#!/usr/bin/env python3
"""Cases for the Stop-time check of hooks/stall_watch.py (`--stop`). Standard library only.

Run it from the repository root:

    python hooks/test_stall_watch_stop.py

Design under test: the Stop hook runs `stall_watch.py --stop`. The mode reads the Stop JSON on
stdin, scans the session transcript for background shells, and prints ONE JSON line
`{"systemMessage": "..."}` that lists each stale job, or prints nothing.

- A job is a Bash call that a background run began. Its id is the `backgroundTaskId` in the
  record's structured `toolUseResult`. Text that quotes a result does not make a job.
- A job is dropped once the transcript holds a `<task-notification>` for its id whose
  `<status>` is terminal: completed, failed, killed or stopped, in any letter case. A stopped notice
  comes on a session resume for a job that did not finish. A running notice closes nothing. The
  notice is a user message or a queued_command attachment record.
- A job is also dropped once a TaskStop result says `Successfully stopped task: <id>` for its id.
  The result is a JSON string, or a list of text blocks. A stop result, or any other text, that
  names another id closes nothing.
- A record whose tool_use_id is not a string does not stop the scan: a job after it is still
  listed.
- A job is stale when its output file has not changed for the quiet age (STALL_WATCH_QUIET,
  default 300 s). A job whose output file is missing, or whose path os.stat rejects (a NUL byte), is
  listed as "unknown", never dropped, and it never drops the other rows.
- A job is listed only when its stall crossed after the previous Stop: the newest stop_hook_summary record,
  skipping the run after a blocked Stop (non-empty hookErrors, or preventedContinuation true). No summary, or an
  unreadable timestamp, lists every quiet job. An unknown job (no output file) is listed when its call is later
  than that Stop.
- A listed job shows its note: the text after `until:` in the description of the Bash call that
  started it, to the end of that line. The note sits on the job's own line, and the message asks
  whether it is met. A job whose call holds no `until:` text is still listed, with no note.
- A background agent (an Agent call started with run_in_background) is a job too. Its id is the
  agentId in the launch's toolUseResult, and its transcript is `<stem>/subagents/agent-<id>.jsonl`
  beside the session file. It is listed when that transcript has not changed for the quiet age and
  its last assistant record holds a tool_use with no result (one long call is not a stall). A
  completed notice or a TaskStop result closes it, as for a shell. A missing transcript is listed
  as unknown, once.
- A resume of a stopped agent is a SendMessage whose result's toolUseResult names the agent as resumedAgentId.
  It reopens the agent: a TaskStop or a completed notice closes an agent only when it is newer than the agent's
  latest launch or resume. The AGENT_LONG age of a resumed agent counts from its latest resume.
- In the Stop check, a background agent that has run AGENT_LONG seconds (1800; STALL_WATCH_LONG overrides)
  blocks the Stop: quiet or busy, in an open call or not, with its transcript missing too. The block names
  the agent and asks for one send_later check-in that names its id. A check-in made after the crossing,
  with a good result, clears it. A notice that says the agent is waiting on its own background work keeps
  it open: it gets no quiet row and no close.
- When guard_stream cannot be imported, --stop still lists each stale job, with no note.
- The busy check (a job whose process tree burns CPU is not listed) has no total time: each ps call keeps its
  own cap (TOOL_TIMEOUT), lsof stops on the hook's silence window, the first ps that gives no answer ends the check, and reads that each finish
  spare a busy job however long they took together.
- Any error prints nothing and exits 0.

Seams: STALL_WATCH_NOW (epoch seconds, the clock), STALL_WATCH_OUTPUT_BASE (a folder that
replaces the folder of each transcript output path and keeps its file name), STALL_WATCH_QUIET
(the age in seconds), STALL_WATCH_LONG (the age in seconds at which a background agent blocks the
Stop). STALL_WATCH_MODULE picks the module under test, as in test_stall_watch.py.

No posix check: this mode must run on Windows. These cases use no sh, ps or lsof, except S21a and
S21c to S21e: they start a shell job, or put a stub sh, ps or lsof first on PATH, and skip off posix,
so Windows runs the rest. Every case that expects silence also runs a control that must list a stale
job, so a mode that is absent or silent everywhere cannot pass it.

The CI-wait check of the same mode (decision ci-wait-reads-run-status, "The fallback"). It reads the same
transcript and prints one JSON line `{"decision": "block", "reason": "..."}`, or nothing:
- A wait opens at the newest ready call: `gh pr ready <N>` in Bash or PowerShell, or a GitHub MCP
  update_pull_request with draft false. Draft true or absent starts none. Quoted text, heredoc bodies and
  `#` comments are no call. Global flags before `pr` (`gh -R <repo> pr ready <N>`) do not hide the call, and the
  PR is read as a merge's is: `-R <repo> <N>`, or the number in a pull URL. A `$VAR` PR word is no number.
  A ready call whose tool_result is a PreToolUse hook refusal opens no wait, and restores the wait it replaced.
  A ready call that ran and then failed (`gh pr ready 5 && false`) still opens one.
- A later user or queued message with a green or cancelled CI verdict line closes the wait. A red verdict
  keeps it open and voids the check-ins before it. A `CI unknown` line (still running included) closes nothing.
- A merge closes the wait only when it names the waited PR: `gh pr merge <N>` or `gh pr close <N>` in Bash or
  PowerShell, `bin/merge <N>` or `merge <N>` (the merge tool), or a GitHub MCP merge_pull_request with that
  pullNumber, or a GitHub MCP update_pull_request with state closed and that pullNumber (it closes as
  `gh pr close` does, whatever its draft field says; state open closes nothing). A bare `gh pr merge` or
  `gh pr close` (no number, so gh aims at the current branch's PR) also closes it. A merge that names another PR closes nothing, and an MCP merge with no pullNumber closes nothing.
  A merge that names a branch (`gh pr merge feature-x`) names no PR, so it closes no numbered wait.
  A merge with only flags and their values (`gh pr merge --squash --body "x"`) is bare, so it closes the wait
  too. A merge with `--auto` closes nothing: nothing has merged yet. A `$VAR` PR word is bare, and a wait on
  `$VAR` closes on any merge or close, as a bare wait does.
- A check-in is a later call of send_later, create_trigger, CronCreate or ScheduleWakeup, bare or on the
  claude-code-remote server. Another MCP server's tool of the same short name (Neon's create_trigger) is no check-in.
  A check-in whose tool_result is an error does not count; one with no result yet, or a good result, does.
  An open wait with no check-in after its anchor (the newest ready call or red verdict) blocks, and the reason
  names the PR.
  A bad or unreadable transcript prints nothing.
- A running-status read of a PR this session opened also opens a wait. A PR is opened by a Bash `gh pr create`
  whose stdout names its /pull/N URL, or by the GitHub MCP create_pull_request whose result holds the URL and the
  head ref. A read ties to it by its number (`gh pr checks N`, a pending read, an error result of exit 8), by its
  head branch (`gh api .../commits/<branch>/check-runs`, in_progress or queued; `gh run view ID --json`, whose output
  names the branch), or by a sha the transcript shows as the PR branch's head: a `gh pr view N --json headRefOid`
  result, a `git rev-parse origin/<branch>` result, or a git push result `old..new <branch>`. A sha ties by prefix,
  at least 7 characters, so a 10-character form of a tied sha ties too. A bare `gh pr create` and a bare
  `gh pr checks` tie to the branch the transcript shows checked out in this folder. A bare `gh pr checks` with no
  such branch, a run view that names neither, and a sha no call ties open no wait. So do a read of another PR, of
  another branch, or a sha shown for another branch, a read of a PR the session did not open, a read before its
  create, and a failed create. A later completed read of the same PR, a merge, a return to draft, or a check-in after
  the read closes the wait. A check-in before the read does not cover it. Quoted text, heredoc bodies and `#`
  comments are no call.
- The check reads the transcript. A wait it would ask for, that names a PR number, costs one `gh api` read of that PR,
  and no other process, network or file write (the cost cases).

The green, unqueued check of the same mode (rule green-unqueued, the GU cases): a PR this session marked ready, green and
that this session has not queued, blocks the Stop, stop_hook_active or not. It reads gh only while something is owed: the
owed PRs newest first, until one is askable.
"""

import ast
import atexit
import builtins
import contextlib
import datetime
import importlib.util
import io
import itertools
import json
import os
import re
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import types
from unittest import mock

from case_runner_test import Skip, run_cases

import ci_wake  # noqa: E402  the one home of the no-workflows read (hooks/ci_wake.py), beside this file
import limits  # noqa: E402  the one reader of the app's command-hook limit (hooks/limits.py), beside this file
from shared_names import MERGE_ENQUEUED_LINE, MERGED_AS_LINE, MERGED_BY_QUEUE_LINE  # noqa: E402  the merge tool's enqueued and merged lines, their one home

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lint"))
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (the one home, lint/_test_temp.py)
sys.path.append(os.path.join(os.path.dirname(HERE), "testing"))  # append: no testing module shadows one this file imports
from claim_line import claim_line  # noqa: E402  the merge tool's claim line (testing/claim_line.py)
import merge_tool_copy  # noqa: E402  the merge tool's source files, merge.py and each family file it loads (testing/merge_tool_copy.py)
MODULE = os.environ.get("STALL_WATCH_MODULE") or os.path.join(HERE, "stall_watch.py")
SETTINGS = os.path.join(HERE, "..", "settings.json")
PY = sys.executable
SCRATCH = _test_temp.run_folder()
atexit.register(shutil.rmtree, SCRATCH, ignore_errors=True)
NOW = int(time.time())  # the clock every case passes as STALL_WATCH_NOW, so no case sleeps
ADVICE = "stop it or tell the owner"
RESUME_SUMMARY = "Background shell command didn't finish before the previous session ended"
WIN_DIR = (r"C:\Users\EXAMPL~1\AppData\Local\Temp\claude"
           r"\C--Users-ExampleUser-Clones-claude-settings\00000000-0000-4000-8000-000000000000\tasks")
CASES = []
NT_DRIVER = ("import json, os, runpy, shlex, shutil, subprocess, sys, tempfile, time, uuid\n"
             "os.name = 'nt'\n"
             "sys.argv = [sys.argv[1], '--stop']\n"
             "runpy.run_path(sys.argv[0], run_name='__main__')\n")


class Fail(Exception):
    pass


def case(fn):
    CASES.append(fn)
    return fn


def expect(ok, msg):
    return [] if ok else [msg]


def new_dir():
    return tempfile.mkdtemp(dir=SCRATCH)


def win_path(job_id):
    return WIN_DIR + "\\" + job_id + ".output"


def call(call_id, command, background=False, desc="test"):
    """A Bash tool_use. A call moved by its timeout has no run_in_background key. desc is the call's
    description; None leaves the key out, as a call in an older transcript has none."""
    inp = {"command": command}
    if desc is not None:
        inp["description"] = desc
    if background:
        inp["run_in_background"] = True
    return {"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": call_id, "name": "Bash", "input": inp}]}}


def started(call_id, job_id, path, timed_out):
    """The tool_result of a background call, with its structured toolUseResult.

    timedOutAfterMs is present only when the timeout moved the call to the background. The text
    follows the transcript: a moved call says so, a call started in the background names its ID."""
    tur = {"stdout": "", "stderr": "", "interrupted": False, "isImage": False,
           "noOutputExpected": False, "backgroundTaskId": job_id}
    if timed_out:
        tur["timedOutAfterMs"] = 120000
        text = ("Command did not complete within its 120s timeout and was moved to the background "
                "(ID: %s). Output is being written to: %s. You will be notified when it finishes."
                % (job_id, path))
    else:
        text = "Command running in background with ID: %s. Output is being written to: %s" % (job_id, path)
    return {"type": "user", "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": call_id, "content": text, "is_error": False}]},
        "toolUseResult": tur}


def moved(job_id, path=None, desc="test"):
    """A Bash call that its timeout moved to the background, and its result."""
    cid = "toolu_" + job_id
    return [call(cid, "sleep 600", desc=desc), started(cid, job_id, path or win_path(job_id), True)]


def flagged(job_id, desc="test", command="sleep 600"):
    """A Bash call started with run_in_background, and its result."""
    cid = "toolu_" + job_id
    return [call(cid, command, background=True, desc=desc),
            started(cid, job_id, win_path(job_id), False)]


def task_notification(job_id, status, summary=None, note=None, result=None):
    """The text of a completion notice: a <task-notification> block. The summary defaults to the
    command name and the status. note and result, when given, are the harness note and the result body that
    follow the summary, as a real notice holds them. Left out, neither element is written."""
    if summary is None:
        summary = 'Background command "sleep 600" ' + status
    extra = ("<note>%s</note>\n" % note if note is not None else "") + (
        "<result>%s</result>\n" % result if result is not None else "")
    return ("<task-notification>\n<task-id>%s</task-id>\n<tool-use-id>toolu_%s</tool-use-id>\n"
            "<output-file>%s</output-file>\n<status>%s</status>\n"
            "<summary>%s</summary>\n%s</task-notification>"
            % (job_id, job_id, win_path(job_id), status, summary, extra))


def notice(job_id, status="completed", summary=None, note=None, result=None):
    """A completion notice as the transcript holds it: a user message whose content is a string."""
    return {"type": "user", "message": {"role": "user",
                                        "content": task_notification(job_id, status, summary, note, result)}}


def attachment_notice(job_id, status="completed", summary=None, note=None, result=None):
    """The same notice as a queued_command attachment record. It has no message key."""
    return {"type": "attachment", "attachment": {
        "type": "queued_command", "prompt": task_notification(job_id, status, summary, note, result)}}


def stop_call(call_id, job_id):
    """A TaskStop tool_use, as the assistant records it."""
    return {"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": call_id, "name": "TaskStop", "input": {"task_id": job_id}}]}}


def stop_result(call_id, job_id, command="sleep 600", blocks=False):
    """The result of a TaskStop call: a tool_result whose content is a JSON string, or a list of
    text blocks when blocks is true, and a toolUseResult with the same fields."""
    body = {"message": "Successfully stopped task: %s (%s)" % (job_id, command), "task_id": job_id,
            "task_type": "local_bash", "command": command}
    content = [{"type": "text", "text": body["message"]}] if blocks else json.dumps(body)
    return {"type": "user", "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": call_id, "content": content}]},
        "toolUseResult": body}


def tool_result(call_id, text, is_error=False, tool_use_result=None):
    """The user record that carries one call's result: a tool_result block with its is_error flag. The record's
    toolUseResult is tool_use_result, when given."""
    rec = {"type": "user", "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": call_id, "content": text, "is_error": is_error}]}}
    if tool_use_result is not None:
        rec["toolUseResult"] = tool_use_result
    return rec


def bash_result(call_id, text):
    """The result of a Bash call that started no job: plain stdout, no task id."""
    return tool_result(call_id, text, tool_use_result={"stdout": text, "stderr": "", "interrupted": False})


def assistant_text(text):
    """A plain text block of an assistant message."""
    return {"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "text", "text": text}]}}


def transcript(items, agents=(), folder=None):
    """Write a session transcript, and each agent's transcript beside it. A dict is one JSON record;
    bytes are written as they are. agents is a list of (agent id, records, idle) tuples: each agent
    transcript is written at agent_path() with its mtime idle seconds before NOW. folder, when given,
    holds the session file."""
    folder = folder or new_dir()
    path = os.path.join(folder, "session.jsonl")
    with open(path, "wb") as f:
        for item in items:
            f.write(item if isinstance(item, bytes) else json.dumps(item).encode("utf-8") + b"\n")
    for aid, records, idle in agents:
        out = agent_path(folder, aid)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "wb") as f:
            for rec in records:
                f.write(json.dumps(rec).encode("utf-8") + b"\n")
        os.utime(out, (NOW - idle, NOW - idle))
    return path


def prompt(text):
    """A user prompt that opens a turn: a user message whose content is plain text."""
    return {"type": "user", "message": {"role": "user", "content": text}}


def at(rec, ago):
    """The record with the timestamp the transcript gives it: `ago` seconds before NOW, as ISO text
    ending in Z."""
    return dict(rec, timestamp=time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(NOW - ago)))


def stamped(records, ago):
    """Each record of a list, stamped `ago` seconds before NOW."""
    return [at(rec, ago) for rec in records]


def stop_summary(ago, blocked=False):
    """The stop_hook_summary record the harness writes after each Stop run, with the fields of a real one.
    blocked gives it hookErrors: a Stop that a hook blocked, whose next run is not a Stop (scan_jobs)."""
    return at({"type": "system", "subtype": "stop_hook_summary", "hookCount": 2,
               "hookInfos": [{"command": "command hook 1", "durationMs": 77}, {"command": "command hook 2"}],
               "hookErrors": ["Stop hook: send the report now."] if blocked else [],
               "hookAdditionalContext": [], "preventedContinuation": False, "stopReason": "",
               "hasOutput": blocked, "level": "suggestion"}, ago)


def queue_op(operation, ago):
    """A queue-operation record: a queued prompt that is enqueued or dequeued. It opens no turn."""
    return at({"type": "queue-operation", "operation": operation, "sessionId": "test-stall-watch-stop",
               "content": "queued prompt"}, ago)


def meta_wake(text, ago):
    """A user record with isMeta true: a hand-back or a hook's feedback that wakes a turn with no prompt."""
    return at({"type": "user", "isMeta": True, "message": {"role": "user", "content": text}}, ago)


def stop_listing(recs, base, now=None):
    """Run one Stop over the records. Return (problems, systemMessage), the message '' when none printed."""
    rc, out, err = run_stop(transcript(recs), base, now=now)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    return problems, system_message(out, problems)


def output_file(base, job_id, idle):
    """Write <base>/<job_id>.output, its mtime set idle seconds before NOW."""
    os.makedirs(base, exist_ok=True)
    path = os.path.join(base, job_id + ".output")
    with open(path, "wb") as f:
        f.write(b"output\n")
    os.utime(path, (NOW - idle, NOW - idle))
    return path


REMOTE_ENV = "CLAUDE_CODE_REMOTE"  # guard_core.is_cloud() reads this: exactly "true" in a cloud session


# Runs the Stop mode of the module with git_reads.silence_window, the hook's silence window, cut to argv[2] seconds.
WINDOW_DRIVER = """import os, runpy, sys
mod, window = sys.argv[1], float(sys.argv[2])
sys.path.insert(0, os.path.dirname(os.path.abspath(mod)))
import git_reads
git_reads.silence_window = lambda: window
sys.argv = [mod, "--stop"]
runpy.run_path(mod, run_name="__main__")
"""


def no_gh_folder():
    """A folder holding a gh that fails at once. It goes on PATH behind a case's own stubs, so a Stop's PR state read
    reads unknown and never reaches the real gh, which has no total time limit to end a stall."""
    folder = os.path.join(SCRATCH, "no-gh")
    os.makedirs(folder, exist_ok=True)
    for name, text in (("gh", "#!/bin/sh\nexit 1\n"), ("gh.cmd", "@exit /b 1\r\n")):
        stub = os.path.join(folder, name)
        if not os.path.exists(stub):
            with open(stub, "w", encoding="utf-8", newline="") as f:
                f.write(text)
            os.chmod(stub, 0o755)
    return folder


def run_stop(transcript_path, base=None, stop_hook_active=False, quiet=None, stdin=None, nt=False,
             module=None, now=None, path_first=None, long=None, remote=None, window=None, entrypoint=None):
    """Run the Stop mode the way the Stop hook does. Return (rc, stdout, stderr). module, when
    given, is the script run in place of MODULE. now, when given, is the clock of this Stop (epoch
    seconds), so a case can run an earlier Stop than the others. path_first, when given, is a folder put
    first on PATH, so a stub of lsof or ps in it runs in place of the tool. long, when given, is
    STALL_WATCH_LONG: the age in seconds at which a background agent blocks the Stop. remote, when given,
    sets CLAUDE_CODE_REMOTE to "true" (True) or removes it (False); left None, the caller's env stands. window,
    when given, is the silence window in seconds, in place of the hook's."""
    mod = module or MODULE
    if not os.path.isfile(mod):
        raise Fail(f"{mod} is missing")
    env = {k: v for k, v in os.environ.items() if not k.startswith("STALL_WATCH_")}
    if module is not None:
        env.pop("PYTHONPATH", None)  # a copy must not import its siblings from another checkout
    env.pop("GH_REPO", None)
    env.pop("MAILBOX_REPO", None)  # set, it arms the mail waiter check in a cloud run; test_mail_wait.py tests that
    env["PATH"] = os.pathsep.join(([path_first] if path_first else []) + [no_gh_folder(), env.get("PATH", "")])
    if remote is not None:
        if remote:
            env[REMOTE_ENV] = "true"
        else:
            env.pop(REMOTE_ENV, None)
    if entrypoint is not None:
        env["CLAUDE_CODE_ENTRYPOINT"] = entrypoint
    env["STALL_WATCH_NOW"] = str(NOW if now is None else now)
    if base is not None:
        env["STALL_WATCH_OUTPUT_BASE"] = base
    if quiet is not None:
        env["STALL_WATCH_QUIET"] = str(quiet)
    if long is not None:
        env["STALL_WATCH_LONG"] = str(long)
    if stdin is None:
        payload = {"session_id": "test-stall-watch-stop", "hook_event_name": "Stop", "cwd": SCRATCH,
                   "transcript_path": transcript_path, "stop_hook_active": stop_hook_active}
        stdin = json.dumps(payload).encode("utf-8")
    argv = [PY, "-c", NT_DRIVER, mod] if nt else [PY, mod, "--stop"]
    if window is not None:
        argv = [PY, "-c", WINDOW_DRIVER, mod, str(window)]
    proc = subprocess.run(argv, input=stdin, capture_output=True, env=env, timeout=20)
    return proc.returncode, proc.stdout.decode("utf-8", "replace"), proc.stderr.decode("utf-8", "replace")


def system_message(out, problems):
    """Return the systemMessage of the one JSON line the mode prints, or '' when it printed nothing."""
    if out.strip() == "":
        return ""
    if len(out.strip().splitlines()) != 1:
        problems.append(f"stop output is not one line: {out[:200]!r}")
    try:
        msg = json.loads(out)["systemMessage"]
    except (ValueError, KeyError, TypeError):
        problems.append(f"stop output is not a systemMessage JSON object: {out[:200]!r}")
        return ""
    if not isinstance(msg, str):
        problems.append("systemMessage is not a string")
        return ""
    return msg


def listed_once(msg, job_id, by_line=False):
    """Each job prints its output path once, so its file name appears once. An agent row (by_line)
    names the agent id, so the lines that name the id are counted instead."""
    if by_line:
        n = sum(job_id in line for line in msg.splitlines())
    else:
        n = msg.count(job_id + ".output")
    return expect(n == 1, f"job {job_id} listed {n} times, want 1: {msg!r}")


@case
def stale_moved_job_is_listed():
    """S1. a call its timeout moved to the background, quiet 600 s: listed once, with age and advice"""
    base = new_dir()
    output_file(base, "bmv600a", 600)
    rc, out, err = run_stop(transcript(moved("bmv600a")), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += listed_once(msg, "bmv600a")
    problems += expect("600s" in msg, f"age 600s is not in the listing: {msg!r}")
    problems += expect(ADVICE in msg.lower(), f"no advice {ADVICE!r}: {msg!r}")
    return problems


@case
def stale_flagged_job_is_listed():
    """S2. a call started with run_in_background, quiet 600 s: listed, from the same signal"""
    base = new_dir()
    output_file(base, "bfl600b", 600)
    rc, out, err = run_stop(transcript(flagged("bfl600b")), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += listed_once(msg, "bfl600b")
    return problems


def terminal_notice_drops_job_and_its_neighbour_stays():
    """S3. completed, failed and killed notices drop their jobs (completed is sent twice, as in the
    transcript). A stale job with no notice is still listed, so the mode itself works"""
    base = new_dir()
    for job in ("bdone600", "bfail600", "bkill600", "bopen600"):
        output_file(base, job, 600)
    recs = (moved("bdone600") + moved("bfail600") + moved("bkill600") + moved("bopen600")
            + [notice("bdone600"), notice("bdone600"), notice("bfail600", "failed"),
               notice("bkill600", "killed")])
    rc, out, err = run_stop(transcript(recs), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    for job in ("bdone600", "bfail600", "bkill600"):
        problems += expect(job not in msg, f"job {job} has a terminal notice but is listed: {msg!r}")
    problems += listed_once(msg, "bopen600")
    return problems


@case
def fresh_output_is_not_listed():
    """S4. a job whose output changed 10 s ago is not listed; a stale job beside it is"""
    base = new_dir()
    output_file(base, "bfresh10", 10)
    output_file(base, "bstale600", 600)
    rc, out, err = run_stop(transcript(moved("bfresh10") + moved("bstale600")), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += expect("bfresh10" not in msg, f"a job quiet 10 s is listed: {msg!r}")
    problems += listed_once(msg, "bstale600")
    return problems


@case
def no_job_prints_nothing_and_quoted_result_is_not_a_job():
    """S5. no background job: prints nothing, exit 0. Text that quotes a background result, with a
    stale output file behind it, is not a job. Control: the same transcript plus a real stale job
    lists that job and not the quoted one"""
    base = new_dir()
    output_file(base, "bquote600", 600)
    quoted = ("Command running in background with ID: bquote600. Output is being written to: %s\n"
              '"backgroundTaskId":"bquote600"' % win_path("bquote600"))
    quote_recs = [
        call("toolu_ls", "ls"),
        {"type": "user", "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": "toolu_ls", "content": "a\nb", "is_error": False}]},
         "toolUseResult": {"stdout": "a\nb", "stderr": "", "interrupted": False}},
        call("toolu_cat", "cat notes.txt"),
        {"type": "user", "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": "toolu_cat", "content": quoted, "is_error": False}]}},
    ]
    rc, out, err = run_stop(transcript(quote_recs), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    problems += expect(out.strip() == "", f"printed {out.strip()[:160]!r} with no job")
    output_file(base, "breal600", 600)
    rc, out, err = run_stop(transcript(quote_recs + moved("breal600")), base)
    msg = system_message(out, problems)
    problems += listed_once(msg, "breal600")
    problems += expect("bquote600" not in msg, f"quoted text was listed as a job: {msg!r}")
    return problems


def missing_or_unreadable_transcript_prints_nothing():
    """S6a. transcript path missing, or a folder: exit 0, nothing printed. Control: a readable
    transcript lists its stale job"""
    base = new_dir()
    output_file(base, "bgone600", 600)
    missing = os.path.join(new_dir(), "gone.jsonl")
    folder = new_dir()
    problems = []
    for bad in (missing, folder):
        rc, out, err = run_stop(bad, base)
        problems += expect(rc == 0, f"{bad}: exit {rc}, want 0: {err.strip()[:200]}")
        problems += expect(out.strip() == "", f"{bad}: printed {out.strip()[:120]!r}")
    rc, out, err = run_stop(transcript(moved("bgone600")), base)
    msg = system_message(out, problems)
    problems += listed_once(msg, "bgone600")
    return problems


def bad_stop_payload_prints_nothing():
    """S6b. stdin that is not JSON, or empty: exit 0, nothing printed. Control: a good payload
    lists the stale job"""
    base = new_dir()
    output_file(base, "bpay600", 600)
    tr = transcript(moved("bpay600"))
    problems = []
    for bad in (b"{not json", b""):
        rc, out, err = run_stop(tr, base, stdin=bad)
        problems += expect(rc == 0, f"stdin {bad!r}: exit {rc}, want 0: {err.strip()[:200]}")
        problems += expect(out.strip() == "", f"stdin {bad!r}: printed {out.strip()[:120]!r}")
    rc, out, err = run_stop(tr, base)
    msg = system_message(out, problems)
    problems += listed_once(msg, "bpay600")
    return problems


@case
def missing_output_file_is_unknown_not_clear():
    """S6c. a job with no output file and no notice: its line says unknown, exit 0. Control: a
    stale job beside it is listed with its age"""
    base = new_dir()
    output_file(base, "bhasout600", 600)
    recs = moved("bnoout600") + moved("bhasout600")
    rc, out, err = run_stop(transcript(recs), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    lines = msg.splitlines()
    problems += expect(any("bnoout600" in l and "unknown" in l.lower() for l in lines),
                       f"no line for bnoout600 says unknown: {msg!r}")
    problems += expect("clear" not in msg.lower(), f"the listing says clear: {msg!r}")
    problems += listed_once(msg, "bhasout600")
    return problems


@case
def stop_hook_active_prints_nothing():
    """S7. stop_hook_active true (this firing already rewrote the turn): nothing printed, exit 0.
    Control: the same transcript with stop_hook_active false lists the stale job"""
    base = new_dir()
    output_file(base, "bactive600", 600)
    tr = transcript(moved("bactive600"))
    rc, out, err = run_stop(tr, base, stop_hook_active=True)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    problems += expect(out.strip() == "", f"printed {out.strip()[:120]!r} with stop_hook_active true")
    rc, out, err = run_stop(tr, base, stop_hook_active=False)
    msg = system_message(out, problems)
    problems += listed_once(msg, "bactive600")
    return problems


@case
def each_stale_job_is_listed_once():
    """S8. three stale jobs, one of them with a duplicated started record: each listed exactly once"""
    base = new_dir()
    ids = ["bmany601", "bmany602", "bmany603"]
    recs = []
    for job in ids:
        output_file(base, job, 600)
        recs += moved(job)
    recs += moved("bmany601")[1:]  # the same started record again
    rc, out, err = run_stop(transcript(recs), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    for job in ids:
        problems += listed_once(msg, job)
    problems += expect(msg.count(".output") == 3, f"{msg.count('.output')} output paths, want 3: {msg!r}")
    return problems


@case
def default_age_is_300_seconds():
    """S9a. no STALL_WATCH_QUIET: a job quiet 200 s is not listed, one quiet 400 s is"""
    base = new_dir()
    output_file(base, "bdef200", 200)
    output_file(base, "bdef400", 400)
    rc, out, err = run_stop(transcript(moved("bdef200") + moved("bdef400")), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += expect("bdef200" not in msg, f"a job quiet 200 s is listed under the 300 s default: {msg!r}")
    problems += listed_once(msg, "bdef400")
    return problems


@case
def quiet_env_sets_the_age():
    """S9b. STALL_WATCH_QUIET=60 (the same name the PreToolUse watch reads): quiet 120 s is listed,
    quiet 30 s is not"""
    base = new_dir()
    output_file(base, "bq120", 120)
    output_file(base, "bq30", 30)
    rc, out, err = run_stop(transcript(moved("bq120") + moved("bq30")), base, quiet=60)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += expect("bq30" not in msg, f"a job quiet 30 s is listed under a 60 s age: {msg!r}")
    problems += listed_once(msg, "bq120")
    return problems


def stop_watch_rows():
    """The settings.json Stop rows that run stall_watch.py --stop. Raises OSError or ValueError when the file
    cannot be read."""
    with open(SETTINGS, encoding="utf-8") as f:
        cfg = json.load(f)
    rows = []
    for entry in cfg.get("hooks", {}).get("Stop", []):
        for h in entry.get("hooks", []):
            if re.search(r"stall_watch\.py.*--stop\b", h.get("command", "")):
                rows.append(h)
    return rows


@case
def settings_has_one_stop_row_for_stop_mode():
    """S10. settings.json: exactly one Stop row runs stall_watch.py --stop, and it sets no timeout, so the app's
    command-hook limit applies (decision hang-stop)"""
    try:
        rows = stop_watch_rows()
    except (OSError, ValueError) as e:
        return [f"cannot read {SETTINGS}: {e}"]
    problems = expect(len(rows) == 1, f"{len(rows)} Stop rows run stall_watch.py --stop, want 1")
    problems += expect(all("timeout" not in h for h in rows),
                       f"timeout is {[h.get('timeout') for h in rows]}, want none: the app's command-hook limit applies")
    return problems


@case
def windows_style_paths_resolve_by_file_name():
    """S11a. transcript paths with a drive letter and backslashes: the file is found by its name
    under the base folder, so it is not unknown"""
    base = new_dir()
    output_file(base, "bwinpath600", 600)
    rc, out, err = run_stop(transcript(moved("bwinpath600")), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += listed_once(msg, "bwinpath600")
    problems += expect("unknown" not in msg.lower(), f"an existing file is reported unknown: {msg!r}")
    problems += expect("600s" in msg, f"age 600s is not in the listing: {msg!r}")
    return problems


@case
def windows_path_is_printed_as_written():
    """S11b. no base folder, a drive-letter path with no file behind it: the job is listed as
    unknown, and the path shows its backslashes once, as written"""
    rc, out, err = run_stop(transcript(moved("bwinmiss60")), None)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += expect(WIN_DIR in msg, f"the path is not printed as written, with single backslashes: {msg!r}")
    problems += expect(any("bwinmiss60" in l and "unknown" in l.lower() for l in msg.splitlines()),
                       f"no line for bwinmiss60 says unknown: {msg!r}")
    return problems


@case
def real_windows_path_is_stat_ed():
    """S11c. Windows only: a real temp file at its real drive-letter path, quiet 600 s: listed"""
    if os.name != "nt":
        raise Skip("needs a Windows host")
    real = output_file(new_dir(), "bwinreal600", 600)
    rc, out, err = run_stop(transcript(moved("bwinreal600", path=real)), None)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += listed_once(msg, "bwinreal600")
    problems += expect("unknown" not in msg.lower(), f"a real file is reported unknown: {msg!r}")
    return problems


def huge_or_non_utf8_line_does_not_stop_the_scan():
    """S12a. a 3 MB line and a line with invalid UTF-8 bytes come before a stale job: exit 0,
    and the job is listed"""
    base = new_dir()
    output_file(base, "bhuge600", 600)
    big = b'{"type":"user","message":{"role":"user","content":"' + b"x" * (3 << 20) + b"\xff\xfe\"}}\n"
    bad = b'{"type":"user","message":{"role":"user","content":"\xff\xc3("}}\n'
    rc, out, err = run_stop(transcript([big, bad] + moved("bhuge600")), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += listed_once(msg, "bhuge600")
    return problems


def garbage_or_truncated_line_keeps_earlier_jobs():
    """S12b. a line that is not JSON in the middle, and a truncated last line (a live transcript):
    the stale job before them is still listed"""
    base = new_dir()
    output_file(base, "btrunc600", 600)
    tr = transcript([b"not json at all\n"] + moved("btrunc600")
                    + [b'{"type":"assistant","message":{"role":"assi'])
    rc, out, err = run_stop(tr, base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += listed_once(msg, "btrunc600")
    return problems


@case
def stop_mode_has_no_posix_check():
    """S13. with os.name patched to nt the mode still lists the stale job"""
    base = new_dir()
    output_file(base, "bnt600", 600)
    rc, out, err = run_stop(transcript(moved("bnt600")), base, nt=True)
    problems = expect(rc == 0, f"exit {rc}, want 0 with os.name nt: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += listed_once(msg, "bnt600")
    return problems


def attachment_completed_notice_closes_job():
    """S14a. a completed notice that arrives as a queued_command attachment closes its job, and a
    stale job with no notice beside it is still listed"""
    base = new_dir()
    output_file(base, "batt600", 600)
    output_file(base, "batt601", 600)
    recs = moved("batt600") + moved("batt601") + [attachment_notice("batt600")]
    rc, out, err = run_stop(transcript(recs), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += expect("batt600" not in msg,
                       f"job batt600 has an attachment completed notice but is listed: {msg!r}")
    problems += listed_once(msg, "batt601")
    return problems


def attachment_failed_and_killed_notices_close_jobs():
    """S14b. failed and killed notices in attachment form close their jobs, and an open job beside
    them is still listed"""
    base = new_dir()
    for job in ("bafail600", "bakill600", "baopen600"):
        output_file(base, job, 600)
    recs = (moved("bafail600") + moved("bakill600") + moved("baopen600")
            + [attachment_notice("bafail600", "failed"), attachment_notice("bakill600", "killed")])
    rc, out, err = run_stop(transcript(recs), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    for job in ("bafail600", "bakill600"):
        problems += expect(job not in msg, f"job {job} has a terminal attachment notice but is listed: {msg!r}")
    problems += listed_once(msg, "baopen600")
    return problems


def attachment_notice_for_longer_id_does_not_close_shorter_job():
    """S14c. a notice for bapfx600 does not close the job bapfx60, whose id is a prefix of it. The
    notice does close bapfx600 itself"""
    base = new_dir()
    output_file(base, "bapfx60", 600)
    output_file(base, "bapfx600", 600)
    recs = moved("bapfx60") + moved("bapfx600") + [attachment_notice("bapfx600")]
    rc, out, err = run_stop(transcript(recs), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += expect("bapfx600" not in msg, f"job bapfx600 has its notice but is listed: {msg!r}")
    problems += listed_once(msg, "bapfx60")
    return problems


def attachment_record_without_prompt_does_not_stop_the_scan():
    """S14d. attachment records with no attachment key, a string attachment, no prompt, or a prompt
    that is null or a list come before a good notice: exit 0, the notice still closes its job, and
    the stale job before them is still listed"""
    base = new_dir()
    output_file(base, "banoprm600", 600)
    output_file(base, "banoprmk600", 600)
    bad = [
        {"type": "attachment"},
        {"type": "attachment", "attachment": "not an object"},
        {"type": "attachment", "attachment": {"type": "queued_command"}},
        {"type": "attachment", "attachment": {"type": "queued_command", "prompt": None}},
        {"type": "attachment", "attachment": {"type": "queued_command", "prompt": ["a", "list"]}},
    ]
    recs = moved("banoprm600") + bad + moved("banoprmk600") + [attachment_notice("banoprmk600")]
    rc, out, err = run_stop(transcript(recs), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += expect("banoprmk600" not in msg, f"the notice after the bad records did not close its job: {msg!r}")
    problems += listed_once(msg, "banoprm600")
    return problems


def stop_result_closes_stopped_job():
    """S15a. a job followed by a TaskStop result 'Successfully stopped task: ID' is closed. The
    command text of that result names another job, which stays listed"""
    base = new_dir()
    output_file(base, "bstop600", 600)
    output_file(base, "bstopk600", 600)
    recs = (moved("bstop600") + moved("bstopk600")
            + [stop_call("toolu_stop1", "bstop600"),
               stop_result("toolu_stop1", "bstop600", command='echo "Successfully stopped task: bstopk600"')])
    rc, out, err = run_stop(transcript(recs), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += expect("bstop600" not in msg, f"job bstop600 has a stop result but is listed: {msg!r}")
    problems += listed_once(msg, "bstopk600")
    return problems


def stop_result_for_longer_id_does_not_close_shorter_job():
    """S15b. a stop result for bpfx600 does not close the job bpfx60, whose id is a prefix of it. The
    stop closes bpfx600 itself"""
    base = new_dir()
    output_file(base, "bpfx60", 600)
    output_file(base, "bpfx600", 600)
    recs = (moved("bpfx60") + moved("bpfx600")
            + [stop_call("toolu_stop2", "bpfx600"), stop_result("toolu_stop2", "bpfx600")])
    rc, out, err = run_stop(transcript(recs), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += expect("bpfx600" not in msg, f"job bpfx600 has a stop result but is listed: {msg!r}")
    problems += listed_once(msg, "bpfx60")
    return problems


def assistant_text_naming_another_id_does_not_close_job():
    """S15c. an assistant message that quotes 'Successfully stopped task' for another id, and names
    the stale job, does not close that job. The real stop result still closes its own job"""
    base = new_dir()
    output_file(base, "bastxt600", 600)
    output_file(base, "bastxk600", 600)
    recs = (moved("bastxt600") + moved("bastxk600")
            + [assistant_text("Successfully stopped task: batxother (sleep 9). bastxt600 is still running."),
               stop_call("toolu_stop3", "bastxk600"), stop_result("toolu_stop3", "bastxk600")])
    rc, out, err = run_stop(transcript(recs), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += expect("bastxk600" not in msg, f"job bastxk600 has a stop result but is listed: {msg!r}")
    problems += listed_once(msg, "bastxt600")
    return problems


def other_tool_result_naming_another_id_does_not_close_job():
    """S15d. a Bash result that quotes 'Successfully stopped task' for another id, and names the
    stale job, does not close that job. The real stop result still closes its own job"""
    base = new_dir()
    output_file(base, "batool600", 600)
    output_file(base, "batoolk600", 600)
    recs = (moved("batool600") + moved("batoolk600")
            + [call("toolu_grep", "cat notes.txt"),
               bash_result("toolu_grep", "Successfully stopped task: batoolx (sleep 9)\nbatool600 still running"),
               stop_call("toolu_stop4", "batoolk600"), stop_result("toolu_stop4", "batoolk600")])
    rc, out, err = run_stop(transcript(recs), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += expect("batoolk600" not in msg, f"job batoolk600 has a stop result but is listed: {msg!r}")
    problems += listed_once(msg, "batool600")
    return problems


def stopped_notice_in_record_form_closes_job():
    """S16a. a stopped notice, as a session resume sends it, in user-record form closes its job. An
    open stale job beside it is still listed"""
    base = new_dir()
    output_file(base, "bstpu600", 600)
    output_file(base, "bstpuopen600", 600)
    recs = moved("bstpu600") + moved("bstpuopen600") + [notice("bstpu600", "stopped", RESUME_SUMMARY)]
    rc, out, err = run_stop(transcript(recs), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += expect("bstpu600" not in msg, f"job bstpu600 has a stopped notice but is listed: {msg!r}")
    problems += listed_once(msg, "bstpuopen600")
    return problems


def stopped_notice_in_attachment_form_closes_job():
    """S16b. the same stopped notice as a queued_command attachment closes its job. An open stale
    job beside it is still listed"""
    base = new_dir()
    output_file(base, "bstpa600", 600)
    output_file(base, "bstpaopen600", 600)
    recs = moved("bstpa600") + moved("bstpaopen600") + [attachment_notice("bstpa600", "stopped", RESUME_SUMMARY)]
    rc, out, err = run_stop(transcript(recs), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += expect("bstpa600" not in msg,
                       f"job bstpa600 has a stopped attachment notice but is listed: {msg!r}")
    problems += listed_once(msg, "bstpaopen600")
    return problems


@case
def running_notice_does_not_close_job_and_stopped_notice_does():
    """S16c. a running notice in user-record form leaves its job listed once. A stopped notice in
    attachment form closes its own job, so that job is not listed."""
    base = new_dir()
    output_file(base, "brunrun600", 600)
    output_file(base, "bstpb600", 600)
    recs = (moved("brunrun600") + moved("bstpb600")
            + [notice("brunrun600", "running"), attachment_notice("bstpb600", "stopped", RESUME_SUMMARY)])
    rc, out, err = run_stop(transcript(recs), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += listed_once(msg, "brunrun600")
    problems += expect("bstpb600" not in msg, f"job bstpb600 has a stopped attachment notice but is listed: {msg!r}")
    return problems


def stopped_notice_for_longer_id_does_not_close_shorter_job():
    """S16d. a stopped notice for bstpq600 does not close bstpq60, whose id is a prefix of it. The
    notice closes bstpq600 itself"""
    base = new_dir()
    output_file(base, "bstpq60", 600)
    output_file(base, "bstpq600", 600)
    recs = moved("bstpq60") + moved("bstpq600") + [notice("bstpq600", "stopped", RESUME_SUMMARY)]
    rc, out, err = run_stop(transcript(recs), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += expect("bstpq600" not in msg, f"job bstpq600 has a stopped notice but is listed: {msg!r}")
    problems += listed_once(msg, "bstpq60")
    return problems


def stop_result_as_text_blocks_closes_job():
    """S17a. a TaskStop result whose content is a list of text blocks closes its job, as the string
    form does. An open stale job beside it is still listed"""
    base = new_dir()
    output_file(base, "bblk600", 600)
    output_file(base, "bblkopen600", 600)
    recs = (moved("bblk600") + moved("bblkopen600")
            + [stop_call("toolu_blk1", "bblk600"), stop_result("toolu_blk1", "bblk600", blocks=True)])
    rc, out, err = run_stop(transcript(recs), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += expect("bblk600" not in msg, f"job bblk600 has a block-list stop result but is listed: {msg!r}")
    problems += listed_once(msg, "bblkopen600")
    return problems


def stop_result_as_text_blocks_for_longer_id_does_not_close_shorter_job():
    """S17b. a block-list stop result for bblx600 does not close bblx60, whose id is a prefix of it.
    The stop closes bblx600 itself"""
    base = new_dir()
    output_file(base, "bblx60", 600)
    output_file(base, "bblx600", 600)
    recs = (moved("bblx60") + moved("bblx600")
            + [stop_call("toolu_blk2", "bblx600"), stop_result("toolu_blk2", "bblx600", blocks=True)])
    rc, out, err = run_stop(transcript(recs), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += expect("bblx600" not in msg, f"job bblx600 has a block-list stop result but is listed: {msg!r}")
    problems += listed_once(msg, "bblx60")
    return problems


def malformed_tool_use_id_does_not_drop_the_alarm():
    """S18. user records whose tool_use_id is a list, or a dict, come before one open stale job:
    exit 0, and the alarm still lists that job"""
    base = new_dir()
    output_file(base, "bmal600", 600)
    bad = [
        {"type": "user", "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": ["q"], "content": "Successfully stopped task: other"}]}},
        {"type": "user", "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": {"id": "q"}, "content": "Successfully stopped task: other"}]}},
    ]
    rc, out, err = run_stop(transcript(bad + moved("bmal600")), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += listed_once(msg, "bmal600")
    return problems


def mixed_case_status_closes_job():
    """S19. a notice with status 'Completed', and an attachment notice with status 'KILLED', close
    their jobs. An open stale job beside them is still listed"""
    base = new_dir()
    for job in ("bmixc600", "bmixk600", "bmixopen600"):
        output_file(base, job, 600)
    recs = (moved("bmixc600") + moved("bmixk600") + moved("bmixopen600")
            + [notice("bmixc600", "Completed"), attachment_notice("bmixk600", "KILLED")])
    rc, out, err = run_stop(transcript(recs), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    for job in ("bmixc600", "bmixk600"):
        problems += expect(job not in msg, f"job {job} has a mixed-case terminal notice but is listed: {msg!r}")
    problems += listed_once(msg, "bmixopen600")
    return problems


def nul_path_drops_one_row_not_the_run():
    """S12c. a job whose output path holds a NUL byte (os.stat raises ValueError) is listed as
    unknown, and a stale job beside it is still listed"""
    base = new_dir()
    output_file(base, "bnulgood600", 600)
    recs = moved("bnul600", path=WIN_DIR + "\\bnul\x00600.output") + moved("bnulgood600")
    rc, out, err = run_stop(transcript(recs), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += expect("unknown" in line_of(msg, "bnul600"), f"the NUL-path job has no unknown row: {msg!r}")
    problems += listed_once(msg, "bnulgood600")
    return problems


def line_of(msg, job_id):
    """The line of the message that names the job, or '' when none does."""
    return next((line for line in msg.splitlines() if job_id in line), "")


@case
def until_note_is_printed_beside_its_quiet_job():
    """N1. a quiet job whose call's description holds `until: <condition>` shows that condition on
    the job's own line, and the message asks whether it is met"""
    base = new_dir()
    output_file(base, "bnote600", 600)
    recs = flagged("bnote600", desc="Serve q_max files on 3202. until: round 1 bids are served")
    rc, out, err = run_stop(transcript(recs), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += listed_once(msg, "bnote600")
    problems += expect("round 1 bids are served" in line_of(msg, "bnote600"),
                       f"the note is not on the job's own line: {msg!r}")
    problems += expect(re.search(r"\bmet\b", msg.lower()) is not None,
                       f"the message does not ask whether the condition is met: {msg!r}")
    return problems


@case
def each_quiet_job_shows_its_own_note():
    """N2. three quiet jobs: a flagged call and a call its timeout moved, each with its own note, and
    a call with no description. Each note sits on its own job's line only, and the job with no note
    is still listed"""
    base = new_dir()
    for job in ("bnoteA", "bnoteB", "bnoteC"):
        output_file(base, job, 600)
    recs = (flagged("bnoteA", desc="until: round 1 bids are served")
            + moved("bnoteB", desc="until: round 2 bids are served")
            + flagged("bnoteC", desc=None))
    rc, out, err = run_stop(transcript(recs), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    for job in ("bnoteA", "bnoteB", "bnoteC"):
        problems += listed_once(msg, job)
    a, b, c = line_of(msg, "bnoteA"), line_of(msg, "bnoteB"), line_of(msg, "bnoteC")
    problems += expect("round 1 bids are served" in a and "round 2" not in a,
                       f"job A's line does not hold only its own note: {a!r}")
    problems += expect("round 2 bids are served" in b and "round 1" not in b,
                       f"job B's line does not hold only its own note: {b!r}")
    problems += expect("round" not in c, f"job C has no note, but its line names one: {c!r}")
    return problems


@case
def stop_lists_quiet_job_without_notes_when_guard_stream_is_missing():
    """N3. guard_stream cannot be imported (a scratch copy of stall_watch.py, shared_names.py and own_session.py,
    with no guard_stream beside them): --stop exits 0 and lists the quiet job once, with no note. A control runs
    the real module on the same transcript and shows the note, so the missing note is not a broken fixture"""
    base = new_dir()
    output_file(base, "bnoimp600", 600)
    recs = flagged("bnoimp600", desc="Serve q_max files on 3202. until: round 1 bids are served")
    path = transcript(recs)
    lone = new_dir()
    shutil.copy(MODULE, os.path.join(lone, "stall_watch.py"))
    shutil.copy(os.path.join(HERE, "shared_names.py"), lone)
    # stall_watch imports own_session with no guard, so the copy needs it; guard_stream is the one left out
    shutil.copy(os.path.join(HERE, "own_session.py"), lone)
    shutil.copy(os.path.join(HERE, "utf8_streams.py"), lone)  # its main block switches the streams first
    rc, out, err = run_stop(path, base, module=os.path.join(lone, "stall_watch.py"))
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += listed_once(msg, "bnoimp600")
    problems += expect("600s" in msg, f"age 600s is not in the listing: {msg!r}")
    problems += expect("round 1 bids" not in msg and "| until:" not in msg,
                       f"a note is printed with guard_stream missing: {msg!r}")
    rc, out, err = run_stop(path, base)
    control = system_message(out, [])
    problems += expect(rc == 0 and "round 1 bids are served" in control,
                       f"control: the real module does not print the note: rc {rc}, {out[:200]!r}")
    return problems


def hooks_copy(shared):
    """A scratch copy of hooks/*.py. shared None leaves out shared_names.py; "stale" writes one with no
    TASK_NOTIFICATION_TAG; "real" keeps the real one. Returns the copy's stall_watch.py."""
    lone = new_dir()
    for name in os.listdir(HERE):
        if name.endswith(".py") and not (name == "shared_names.py" and shared != "real"):
            shutil.copy(os.path.join(HERE, name), os.path.join(lone, name))
    if shared == "stale":
        with open(os.path.join(lone, "shared_names.py"), "w", encoding="utf-8") as f:
            f.write("PROJECT_FROZEN_FILES = ()\n")
    return os.path.join(lone, os.path.basename(MODULE))


def finished_job_is_silent_without_the_notice_tag(shared, label):
    """A job its completed notice closed, idle 2 h: with shared_names `shared` the check prints nothing
    and exits 0, since a false 'still running' alarm is worse than a missed stall. A control runs the
    copy with the real shared_names on the same transcript (silent) and a still-running job (listed)."""
    base = new_dir()
    output_file(base, "bfin7200", 7200)
    output_file(base, "brun7200", 7200)
    done = transcript(flagged("bfin7200") + [notice("bfin7200")])
    rc, out, err = run_stop(done, base, module=hooks_copy(shared))
    problems = expect(rc == 0, f"{label}: exit {rc}, want 0: {err.strip()[:200]}")
    problems += expect(out.strip() == "", f"{label}: a finished job prints an alarm: {out[:300]!r}")
    real = hooks_copy("real")
    rc, out, err = run_stop(done, base, module=real)
    problems += expect(rc == 0 and out.strip() == "", f"control: real shared_names, finished job: rc {rc}, {out[:200]!r}")
    rc, out, err = run_stop(transcript(flagged("brun7200")), base, module=real)
    problems += expect(rc == 0 and "brun7200" in out, f"control: a running job is not listed: rc {rc}, {out[:200]!r}")
    return problems


@case
def finished_job_is_silent_with_shared_names_missing():
    """N4a. shared_names.py absent: a finished job idle 2 h prints nothing, exit 0"""
    return finished_job_is_silent_without_the_notice_tag(None, "shared_names missing")


@case
def finished_job_is_silent_with_shared_names_stale():
    """N4b. shared_names.py without TASK_NOTIFICATION_TAG: a finished job idle 2 h prints nothing, exit 0"""
    return finished_job_is_silent_without_the_notice_tag("stale", "shared_names stale")


# Row tables. Each row is one case body from above, and keeps its S-label.
PREFIX_ROWS = (
    attachment_notice_for_longer_id_does_not_close_shorter_job,
    stop_result_for_longer_id_does_not_close_shorter_job,
    stopped_notice_for_longer_id_does_not_close_shorter_job,
    stop_result_as_text_blocks_for_longer_id_does_not_close_shorter_job,
)
NOTICE_ROWS = (
    terminal_notice_drops_job_and_its_neighbour_stays,
    attachment_completed_notice_closes_job,
    attachment_failed_and_killed_notices_close_jobs,
    stopped_notice_in_record_form_closes_job,
    stopped_notice_in_attachment_form_closes_job,
    mixed_case_status_closes_job,
)
JUNK_ROWS = (
    missing_or_unreadable_transcript_prints_nothing,
    bad_stop_payload_prints_nothing,
    huge_or_non_utf8_line_does_not_stop_the_scan,
    garbage_or_truncated_line_keeps_earlier_jobs,
    attachment_record_without_prompt_does_not_stop_the_scan,
    malformed_tool_use_id_does_not_drop_the_alarm,
    nul_path_drops_one_row_not_the_run,
)
TASKSTOP_ROWS = (
    stop_result_closes_stopped_job,
    assistant_text_naming_another_id_does_not_close_job,
    other_tool_result_naming_another_id_does_not_close_job,
    stop_result_as_text_blocks_closes_job,
)


def table_rows(rows):
    """Run each row body. A failing row prints its S-label before its problem. A crash names
    its row too, and does not stop the table."""
    problems = []
    for body in rows:
        label = body.__doc__.split(".")[0].strip()
        try:
            found = body()
        except Exception as e:
            found = [str(e)]
        problems += ["%s: %s" % (label, p) for p in found]
    return problems


@case
def table_longer_id_never_closes_a_shorter_job():
    """Table, id prefix: a longer id closes no shorter job, in each notice and stop form."""
    return table_rows(PREFIX_ROWS)


@case
def table_notice_form_by_status_closes_terminal_jobs():
    """Table, notice form by status: completed, failed, killed and stopped notices close their
    jobs, in record and attachment form."""
    return table_rows(NOTICE_ROWS)


@case
def table_junk_input_keeps_the_alarm():
    """Table, junk input: bad stdin, transcript and records never stop the scan or the alarm."""
    return table_rows(JUNK_ROWS)


@case
def table_taskstop_forms():
    """Table, TaskStop forms: a stop result closes its job, as text or as a block list, and a
    quoted or other-tool id closes nothing."""
    return table_rows(TASKSTOP_ROWS)


def log_job(job_id, command, cwd=None):
    """A background call whose command sends its output to a log, and its result. cwd, when given,
    is the call record's working directory, as the transcript holds it."""
    cid = "toolu_" + job_id
    rec = call(cid, command, background=True)
    if cwd is not None:
        rec["cwd"] = cwd
    return [rec, started(cid, job_id, win_path(job_id), False)]


def log_at(path, idle):
    with open(path, "wb") as f:
        f.write(b"merge: waiting on checks\n")
    os.utime(path, (NOW - idle, NOW - idle))
    return path


@case
def open_job_whose_named_log_grows_is_not_listed():
    """S20a. a merge.py-like job: its output file quiet 600 s, the log its command names by
    redirection changed 10 s ago: not listed. A relative log resolves against the call's cwd"""
    base, d = new_dir(), new_dir()
    output_file(base, "bmlog600", 600)
    output_file(base, "bmrel600", 600)
    output_file(base, "bmopen600", 600)
    log = log_at(os.path.join(d, "merge.log"), 10)
    log_at(os.path.join(d, "rel.log"), 10)
    recs = (log_job("bmlog600", "python3 merge.py 586 --confirm > '%s' 2>&1" % log)
            + log_job("bmrel600", "python3 merge.py 586 >> rel.log 2>&1", cwd=d) + moved("bmopen600"))
    rc, out, err = run_stop(transcript(recs), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += expect("bmlog600" not in msg, f"a job whose named log grows is listed: {msg!r}")
    problems += expect("bmrel600" not in msg, f"a job whose relative named log grows is listed: {msg!r}")
    problems += listed_once(msg, "bmopen600")
    return problems


@case
def open_job_whose_named_log_is_quiet_is_listed():
    """S20b. the same job whose named log is also quiet 600 s is listed; so is a job that names a log
    only inside quotes or a comment, though that file changed 10 s ago"""
    base, d = new_dir(), new_dir()
    output_file(base, "bmquiet600", 600)
    output_file(base, "bmquote600", 600)
    quiet = log_at(os.path.join(d, "quiet.log"), 600)
    fresh = log_at(os.path.join(d, "fresh.log"), 10)
    recs = (log_job("bmquiet600", "python3 merge.py 586 > '%s' 2>&1" % quiet)
            + log_job("bmquote600", "echo '> %s' \"--log %s\"; sleep 600 # >> %s" % (fresh, fresh, fresh)))
    rc, out, err = run_stop(transcript(recs), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += listed_once(msg, "bmquiet600")
    problems += listed_once(msg, "bmquote600")
    return problems


@case
def named_log_with_odd_cwd_keeps_the_report():
    """S20c. a call record whose cwd is not a string, with a relative and a `--log=F` named log: the
    report still lists the stale jobs, and a fresh absolute `--log=F` log still keeps its job off"""
    base, d = new_dir(), new_dir()
    output_file(base, "bmodd600", 600)
    output_file(base, "bmflag600", 600)
    fresh = log_at(os.path.join(d, "flag.log"), 10)
    recs = (log_job("bmodd600", "python3 merge.py 586 &> rel.log", cwd=["x"])
            + log_job("bmflag600", "python3 merge.py 586 --log='%s'" % fresh, cwd=5))
    rc, out, err = run_stop(transcript(recs), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += listed_once(msg, "bmodd600")
    problems += expect("bmflag600" not in msg, f"a job whose --log= log grows is listed: {msg!r}")
    return problems


@case
def job_listed_at_one_stop_is_silent_at_the_next():
    """B1. a job started in a prior turn, quiet since 1400 s ago, so its stall crossed 1100 s ago, after the
    previous Stop (its stop_hook_summary, 1200 s ago). The first Stop, at the end of the next turn, lists it. The
    second Stop, with no new output, is silent about it: its stall crossed before the first Stop's summary, 900 s
    ago. A job started in the turn after is listed at the second Stop, the control that shows the second Stop still lists"""
    base = new_dir()
    output_file(base, "bcross", 1400)
    turn0 = [at(prompt("first"), 1500)] + stamped(moved("bcross"), 1490) + [at(assistant_text("first answer"), 1200), stop_summary(1200)]
    turn1 = [at(prompt("start"), 1000), at(assistant_text("started"), 900)]
    rc1, out1, err1 = run_stop(transcript(turn0 + turn1), base, now=NOW - 900)
    problems = expect(rc1 == 0, f"first Stop exit {rc1}, want 0: {err1.strip()[:200]}")
    msg1 = system_message(out1, problems)
    problems += listed_once(msg1, "bcross")
    output_file(base, "bctl1", 600)  # the control: quiet since 600 s ago, so its stall crossed 300 s ago
    turn2 = [stop_summary(900), at(prompt("next"), 800)] + stamped(moved("bctl1"), 800) + [at(assistant_text("ok"), 700)]
    rc2, out2, err2 = run_stop(transcript(turn0 + turn1 + turn2), base)
    problems += expect(rc2 == 0, f"second Stop exit {rc2}, want 0: {err2.strip()[:200]}")
    msg2 = system_message(out2, problems)
    problems += expect("bcross" not in msg2, f"job bcross is listed again at the second Stop: {msg2!r}")
    problems += listed_once(msg2, "bctl1")
    return problems


@case
def job_that_stalls_again_is_listed_again():
    """B2. a job listed at the first Stop, whose output file or whose named log moves after it and goes quiet
    again: the second Stop lists it again. The named-log job keeps its output file quiet, so a rule that reads
    only the output file misses that re-stall"""
    base, d = new_dir(), new_dir()
    output_file(base, "bagain", 1300)
    output_file(base, "bnlog", 1300)
    log = log_at(os.path.join(d, "merge.log"), 1300)
    turn1 = ([at(prompt("start"), 1400)] + stamped(moved("bagain"), 1390)
             + stamped(log_job("bnlog", "python3 merge.py 586 > '%s' 2>&1" % log), 1390)
             + [at(assistant_text("started"), 900)])
    rc1, out1, err1 = run_stop(transcript(turn1), base, now=NOW - 900)
    problems = expect(rc1 == 0, f"first Stop exit {rc1}, want 0: {err1.strip()[:200]}")
    msg1 = system_message(out1, problems)
    problems += listed_once(msg1, "bagain")
    problems += listed_once(msg1, "bnlog")
    output_file(base, "bagain", 600)  # its output file moves after the first Stop, then goes quiet
    log_at(log, 600)  # the named log of bnlog moves after the first Stop, then goes quiet
    turn2 = [at(prompt("next"), 800), at(assistant_text("ok"), 700)]
    rc2, out2, err2 = run_stop(transcript(turn1 + turn2), base)
    problems += expect(rc2 == 0, f"second Stop exit {rc2}, want 0: {err2.strip()[:200]}")
    msg2 = system_message(out2, problems)
    problems += listed_once(msg2, "bagain")
    problems += listed_once(msg2, "bnlog")
    return problems


@case
def unknown_job_is_reported_at_the_first_stop_after_it_starts():
    """B3. a job with no output file, started in turn 1, after the turn 0 Stop 1300 s ago: the first Stop after it
    lists it as unknown, and the next Stop does not. A job started in turn 2 is listed at the next Stop. Its start
    is 1000 s before NOW, after the turn 0 summary, so the first Stop lists it. The first Stop's summary is 600 s
    before NOW, so the second Stop does not list it again"""
    base = new_dir()  # empty: every job here is unknown
    turn0 = [at(prompt("first"), 1500), at(assistant_text("first answer"), 1300), stop_summary(1300)]
    turn1 = [at(prompt("start"), 1200)] + stamped(moved("bunk1"), 1000) + [at(assistant_text("started"), 600)]
    rc1, out1, err1 = run_stop(transcript(turn0 + turn1), base, now=NOW - 600)
    problems = expect(rc1 == 0, f"first Stop exit {rc1}, want 0: {err1.strip()[:200]}")
    msg1 = system_message(out1, problems)
    problems += listed_once(msg1, "bunk1")
    problems += expect("unknown" in line_of(msg1, "bunk1"), f"bunk1 is not listed as unknown: {msg1!r}")
    turn2 = [stop_summary(600), at(prompt("next"), 550)] + stamped(moved("bunk2"), 500) + [at(assistant_text("ok"), 400)]
    rc2, out2, err2 = run_stop(transcript(turn0 + turn1 + turn2), base)
    problems += expect(rc2 == 0, f"second Stop exit {rc2}, want 0: {err2.strip()[:200]}")
    msg2 = system_message(out2, problems)
    problems += expect("bunk1" not in msg2, f"unknown job bunk1 is listed again at the second Stop: {msg2!r}")
    problems += listed_once(msg2, "bunk2")
    return problems


@case
def first_stop_lists_a_quiet_job_as_before():
    """B4. a transcript with no prior turn, the first Stop: a quiet job is listed with its age, as before"""
    base = new_dir()
    output_file(base, "bfirst", 600)
    recs = [at(prompt("start"), 1000)] + stamped(moved("bfirst"), 990) + [at(assistant_text("started"), 900)]
    rc, out, err = run_stop(transcript(recs), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += listed_once(msg, "bfirst")
    problems += expect("600s" in msg, f"age 600s is not in the listing: {msg!r}")
    return problems


@case
def C1_stall_in_the_idle_gap_before_a_prompt_is_listed():
    """C1. a queue-operation enqueue and dequeue sit between the previous Stop and the next prompt. A job whose
    stall crossed in that gap, after the previous Stop, is listed at the next Stop"""
    base = new_dir()
    output_file(base, "bgap", 1800)  # crossed 1500 s ago, after the Stop 2000 s ago
    recs = ([at(prompt("first"), 2300)] + stamped(moved("bgap"), 2290)
            + [at(assistant_text("ok"), 2100), stop_summary(2000), queue_op("enqueue", 1010),
               queue_op("dequeue", 1000), at(prompt("next"), 999), at(assistant_text("ok"), 900)])
    problems, msg = stop_listing(recs, base)
    return problems + listed_once(msg, "bgap")


@case
def C2_two_stop_runs_in_one_turn_list_a_job_once():
    """C2. two Stop runs in one turn, each with its summary. A job whose stall crossed before the first run is
    listed there and is silent at the second run. A job whose stall crossed after the first run is listed at the second"""
    base = new_dir()
    output_file(base, "bdup", 1200)  # crossed 900 s ago
    output_file(base, "bnew", 600)  # crossed 300 s ago, after the first run 800 s ago
    turn = ([at(prompt("first"), 1500)] + stamped(moved("bdup"), 1490)
            + [at(assistant_text("ok"), 1100), stop_summary(1100), at(prompt("start"), 1000)]
            + stamped(moved("bnew"), 900) + [at(assistant_text("working"), 850)])
    problems, msg1 = stop_listing(turn, base, now=NOW - 800)
    problems += listed_once(msg1, "bdup")
    problems += expect("bnew" not in msg1, f"job bnew is listed before its stall crossed: {msg1!r}")
    turn += [stop_summary(800), at(assistant_text("again"), 700)]  # the first run's summary, then the second run
    p2, msg2 = stop_listing(turn, base)
    problems += p2 + expect("bdup" not in msg2, f"job bdup is listed again at the second Stop of the turn: {msg2!r}")
    return problems + listed_once(msg2, "bnew")


@case
def C3_isMeta_hand_back_does_not_relist_a_listed_job():
    """C3. a job listed at the Stop 800 s ago (its summary), then an isMeta hand-back wakes a turn with no prompt
    record. The Stop at the end of that turn is silent about the job. A job that crossed after that summary is
    listed there, so the hand-back does not hide it"""
    base = new_dir()
    output_file(base, "bhand", 1200)  # crossed 900 s ago, before the summary
    output_file(base, "bfresh", 800)  # crossed 500 s ago, after the summary
    recs = ([at(prompt("zero"), 2100), at(assistant_text("ok"), 2000), stop_summary(2000),
             at(prompt("first"), 1500)] + stamped(moved("bhand"), 1490) + stamped(moved("bfresh"), 1000)
            + [at(assistant_text("ok"), 850), stop_summary(800), meta_wake("agent report", 700),
               at(assistant_text("ok"), 650)])
    problems, msg = stop_listing(recs, base)
    problems += expect("bhand" not in msg, f"job bhand is listed again after the isMeta hand-back: {msg!r}")
    return problems + listed_once(msg, "bfresh")


@case
def C4_queued_notice_after_a_text_record_does_not_hide_a_stall():
    """C4. a stall that crossed 900 s ago, after the Stop 1200 s ago. Then a text-only assistant record, a queued
    notice for another job, and no Stop since: the Stop now lists the stall"""
    base = new_dir()
    output_file(base, "bearly", 1200)  # crossed 900 s ago
    recs = ([at(prompt("first"), 1500)] + stamped(moved("bearly"), 1490)
            + [at(assistant_text("ok"), 1250), stop_summary(1200), at(prompt("next"), 1000),
               at(assistant_text("working"), 700), at(attachment_notice("bother"), 600),
               at(assistant_text("ok"), 550)])
    problems, msg = stop_listing(recs, base)
    return problems + listed_once(msg, "bearly")


@case
def H1_stall_between_a_blocked_stop_and_its_active_run_is_listed_at_the_next_stop():
    """H1. a Stop at 800 s ago that a hook blocked, the reply, the run at 600 s ago with stop_hook_active true
    (it prints nothing), then a new prompt. A stall that crossed 700 s ago, between the blocked run and the active
    run, is listed at this Stop. A stall that crossed before the blocked run is silent here"""
    base = new_dir()
    output_file(base, "bduring", 1000)  # crossed 700 s ago
    output_file(base, "bbefore", 1300)  # crossed 1000 s ago
    recs = ([at(prompt("first"), 1500)] + stamped(moved("bduring"), 1490) + stamped(moved("bbefore"), 1480)
            + [at(assistant_text("ok"), 850), stop_summary(800, blocked=True),
               meta_wake("Stop hook feedback: send the report now.", 790), at(assistant_text("report"), 650),
               stop_summary(600), at(prompt("next"), 500), at(assistant_text("ok"), 450)])
    problems, msg = stop_listing(recs, base)
    problems += listed_once(msg, "bduring")
    return problems + expect("bbefore" not in msg, f"job bbefore is listed again: {msg!r}")


@case
def C6_stall_between_two_blocked_stops_is_listed_after_a_clean_run():
    """C6. a Stop at 1000 s ago that a hook blocked, its reply, the run at 800 s ago that a hook blocked too, the
    run at 600 s ago that is clean, then a new prompt. A stall that crossed 900 s ago, between the first and the
    second blocked run, is listed at this Stop. A stall that crossed 1100 s ago, before the first blocked run, is
    silent here. A stall that crossed 400 s ago, after the clean run, is listed"""
    base = new_dir()
    output_file(base, "bmid6", 1200)  # crossed 900 s ago
    output_file(base, "bpre6", 1400)  # crossed 1100 s ago
    output_file(base, "bpost6", 700)  # crossed 400 s ago
    recs = ([at(prompt("first"), 1500)] + stamped(moved("bmid6"), 1490) + stamped(moved("bpre6"), 1480)
            + stamped(moved("bpost6"), 1470)
            + [at(assistant_text("ok"), 1050), stop_summary(1000, blocked=True),
               meta_wake("Stop hook feedback: send the report now.", 990), at(assistant_text("report"), 950),
               stop_summary(800, blocked=True), meta_wake("Stop hook feedback: send the report now.", 790),
               at(assistant_text("report"), 750), stop_summary(600),
               at(prompt("next"), 500), at(assistant_text("ok"), 450)])
    problems, msg = stop_listing(recs, base)
    problems += listed_once(msg, "bmid6")
    problems += expect("bpre6" not in msg, f"job bpre6 is listed though its stall crossed before the first blocked Stop: {msg!r}")
    return problems + listed_once(msg, "bpost6")


@case
def C5_newest_summary_with_a_bad_timestamp_fails_open():
    """C5. the newest Stop summary has a timestamp that is not ISO text, and an older summary is readable. The job
    whose stall crossed before the older summary is listed: a bad timestamp lists every quiet job"""
    base = new_dir()
    output_file(base, "bbad", 1800)  # crossed 1500 s ago, before the older summary
    bad = stop_summary(800)
    bad["timestamp"] = "yesterday"
    recs = ([at(prompt("first"), 1600)] + stamped(moved("bbad"), 1590)
            + [at(assistant_text("ok"), 1450), stop_summary(1400), at(assistant_text("ok"), 900), bad,
               at(prompt("next"), 500), at(assistant_text("ok"), 450)])
    problems, msg = stop_listing(recs, base)
    return problems + listed_once(msg, "bbad")


# Background agents. An Agent call started with run_in_background returns an async launch whose
# toolUseResult names the agent id and the outputFile. The agent's own transcript sits beside the
# session file, at <stem>/subagents/agent-<id>.jsonl. Each case builds that layout with transcript(agents=).


def agent_id(n):
    """A 17-character agent id. Every id has the same length, so no id is a part of another."""
    return "a%016x" % (0x51a7e0000 + n)


def agent_path(folder, aid):
    """Where a background agent's transcript sits beside the session file in folder: the folder named
    after the file's stem, then subagents/agent-<id>.jsonl."""
    return os.path.join(folder, "session", "subagents", "agent-%s.jsonl" % aid)


def agent_launch(aid, output, desc="review the diff"):
    """A background agent's launch: its Agent tool_use, then the async result. The result's toolUseResult
    names the agent id and the outputFile."""
    cid = "toolu_" + aid
    use = {"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": cid, "name": "Agent",
         "input": {"description": desc, "prompt": "review", "run_in_background": True}}]}}
    result = {"type": "user", "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": cid,
         "content": "Async agent launched successfully. agentId: %s." % aid}]},
        "toolUseResult": {"isAsync": True, "status": "async_launched", "agentId": aid,
                          "description": desc, "outputFile": output}}
    return [use, result]


def background_agent(folder, aid, records, idle, output=None):
    """A background agent of the session in folder. Return (launch, spec): the launch records for the
    session's items, and the spec for transcript(agents=). The launch names output when given, else the
    agent's own transcript."""
    return agent_launch(aid, output or agent_path(folder, aid)), (aid, records, idle)


def agent_step(tag, text="done\n"):
    """Agent transcript records that end on a tool_result: the agent's last step has finished."""
    return [call("toolu_" + tag, "ls"), bash_result("toolu_" + tag, text)]


def agent_long_call():
    """Agent transcript records that end on a tool_use with no result: one long call in progress."""
    return [assistant_text("checking the build"), call("toolu_long", "sleep 900")]


def load_module(name="stall_watch_under_test"):
    """The module under test (MODULE), loaded in this process."""
    spec = importlib.util.spec_from_file_location(name, MODULE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def stop_in_process(transcript_path, spies=None, patch=None, remote=None):
    """Run the Stop check in this process at NOW, with the default quiet and long ages and no output base: every
    STALL_WATCH_ variable the caller set is cleared for the run, as run_stop clears them from the subprocess. Return
    (rc, stdout, the paths os.stat was called with, the paths open was called with). The wrappers count
    every path the check stats or opens, so a case counts the calls that name one agent.

    spies, when given, is a list that collects each process start, network call and write the check makes.
    Each such call raises, so none runs. A case reads the list after the run.
    patch, when given, is {function name: stand-in}: each named function of the module is replaced for this run only.
    remote, when given, sets CLAUDE_CODE_REMOTE for this run (True: "true"; False: unset), and the caller's value is
    put back after it, as run_stop does for its subprocess."""
    mod = load_module("stall_watch_in_process")
    for name, stand_in in (patch or {}).items():
        setattr(mod, name, stand_in)
    stats, opens = [], []
    real_stat, real_os_open, real_open, real_io_open = os.stat, os.open, builtins.open, io.open
    write_flags = os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_TRUNC

    def counted_stat(path, *args, **kwargs):
        stats.append(str(path))
        return real_stat(path, *args, **kwargs)

    def counted_open(file, mode="r", *args, **kwargs):
        opens.append(str(file))
        if spies is not None and any(c in mode for c in "wax+"):
            spies.append(("write", str(file), mode))
            raise PermissionError("write refused in this check")
        return real_open(file, mode, *args, **kwargs)

    def counted_os_open(path, flags, *args, **kwargs):
        opens.append(str(path))
        if spies is not None and flags & write_flags:
            spies.append(("write", str(path), flags))
            raise PermissionError("write refused in this check")
        return real_os_open(path, flags, *args, **kwargs)

    seams = [k for k in os.environ if k.startswith("STALL_WATCH_")] + ["STALL_WATCH_NOW"]  # every seam, as run_stop strips them
    saved = {k: os.environ.get(k) for k in seams + [REMOTE_ENV, "PATH", "GH_REPO", "MAILBOX_REPO"]}
    no_gh = no_gh_folder()  # made before the spies, which refuse a write
    payload = {"session_id": "test-stall-watch-stop", "hook_event_name": "Stop", "cwd": SCRATCH,
               "transcript_path": transcript_path, "stop_hook_active": False}
    old_stdin = sys.stdin
    spied = []  # (owner, name, original) of each call the spies stand in for, restored in finally
    try:
        for k in seams:
            os.environ.pop(k, None)
        os.environ["STALL_WATCH_NOW"] = str(NOW)
        os.environ.pop("GH_REPO", None)
        os.environ.pop("MAILBOX_REPO", None)
        os.environ["PATH"] = no_gh + os.pathsep + os.environ.get("PATH", "")
        if remote is not None:
            if remote:
                os.environ[REMOTE_ENV] = "true"
            else:
                os.environ.pop(REMOTE_ENV, None)
        sys.stdin = io.StringIO(json.dumps(payload))
        os.stat, os.open, builtins.open, io.open = counted_stat, counted_os_open, counted_open, counted_open
        if spies is not None:
            spy_calls(spies, spied)
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            rc = mod.stop()
        return rc, buf.getvalue(), stats, opens
    finally:
        os.stat, os.open, builtins.open, io.open = real_stat, real_os_open, real_open, real_io_open
        unspy_calls(spied)
        sys.stdin = old_stdin
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


@case
def A1_quiet_agent_is_listed_once_with_its_remedy():
    """A1. a background agent whose transcript has not changed for 600 s, after 300 earlier steps, its last
    record a tool_result: listed once, by its id, with the remedy: resume it by name, or send a fresh
    reviewer the prior report"""
    folder = new_dir()
    many = []
    for i in range(300):
        many += agent_step("s%d" % i)
    launch, spec = background_agent(folder, agent_id(1), many + agent_step("last"), 600)
    path = transcript(stamped(launch, 900), agents=[spec], folder=folder)
    rc, out, err = run_stop(path)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += listed_once(msg, agent_id(1), by_line=True)
    if problems:  # the remedy is read from a listing: with no listing, there is no remedy to check
        return problems
    low = msg.lower()
    for word in ("resume", "by name", "fresh reviewer", "prior report"):
        problems += expect(word in low, f"the remedy has no {word!r}: {msg!r}")
    return problems


@case
def A1b_quiet_agent_whose_result_quotes_a_tool_use_is_listed():
    """A1b. a quiet agent whose last record is a tool_result whose text quotes a tool_use record: listed once.
    A check that reads the text for a tool_use takes it for one long call and does not list the agent"""
    folder = new_dir()
    quoted = '{"type":"tool_use","id":"toolu_zz","name":"Bash","input":{"command":"sleep 900"}}'
    launch, spec = background_agent(folder, agent_id(2), agent_step("q1", quoted), 600)
    path = transcript(stamped(launch, 900), agents=[spec], folder=folder)
    rc, out, err = run_stop(path)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += listed_once(msg, agent_id(2), by_line=True)
    return problems


@case
def A1c_quiet_agent_with_a_huge_last_record_is_listed():
    """A1c. a quiet agent whose last record is a 300 KB tool_result: listed once. A tail read that gives up
    on a long last line never reaches the record, so the agent is not listed"""
    folder = new_dir()
    launch, spec = background_agent(folder, agent_id(3), agent_step("big", "x" * 300000), 600)
    path = transcript(stamped(launch, 900), agents=[spec], folder=folder)
    rc, out, err = run_stop(path)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += listed_once(msg, agent_id(3), by_line=True)
    return problems


@case
def A2_fresh_agent_is_not_listed():
    """A2. an agent whose transcript changed 10 s ago is not listed. Control: a quiet agent beside it is listed,
    so the check ran"""
    folder = new_dir()
    lf, fresh = background_agent(folder, agent_id(4), agent_step("f1"), 10)
    lc, ctl = background_agent(folder, agent_id(5), agent_step("c1"), 600)
    path = transcript(stamped(lf + lc, 900), agents=[fresh, ctl], folder=folder)
    rc, out, err = run_stop(path)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += listed_once(msg, agent_id(5), by_line=True)
    problems += expect(agent_id(4) not in msg, f"fresh agent {agent_id(4)} is listed: {msg!r}")
    return problems


@case
def A3a_completed_notice_drops_the_agent():
    """A3a. a completed notice, as a queued_command attachment, drops its agent. Control: a quiet agent
    with no notice is listed"""
    folder = new_dir()
    ld, done = background_agent(folder, agent_id(6), agent_step("d1"), 600)
    lc, ctl = background_agent(folder, agent_id(7), agent_step("c1"), 600)
    recs = (stamped(ld + lc, 900)
            + [attachment_notice(agent_id(6), "completed", summary='Agent "review the diff" completed')])
    path = transcript(recs, agents=[done, ctl], folder=folder)
    rc, out, err = run_stop(path)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += listed_once(msg, agent_id(7), by_line=True)
    problems += expect(agent_id(6) not in msg, f"agent {agent_id(6)} has a completed notice but is listed: {msg!r}")
    return problems


@case
def A3b_task_stop_result_drops_the_agent():
    """A3b. a TaskStop result that says 'Successfully stopped task: <id>' drops its agent. Control: a quiet
    agent with no stop is listed"""
    folder = new_dir()
    ls_, stopped = background_agent(folder, agent_id(8), agent_step("s1"), 600)
    lc, ctl = background_agent(folder, agent_id(9), agent_step("c1"), 600)
    recs = (stamped(ls_ + lc, 900)
            + [stop_call("toolu_ts1", agent_id(8)),
               stop_result("toolu_ts1", agent_id(8), command="review the diff")])
    path = transcript(recs, agents=[stopped, ctl], folder=folder)
    rc, out, err = run_stop(path)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += listed_once(msg, agent_id(9), by_line=True)
    problems += expect(agent_id(8) not in msg, f"agent {agent_id(8)} was stopped but is listed: {msg!r}")
    return problems


@case
def A4_quiet_agent_in_one_long_call_is_not_listed():
    """A4. a quiet agent whose last record is a tool_use with no result, one long call in progress: not listed.
    Control: a quiet agent whose last record is a tool_result is listed"""
    folder = new_dir()
    lw, wait = background_agent(folder, agent_id(10), agent_long_call(), 600)
    lc, ctl = background_agent(folder, agent_id(11), agent_step("c1"), 600)
    path = transcript(stamped(lw + lc, 900), agents=[wait, ctl], folder=folder)
    rc, out, err = run_stop(path)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += listed_once(msg, agent_id(11), by_line=True)
    problems += expect(agent_id(10) not in msg, f"agent {agent_id(10)} in one long call is listed: {msg!r}")
    return problems


@case
def A5_dead_windows_output_file_still_finds_the_agent_beside_the_session():
    """A5. a quiet agent whose launch names a Windows outputFile that does not exist here: the agent is found
    beside the session file and listed, not as unknown"""
    folder = new_dir()
    launch, spec = background_agent(folder, agent_id(12), agent_step("w1"), 600, output=win_path(agent_id(12)))
    path = transcript(stamped(launch, 900), agents=[spec], folder=folder)
    rc, out, err = run_stop(path)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += listed_once(msg, agent_id(12), by_line=True)
    problems += expect("unknown" not in line_of(msg, agent_id(12)),
                       f"agent {agent_id(12)} is listed as unknown: {msg!r}")
    return problems


@case
def A6_agent_with_no_transcript_is_unknown_at_the_first_stop_only():
    """A6. a background agent whose transcript is missing both at its outputFile and beside the session:
    listed as unknown at the first Stop after its launch, and not at the next. Control: an agent launched
    after that Stop is listed as unknown at the next one"""
    turn0 = [at(prompt("first"), 1500), at(assistant_text("first answer"), 1300), stop_summary(1300)]
    lu = agent_launch(agent_id(13), win_path(agent_id(13)))
    turn1 = [at(prompt("start"), 1200)] + stamped(lu, 1000) + [at(assistant_text("started"), 600)]
    rc1, out1, err1 = run_stop(transcript(turn0 + turn1), now=NOW - 600)
    problems = expect(rc1 == 0, f"first Stop exit {rc1}, want 0: {err1.strip()[:200]}")
    msg1 = system_message(out1, problems)
    problems += listed_once(msg1, agent_id(13), by_line=True)
    problems += expect("unknown" in line_of(msg1, agent_id(13)),
                       f"agent {agent_id(13)} is not listed as unknown: {msg1!r}")
    lc = agent_launch(agent_id(14), win_path(agent_id(14)))
    turn2 = [stop_summary(600), at(prompt("next"), 550)] + stamped(lc, 500) + [at(assistant_text("ok"), 400)]
    rc2, out2, err2 = run_stop(transcript(turn0 + turn1 + turn2))
    problems += expect(rc2 == 0, f"second Stop exit {rc2}, want 0: {err2.strip()[:200]}")
    msg2 = system_message(out2, problems)
    problems += listed_once(msg2, agent_id(14), by_line=True)
    problems += expect("unknown" in line_of(msg2, agent_id(14)),
                       f"agent {agent_id(14)} is not listed as unknown at the second Stop: {msg2!r}")
    problems += expect(agent_id(13) not in msg2,
                       f"unknown agent {agent_id(13)} is listed again at the second Stop: {msg2!r}")
    return problems


@case
def A6b_agent_at_31_min_with_no_transcript_still_blocks():
    """A6b. a background agent launched 31 min before the Stop whose transcript is missing, both beside the session
    and at its outputFile: the Stop blocks and names it. Control: the same missing transcript, launched 29 min
    before, is named in no block (A6 keeps its unknown row)"""
    a31, a29 = agent_id(90), agent_id(91)
    folder = new_dir()
    rc, out, err = run_stop(transcript(stamped(agent_launch(a31, win_path(a31)), 1860)
                                       + stamped(agent_launch(a29, win_path(a29)), 1740), folder=folder))
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    problems += agent_block(out, a31)
    problems += expect(a29 not in block_text(out), f"control: the 29-min agent {a29} is named in a block")
    return problems


@case
def A7_quiet_agent_is_listed_once_per_crossing():
    """A7. a quiet agent whose stall crossed after the previous Stop is listed at the next Stop, and not again
    at the one after, as for a shell job. Control: an agent that goes quiet after that Stop is listed at the
    second one"""
    folder = new_dir()
    lx, x = background_agent(folder, agent_id(15), agent_step("x1"), 1400)  # quiet since 1400 s before NOW
    turn0 = ([at(prompt("first"), 1500)] + stamped(lx, 1490)
             + [at(assistant_text("first answer"), 1200), stop_summary(1200)])
    turn1 = [at(prompt("start"), 1000), at(assistant_text("started"), 900)]
    rc1, out1, err1 = run_stop(transcript(turn0 + turn1, agents=[x], folder=folder), now=NOW - 900)
    problems = expect(rc1 == 0, f"first Stop exit {rc1}, want 0: {err1.strip()[:200]}")
    msg1 = system_message(out1, problems)
    problems += listed_once(msg1, agent_id(15), by_line=True)
    lc, ctl = background_agent(folder, agent_id(16), agent_step("c1"), 600)  # quiet since 600 s before NOW
    turn2 = [stop_summary(900), at(prompt("next"), 800)] + stamped(lc, 800) + [at(assistant_text("ok"), 700)]
    rc2, out2, err2 = run_stop(transcript(turn0 + turn1 + turn2, agents=[ctl], folder=folder))
    problems += expect(rc2 == 0, f"second Stop exit {rc2}, want 0: {err2.strip()[:200]}")
    msg2 = system_message(out2, problems)
    problems += listed_once(msg2, agent_id(16), by_line=True)
    problems += expect(agent_id(15) not in msg2, f"agent {agent_id(15)} is listed again at the second Stop: {msg2!r}")
    return problems


@case
def A8_cost_one_stat_per_running_agent_and_a_read_only_when_quiet():
    """A8. the cost of the agent check, run in this process: each running agent is stat'ed once per Stop, a
    fresh agent is not opened, and a quiet agent is read. Scope first: the session file was opened and the
    quiet agent was read, so the counts below come from the agent check. The default scan_jobs call (no
    keep_waiting) keeps today's result: an agent whose notice says it is waiting on its own background work
    is closed by that notice, and a quiet control beside it stays listed"""
    folder = new_dir()
    lf, fresh = background_agent(folder, agent_id(17), agent_step("f1"), 10)
    lq, quiet = background_agent(folder, agent_id(18), agent_step("q1"), 600)
    path = transcript(stamped(lf + lq, 900), agents=[fresh, quiet], folder=folder)
    rc, out, stats, opens = stop_in_process(path)
    problems = expect(rc == 0, f"exit {rc}, want 0")
    problems += expect(any(os.path.basename(p) == "session.jsonl" for p in opens),
                       f"stop() did not open the session transcript, so nothing was scanned: opens {opens}")
    problems += expect(any(agent_id(18) in p for p in opens),
                       f"the quiet agent {agent_id(18)} was not read (scope): opens {opens}")
    fresh_stats = sum(agent_id(17) in p for p in stats)
    problems += expect(fresh_stats == 1, f"fresh agent {agent_id(17)} stat count {fresh_stats}, want 1: {stats}")
    problems += expect(sum(agent_id(17) in p for p in opens) == 0,
                       f"fresh agent {agent_id(17)} was opened: {opens}")
    quiet_stats = sum(agent_id(18) in p for p in stats)
    problems += expect(quiet_stats == 1, f"quiet agent {agent_id(18)} stat count {quiet_stats}, want 1: {stats}")
    folder2 = new_dir()
    lw, waiting = background_agent(folder2, agent_id(19), agent_step("w2"), 600)
    lq, control = background_agent(folder2, agent_id(20), agent_step("q2"), 600)
    wpath = transcript(stamped(lw + lq, 900) + [waiting_notice(agent_id(19))], agents=[waiting, control],
                       folder=folder2)
    jobs, _prev = load_module("stall_watch_default_scan").scan_jobs(wpath)
    problems += expect(agent_id(19) not in jobs,
                       f"default scan_jobs keeps the waiting agent {agent_id(19)} open: {sorted(jobs)}")
    problems += expect(agent_id(20) in jobs,
                       f"default scan_jobs does not list the quiet control {agent_id(20)}: {sorted(jobs)}")
    return problems


@case
def A9_shell_job_and_agent_share_one_message():
    """A9. a quiet shell job and a quiet agent in one transcript: both are listed in one systemMessage. The
    shell row is green on main, so it is the control for the agent row"""
    base, folder = new_dir(), new_dir()
    output_file(base, "bmix600", 600)
    launch, spec = background_agent(folder, agent_id(19), agent_step("m1"), 600)
    path = transcript(moved("bmix600") + stamped(launch, 900), agents=[spec], folder=folder)
    rc, out, err = run_stop(path, base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += listed_once(msg, "bmix600")
    problems += listed_once(msg, agent_id(19), by_line=True)
    return problems


@case
def A10_full_size_each_quiet_agent_is_listed_once():
    """A10. thirty quiet agents at once: each is listed once, by its own id"""
    folder = new_dir()
    launches, specs, ids = [], [], []
    for n in range(30):
        aid = agent_id(100 + n)
        ids.append(aid)
        launch, spec = background_agent(folder, aid, agent_step("t%d" % n), 600)
        launches += launch
        specs.append(spec)
    path = transcript(stamped(launches, 900), agents=specs, folder=folder)
    rc, out, err = run_stop(path)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    for aid in ids:
        problems += listed_once(msg, aid, by_line=True)
    return problems


# ---- Background agents past the long age (decision stall-watch, "The Stop-time check") ----
# A background agent that has run LONG_AGE seconds (AGENT_LONG; STALL_WATCH_LONG overrides) blocks the Stop until one
# send_later check-in, made after the crossing, names its id. A notice that says the agent is waiting on its own
# background work keeps it open in the Stop check. The age is measured from the launch record's timestamp.

WAITING = "is waiting on its own background work"  # the harness's notice text for an agent that ended its turn with work of its own
LONG_AGE = 1800  # seconds: the age at which a background agent demands a check-in


def waiting_notice(aid):
    """The completed notice of an agent that ended its turn while its own background work still runs."""
    return notice(aid, "completed", summary='Agent "review the diff" ' + WAITING)


def finished_notice(aid):
    """The completed notice of an agent that finished its work."""
    return notice(aid, "completed", summary='Agent "review the diff" completed')


def agent_checkin(ago, aid, is_error=False, delay=None, at_time=None, tool=None, fields=None):
    """A check-in of tool (send_later unless tool names another) that names agent aid, made ago seconds before NOW, with
    its result: an error when is_error, else a good result. Both records are stamped, so the check-in's time is known.
    delay, when given, is the check-in's delay_minutes: how many minutes ahead it is set. at_time, when given, is its
    `at` text. fields, when given, is merged into the input as it stands (a ScheduleWakeup delaySeconds, a CronCreate cron)."""
    inp = {"message": "check agent %s" % aid}
    if delay is not None:
        inp["delay_minutes"] = delay
    if at_time is not None:
        inp["at"] = at_time
    inp.update(fields or {})
    rec = tool_call(tool or SEND_LATER, inp)
    call_id = rec["message"]["content"][0]["id"]
    text = "send_later failed: no session" if is_error else "scheduled"
    return stamped([rec, tool_result(call_id, text, is_error=is_error, tool_use_result=text)], ago)


def block_text(out):
    """The reason of the Stop's block line, or '' when the output holds no block. Adds no problem."""
    try:
        body = json.loads(out)
    except ValueError:
        return ""
    if isinstance(body, dict) and body.get("decision") == "block" and isinstance(body.get("reason"), str):
        return body["reason"]
    return ""


def agent_block(out, aid, desktop=False):
    """The problems with the Stop output as the one block line that names agent aid and asks for a check-in. An
    ordinary session's block asks for send_later. A desktop session's (desktop=True) asks for a CronCreate, with
    recurring false, or a ScheduleWakeup, and names no send_later: the desktop app has no send_later."""
    if out.strip() == "":
        return ["no block printed, want one naming agent %s" % aid]
    problems = []
    reason = block_reason(out, problems)
    if reason is None:
        return problems
    problems += expect(aid in reason, f"block reason does not name agent {aid}: {reason!r}")
    if desktop:
        problems += expect("CronCreate" in reason or "ScheduleWakeup" in reason,
                           f"desktop block reason does not ask for a CronCreate or ScheduleWakeup check-in: {reason!r}")
        problems += expect(re.search(r"recurring\W+(?:is\W+)?false", reason) is not None,
                           f"desktop block reason does not say the CronCreate check-in has recurring false: {reason!r}")
        problems += expect("send_later" not in reason, f"desktop block reason names send_later: {reason!r}")
        return problems
    problems += expect("send_later" in reason, f"block reason does not ask for a send_later check-in: {reason!r}")
    return problems


@case
def A11_active_agent_at_31_min_blocks_and_at_29_min_does_not():
    """A11. a background agent launched 31 min before the Stop, still writing (its transcript changed 10 s ago):
    the Stop blocks, and its reason names the agent. Control: an agent with the same activity, launched 29 min
    before, is named in no block"""
    a31, a29 = agent_id(30), agent_id(31)
    folder = new_dir()
    l31, s31 = background_agent(folder, a31, agent_step("a31"), 10)
    l29, s29 = background_agent(folder, a29, agent_step("a29"), 10)
    rc, out, err = run_stop(transcript(stamped(l31, 1860) + stamped(l29, 1740), agents=[s31, s29], folder=folder))
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    problems += agent_block(out, a31)
    problems += expect(a29 not in block_text(out), f"control: the 29-min agent {a29} is named in a block")
    return problems


@case
def A11b_STALL_WATCH_LONG_sets_the_age_at_which_an_agent_blocks():
    """A11b. the env STALL_WATCH_LONG sets the age, here 600 s: an agent launched 700 s before the Stop, still
    writing, blocks and is named. Control: an agent launched 500 s before is named in no block"""
    a700, a500 = agent_id(33), agent_id(34)
    folder = new_dir()
    l7, s7 = background_agent(folder, a700, agent_step("e1"), 10)
    l5, s5 = background_agent(folder, a500, agent_step("e2"), 10)
    rc, out, err = run_stop(transcript(stamped(l7, 700) + stamped(l5, 500), agents=[s7, s5], folder=folder), long=600)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    problems += agent_block(out, a700)
    problems += expect(a500 not in block_text(out), f"control: the 500-s agent {a500} is named in a block")
    return problems


@case
def A11c_full_size_thirty_long_agents_are_each_named_once_in_one_block():
    """A11c. full size: thirty agents, each launched 31 min before the Stop and still writing. One block line
    names each id once, as `<id>)`. Control: the same thirty launched 29 min before are named in no block"""
    def session(ago):
        folder = new_dir()
        launches, specs, ids = [], [], []
        for n in range(30):
            aid = agent_id(200 + n)
            launch, spec = background_agent(folder, aid, agent_step("t%d" % n), 10)
            launches += stamped(launch, ago)
            specs.append(spec)
            ids.append(aid)
        return transcript(launches, agents=specs, folder=folder), ids

    path, ids = session(1860)
    rc, out, err = run_stop(path)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    reason = block_text(out)
    for aid in ids:
        n = reason.count(aid + ")")
        problems += expect(n == 1, f"agent {aid} is named {n} times in the block, want 1")
    path, ids = session(1740)
    rc, out, err = run_stop(path)
    problems += expect(rc == 0, f"control: exit {rc}, want 0: {err.strip()[:200]}")
    problems += expect(not any(aid in block_text(out) for aid in ids),
                       f"control: a 29-min agent is named in a block: {block_text(out)[:200]!r}")
    return problems


@case
def A11d_AGENT_LONG_is_1800_seconds():
    """A11d. the constant AGENT_LONG is 1800: the age at which a background agent demands a check-in"""
    value = getattr(load_module("stall_watch_constant"), "AGENT_LONG", None)
    return expect(value == LONG_AGE, f"AGENT_LONG is {value!r}, want {LONG_AGE}")


@case
def A11e_waiting_text_has_one_home_in_shared_names():
    """A11e. the harness's waiting text is one string constant in hooks/shared_names.py, the one home of it"""
    spec = importlib.util.spec_from_file_location("shared_names_home", os.path.join(HERE, "shared_names.py"))
    shared = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(shared)
    homes = sorted(name for name, val in vars(shared).items() if isinstance(val, str) and WAITING in val)
    return expect(len(homes) == 1, f"the waiting text has {len(homes)} homes in shared_names, want 1: {homes}")


@case
def A11f_agent_at_exactly_the_limit_blocks_and_one_second_short_does_not():
    """A11f. a background agent launched exactly LONG_AGE (1800 s) before the Stop, still writing: the Stop blocks
    and names it, since its age has reached the limit. Control: an agent launched 1799 s before is named in no block"""
    at_limit, short = agent_id(81), agent_id(82)
    folder = new_dir()
    l_lim, s_lim = background_agent(folder, at_limit, agent_step("f1"), 10)
    l_short, s_short = background_agent(folder, short, agent_step("f2"), 10)
    recs = stamped(l_lim, LONG_AGE) + stamped(l_short, LONG_AGE - 1)
    rc, out, err = run_stop(transcript(recs, agents=[s_lim, s_short], folder=folder))
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    problems += agent_block(out, at_limit)
    problems += expect(short not in block_text(out), f"control: the 1799-s agent {short} is named in a block")
    return problems


@case
def A12_waiting_notice_keeps_the_agent_open_and_blocks_at_31_min():
    """A12. a background agent launched 31 min before the Stop, whose completed notice says it is waiting on its
    own background work: the agent stays open, and the Stop blocks and names it. Control: a second agent,
    launched 31 min before, with a finished notice, is closed and named in no block"""
    waiting_id, done_id = agent_id(40), agent_id(41)
    folder = new_dir()
    lw, waiting = background_agent(folder, waiting_id, agent_step("w1"), 10)
    ld, done = background_agent(folder, done_id, agent_step("d1"), 10)
    recs = stamped(lw + ld, 1860) + [waiting_notice(waiting_id), finished_notice(done_id)]
    rc, out, err = run_stop(transcript(recs, agents=[waiting, done], folder=folder))
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    problems += agent_block(out, waiting_id)
    problems += expect(WAITING in block_text(out),
                       f"the block does not say the agent is waiting on its own background work: {block_text(out)!r}")
    problems += expect(done_id not in block_text(out), f"control: the finished agent {done_id} is named in a block")
    return problems


@case
def A13_checkin_after_the_crossing_that_names_the_agent_clears_the_block():
    """A13. a background agent launched 31 min before the Stop and still writing: with no check-in, the Stop
    blocks and names it. Control: the same session with a send_later check-in that names it, made 30 s before
    the Stop (after the crossing at 30 min), prints no block. Desktop part: the same agent in a desktop session
    (every record carries entrypoint claude-desktop) blocks with a CronCreate or ScheduleWakeup check-in and no
    send_later. Its control: Neon's create_trigger that names the agent is no check-in, so that block still prints"""
    aid = agent_id(50)
    folder = new_dir()
    launch, spec = background_agent(folder, aid, agent_step("c1"), 10)
    rc, out, err = run_stop(transcript(stamped(launch, 1860), agents=[spec], folder=folder))
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    problems += agent_block(out, aid)
    folder = new_dir()
    launch, spec = background_agent(folder, aid, agent_step("c1"), 10)
    recs = stamped(launch, 1860) + agent_checkin(30, aid)
    rc, out, err = run_stop(transcript(recs, agents=[spec], folder=folder))
    problems += expect(rc == 0, f"control: exit {rc}, want 0: {err.strip()[:200]}")
    problems += expect('"decision"' not in out, f"control: a check-in after the crossing left a block: {out[:200]!r}")
    lead = stamped([prompt("review the diff")], 1900)  # a desktop session opens its turn before the launch
    folder = new_dir()
    launch, spec = background_agent(folder, aid, agent_step("c1"), 10)
    rc, out, err = run_stop(transcript(desktop(lead + stamped(launch, 1860)), agents=[spec], folder=folder))
    problems += expect(rc == 0, f"desktop: exit {rc}, want 0: {err.strip()[:200]}")
    problems += ["desktop: " + p for p in agent_block(out, aid, desktop=True)]
    folder = new_dir()
    launch, spec = background_agent(folder, aid, agent_step("c1"), 10)
    recs = lead + stamped(launch, 1860) + agent_checkin(30, aid, tool=NEON_CREATE_TRIGGER)
    rc, out, err = run_stop(transcript(desktop(recs), agents=[spec], folder=folder))
    problems += expect(rc == 0, f"desktop, Neon control: exit {rc}, want 0: {err.strip()[:200]}")
    problems += ["desktop, Neon create_trigger that names the agent: " + p
                 for p in agent_block(out, aid, desktop=True)]
    return problems


@case
def A13b_checkin_before_the_crossing_another_id_or_an_error_does_not_clear_the_block():
    """A13b. the same 31-min agent with a check-in that does not clear it: one made before the crossing (17 min
    old then), one that names another agent, one whose result is an error, and Neon's create_trigger that names
    the agent (another MCP server's tool of the same short name). Each run still blocks and names the agent"""
    aid, other = agent_id(51), agent_id(52)
    variants = (("a check-in made before the crossing", agent_checkin(1000, aid)),
                ("a check-in that names another agent", agent_checkin(30, other)),
                ("a check-in whose result is an error", agent_checkin(30, aid, is_error=True)),
                ("another MCP server's create_trigger that names the agent", agent_checkin(30, aid, tool=NEON_CREATE_TRIGGER)))
    problems = []
    for label, extra in variants:
        folder = new_dir()
        launch, spec = background_agent(folder, aid, agent_step("c1"), 10)
        rc, out, err = run_stop(transcript(stamped(launch, 1860) + extra, agents=[spec], folder=folder))
        problems += expect(rc == 0, f"{label}: exit {rc}, want 0: {err.strip()[:200]}")
        problems += [f"{label}: {p}" for p in agent_block(out, aid)]
    return problems


@case
def A13c_checkin_made_before_the_crossing_that_fires_after_it_clears_the_block():
    """A13c. the same 31-min agent with a send_later check-in made at minute 29, before the crossing at minute 30,
    whose delay_minutes is 30: it fires at minute 59, after the crossing and 28 min ahead of the Stop, so it counts
    and the Stop prints no block. The same for a CronCreate made at minute 29 whose result gives a nextFireAt at
    minute 45 (ruling own-translator-every-family)"""
    aid = agent_id(53)
    folder = new_dir()
    launch, spec = background_agent(folder, aid, agent_step("n1"), 10)
    rc, out, err = run_stop(transcript(stamped(launch, 1860) + agent_checkin(120, aid, delay=30),
                                       agents=[spec], folder=folder))
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    problems += expect('"decision"' not in out,
                       f"a check-in made at minute 29 that fires at minute 59 left a block of agent {aid}: {out[:200]!r}")
    folder = new_dir()
    launch, spec = background_agent(folder, aid, agent_step("n1b"), 10)
    cron = checkin_answered("CronCreate", False, returned=RET_A, fires_in=840, text="check agent %s" % aid)
    rc, out, err = run_stop(transcript(stamped(launch, 1860) + stamped(cron, 120), agents=[spec], folder=folder))
    problems += expect(rc == 0, f"CronCreate: exit {rc}, want 0: {err.strip()[:200]}")
    problems += expect('"decision"' not in out,
                       f"a CronCreate made at minute 29 whose nextFireAt is minute 45 left a block of agent {aid}: "
                       f"{out[:200]!r}")
    return problems


@case
def A13d_checkin_made_before_the_crossing_with_an_at_after_it_clears_the_block():
    """A13d. the agent of A13c with a send_later check-in made at minute 29, before the crossing, whose `at` is
    minute 45 (UTC, with its offset): it fires after the crossing and 14 min ahead of the Stop, so it counts and
    the Stop prints no block"""
    aid = agent_id(54)
    folder = new_dir()
    launch, spec = background_agent(folder, aid, agent_step("n2"), 10)
    rc, out, err = run_stop(transcript(stamped(launch, 1860) + agent_checkin(120, aid, at_time=at_text(120, 16)),
                                       agents=[spec], folder=folder))
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    problems += expect('"decision"' not in out,
                       f"a check-in made at minute 29 whose at is minute 45 left a block of agent {aid}: {out[:200]!r}")
    return problems


@case
def A13e_checkin_made_before_the_crossing_that_does_not_fire_in_the_window_still_blocks():
    """A13e. controls for A13c and A13d, each a check-in made before the crossing that still blocks: one that fires
    before the crossing (made at minute 10 with delay 5, it fires at minute 15); one made at minute 29 that fires
    more than 30 min ahead of the Stop, by delay_minutes 180 and by an `at` 180 min after its call; and one made at
    minute 29 with delay 30 that names another agent"""
    aid, other = agent_id(55), agent_id(56)
    variants = (("a check-in made at minute 10 that fires at minute 15", agent_checkin(1260, aid, delay=5)),
                ("a check-in made at minute 29 with delay_minutes 180", agent_checkin(120, aid, delay=180)),
                ("a check-in made at minute 29 whose at is 180 min after the call",
                 agent_checkin(120, aid, at_time=at_text(120, 180))),
                ("a check-in made at minute 29 with delay 30 that names another agent",
                 agent_checkin(120, other, delay=30)))
    problems = []
    for label, extra in variants:
        folder = new_dir()
        launch, spec = background_agent(folder, aid, agent_step("n3"), 10)
        rc, out, err = run_stop(transcript(stamped(launch, 1860) + extra, agents=[spec], folder=folder))
        problems += expect(rc == 0, f"{label}: exit {rc}, want 0: {err.strip()[:200]}")
        problems += [f"{label}: {p}" for p in agent_block(out, aid)]
    return problems


@case
def A13f_checkin_set_at_minute_29_with_delay_180_does_not_clear_the_block_when_the_stop_is_at_minute_180():
    """A13f. a background agent launched 180 min before the Stop, still writing, with a send_later check-in made at
    minute 29, before the crossing at minute 30, whose delay_minutes is 180 or whose `at` is 180 min after its call. It
    fires at minute 209, 29 min after the Stop at minute 180, so a Stop that reads the fire time alone lets it count.
    The remedy limits the delay set, 30 minutes at most, so the check-in does not count: the Stop still blocks and
    names the agent"""
    aid = agent_id(57)
    variants = (("delay_minutes 180", agent_checkin(9060, aid, delay=180)),
                ("an at 180 minutes after the call", agent_checkin(9060, aid, at_time=at_text(9060, 180))))
    problems = []
    for label, extra in variants:
        folder = new_dir()
        launch, spec = background_agent(folder, aid, agent_step("n4"), 10)
        rc, out, err = run_stop(transcript(stamped(launch, 10800) + extra, agents=[spec], folder=folder))
        problems += expect(rc == 0, f"{label}: exit {rc}, want 0: {err.strip()[:200]}")
        problems += expect(aid in block_text(out),
                           f"a check-in set at minute 29 with {label} cleared the block of agent {aid} at minute 180, "
                           f"though the remedy allows 30 minutes ahead at most: {out[:200]!r}")
    return problems


@case
def A14_waiting_agent_quiet_for_10_min_at_15_min_gets_no_quiet_row():
    """A14. a background agent launched 15 min before the Stop, quiet for 10 min, whose completed notice says it
    is waiting on its own background work: no quiet row, since a waiting agent is silent by design. Control: a
    non-waiting agent quiet for 10 min at the same age is listed once"""
    waiting_id, ctl_id = agent_id(60), agent_id(61)
    folder = new_dir()
    lw, waiting = background_agent(folder, waiting_id, agent_step("w1"), 600)
    lc, ctl = background_agent(folder, ctl_id, agent_step("c1"), 600)
    recs = stamped(lw + lc, 900) + [waiting_notice(waiting_id)]
    rc, out, err = run_stop(transcript(recs, agents=[waiting, ctl], folder=folder))
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += listed_once(msg, ctl_id, by_line=True)
    problems += expect(waiting_id not in out, f"waiting agent {waiting_id} has a quiet row: {out[:200]!r}")
    return problems


@case
def A15_agent_in_one_open_call_at_31_min_blocks_and_at_29_min_does_not():
    """A15. a background agent launched 31 min before the Stop, quiet for 10 min, its last record a tool_use with
    no result (one long call, which the stall check never lists): the Stop blocks and names it. Control: the
    same open call, launched 29 min before, is named in no block"""
    a31, a29 = agent_id(70), agent_id(71)
    folder = new_dir()
    l31, s31 = background_agent(folder, a31, agent_long_call(), 600)
    l29, s29 = background_agent(folder, a29, agent_long_call(), 600)
    rc, out, err = run_stop(transcript(stamped(l31, 1860) + stamped(l29, 1740), agents=[s31, s29], folder=folder))
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    problems += agent_block(out, a31)
    problems += expect(a29 not in block_text(out), f"control: the 29-min agent {a29} is named in a block")
    return problems


@case
def A16_ready_pr_and_a_long_agent_give_one_block_naming_both():
    """A16. an open CI wait on the fixture PR (CI_PR, a ready call with no check-in) and a background agent launched
    31 min before the Stop, still writing: one block line, whose reason names the PR and the agent. Control: the
    ready call alone blocks and names the PR"""
    aid = agent_id(80)
    folder = new_dir()
    launch, spec = background_agent(folder, aid, agent_step("b1"), 10)
    rc, out, err = run_stop(transcript(stamped(launch, 1860) + [ready()], agents=[spec], folder=folder), remote=True)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    problems += agent_block(out, aid)
    problems += block_problems(out, pr=CI_PR)
    folder = new_dir()
    rc, out, err = run_stop(transcript([ready()], folder=folder), remote=True)
    problems += expect(rc == 0, f"control: exit {rc}, want 0: {err.strip()[:200]}")
    problems += ["control: " + p for p in block_problems(out, pr=CI_PR)]
    return problems


def stop_records(tag, aid, command="review the diff"):
    """A TaskStop call of agent aid, and its result, under the call id toolu_stop_<tag>."""
    cid = "toolu_stop_" + tag
    return [stop_call(cid, aid), stop_result(cid, aid, command=command)]


def resume_records(tag, aid):
    """A SendMessage that resumes the stopped agent aid, and its result, under the call id toolu_resume_<tag>. The
    result has the shape a real resume writes: its text is a JSON reply, and its toolUseResult names the agent it
    resumed (resumedAgentId). The check reads the resume from that field, not from the call's `to`, which may
    hold a name."""
    cid = "toolu_resume_" + tag
    use = {"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": cid, "name": "SendMessage",
         "input": {"to": aid, "summary": "Continue the review", "message": "Continue and report again."}}]}}
    body = {"success": True, "message": "Resuming agent %s" % aid[:7], "resumedAgentId": aid,
            "pin": {"id": aid, "name": aid, "ref": "10a5fe"}}
    result = {"type": "user", "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": cid, "content": [{"type": "text", "text": json.dumps(body)}]}]},
        "toolUseResult": body}
    return [use, result]


@case
def A17a_resumed_agent_after_task_stop_blocks_at_30_min_since_its_resume():
    """A17a. a background agent launched 50 min before the Stop, stopped by TaskStop 48 min before it, then resumed
    under the same id 31 min before it, still writing, with no check-in: the Stop blocks and names it, since a resume
    reopens an agent that a TaskStop closed. Control: a second agent launched 50 min before, never stopped, still
    writing, is named in the block"""
    aid, ctl = agent_id(300), agent_id(301)
    folder = new_dir()
    launch, spec = background_agent(folder, aid, agent_step("r1"), 10)
    lc, sc = background_agent(folder, ctl, agent_step("c1"), 10)
    recs = (stamped(launch, 3000) + stamped(stop_records("a", aid), 2880)
            + stamped(resume_records("a", aid), 1860) + stamped(lc, 3000))
    rc, out, err = run_stop(transcript(recs, agents=[spec, sc], folder=folder))
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    problems += expect(aid in block_text(out),
                       f"resumed agent {aid} is not named in a block: its TaskStop closed it and its resume did not "
                       f"reopen it: {out[:200]!r}")
    problems += ["control: " + p for p in agent_block(out, ctl)]
    return problems


@case
def A17b_resumed_agent_after_its_completed_notice_blocks_at_30_min_since_its_resume():
    """A17b. a background agent launched 50 min before the Stop, whose completed notice came 48 min before it, then
    resumed under the same id 31 min before it, still writing, with no check-in: the Stop blocks and names it, since
    a resume reopens an agent that a completed notice closed. Control: a second agent launched 50 min before, never
    stopped, still writing, is named in the block"""
    aid, ctl = agent_id(302), agent_id(303)
    folder = new_dir()
    launch, spec = background_agent(folder, aid, agent_step("r1"), 10)
    lc, sc = background_agent(folder, ctl, agent_step("c1"), 10)
    recs = (stamped(launch, 3000) + stamped([finished_notice(aid)], 2880)
            + stamped(resume_records("b", aid), 1860) + stamped(lc, 3000))
    rc, out, err = run_stop(transcript(recs, agents=[spec, sc], folder=folder))
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    problems += expect(aid in block_text(out),
                       f"resumed agent {aid} is not named in a block: its completed notice closed it and its resume "
                       f"did not reopen it: {out[:200]!r}")
    problems += ["control: " + p for p in agent_block(out, ctl)]
    return problems


@case
def A17c_agent_stopped_and_never_resumed_is_not_named_and_control_blocks():
    """A17c. a background agent launched 50 min before the Stop, stopped by TaskStop 48 min before it and never
    resumed, still writing: the Stop names it in no block. Control: a second agent launched 50 min before, never
    stopped, still writing, is named in the block"""
    aid, ctl = agent_id(304), agent_id(305)
    folder = new_dir()
    launch, spec = background_agent(folder, aid, agent_step("s1"), 10)
    lc, sc = background_agent(folder, ctl, agent_step("c1"), 10)
    recs = stamped(launch, 3000) + stamped(stop_records("c", aid), 2880) + stamped(lc, 3000)
    rc, out, err = run_stop(transcript(recs, agents=[spec, sc], folder=folder))
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    problems += expect(aid not in out,
                       f"stopped agent {aid} is named though no resume followed its TaskStop: {out[:200]!r}")
    problems += ["control: " + p for p in agent_block(out, ctl)]
    return problems


@case
def A17d_agent_stopped_again_after_a_resume_is_not_named():
    """A17d. a background agent launched 50 min before the Stop, stopped 48 min before it, resumed 40 min before it,
    and stopped again 32 min before it, still writing: the Stop names it in no block, since the second TaskStop is
    newer than the resume. Control: a second agent launched 50 min before, never stopped, still writing, is named in
    the block"""
    aid, ctl = agent_id(306), agent_id(307)
    folder = new_dir()
    launch, spec = background_agent(folder, aid, agent_step("s1"), 10)
    lc, sc = background_agent(folder, ctl, agent_step("c1"), 10)
    recs = (stamped(launch, 3000) + stamped(stop_records("d1", aid), 2880)
            + stamped(resume_records("d", aid), 2400) + stamped(stop_records("d2", aid), 1920) + stamped(lc, 3000))
    rc, out, err = run_stop(transcript(recs, agents=[spec, sc], folder=folder))
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    problems += expect(aid not in out,
                       f"agent {aid} was stopped again after its resume but is named: {out[:200]!r}")
    problems += ["control: " + p for p in agent_block(out, ctl)]
    return problems


@case
def A17e_the_30_min_after_a_resume_counts_from_the_latest_resume():
    """A17e. the 1800 s of a resumed agent count from its latest resume, not from its launch or its first resume. A
    background agent launched 50 min before the Stop is stopped 48 min before it, resumed 40 min before it, stopped
    33 min before it, and resumed again 29 min before it, still writing, with no check-in: the Stop names it in no
    block, since 29 min have passed since the latest resume. Control: a second agent launched 50 min before, never
    stopped, still writing, is named in the block"""
    aid, ctl = agent_id(308), agent_id(309)
    folder = new_dir()
    launch, spec = background_agent(folder, aid, agent_step("e1"), 10)
    lc, sc = background_agent(folder, ctl, agent_step("c1"), 10)
    recs = (stamped(launch, 3000) + stamped(stop_records("e1", aid), 2880)
            + stamped(resume_records("e1", aid), 2400) + stamped(stop_records("e2", aid), 2000)
            + stamped(resume_records("e2", aid), 1740) + stamped(lc, 3000))
    rc, out, err = run_stop(transcript(recs, agents=[spec, sc], folder=folder))
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    problems += expect(aid not in block_text(out),
                       f"agent {aid} is named in a block 29 min after its latest resume: the age counts from an "
                       f"earlier point, not the latest resume: {block_text(out)[:200]!r}")
    problems += ["control: " + p for p in agent_block(out, ctl)]
    return problems


def waited_then_resumed(folder, aid, tag, resume_ago, close):
    """A background agent launched 50 min before the Stop, sent a waiting notice 48 min before it, and, when close,
    a plain completed notice 45 min before it. It was then resumed under its id resume_ago seconds before the Stop.
    Return (the transcript records, the agent's spec for transcript(agents=)). Its transcript is quiet for 400 s."""
    launch, spec = background_agent(folder, aid, agent_step(tag), 400)
    recs = stamped(launch, 3000) + stamped([waiting_notice(aid)], 2880)
    if close:
        recs += stamped([finished_notice(aid)], 2700)
    return recs + stamped(resume_records(tag, aid), resume_ago), spec


@case
def A17f_agent_resumed_after_a_waiting_notice_and_a_plain_close_is_listed_quiet():
    """A17f. a background agent launched 50 min before the Stop, sent a waiting notice 48 min before it, closed by a
    plain completed notice 45 min before it, then resumed 10 min before it and quiet for 400 s: the Stop lists it as
    quiet, since the resume is newer than the waiting notice and clears its waiting flag. Control: a second agent,
    launched 15 min before, never waiting and quiet for 400 s, is listed once"""
    aid, ctl_id = agent_id(310), agent_id(311)
    folder = new_dir()
    recs, spec = waited_then_resumed(folder, aid, "f", 600, close=True)
    lc, ctl = background_agent(folder, ctl_id, agent_step("c1"), 400)
    rc, out, err = run_stop(transcript(recs + stamped(lc, 900), agents=[spec, ctl], folder=folder))
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += expect(aid in msg,
                       f"resumed agent {aid} is not listed as quiet: its resume came after its waiting notice, but "
                       f"the waiting flag was not cleared: {out[:200]!r}")
    problems += ["control: " + p for p in listed_once(msg, ctl_id, by_line=True)]
    return problems


@case
def A17g_agent_resumed_with_no_close_after_a_waiting_notice_is_listed_quiet():
    """A17g. a background agent launched 50 min before the Stop, sent a waiting notice 48 min before it, then resumed
    10 min before it with no close between, and quiet for 400 s: the Stop lists it as quiet, since the resume is newer
    than the waiting notice and clears its waiting flag. Control: a second agent, launched 15 min before, never waiting
    and quiet for 400 s, is listed once"""
    aid, ctl_id = agent_id(312), agent_id(313)
    folder = new_dir()
    recs, spec = waited_then_resumed(folder, aid, "g", 600, close=False)
    lc, ctl = background_agent(folder, ctl_id, agent_step("c1"), 400)
    rc, out, err = run_stop(transcript(recs + stamped(lc, 900), agents=[spec, ctl], folder=folder))
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += expect(aid in msg,
                       f"resumed agent {aid} is not listed as quiet: its resume came after its waiting notice, but "
                       f"the waiting flag was not cleared: {out[:200]!r}")
    problems += ["control: " + p for p in listed_once(msg, ctl_id, by_line=True)]
    return problems


@case
def A17h_agent_resumed_2000_s_ago_after_a_waiting_notice_is_not_said_to_be_waiting():
    """A17h. a background agent launched 50 min before the Stop, sent a waiting notice 48 min before it, closed by a
    plain completed notice 45 min before it, then resumed 2000 s before the Stop, quiet for 400 s, with no check-in:
    the Stop blocks and names it, and the block does not say it is waiting on its own background work, since the
    resume is newer than the waiting notice and clears its waiting flag"""
    aid = agent_id(314)
    folder = new_dir()
    recs, spec = waited_then_resumed(folder, aid, "h", 2000, close=True)
    rc, out, err = run_stop(transcript(recs, agents=[spec], folder=folder))
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    problems += expect(aid in block_text(out),
                       f"resumed agent {aid} is not named in a block 2000 s after its resume: {out[:200]!r}")
    problems += expect(WAITING not in block_text(out),
                       f"the block of resumed agent {aid} says it is waiting on its own background work, though its "
                       f"resume came after its waiting notice: {block_text(out)[:300]!r}")
    return problems


@case
def A17i_waiting_notice_newer_than_the_latest_resume_keeps_the_agent_waiting():
    """A17i. a background agent launched 50 min before the Stop, resumed 15 min before it, then sent a waiting notice
    10 min before it, and quiet for 400 s: the waiting notice is newer than the resume, so the agent stays waiting and
    gets no quiet row. Control: a second agent, launched 15 min before, never waiting and quiet for 400 s, is listed
    once"""
    aid, ctl_id = agent_id(315), agent_id(316)
    folder = new_dir()
    launch, spec = background_agent(folder, aid, agent_step("i"), 400)
    lc, ctl = background_agent(folder, ctl_id, agent_step("c1"), 400)
    recs = (stamped(launch, 3000) + stamped(resume_records("i", aid), 900)
            + stamped([waiting_notice(aid)], 600) + stamped(lc, 900))
    rc, out, err = run_stop(transcript(recs, agents=[spec, ctl], folder=folder))
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += expect(aid not in msg,
                       f"waiting agent {aid} has a quiet row though its waiting notice is newer than its resume: "
                       f"{out[:200]!r}")
    problems += ["control: " + p for p in listed_once(msg, ctl_id, by_line=True)]
    return problems


@case
def A17k_waiting_notice_resume_then_waiting_notice_again_keeps_the_agent_waiting():
    """A17k. a background agent launched 50 min before the Stop, sent a waiting notice 48 min before it, resumed 20 min
    before it, sent a waiting notice again 10 min before it, and quiet for 400 s: the second waiting notice is newer than
    the resume, so the flag is set again and the agent gets no quiet row. Control: a second agent, launched 15 min before,
    never waiting and quiet for 400 s, is listed once"""
    aid, ctl_id = agent_id(317), agent_id(318)
    folder = new_dir()
    launch, spec = background_agent(folder, aid, agent_step("k"), 400)
    lc, ctl = background_agent(folder, ctl_id, agent_step("c2"), 400)
    recs = (stamped(launch, 3000) + stamped([waiting_notice(aid)], 2880) + stamped(resume_records("k", aid), 1200)
            + stamped([waiting_notice(aid)], 600) + stamped(lc, 900))
    rc, out, err = run_stop(transcript(recs, agents=[spec, ctl], folder=folder))
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += expect(aid not in msg,
                       f"agent {aid} has a quiet row though its second waiting notice is newer than its resume: "
                       f"{out[:200]!r}")
    problems += ["control: " + p for p in listed_once(msg, ctl_id, by_line=True)]
    return problems


@case
def A17j_agent_never_resumed_with_a_waiting_notice_stays_waiting_and_its_block_says_so():
    """A17j. a background agent launched 31 min before the Stop, sent a waiting notice 10 min before it, never resumed,
    and quiet for 400 s: it gets no quiet row, and its 1800 s block names it and says it is waiting on its own
    background work. Control: a second agent, launched 15 min before, never waiting and quiet for 400 s, is listed
    once"""
    aid, ctl_id = agent_id(317), agent_id(318)
    folder = new_dir()
    launch, spec = background_agent(folder, aid, agent_step("j"), 400)
    lc, ctl = background_agent(folder, ctl_id, agent_step("c1"), 400)
    recs = stamped(launch, 1860) + stamped([waiting_notice(aid)], 600) + stamped(lc, 900)
    rc, out, err = run_stop(transcript(recs, agents=[spec, ctl], folder=folder))
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    problems += agent_block(out, aid)
    problems += expect(WAITING in block_text(out),
                       f"the block of the never-resumed waiting agent {aid} does not say it is waiting on its own "
                       f"background work: {block_text(out)[:300]!r}")
    msg = system_message(out, problems)
    problems += expect(aid not in msg, f"waiting agent {aid} has a quiet row: {msg[:200]!r}")
    problems += ["control: " + p for p in listed_once(msg, ctl_id, by_line=True)]
    return problems


def unread_row(msg, aid):
    """True when one row of msg names agent aid and says it is unread."""
    return any(aid in line and "unread" in line for line in msg.splitlines())


@case
def A18a_agent_the_check_cannot_read_gets_one_unread_row():
    """A18a. a quiet background agent the check cannot read, in two ways: its launch record has no parseable time, so
    its age is unknown; or a read inside its job loop raises. Each run prints one row that names its id and says it is
    unread, and the Stop exits 0. Control: the same quiet agent, read with no failure, is listed as quiet"""
    aid = agent_id(320)
    folder = new_dir()
    launch, spec = background_agent(folder, aid, agent_step("u1"), 400)
    rc, out, err = run_stop(transcript(launch, agents=[spec], folder=folder))
    problems = expect(rc == 0, f"no launch time: exit {rc}, want 0: {err.strip()[:200]}")
    problems += expect(unread_row(system_message(out, problems), aid),
                       f"agent {aid} with no parseable launch time has no row that says it is unread: {out[:200]!r}")
    folder = new_dir()
    launch, spec = background_agent(folder, aid, agent_step("u2"), 400)
    path = transcript(stamped(launch, 900), agents=[spec], folder=folder)

    def failing_read(*args, **kwargs):  # a stand-in for a read inside the job loop that raises
        raise ValueError("a read in the job loop failed")
    rc, out, _, _ = stop_in_process(path, patch={"open_call": failing_read})
    problems += expect(rc == 0, f"a raised read: exit {rc}, want 0")
    problems += expect(unread_row(system_message(out, problems), aid),
                       f"agent {aid} whose read raised in the job loop has no row that says it is unread: {out[:200]!r}")
    rc, out, _, _ = stop_in_process(path)
    problems += ["control: " + p for p in listed_once(system_message(out, problems), aid, by_line=True)]
    return problems


@case
def A18b_checkin_set_hours_ahead_does_not_clear_the_block():
    """A18b. a background agent launched 31 min before the Stop, still writing, with a send_later check-in that names
    it, made 30 s before the Stop, whose delay_minutes is 180: the remedy allows at most 30 minutes ahead, so the
    check-in does not count and the Stop still blocks and names the agent"""
    aid = agent_id(321)
    folder = new_dir()
    launch, spec = background_agent(folder, aid, agent_step("k1"), 10)
    rc, out, err = run_stop(transcript(stamped(launch, 1860) + agent_checkin(30, aid, delay=180),
                                       agents=[spec], folder=folder))
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    problems += expect(aid in block_text(out),
                       f"a check-in set 180 minutes ahead cleared the block of agent {aid}, though the remedy allows "
                       f"30 minutes ahead at most: {out[:200]!r}")
    return problems


@case
def A18c_checkin_set_29_minutes_ahead_clears_the_block():
    """A18c. the agent of A18b with a send_later check-in that names it, made 30 s before the Stop, whose delay_minutes
    is 29: within the 30-minute remedy, so it counts and the Stop prints no block"""
    aid = agent_id(322)
    folder = new_dir()
    launch, spec = background_agent(folder, aid, agent_step("k2"), 10)
    rc, out, err = run_stop(transcript(stamped(launch, 1860) + agent_checkin(30, aid, delay=29),
                                       agents=[spec], folder=folder))
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    problems += expect('"decision"' not in out, f"a check-in set 29 minutes ahead left a block: {out[:200]!r}")
    return problems


LOCAL_NOW = "2026-11-24T12:00:00-06:00"  # a fixed local-time clock at UTC-06:00, so no case reads the machine's zone


def at_text(ago, minutes, offset_hours=0, with_offset=True):
    """The `at` text of a check-in made ago seconds before NOW, set minutes after that call: ISO-8601 in the zone
    offset_hours from UTC, with its offset text, or with no offset text at all when with_offset is False."""
    zone = datetime.timezone(datetime.timedelta(hours=offset_hours))
    when = datetime.datetime.fromtimestamp(NOW - ago + minutes * 60, zone)
    if not with_offset:
        when = when.replace(tzinfo=None)
    return when.isoformat(timespec="seconds")


@case
def A18d_checkin_at_29_minutes_after_the_call_counts():
    """A18d. a background agent launched 31 min before the Stop, still writing, with a send_later check-in that names
    it, made 30 s before the Stop, whose `at` is 29 minutes after that call (UTC, with its offset): within the 30-minute
    remedy, so it counts and the Stop prints no block. Control: the same agent with no check-in blocks"""
    aid = agent_id(323)
    folder = new_dir()
    launch, spec = background_agent(folder, aid, agent_step("m1"), 10)
    rc, out, err = run_stop(transcript(stamped(launch, 1860) + agent_checkin(30, aid, at_time=at_text(30, 29)),
                                       agents=[spec], folder=folder))
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    problems += expect('"decision"' not in out, f"a check-in whose at is 29 minutes after the call left a block: {out[:200]!r}")
    folder = new_dir()
    launch, spec = background_agent(folder, aid, agent_step("m1"), 10)
    rc, out, err = run_stop(transcript(stamped(launch, 1860), agents=[spec], folder=folder))
    problems += ["control: " + p for p in agent_block(out, aid)]
    return problems


@case
def A18e_checkin_at_180_minutes_after_the_call_does_not_count():
    """A18e. the agent of A18d with a send_later check-in that names it, made 30 s before the Stop, whose `at` is 180
    minutes after that call (UTC, with its offset): the remedy allows 30 minutes ahead at most, so the check-in does not
    count and the Stop still blocks and names the agent"""
    aid = agent_id(324)
    folder = new_dir()
    launch, spec = background_agent(folder, aid, agent_step("m2"), 10)
    rc, out, err = run_stop(transcript(stamped(launch, 1860) + agent_checkin(30, aid, at_time=at_text(30, 180)),
                                       agents=[spec], folder=folder))
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    problems += expect(aid in block_text(out),
                       f"a check-in whose at is 180 minutes after the call cleared the block of agent {aid}, though the "
                       f"remedy allows 30 minutes ahead at most: {out[:200]!r}")
    return problems


@case
def A18f_checkin_at_with_no_offset_is_read_in_the_local_clock_offset():
    """A18f. the agent of A18d with a send_later check-in whose `at` has no UTC offset, set 29 minutes after the call. It
    is read in the offset of the local-time clock (LOCAL_TIME_NOW, fixed at UTC-06:00 here), so it counts and the Stop
    prints no block. Control: the same offset-less text 180 minutes after the call does not count, and the Stop blocks"""
    aid = agent_id(325)
    problems = []
    with mock.patch.dict(os.environ, {"LOCAL_TIME_NOW": LOCAL_NOW}):
        folder = new_dir()
        launch, spec = background_agent(folder, aid, agent_step("m3"), 10)
        rc, out, err = run_stop(transcript(stamped(launch, 1860) + agent_checkin(30, aid, at_time=at_text(30, 29, -6, False)),
                                           agents=[spec], folder=folder))
        problems += expect(rc == 0, f"offset-less at 29 minutes ahead: exit {rc}, want 0: {err.strip()[:200]}")
        problems += expect('"decision"' not in out,
                           f"an offset-less at 29 minutes after the call left a block: {out[:200]!r}")
        folder = new_dir()
        launch, spec = background_agent(folder, aid, agent_step("m3b"), 10)
        rc, out, err = run_stop(transcript(stamped(launch, 1860) + agent_checkin(30, aid, at_time=at_text(30, 180, -6, False)),
                                           agents=[spec], folder=folder))
        problems += ["control, offset-less at 180 minutes ahead: " + p for p in agent_block(out, aid)]
    return problems


@case
def A18g_checkin_with_neither_field_still_counts():
    """A18g. the agent of A18d with a check-in that names it and has neither delay_minutes nor `at`, as a CronCreate or
    a ScheduleWakeup call gives: its time is not judged, so it counts and the Stop prints no block for either tool.
    Control: the same agent with no check-in blocks"""
    aid = agent_id(326)
    problems = []
    for tool in ("CronCreate", "ScheduleWakeup"):
        folder = new_dir()
        launch, spec = background_agent(folder, aid, agent_step("m4"), 10)
        rc, out, err = run_stop(transcript(stamped(launch, 1860) + agent_checkin(30, aid, tool=tool),
                                           agents=[spec], folder=folder))
        problems += expect(rc == 0, f"{tool} check-in: exit {rc}, want 0: {err.strip()[:200]}")
        problems += expect('"decision"' not in out,
                           f"a {tool} check-in with neither field left a block of agent {aid}: {out[:200]!r}")
    folder = new_dir()
    launch, spec = background_agent(folder, aid, agent_step("m4"), 10)
    rc, out, err = run_stop(transcript(stamped(launch, 1860), agents=[spec], folder=folder))
    problems += ["control: " + p for p in agent_block(out, aid)]
    return problems


@case
def A18h_checkin_with_delay_180_and_an_unreadable_at_does_not_count():
    """A18h. a background agent launched 31 min before the Stop, still writing, with a send_later check-in that names it,
    made 30 s before the Stop, whose delay_minutes is 180 and whose `at` does not read ("tomorrow", then ""): the 180
    minutes already read stand, so the check-in does not count and the Stop still blocks and names the agent. A failed
    read of `at` must not drop the delay"""
    problems = []
    for at_value in ("tomorrow", ""):
        aid = agent_id(327)
        folder = new_dir()
        launch, spec = background_agent(folder, aid, agent_step("m5"), 10)
        rc, out, err = run_stop(transcript(stamped(launch, 1860) + agent_checkin(30, aid, delay=180, at_time=at_value),
                                           agents=[spec], folder=folder))
        problems += expect(rc == 0, f"at {at_value!r}: exit {rc}, want 0: {err.strip()[:200]}")
        problems += expect(aid in block_text(out),
                           f"a check-in with delay_minutes 180 and at {at_value!r} cleared the block of agent {aid}, "
                           f"though its 180 minutes read: {out[:200]!r}")
    return problems


@case
def A18i_schedule_wakeup_with_delay_seconds_3600_does_not_count():
    """A18i. a background agent launched 31 min before the Stop, still writing, with a ScheduleWakeup check-in that names
    it, made 30 s before the Stop, whose delaySeconds is 3600 (60 minutes ahead): the remedy allows 30 minutes at most,
    so the check-in does not count and the Stop still blocks and names the agent"""
    aid = agent_id(328)
    folder = new_dir()
    launch, spec = background_agent(folder, aid, agent_step("m6"), 10)
    rc, out, err = run_stop(transcript(stamped(launch, 1860) + agent_checkin(30, aid, tool="ScheduleWakeup",
                                                                            fields={"delaySeconds": 3600}),
                                       agents=[spec], folder=folder))
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    problems += expect(aid in block_text(out),
                       f"a ScheduleWakeup check-in set 3600 seconds (60 minutes) ahead cleared the block of agent {aid}, "
                       f"though the remedy allows 30 minutes ahead at most: {out[:200]!r}")
    return problems


@case
def A18j_schedule_wakeup_with_delay_seconds_1500_counts():
    """A18j. the agent of A18i with a ScheduleWakeup check-in whose delaySeconds is 1500 (25 minutes ahead): within the
    30-minute remedy, so it counts and the Stop prints no block"""
    aid = agent_id(329)
    folder = new_dir()
    launch, spec = background_agent(folder, aid, agent_step("m7"), 10)
    rc, out, err = run_stop(transcript(stamped(launch, 1860) + agent_checkin(30, aid, tool="ScheduleWakeup",
                                                                            fields={"delaySeconds": 1500}),
                                       agents=[spec], folder=folder))
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    problems += expect('"decision"' not in out,
                       f"a ScheduleWakeup check-in set 1500 seconds (25 minutes) ahead left a block: {out[:200]!r}")
    return problems


@case
def A18k_cron_create_check_in_is_judged_by_the_fire_time_its_result_gives():
    """A18k. the agent of A18i with a CronCreate check-in that names it, made 30 s before the Stop. Its result's
    nextFireAt is its fire time (ruling own-translator-every-family): 31 minutes after the call does not count, so
    the Stop blocks and names the agent. Controls, each with no block: 30 minutes, and 29 s past it, since a cron
    fires on a whole minute and that rounds to the limit; a recurring cron that fires in 10 minutes; a result with no
    fire time, whatever the cron text says, which is not read. A failed CronCreate still blocks"""
    aid = agent_id(330)

    def stop(extra):
        folder = new_dir()
        launch, spec = background_agent(folder, aid, agent_step("m8"), 10)
        return run_stop(transcript(stamped(launch, 1860) + extra, agents=[spec], folder=folder))

    def cron(minutes, seconds=0, recurring=False):  # nextFireAt that long after the call, made 30 s before the Stop
        return stamped(checkin_answered("CronCreate", False, returned=RET_A, fires_in=minutes * 60 + seconds - 30,
                                        text="check agent %s" % aid, recurring=recurring), 30)

    rc, out, err = stop(cron(31))
    problems = expect(rc == 0, f"31 minutes: exit {rc}, want 0: {err.strip()[:200]}")
    problems += expect(aid in block_text(out),
                       f"a CronCreate check-in whose nextFireAt is 31 minutes after the call cleared the block of agent "
                       f"{aid}, though the remedy allows 30 minutes ahead at most: {out[:200]!r}")
    for label, extra in (("nextFireAt 30 minutes after the call", cron(30)),
                         ("nextFireAt 29 s past 30 minutes, which rounds to the limit", cron(30, 29)),
                         ("a recurring cron that fires in 10 minutes", cron(10, recurring=True)),
                         ("a result with no fire time", agent_checkin(30, aid, tool="CronCreate",
                                                                      fields={"cron": "0 3 1 1 *",
                                                                              "recurring": False}))):
        rc, out, err = stop(extra)
        problems += expect(rc == 0, f"{label}: exit {rc}, want 0: {err.strip()[:200]}")
        problems += expect('"decision"' not in out, f"{label}: left a block: {out[:200]!r}")
    rc, out, err = stop(agent_checkin(30, aid, is_error=True, tool="CronCreate"))
    problems += expect(rc == 0, f"failed CronCreate: exit {rc}, want 0: {err.strip()[:200]}")
    problems += ["failed CronCreate: " + p for p in agent_block(out, aid)]
    return problems


@case
def A18l_unparseable_launch_row_reads_background_agent_launch_time_unread():
    """A18l. a quiet background agent whose launch time does not parse gets a row that reads "background agent, launch
    time unread", with a space after the comma"""
    aid = agent_id(331)
    folder = new_dir()
    launch, spec = background_agent(folder, aid, agent_step("u5"), 400)
    rc, out, err = run_stop(transcript(launch, agents=[spec], folder=folder))
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    rows = [line for line in msg.splitlines() if aid in line]
    problems += expect(any("background agent, launch time unread" in line for line in rows),
                       f"the row for agent {aid} with no parseable launch time does not read 'background agent, launch "
                       f"time unread': {rows!r}")
    return problems


@case
def A18m_unread_row_names_the_exception_type():
    """A18m. a quiet background agent whose read raises in the job loop gets a row that says it is unread and names the
    exception's type. Two runs, one raising ValueError and one KeyError, so the row names the type it was given"""
    problems = []
    for exc in (ValueError, KeyError):
        aid = agent_id(332)
        folder = new_dir()
        launch, spec = background_agent(folder, aid, agent_step("u6"), 400)
        path = transcript(stamped(launch, 900), agents=[spec], folder=folder)

        def failing_read(*args, _exc=exc, **kwargs):  # a stand-in for a read inside the job loop that raises
            raise _exc("a read in the job loop failed")
        rc, out, _, _ = stop_in_process(path, patch={"open_call": failing_read})
        problems += expect(rc == 0, f"{exc.__name__}: exit {rc}, want 0")
        msg = system_message(out, problems)
        rows = [line for line in msg.splitlines() if aid in line and "unread" in line]
        problems += expect(any(exc.__name__ in line for line in rows),
                           f"the unread row for agent {aid} whose read raised {exc.__name__} does not name it: {rows!r}")
    return problems


# ---- The waiting text in a completed notice (decision stall-watch, "The Stop-time check") ----
# A completed notice closes its agent unless its <summary> says the agent is waiting. The phrase in the <result> body
# or in a <note> element does not make the agent wait. REAL_NOTE is the harness note of a real waiting notice; it never
# holds the waiting text.

REAL_NOTE = ("This agent stopped with background work of its own still running. It may resume on its own when that "
             "work completes or reports, and the same task-id notifies again if it does; the result below may be interim.")
INTERIM = "Still building. Waiting for the completion notice."
FINISHED = 'Agent "review the diff" finished'
INCIDENT_AGES = (24540, 27000, 30000, 33000, 36120)  # seconds: 409 to 602 minutes, the ages the incident ran at


def real_waiting_notice(aid, result=INTERIM):
    """The record of a real waiting notice: the waiting phrase in its summary, the harness note, an interim result."""
    return notice(aid, "completed", summary='Agent "review the diff" ' + WAITING, note=REAL_NOTE, result=result)


def scope_problems(mod):
    """Scope before subject (P7): the module reads the harness's waiting text and the notice tag. Without them the
    check prints nothing, so a case about the subject would pass for the wrong reason."""
    return (expect(mod.AGENT_WAITING_TEXT == WAITING, f"module waiting text is {mod.AGENT_WAITING_TEXT!r}, want {WAITING!r}")
            + expect(bool(mod.TASK_NOTIFICATION_TAG), "module has no task notice tag"))


def pair_session(folder, ago, done, live, done_records):
    """A session in folder with two background agents, launched ago seconds before the Stop and still writing: done,
    which has done_records after its launch (already stamped), and live, which has no notice. Return the path."""
    ld, sd = background_agent(folder, done, agent_step("pd"), 10)
    ll, sl = background_agent(folder, live, agent_step("pl"), 10)
    return transcript(stamped(ld + ll, ago) + list(done_records), agents=[sd, sl], folder=folder)


def live_named_done_not(out, live, done, label):
    """Scope first: the live agent is named in the one block. Then the finished agent is named nowhere in the output."""
    problems = [f"{label}: {p}" for p in agent_block(out, live)]
    problems += expect(done not in out, f"{label}: the finished agent {done} is named, though its notice closed it: {out[:200]!r}")
    return problems


@case
def A19_finished_notice_quoting_waiting_text_in_result_closes_the_agent():
    """A19. a completed notice whose summary says the agent finished, and whose result quotes the waiting text, closes
    the agent: closed_by_notice(keep_waiting=True) holds its id and waiting_ids does not. Fails on the current tree: the whole notice
    carries the phrase, so the agent reads as waiting. Scope first: the phrase is in the result, not the summary"""
    mod = load_module("stall_watch_a19")
    aid = agent_id(90)
    text = task_notification(aid, "completed", summary=FINISHED, result='The notice reads "%s" in quotes.' % WAITING)
    problems = scope_problems(mod)
    problems += expect(("<summary>%s</summary>" % FINISHED) in text and WAITING in text,
                       f"scope: the notice does not hold the phrase in its result under a finished summary: {text!r}")
    closed = mod.closed_by_notice(text, keep_waiting=True)
    problems += expect(aid in closed, f"closed_by_notice(keep_waiting=True) does not close {aid}, whose notice says it finished: {closed}")
    problems += expect(aid not in mod.waiting_ids(text), f"waiting_ids names {aid}, a finished agent")
    return problems


@case
def A19a_finished_notice_quoting_waiting_text_prints_no_block_at_any_age():
    """A19a. a finished agent whose result quotes the waiting text is closed at 31 min, 409 min and 602 min, the ages
    the incident ran at, so the Stop names it in no block. Scope first: a live agent launched the same time, with no
    notice, is named in the block. Fails on the current tree: the quoting notice keeps the agent open"""
    problems = []
    done, live = agent_id(91), agent_id(92)
    quote = notice(done, "completed", summary=FINISHED, result='The notice reads "%s" in quotes.' % WAITING)
    for ago in (1860, 24540, 36120):
        rc, out, err = run_stop(pair_session(new_dir(), ago, done, live, [quote]))
        problems += expect(rc == 0, f"{ago} s: exit {rc}, want 0: {err.strip()[:200]}")
        problems += live_named_done_not(out, live, done, f"{ago} s")
    return problems


@case
def A19b_waiting_text_in_note_element_only_does_not_keep_the_agent_open():
    """A19b. a finished agent whose <note> element holds the waiting text, and whose summary does not: the note is not
    the summary, so the agent is closed at 31 min, and the live control is named. Fails on the current tree. No real harness note
    holds the phrase, so this guards a form no real notice has yet; the real note is case A19i. Scope first: the phrase
    is in the note under a finished summary"""
    mod = load_module("stall_watch_a19b")
    aid, live = agent_id(93), agent_id(94)
    note = REAL_NOTE + " The agent " + WAITING + "."
    rec = notice(aid, "completed", summary=FINISHED, note=note, result="done")
    text = rec["message"]["content"]
    problems = scope_problems(mod)
    problems += expect(("<summary>%s</summary>" % FINISHED) in text and ("<note>%s</note>" % note) in text,
                       f"scope: the phrase is not in the note element under a finished summary: {text!r}")
    closed = mod.closed_by_notice(text, keep_waiting=True)
    problems += expect(aid in closed, f"closed_by_notice(keep_waiting=True) does not close {aid}, whose note alone holds the waiting text: {closed}")
    problems += expect(aid not in mod.waiting_ids(text), f"waiting_ids names {aid}, a finished agent whose summary lacks the waiting text")
    rc, out, err = run_stop(pair_session(new_dir(), 1860, aid, live, [rec]))
    problems += expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    problems += live_named_done_not(out, live, aid, "note-only phrase")
    return problems


@case
def A19c_real_waiting_notice_keeps_the_agent_open_and_blocks_at_30_min():
    """A19c. control, passing on the current tree. A real waiting notice: the phrase in its summary, the harness note, an interim
    result. The agent stays open: closed_by_notice(keep_waiting=True) holds no id and waiting_ids holds it. The Stop
    blocks on it at 1800 s, and the block says it is waiting on its own background work. Scope first: the phrase is in
    the summary"""
    mod = load_module("stall_watch_a19c")
    aid = agent_id(95)
    rec = real_waiting_notice(aid)
    text = rec["message"]["content"]
    problems = scope_problems(mod)
    problems += expect(("<summary>Agent \"review the diff\" %s</summary>" % WAITING) in text,
                       f"scope: the phrase is not in the summary of the real waiting notice: {text!r}")
    closed = mod.closed_by_notice(text, keep_waiting=True)
    problems += expect(closed == [], f"a real waiting notice closes its agent: {closed}")
    problems += expect(mod.waiting_ids(text) == [aid], f"waiting_ids of a real waiting notice is {mod.waiting_ids(text)}, want [{aid}]")
    folder = new_dir()
    launch, spec = background_agent(folder, aid, agent_step("cw"), 10)
    rc, out, err = run_stop(transcript(stamped(launch, LONG_AGE) + [rec], agents=[spec], folder=folder))
    problems += expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    problems += agent_block(out, aid)
    problems += expect(WAITING in block_text(out),
                       f"the block does not say the agent is waiting on its own background work: {block_text(out)!r}")
    return problems


@case
def A19d_waiting_notice_then_finished_notice_for_the_same_id_closes_the_agent():
    """A19d. control, passing on the current tree. An agent sends a waiting notice 600 s before the Stop, then a finished notice for
    the same id 300 s before it. Scope first: the waiting notice alone keeps the agent open and the Stop blocks on it.
    With the finished notice after it, the agent is closed and named in no block, and the live agent is still named"""
    aid, live = agent_id(96), agent_id(97)
    waiting = real_waiting_notice(aid)
    finished = notice(aid, "completed", summary=FINISHED, result="done")
    rc, out, err = run_stop(pair_session(new_dir(), 1860, aid, live, stamped([waiting], 600)))
    problems = expect(rc == 0, f"waiting only: exit {rc}, want 0: {err.strip()[:200]}")
    problems += agent_block(out, aid)
    rc, out, err = run_stop(pair_session(new_dir(), 1860, aid, live,
                                         stamped([waiting], 600) + stamped([finished], 300)))
    problems += expect(rc == 0, f"waiting then finished: exit {rc}, want 0: {err.strip()[:200]}")
    problems += live_named_done_not(out, live, aid, "waiting then finished")
    return problems


@case
def A19e_scanner_traps_in_a_finished_result_do_not_keep_the_agent_open():
    """A19e. a finished agent whose result holds the waiting text in a shape a scanner can trip on: the phrase in a
    quoted string; a whole summary element that says the agent is waiting; the phrase on a later line after a lone <
    and a lone quote. Each closes the agent at 31 min, so only the live agent is named. Control, passing on the current tree: a real
    waiting notice whose result holds a </summary> tag, a lone < and a lone quote stays open and is named"""
    live = agent_id(98)
    traps = [
        ("phrase in a quoted string", 'The log read "Agent x %s" and stopped.' % WAITING),
        ("a whole summary element", '<summary>Agent "fix" %s</summary> is the line quoted.' % WAITING),
        ("lone < and lone quote", 'check x < 3 and he said "no\nthe last line: %s.' % WAITING),
    ]
    problems = []
    for n, (label, result) in enumerate(traps):
        aid = agent_id(99 + n)
        rec = notice(aid, "completed", summary=FINISHED, result=result)
        rc, out, err = run_stop(pair_session(new_dir(), 1860, aid, live, [rec]))
        problems += expect(rc == 0, f"{label}: exit {rc}, want 0: {err.strip()[:200]}")
        problems += live_named_done_not(out, live, aid, label)
    ctl = agent_id(102)
    rec = notice(ctl, "completed", summary='Agent "review the diff" ' + WAITING, note=REAL_NOTE,
                 result='parsed </summary> then x < 3 and he said "no"')
    rc, out, err = run_stop(pair_session(new_dir(), 1860, ctl, live, [rec]))
    problems += expect(rc == 0, f"control: exit {rc}, want 0: {err.strip()[:200]}")
    problems += [f"control: {p}" for p in agent_block(out, ctl)]
    return problems


@case
def A19f_finished_agent_whose_description_holds_the_waiting_text_is_closed():
    """A19f. a finished agent whose description, which its summary carries, holds the waiting text. The summary ends
    with 'finished', so the agent is closed and the Stop names only the live agent at 31 min. Fails on the current tree: the whole
    notice carries the phrase. A check that the summary merely contains the phrase would keep it open, so this stops it"""
    aid, live = agent_id(103), agent_id(104)
    summary = 'Agent "check the fix is waiting on its own background work" finished'
    rec = notice(aid, "completed", summary=summary, result="done")
    problems = expect(WAITING in summary and summary.endswith("finished"),
                      f"scope: the summary does not hold the phrase in a finished description: {summary!r}")
    rc, out, err = run_stop(pair_session(new_dir(), 1860, aid, live, [rec]))
    problems += expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    problems += live_named_done_not(out, live, aid, "description holds the phrase")
    return problems


@case
def A19g_five_finished_agents_quoting_the_waiting_text_at_incident_ages_are_all_closed():
    """A19g. full size: five finished agents, each launched at one of the incident's ages (409 to 602 minutes), each with
    a result that quotes the waiting text. None is named in the block, and a live agent launched 602 minutes before is
    named. Fails on the current tree: each quoting notice keeps its agent open"""
    folder = new_dir()
    launches, specs, notices, dones = [], [], [], []
    for n, ago in enumerate(INCIDENT_AGES):
        aid = agent_id(110 + n)
        dones.append(aid)
        launch, spec = background_agent(folder, aid, agent_step("g%d" % n), 10)
        launches += stamped(launch, ago)
        specs.append(spec)
        notices.append(notice(aid, "completed", summary=FINISHED, result='The notice reads "%s" in quotes.' % WAITING))
    live = agent_id(119)
    ll, sl = background_agent(folder, live, agent_step("gl"), 10)
    launches += stamped(ll, INCIDENT_AGES[-1])
    specs.append(sl)
    rc, out, err = run_stop(transcript(launches + notices, agents=specs, folder=folder))
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    problems += [f"live control: {p}" for p in agent_block(out, live)]
    for aid in dones:
        problems += expect(aid not in out, f"finished agent {aid} is named, though its notice closed it: {out[:200]!r}")
    return problems


@case
def A19h_finished_notice_with_an_empty_result_closes_the_agent():
    """A19h. the empty state: a finished notice whose result is empty closes its agent, so closed_by_notice(keep_waiting=True)
    holds its id. Passing on the current tree, since no phrase is present; it is the control for the empty case"""
    mod = load_module("stall_watch_a19h")
    aid = agent_id(120)
    text = task_notification(aid, "completed", summary=FINISHED, result="")
    problems = scope_problems(mod)
    problems += expect("<result></result>" in text, f"scope: the notice has no empty result element: {text!r}")
    problems += expect(aid in mod.closed_by_notice(text, keep_waiting=True),
                       f"closed_by_notice(keep_waiting=True) does not close {aid} with an empty result")
    return problems


@case
def A19i_real_harness_note_on_a_finished_notice_does_not_keep_the_agent_open():
    """A19i. control, passing on the current tree. A finished notice that carries the real harness note, whose words do not hold the
    waiting text: the note does not keep the agent open. closed_by_notice(keep_waiting=True) holds its id and waiting_ids
    does not. Scope first: the note is the real harness note, under a finished summary"""
    mod = load_module("stall_watch_a19i")
    aid = agent_id(121)
    text = task_notification(aid, "completed", summary=FINISHED, note=REAL_NOTE, result="done")
    problems = scope_problems(mod)
    problems += expect(("<note>%s</note>" % REAL_NOTE) in text and WAITING not in REAL_NOTE,
                       "scope: the harness note is not the real one, or it holds the waiting text")
    problems += expect(aid in mod.closed_by_notice(text, keep_waiting=True),
                       f"closed_by_notice(keep_waiting=True) does not close {aid} whose note is the real harness note")
    problems += expect(aid not in mod.waiting_ids(text), f"waiting_ids names {aid}, a finished agent")
    return problems


@case
def A19j_real_waiting_notice_whose_summary_holds_an_opening_result_tag_keeps_the_agent_open():
    """A19j. a real waiting notice whose agent description holds a literal <result> tag: the summary reads 'Agent "fix
    <result> parse" is waiting on its own background work'. The agent stays open: says_waiting is true for the notice,
    closed_by_notice(keep_waiting=True) holds no id, and waiting_ids holds it. Fails on the current tree: the first
    <result> cuts the summary before its closing tag, so the notice reads as finished. Scope first: the tag and the
    phrase are in the summary, and the summary ends with the phrase"""
    mod = load_module("stall_watch_a19j")
    aid = agent_id(122)
    summary = 'Agent "fix <result> parse" ' + WAITING
    rec = notice(aid, "completed", summary=summary, note=REAL_NOTE, result=INTERIM)
    text = rec["message"]["content"]
    problems = scope_problems(mod)
    problems += expect(("<summary>%s</summary>" % summary) in text and "<result>" in summary and summary.endswith(WAITING),
                       f"scope: the summary does not hold the opening result tag and end with the phrase: {text!r}")
    segment = text.split(mod.TASK_NOTIFICATION_TAG)[1] if mod.TASK_NOTIFICATION_TAG else text  # what closed_by_notice reads
    problems += expect(mod.says_waiting(segment),
                       f"says_waiting is false for a real waiting notice whose summary holds <result>: {segment[:300]!r}")
    closed = mod.closed_by_notice(text, keep_waiting=True)
    problems += expect(aid not in closed, f"closed_by_notice(keep_waiting=True) closes {aid}, whose notice says it is waiting: {closed}")
    problems += expect(aid in mod.waiting_ids(text), f"waiting_ids is {mod.waiting_ids(text)}, does not hold {aid}")
    return problems


@case
def A19k_real_waiting_notice_whose_summary_holds_a_closing_summary_tag_keeps_the_agent_open():
    """A19k. a real waiting notice whose agent description holds a literal </summary> tag: the summary reads 'Agent "fix
    </summary> parse" is waiting on its own background work'. The agent stays open: says_waiting is true for the notice,
    closed_by_notice(keep_waiting=True) holds no id, and waiting_ids holds it. Fails on the current tree: the lazy summary
    match stops at the description's closing tag, so the notice reads as finished. Scope first: the closing tag and the
    phrase are in the summary, and the summary ends with the phrase"""
    mod = load_module("stall_watch_a19k")
    aid = agent_id(123)
    summary = 'Agent "fix </summary> parse" ' + WAITING
    rec = notice(aid, "completed", summary=summary, note=REAL_NOTE, result=INTERIM)
    text = rec["message"]["content"]
    problems = scope_problems(mod)
    problems += expect(("<summary>%s</summary>" % summary) in text and "</summary>" in summary and summary.endswith(WAITING),
                       f"scope: the summary does not hold the closing summary tag and end with the phrase: {text!r}")
    segment = text.split(mod.TASK_NOTIFICATION_TAG)[1] if mod.TASK_NOTIFICATION_TAG else text  # what closed_by_notice reads
    problems += expect(mod.says_waiting(segment),
                       f"says_waiting is false for a real waiting notice whose summary holds </summary>: {segment[:300]!r}")
    closed = mod.closed_by_notice(text, keep_waiting=True)
    problems += expect(aid not in closed, f"closed_by_notice(keep_waiting=True) closes {aid}, whose notice says it is waiting: {closed}")
    problems += expect(aid in mod.waiting_ids(text), f"waiting_ids is {mod.waiting_ids(text)}, does not hold {aid}")
    return problems


@case
def A19l_finished_notice_whose_result_quotes_a_closing_summary_tag_then_a_result_tag_closes_the_agent():
    """A19l. a finished notice, summary 'Agent "review the diff" finished', whose result body holds the waiting text, then a
    literal closing summary tag, a newline, a literal opening result tag and z. The summary ends at the notice's own closing
    summary tag, the first one a result, note or notice end follows, so the quoted tag in the result does not reach it.
    Says_waiting is false, closed_by_notice(keep_waiting=True) closes the agent, and waiting_ids holds none. Fails on the
    current tree: the last qualifying closing tag is the quoted one, so the summary runs into the result and ends with the
    phrase. Scope first: the summary is the finished one, and the result holds the quoted tag"""
    mod = load_module("stall_watch_a19l")
    aid = agent_id(124)
    result = "q " + WAITING + "</summary>\n<result>z"
    text = task_notification(aid, "completed", summary=FINISHED, result=result)
    problems = scope_problems(mod)
    problems += expect(("<summary>%s</summary>" % FINISHED) in text and ("<result>%s</result>" % result) in text,
                       f"scope: the notice does not hold the finished summary and the quoted tag in its result: {text!r}")
    segment = text.split(mod.TASK_NOTIFICATION_TAG)[1] if mod.TASK_NOTIFICATION_TAG else text  # what closed_by_notice reads
    problems += expect(not mod.says_waiting(segment),
                       f"says_waiting is true for a finished notice whose result quotes a closing summary tag: {segment[:300]!r}")
    problems += expect(aid in mod.closed_by_notice(text, keep_waiting=True),
                       f"closed_by_notice(keep_waiting=True) does not close {aid}, a finished agent")
    problems += expect(mod.waiting_ids(text) == [], f"waiting_ids is {mod.waiting_ids(text)}, want none for a finished agent")
    return problems


@case
def A19m_finished_notice_whose_result_quotes_a_closing_summary_tag_then_a_note_tag_closes_the_agent():
    """A19m. as A19l, but the quoted closing summary tag is followed at once by a literal opening note tag, then z. The
    notice's own closing summary tag comes first and is followed by the result tag, so it is the summary's end. Says_waiting
    is false, closed_by_notice(keep_waiting=True) closes the agent, and waiting_ids holds none. Fails on the current tree,
    where the quoted tag, followed by the note tag, is the last qualifying closing tag. Scope first: the summary is the
    finished one, and the result holds the quoted tag followed by the note tag"""
    mod = load_module("stall_watch_a19m")
    aid = agent_id(125)
    result = "q " + WAITING + "</summary><note>z"
    text = task_notification(aid, "completed", summary=FINISHED, result=result)
    problems = scope_problems(mod)
    problems += expect(("<summary>%s</summary>" % FINISHED) in text and ("<result>%s</result>" % result) in text,
                       f"scope: the notice does not hold the finished summary and the quoted tag in its result: {text!r}")
    segment = text.split(mod.TASK_NOTIFICATION_TAG)[1] if mod.TASK_NOTIFICATION_TAG else text  # what closed_by_notice reads
    problems += expect(not mod.says_waiting(segment),
                       f"says_waiting is true for a finished notice whose result quotes a closing summary tag: {segment[:300]!r}")
    problems += expect(aid in mod.closed_by_notice(text, keep_waiting=True),
                       f"closed_by_notice(keep_waiting=True) does not close {aid}, a finished agent")
    problems += expect(mod.waiting_ids(text) == [], f"waiting_ids is {mod.waiting_ids(text)}, want none for a finished agent")
    return problems


@case
def A19n_finished_notice_whose_result_quotes_a_closing_summary_tag_then_the_notice_end_closes_the_agent():
    """A19n. as A19l, but the quoted closing summary tag is followed at once by the notice's own closing tag. The notice's
    own closing summary tag comes first and is followed by the result tag, so it is the summary's end. Says_waiting is
    false, closed_by_notice(keep_waiting=True) closes the agent, and waiting_ids holds none. Fails on the current tree,
    where the quoted tag, followed by the notice's closing tag, is the last qualifying closing tag. Scope first: the summary
    is the finished one, and the result holds the quoted tag followed by the notice's closing tag"""
    mod = load_module("stall_watch_a19n")
    aid = agent_id(126)
    result = "q " + WAITING + "</summary></task-notification>"
    text = task_notification(aid, "completed", summary=FINISHED, result=result)
    problems = scope_problems(mod)
    problems += expect(("<summary>%s</summary>" % FINISHED) in text and ("<result>%s</result>" % result) in text,
                       f"scope: the notice does not hold the finished summary and the quoted tag in its result: {text!r}")
    segment = text.split(mod.TASK_NOTIFICATION_TAG)[1] if mod.TASK_NOTIFICATION_TAG else text  # what closed_by_notice reads
    problems += expect(not mod.says_waiting(segment),
                       f"says_waiting is true for a finished notice whose result quotes a closing summary tag: {segment[:300]!r}")
    problems += expect(aid in mod.closed_by_notice(text, keep_waiting=True),
                       f"closed_by_notice(keep_waiting=True) does not close {aid}, a finished agent")
    problems += expect(mod.waiting_ids(text) == [], f"waiting_ids is {mod.waiting_ids(text)}, want none for a finished agent")
    return problems


@case
def A19o_real_waiting_notice_whose_result_quotes_a_closing_summary_tag_then_a_result_tag_keeps_the_agent_open():
    """A19o. a real waiting notice, summary 'Agent "review the diff" is waiting on its own background work', whose result body
    is the interim text, then a literal closing summary tag, a newline, a literal opening result tag and z. The summary ends
    at the notice's own closing summary tag, so the quoted tag does not move the end. The agent stays open: says_waiting is
    true, closed_by_notice(keep_waiting=True) holds no id, and waiting_ids holds it. Fails on the current tree: the last
    qualifying closing tag is the quoted one, so the summary ends at the interim text and reads as finished. Scope first:
    the summary ends with the phrase, and the result holds the quoted tag"""
    mod = load_module("stall_watch_a19o")
    aid = agent_id(127)
    text = real_waiting_notice(aid, result=INTERIM + "</summary>\n<result>z")["message"]["content"]
    problems = scope_problems(mod)
    problems += expect(("<summary>Agent \"review the diff\" %s</summary>" % WAITING) in text and "</summary>\n<result>z</result>" in text,
                       f"scope: the summary does not end with the phrase, or the result lacks the quoted tag: {text!r}")
    segment = text.split(mod.TASK_NOTIFICATION_TAG)[1] if mod.TASK_NOTIFICATION_TAG else text  # what closed_by_notice reads
    problems += expect(mod.says_waiting(segment),
                       f"says_waiting is false for a real waiting notice whose result quotes a closing summary tag: {segment[:300]!r}")
    problems += expect(aid not in mod.closed_by_notice(text, keep_waiting=True),
                       f"closed_by_notice(keep_waiting=True) closes {aid}, whose notice says it is waiting")
    problems += expect(aid in mod.waiting_ids(text), f"waiting_ids is {mod.waiting_ids(text)}, does not hold {aid}")
    return problems


# ---- The CI-wait check of this mode (decision ci-wait-reads-run-status, "The fallback") ----
# A wait opens at the newest ready call and closes at a green or cancelled verdict, or a merge or close of its own
# PR. A wait that a bare ready call opens (no PR number) closes at a merge or close of any PR. A red verdict keeps
# it open. A check-in after the anchor (the newest ready call or red verdict) passes it, unless its result is an
# error. An unknown verdict closes nothing. A running read of the PR an open wait names keeps that wait, its anchor
# and its check-ins. The check reads the records in file order, so no fixture carries a time.

CI_PR = "4217"  # no sha, path or fixture id holds this number as a whole token, so \b4217\b names the PR alone
CI_OTHER_PR = "1111"
CI_EARLIER_PR = "3086"  # a third PR: the one a wait was on before two refused ready calls
CI_SHA = "9f8e7d6"
CI_OWNER, CI_REPO = "example-org", "example-repo"
MCP_READY = "mcp__github__update_pull_request"
MCP_MERGE = "mcp__github__merge_pull_request"
SEND_LATER = "mcp__claude-code-remote__send_later"
CREATE_TRIGGER = "mcp__claude-code-remote__create_trigger"
UPDATE_TRIGGER = "mcp__claude-code-remote__update_trigger"
NEON_CREATE_TRIGGER = "mcp__Neon__create_trigger"  # another MCP server's tool with the same short name: no check-in
CHECKIN_TOOLS = (SEND_LATER, CREATE_TRIGGER, "CronCreate", "ScheduleWakeup")
GREEN = "CI green on %s: no failing jobs" % CI_SHA
RED = "CI red on %s: lint, unit" % CI_SHA
CANCELLED = "CI cancelled on %s: build" % CI_SHA
UNKNOWN = "CI unknown on %s: still running" % CI_SHA
CALL_IDS = itertools.count(1)
# Each call that starts a process, opens a network socket or writes a file. The cost case stands each in for a
# recorder, so a check that makes one is named.
SPIED_CALLS = (
    (subprocess, "Popen", "process"), (subprocess, "run", "process"), (subprocess, "call", "process"),
    (subprocess, "check_call", "process"), (subprocess, "check_output", "process"),
    (os, "system", "process"), (os, "popen", "process"),
    (socket, "socket", "network"), (socket, "create_connection", "network"),
    (os, "remove", "write"), (os, "unlink", "write"), (os, "rename", "write"), (os, "replace", "write"),
    (os, "mkdir", "write"), (os, "makedirs", "write"), (os, "rmdir", "write"), (os, "utime", "write"),
    (os, "chmod", "write"),
)


def spy_calls(spies, spied):
    """Stand in for each SPIED_CALLS entry: it records itself in spies and raises. Each original goes in spied."""
    def refuse(kind):
        def fn(*args, **kwargs):
            spies.append((kind, repr(args)[:120]))
            raise PermissionError("%s refused in this check" % kind)
        return fn
    for owner, name, kind in SPIED_CALLS:
        spied.append((owner, name, getattr(owner, name)))
        setattr(owner, name, refuse(kind))


def unspy_calls(spied):
    """Put back each original that spy_calls stood in for."""
    for owner, name, real in spied:
        setattr(owner, name, real)


def cid():
    """A tool_use id no other call in the fixture has."""
    return "toolu_ci%03d" % next(CALL_IDS)


def ready(number=CI_PR, command=None):
    """A Bash call of `gh pr ready <number>`, or of command when given."""
    return call(cid(), command or "gh pr ready %s" % number, desc="Mark the PR ready")


OWN_HEAD = "feat-own"  # the head branch of a PR a case opens
OWN_SHA = "9f3c2a1b7d4e5f60a1b2c3d4e5f60718293a4b5c"  # that PR's head sha; no PR number is a token of it
UNTIED_SHA = "5b1d0c9e2a7f4836b0c1d2e3f4a5b6c7d8e9f0a1"  # a sha no call or result ties to that PR
RUN_ID = "9001"  # a workflow run id; no PR number is a token of it
MCP_CREATE = "mcp__github__create_pull_request"
OPENED_URL = "https://github.com/%s/%s/pull/%s" % (CI_OWNER, CI_REPO, CI_PR)
PENDING_LINE = "lint\tpending\t0\thttps://github.com/%s/%s/actions/runs/%s/job/7001" % (CI_OWNER, CI_REPO, RUN_ID)
PASS_LINE = "lint\tpass\t2m3s\thttps://github.com/%s/%s/actions/runs/%s/job/7001" % (CI_OWNER, CI_REPO, RUN_ID)


def opened(route, number=CI_PR, head=None, ok=True, draft=True, command=None, out=None, repo=CI_REPO, check_in=True, owner=CI_OWNER):
    """The call that opens a PR this session created, with its result. route 'gh' is a Bash `gh pr create`, whose
    stdout names the PR's URL. route 'mcp' is the GitHub create_pull_request, whose result is the PR object: its number,
    html_url, draft and head ref. ok False is a failed gh create, gh 2.105.0's text when the branch's PR already exists:
    the message on one line, then that PR's URL on a line of its own. No PR is opened. out, when given, is the stdout of the call (a chained command prints more). repo is
    the repo the PR is in, CI_REPO when left out. check_in: a successful create is followed by one check-in, so the
    wait a draft create opens is covered and a case reads only what it tests. check_in False leaves the create alone."""
    url = "https://github.com/%s/%s/pull/%s" % (owner, repo, number)
    after = [checkin(SEND_LATER)] if check_in else []
    if route == "mcp":
        inp = {"owner": CI_OWNER, "repo": repo, "title": "Lane", "base": "main", "draft": draft}
        if head:
            inp["head"] = head
        rec = tool_call(MCP_CREATE, inp)
        body = json.dumps({"number": int(number), "html_url": url, "draft": draft, "head": {"ref": head}})
        return [rec, tool_result(rec["message"]["content"][0]["id"], body)] + after
    cmd = command or 'gh pr create%s%s --title "Lane" --body "x"' % (" --draft" if draft else "",
                                                                    " --head " + head if head else "")
    rec = call(cid(), cmd, desc="Open the PR")
    call_id = rec["message"]["content"][0]["id"]
    if not ok:
        text = 'Exit code 1\na pull request for branch "%s" into branch "main" already exists:\n%s' % (head or OWN_HEAD, url)
        return [rec, tool_result(call_id, text, is_error=True, tool_use_result="Error: " + text)]
    return [rec, bash_result(call_id, out if out is not None else url + "\n")] + after


def status_read(form, target, state, tie=None, command=None):
    """A read of a PR's running status, or of its completed status, as a call and its result. form 'checks' is
    `gh pr checks <target>` (an empty target is the bare call). A pending read is an error result, since gh exits 8
    while checks run (CI106 fixes the shape of a non-zero exit). form 'check_runs' is
    `gh api .../commits/<target>/check-runs`. form 'run_view' is `gh run view <target>`; with tie (head branch, head
    sha) it is --json, and its output names both. state is 'pending' or 'pass' for checks, and 'in_progress',
    'queued' or 'completed' for the other two. command, when given, is the call's text."""
    if form == "checks":
        rec = call(cid(), command or ("gh pr checks " + target).rstrip(), desc="Read the checks")
        call_id = rec["message"]["content"][0]["id"]
        if state == "pending":
            text = "Exit code 8\n" + PENDING_LINE
            return [rec, tool_result(call_id, text, is_error=True, tool_use_result="Error: " + text)]
        return [rec, bash_result(call_id, PASS_LINE + "\n")]
    if form == "check_runs":
        rec = call(cid(), command or "gh api repos/%s/%s/commits/%s/check-runs" % (CI_OWNER, CI_REPO, target),
                   desc="Read the check runs")
        done = state == "completed"
        body = json.dumps({"total_count": 1, "check_runs": [{"id": 7001, "name": "lint",
                                                            "status": "completed" if done else state,
                                                            "conclusion": "success" if done else None}]})
        return [rec, bash_result(rec["message"]["content"][0]["id"], body)]
    if form == "run_view":
        if tie:
            cmd = command or "gh run view %s --json headBranch,headSha,status" % target
            body = json.dumps({"databaseId": int(RUN_ID), "headBranch": tie[0], "headSha": tie[1], "status": state})
        else:
            cmd = command or "gh run view %s" % target
            body = "Run %s (lint)\nstatus: %s\n" % (RUN_ID, state)
        rec = call(cid(), cmd, desc="Read the run")
        return [rec, bash_result(rec["message"]["content"][0]["id"], body)]
    raise ValueError("no status read form %r" % form)


def quoted(command, text):
    """A Bash call whose command holds text that is no call (quoted, in a heredoc body, or after a comment), and its
    result text."""
    rec = call(cid(), command, desc="note")
    return [rec, bash_result(rec["message"]["content"][0]["id"], text)]


OLD_SHA = "8e2d1c0b9a8f7e6d5c4b3a2f1e0d9c8b7a6f5e4d"  # the branch head before a push in these cases


def checked_out(branch):
    """A `git switch -c <branch>` call and its result: the branch the transcript shows checked out in this folder."""
    rec = call(cid(), "git switch -c %s" % branch, desc="Switch to the lane branch")
    return [rec, bash_result(rec["message"]["content"][0]["id"], "Switched to a new branch '%s'\n" % branch)]


def head_read(number, sha):
    """A `gh pr view <number> --json headRefOid` call and its result, which names the PR's head sha."""
    rec = call(cid(), "gh pr view %s --json headRefOid" % number, desc="Read the PR head")
    return [rec, bash_result(rec["message"]["content"][0]["id"], json.dumps({"headRefOid": sha}))]


def rev_parse(branch, sha):
    """A `git rev-parse origin/<branch>` call and its result: the sha the remote branch names."""
    rec = call(cid(), "git rev-parse origin/%s" % branch, desc="Read the branch head")
    return [rec, bash_result(rec["message"]["content"][0]["id"], sha + "\n")]


def pushed(branch, old, new, repo=None):
    """A `git push origin <branch>` call and its result in git's form, old..new branch -> branch, with the shortened
    shas git prints (seven characters). repo, owner/name, adds the `To` line git prints above the ref; left None, the
    output names no repository."""
    rec = call(cid(), "git push origin %s" % branch, desc="Push the lane branch")
    to = "To https://github.com/%s.git\n" % repo if repo else ""
    text = to + "   %s..%s  %s -> %s\n" % (old[:7], new[:7], branch, branch)
    return [rec, bash_result(rec["message"]["content"][0]["id"], text)]


def pushed_rejected(branch):
    """A `git push origin <branch>` call and its result when the remote refuses it: git prints a `! [rejected]` line
    with no old..new range, and no commit reaches the branch."""
    rec = call(cid(), "git push origin %s" % branch, desc="Push the lane branch")
    text = " ! [rejected]        %s -> %s (non-fast-forward)\nerror: failed to push some refs\n" % (branch, branch)
    return [rec, bash_result(rec["message"]["content"][0]["id"], text)]


def tool_call(name, inp):
    """An assistant call of any tool, with its input."""
    return {"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": cid(), "name": name, "input": inp}]}}


def mcp_pr(name, number=CI_PR, **fields):
    """A GitHub MCP call that names one PR. The fields add draft, or leave it out for an absent draft."""
    return tool_call(name, dict({"owner": CI_OWNER, "repo": CI_REPO, "pullNumber": int(number)}, **fields))


def checkin(name):
    """A later call of one of the tools that set a check-in."""
    return tool_call(name, {"message": "CI check on PR %s" % CI_PR})


RET_A = "5c1e0a11"  # the id a CronCreate check-in returns in these cases
RET_SHARED = "5c1e0a41"  # the id of a check-in that a parked wait and the open wait both hold (CI251)
FIRED_AHEAD, UNFIRED_AHEAD = -60, 600  # seconds from NOW: a check-in's fire time, before or after the Stop


def checkin_answered(name, is_error, returned=None, fires_in=UNFIRED_AHEAD, pr=CI_PR, text=None, recurring=False):
    """A check-in call and its result, in file order. An error result carries its text as toolUseResult, as a
    failed call does in a transcript. A CronCreate with returned takes the measured form: its input, and a result
    text with no CI_KEYS word, so only toolUseResult carries the id and nextFireAt (epoch ms, fires_in s from NOW).
    text, when given, is the check-in's prompt in place of "CI check on PR <pr>" (CI126). recurring is the
    CronCreate's recurring field, in its input and its result."""
    if name == "CronCreate" and returned is not None:
        call_rec = tool_call(name, {"cron": "14 22 24 11 *", "recurring": recurring,
                                    "prompt": text or "CI check on PR %s" % pr})
        call_id = call_rec["message"]["content"][0]["id"]
        text = ("Scheduled one-shot task %s (14 22 24 11 *). Session-only (not written to disk, dies when Claude "
                "exits). It will fire once then auto-delete." % returned)
        fields = {"id": returned, "humanSchedule": "14 22 24 11 *", "recurring": recurring, "durable": False,
                  "nextFireAt": (NOW + fires_in) * 1000}
        return [call_rec, tool_result(call_id, text, tool_use_result=fields)]
    call_rec = checkin(name)
    call_id = call_rec["message"]["content"][0]["id"]
    text = "send_later failed: no session" if is_error else "scheduled"
    return [call_rec, tool_result(call_id, text, is_error=is_error, tool_use_result=text)]


def merge_bin(number=CI_PR, cmd="bin/merge", confirm=True, background=False):
    """A Bash call of the merge tool: cmd (bin/merge, or the bare merge command) with the PR number, and
    --confirm when confirm is true. background runs it with run_in_background."""
    words = [cmd, str(number)] + (["--confirm"] if confirm else [])
    return call(cid(), " ".join(words), background=background, desc="Merge the PR")


def shell(command):
    """A Bash call of command, with no result."""
    return call(cid(), command)


def queued(text):
    """A verdict as a queued_command attachment record, the other form a notice takes."""
    return {"type": "attachment", "attachment": {"type": "queued_command", "prompt": text}}


def text_blocks(text):
    """A user message whose content is a list of text blocks."""
    return {"type": "user", "message": {"role": "user", "content": [{"type": "text", "text": text}]}}


def ci_run(source, stop_hook_active=False, base=None, path_first=None, remote=True):
    """Run the Stop check on a transcript, given as a list of records or as a path. Return (problems, stdout).
    path_first, when given, is a folder put first on PATH (gh_open_path, for a case whose check may read PR state).
    remote is True by default: the run is a cloud session (CLAUDE_CODE_REMOTE "true"). A cloud session keeps the
    demand a watched call opens (gh pr ready, a draft create, a push of a draft's branch), and a local or desktop
    session does not, since the CI watcher covers that wait (decision ci-wait-reads-run-status). So the cases here
    keep the bodies they had, and their blocks read as before. A case about a local or desktop session passes
    remote=False."""
    path = source if isinstance(source, str) else transcript(source)
    rc, out, err = run_stop(path, base, stop_hook_active=stop_hook_active, path_first=path_first, remote=remote)
    return expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}"), out


def block_reason(out, problems):
    """The reason of the one JSON line a block prints. None, with a problem added, when the output is not
    one block line."""
    lines = out.strip().splitlines()
    if len(lines) != 1:
        problems.append(f"stop output is not one line: {out[:200]!r}")
        return None
    try:
        body = json.loads(lines[0])
    except ValueError:
        problems.append(f"stop output is not JSON: {out[:200]!r}")
        return None
    if not isinstance(body, dict) or body.get("decision") != "block" or not isinstance(body.get("reason"), str):
        problems.append(f"stop output is not a block with a reason: {out[:200]!r}")
        return None
    return body["reason"]


def expect_block(source, pr=CI_PR, not_named=(), base=None, stop_hook_active=False, remote=True):
    """The check prints one block that tells the session to set a send_later check-in and names pr. pr None: the
    wait names no PR number, so the reason is not checked for one. No number in not_named appears in the reason."""
    problems, out = ci_run(source, stop_hook_active, base, remote=remote)
    return problems + block_problems(out, pr, not_named)


def block_problems(out, pr=CI_PR, not_named=(), must_name="send_later"):
    """The problems with out as the CI check's one block line (see expect_block). It also serves the in-process
    cases, which read out without a subprocess. must_name is the check-in tool the reason must name, or a tuple of
    alternatives: send_later for an ordinary block, CronCreate or ScheduleWakeup for a cloud desktop timer block
    (desktop_remedy_problems)."""
    if out.strip() == "":
        return ["no CI block printed, want one%s" % ("" if pr is None else f" naming PR {pr}")]
    problems = []
    reason = block_reason(out, problems)
    if reason is None:
        return problems
    names = (must_name,) if isinstance(must_name, str) else tuple(must_name)
    problems += expect(any(name in reason for name in names),
                       f"block reason does not say to set a {' or '.join(names)} check-in: {reason!r}")
    if pr is not None:
        problems += expect(re.search(r"\b%s\b" % pr, reason) is not None,
                           f"block reason does not name PR {pr}: {reason!r}")
    for other in not_named:
        problems += expect(re.search(r"\b%s\b" % other, reason) is None,
                           f"block reason names PR {other}, which has a closed wait: {reason!r}")
    return problems


def expect_silent(source, stop_hook_active=False, base=None, path_first=None, remote=True):
    """The check prints nothing."""
    problems, out = ci_run(source, stop_hook_active, base, path_first, remote=remote)
    return problems + expect(out.strip() == "", f"the CI check printed where it should be silent: {out[:200]!r}")


def silent_with_control(source, control, stop_hook_active=False, pr=CI_PR):
    """source prints nothing about the CI wait. control, the same session with the closer left out or a ready
    call added, must block, and name pr. The control shows the check is live, so a mode that is absent or silent
    everywhere fails here too."""
    return expect_silent(source, stop_hook_active) + ["control: " + p for p in expect_block(control, pr=pr)]


@case
def CI01_no_ready_call_prints_nothing():
    """CI01. no ready call: plain Bash calls open no wait. Control: the same session with a ready call blocks"""
    c = cid()
    items = [prompt("check the tree"), call(c, "git status", desc="status"), bash_result(c, "clean")]
    return silent_with_control(items, items + [ready()])


@case
def CI02_ready_without_checkin_blocks_and_names_the_pr():
    """CI02. a ready call with no check-in after it blocks, and the reason names the PR"""
    return expect_block([prompt("merge when green"), ready()])


@case
def CI03_ready_then_send_later_passes():
    """CI03. ready, then a send_later check-in: passes. Control: ready with no check-in blocks"""
    return silent_with_control([ready(), checkin(SEND_LATER)], [ready()])


@case
def CI04_ready_then_create_trigger_passes():
    """CI04. ready, then a create_trigger check-in on the claude-code-remote server: passes. Control: ready with no
    check-in blocks. Second part: ready, then Neon's create_trigger (another server's tool of the same short name) is
    no check-in, so the Stop still blocks. Third part: an update_trigger that moves a check-in to a future run_once_at
    is one, for a CI wait and for a long agent. One that only renames, disables, sets a past time or fails is none"""
    problems = silent_with_control([ready(), checkin(CREATE_TRIGGER)], [ready()])
    problems += ["Neon create_trigger counted as a check-in: " + p
                 for p in expect_block([ready(), checkin(NEON_CREATE_TRIGGER)])]

    def updated(fields, is_error=False):
        rec = tool_call(UPDATE_TRIGGER, dict({"trigger_id": "trig_01"}, **fields))
        text = "update_trigger failed" if is_error else "updated"
        result = tool_result(rec["message"]["content"][0]["id"], text, is_error=is_error, tool_use_result=text)
        return [ready()] + stamped([rec, result], 60)

    later = at_text(60, 10)
    problems += ["a moved check-in did not count: " + p for p in expect_silent(updated({"run_once_at": later}))]
    for label, items in (("a rename only", updated({"name": "CI check on PR %s" % CI_PR})),
                         ("a disable", updated({"enabled": False, "run_once_at": later})),
                         ("a time before the call", updated({"run_once_at": at_text(60, -30)})),
                         ("an update whose result is an error", updated({"run_once_at": later}, is_error=True))):
        problems += ["%s counted as a check-in: " % label + p for p in expect_block(items)]

    def agent_stop(n, fields):
        aid = agent_id(n)
        folder = new_dir()
        launch, spec = background_agent(folder, aid, agent_step("u1"), 10)
        records = stamped(launch, 1860) + agent_checkin(30, aid, tool=UPDATE_TRIGGER, fields=dict({"trigger_id": "trig_01"}, **fields))
        return aid, run_stop(transcript(records, agents=[spec], folder=folder))[1]

    aid, out = agent_stop(327, {"run_once_at": at_text(30, 29)})
    problems += expect('"decision"' not in out, f"a check-in moved to 29 minutes ahead left the agent's block: {out[:200]!r}")
    for n, label, fields in ((328, "a rename only", {"name": "agent check"}), (329, "a move 180 minutes ahead", {"run_once_at": at_text(30, 180)})):
        aid, out = agent_stop(n, fields)
        problems += expect(aid in block_text(out), f"{label} cleared the block of agent {aid}: {out[:200]!r}")
    return problems


@case
def CI05_ready_then_croncreate_passes():
    """CI05. ready, then a CronCreate check-in: passes. Control: ready with no check-in blocks"""
    return silent_with_control([ready(), checkin(CHECKIN_TOOLS[2])], [ready()])


@case
def CI06_ready_then_schedulewakeup_passes():
    """CI06. ready, then a ScheduleWakeup check-in: passes. Control: ready with no check-in blocks"""
    return silent_with_control([ready(), checkin(CHECKIN_TOOLS[3])], [ready()])


@case
def CI07_ready_then_green_verdict_passes():
    """CI07. ready, then a user message with a green verdict line: passes. Control: ready with no verdict blocks"""
    return silent_with_control([ready(), prompt(GREEN)], [ready()])


@case
def CI08_ready_then_red_verdict_without_checkin_blocks():
    """CI08. ready, then a red verdict and no check-in: the red verdict re-opens the wait, so it blocks"""
    return expect_block([ready(), prompt(RED)])


@case
def CI09_red_verdict_then_checkin_passes():
    """CI09. ready, a red verdict, then a send_later check-in: passes. Control: the red verdict alone blocks"""
    return silent_with_control([ready(), prompt(RED), checkin(SEND_LATER)], [ready(), prompt(RED)])


@case
def CI10_second_red_after_a_checkin_blocks():
    """CI10. a second red verdict after the check-in re-opens the wait again, so it blocks. Control: the first
    red and its check-in pass"""
    items = [ready(), prompt(RED), checkin(SEND_LATER), prompt(RED)]
    return expect_block(items) + ["control: " + p for p in expect_silent(items[:3])]


@case
def CI11_checkin_before_the_ready_call_does_not_count():
    """CI11. a check-in made before the newest ready call does not cover it, so it blocks. Control: the same
    two calls in the other order pass"""
    return expect_block([checkin(SEND_LATER), ready()]) + [
        "control: " + p for p in expect_silent([ready(), checkin(SEND_LATER)])]


@case
def CI12_checkin_for_an_older_ready_does_not_cover_a_newer_one():
    """CI12. a check-in after an older ready call does not cover the newest one: it blocks, and the reason names
    the newest PR only. Control: a check-in after the newest ready call passes"""
    items = [ready(CI_OTHER_PR), checkin(SEND_LATER), ready(CI_PR)]
    return expect_block(items, not_named=[CI_OTHER_PR]) + [
        "control: " + p for p in expect_silent(items + [checkin(SEND_LATER)])]


@case
def CI13_green_verdict_closes_an_older_ready_only():
    """CI13. a green verdict closes the older wait, and the newest ready call is still open: it blocks, and the
    reason names the newest PR only. Control: the newest wait closed by its own green verdict passes"""
    items = [ready(CI_OTHER_PR), prompt(GREEN), ready(CI_PR)]
    return expect_block(items, not_named=[CI_OTHER_PR]) + [
        "control: " + p for p in expect_silent(items + [prompt(GREEN)])]


@case
def CI14_cancelled_verdict_closes_the_wait():
    """CI14. ready, then a cancelled verdict: passes. Control: ready with no verdict blocks"""
    return silent_with_control([ready(), prompt(CANCELLED)], [ready()])


@case
def CI15_unknown_verdict_leaves_the_wait_open():
    """CI15. ready, then a CI unknown verdict (still running): nothing wakes the session, so the wait stays open
    and blocks, and the reason names the PR. Control: ready, then a green verdict, passes"""
    return ["unknown verdict: " + p for p in expect_block([ready(), prompt(UNKNOWN)])] + [
        "control: " + p for p in expect_silent([ready(), prompt(GREEN)])]


@case
def CI16_verdict_before_the_ready_call_does_not_close_it():
    """CI16. a verdict made before the ready call closes nothing, so it blocks. Control: the verdict after the
    ready call passes"""
    return expect_block([prompt(GREEN), ready()]) + [
        "control: " + p for p in expect_silent([ready(), prompt(GREEN)])]


@case
def CI17_verdict_in_a_queued_command_closes_the_wait():
    """CI17. ready, then a verdict that arrives as a queued_command attachment: passes. Control: ready with no
    verdict blocks"""
    return silent_with_control([ready(), queued(GREEN)], [ready()])


@case
def CI18_verdict_in_a_text_block_list_closes_the_wait():
    """CI18. ready, then a user message whose content is a list of text blocks holding a verdict: passes.
    Control: ready with no verdict blocks"""
    return silent_with_control([ready(), text_blocks(GREEN)], [ready()])


@case
def CI19_verdict_on_its_own_line_in_a_longer_message_closes_the_wait():
    """CI19. ready, then a user message that holds a verdict on its own line: passes. Control: ready with no
    verdict blocks"""
    return silent_with_control([ready(), prompt("CI wake for the PR:\n%s\nsee the run" % GREEN)], [ready()])


@case
def CI20_assistant_text_quoting_a_verdict_closes_nothing():
    """CI20. the assistant quotes a green verdict line in its own text, so it blocks: only a user or queued
    message closes the wait. Control: the same line as a user message passes"""
    return expect_block([ready(), assistant_text(GREEN)]) + [
        "control: " + p for p in expect_silent([ready(), prompt(GREEN)])]


@case
def CI21_tool_result_printing_a_verdict_closes_nothing():
    """CI21. a Bash result that prints a verdict line closes nothing, so it blocks. Control: the same line as a
    user message passes"""
    c = cid()
    items = [ready(), call(c, "cat wake.log", desc="read the log"), bash_result(c, GREEN)]
    return expect_block(items) + ["control: " + p for p in expect_silent([ready(), prompt(GREEN)])]


def closer_pair(own, other, label):
    """A merge or close that names the waited PR closes the wait, so the check is silent. The same call naming
    another PR closes nothing, so it blocks, and the reason names only the waited PR. label names the form in
    each problem."""
    return (["%s of the waited PR: %s" % (label, p) for p in expect_silent([ready(), own])]
            + ["%s of another PR: %s" % (label, p)
               for p in expect_block([ready(), other], not_named=[CI_OTHER_PR])])


@case
def CI22_mcp_merge_closes_the_wait_only_for_its_own_pr():
    """CI22. a GitHub MCP merge_pull_request closes the wait only when it names the waited PR. Another PR's merge
    blocks, and the reason names only the waited PR. Control: the merge of the waited PR passes"""
    return closer_pair(mcp_pr(MCP_MERGE), mcp_pr(MCP_MERGE, CI_OTHER_PR), "GitHub MCP merge")


@case
def CI23_bin_merge_closes_the_wait_only_for_its_own_pr():
    """CI23. bin/merge closes the wait only when it names the waited PR. Another PR's merge blocks, and the reason
    names only the waited PR. Control: bin/merge of the waited PR passes"""
    return closer_pair(merge_bin(), merge_bin(CI_OTHER_PR), "bin/merge")


@case
def CI24_fresh_ready_after_red_then_green_passes():
    """CI24. ready, a red verdict, a fresh ready call, then a green verdict: passes. Control: the fresh ready
    call with no verdict blocks"""
    return silent_with_control([ready(), prompt(RED), ready(), prompt(GREEN)], [ready(), prompt(RED), ready()])


@case
def CI25_mcp_ready_draft_false_blocks():
    """CI25. a GitHub MCP update_pull_request with draft false is a ready call, so it blocks and names the PR"""
    return expect_block([mcp_pr(MCP_READY, draft=False)])


@case
def CI26_mcp_ready_draft_true_starts_no_wait():
    """CI26. an MCP update_pull_request with draft true starts no wait. Control: draft false blocks"""
    return silent_with_control([mcp_pr(MCP_READY, draft=True)], [mcp_pr(MCP_READY, draft=False)])


@case
def CI27_mcp_ready_draft_absent_starts_no_wait():
    """CI27. an MCP update_pull_request with no draft key starts no wait. Control: draft false blocks"""
    return silent_with_control([mcp_pr(MCP_READY)], [mcp_pr(MCP_READY, draft=False)])


@case
def CI28_mcp_ready_then_checkin_passes():
    """CI28. an MCP ready call, then a send_later check-in: passes. Control: the MCP ready call alone blocks"""
    return silent_with_control([mcp_pr(MCP_READY, draft=False), checkin(SEND_LATER)],
                               [mcp_pr(MCP_READY, draft=False)])


@case
def CI29_powershell_ready_blocks():
    """CI29. a PowerShell call of gh pr ready is a ready call, so it blocks and names the PR"""
    return expect_block([tool_call("PowerShell", {"command": "gh pr ready %s" % CI_PR,
                                                  "description": "Mark the PR ready"})])


@case
def CI30_ready_with_undo_starts_no_wait():
    """CI30. gh pr ready --undo turns a PR back to draft, so it starts no wait. Control: the plain ready call blocks"""
    return silent_with_control([ready(command="gh pr ready %s --undo" % CI_PR)], [ready()])


@case
def CI31_ready_in_double_quotes_is_not_a_ready_call():
    """CI31. gh pr ready inside double quotes is text, so it starts no wait. Control: the plain ready call blocks"""
    return silent_with_control([ready(command='echo "gh pr ready %s"' % CI_PR)], [ready()])


@case
def CI32_ready_in_single_quotes_is_not_a_ready_call():
    """CI32. gh pr ready inside single quotes is text, so it starts no wait. Control: the plain ready call blocks"""
    return silent_with_control([ready(command="echo 'gh pr ready %s'" % CI_PR)], [ready()])


@case
def CI33_ready_in_a_heredoc_body_is_not_a_ready_call():
    """CI33. gh pr ready in a heredoc body is text, so it starts no wait. Control: the plain ready call blocks"""
    return silent_with_control([ready(command="cat > notes.md <<'EOF'\ngh pr ready %s\nEOF" % CI_PR)], [ready()])


@case
def CI34_ready_after_a_hash_comment_is_not_a_ready_call():
    """CI34. gh pr ready after a # comment is a comment, so it starts no wait. Control: the plain ready call blocks"""
    return silent_with_control([ready(command="ls -la  # gh pr ready %s" % CI_PR)], [ready()])


@case
def CI35_ready_in_multi_line_quoted_text_is_not_a_ready_call():
    """CI35. gh pr ready on a middle line of a quoted string is text, so it starts no wait. Control: the plain
    ready call blocks"""
    return silent_with_control([ready(command='echo "first line\ngh pr ready %s\nlast line"' % CI_PR)], [ready()])


@case
def CI36_ready_in_assistant_prose_is_not_a_ready_call():
    """CI36. the assistant names gh pr ready in its text, not as a call, so it starts no wait. Control: the same
    session with a ready call blocks"""
    return silent_with_control([assistant_text("Next I will run gh pr ready %s." % CI_PR)], [ready()])


@case
def CI37_hash_inside_quotes_does_not_hide_a_ready_call():
    """CI37. a # inside quotes does not hide a real ready call after it: blocks"""
    return expect_block([ready(command='echo "# not a comment" && gh pr ready %s' % CI_PR)])


@case
def CI38_lone_apostrophe_does_not_hide_a_ready_call():
    """CI38. a lone apostrophe in an earlier word does not hide a real ready call after it: blocks"""
    return expect_block([ready(command="echo don't; gh pr ready %s" % CI_PR)])


@case
def CI39_ready_after_git_push_in_one_command_blocks():
    """CI39. a ready call chained after git push in one command is a real ready call: blocks"""
    return expect_block([ready(command="git push origin HEAD && gh pr ready %s" % CI_PR)])


@case
def CI40_stop_hook_active_prints_nothing_for_an_open_wait():
    """CI40. stop_hook_active true: the open wait prints nothing. Control: the same session with the flag false
    blocks"""
    items = [ready()]
    return silent_with_control(items, items, stop_hook_active=True)


@case
def CI41_missing_transcript_prints_nothing():
    """CI41. a transcript path with no file prints nothing. Control: a readable transcript with an open wait
    blocks"""
    return silent_with_control(os.path.join(new_dir(), "session.jsonl"), [ready()])


@case
def CI42_garbage_transcript_prints_nothing():
    """CI42. a transcript of garbage bytes and a truncated record prints nothing. Control: a readable transcript
    with an open wait blocks"""
    garbage = [b"\x00\xff not a record\n", b"{{{\n", b'{"type": "assistant", "message": ']
    return silent_with_control(garbage, [ready()])


@case
def CI43_empty_transcript_prints_nothing():
    """CI43. an empty transcript file prints nothing. Control: a readable transcript with an open wait blocks"""
    return silent_with_control([], [ready()])


@case
def CI44_transcript_path_that_is_a_folder_prints_nothing():
    """CI44. a transcript path that names a folder is unreadable, so it prints nothing. Control: a readable
    transcript with an open wait blocks"""
    return silent_with_control(new_dir(), [ready()])


@case
def CI45_full_size_session_blocks_and_names_only_the_newest():
    """CI45. full size: 2000 text records, then 30 PRs each closed by a green verdict, then one open ready call.
    It blocks and names only the open PR. Control: the same session without the open ready call is silent"""
    items = [prompt("start")] + [assistant_text("step %d" % n) for n in range(2000)]
    for i in range(30):
        items += [ready(str(1000 + i)), prompt(GREEN)]
    items.append(ready())
    closed = [str(1000 + i) for i in range(30)]
    return expect_block(items, not_named=closed) + ["control: " + p for p in expect_silent(items[:-1])]


@case
def CI46_open_wait_and_quiet_job_print_one_block_line():
    """CI46. an open wait and a quiet background job: one line is printed, the block, and it names the PR.
    Control: the quiet job alone is listed, so both results apply"""
    base = new_dir()
    output_file(base, "bci600", 600)
    problems = expect_block(moved("bci600") + [ready()], base=base)
    rc, out, err = run_stop(transcript(moved("bci600")), base, remote=True)
    ctl = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    ctl += listed_once(system_message(out, ctl), "bci600")
    return problems + ["control: " + p for p in ctl]


@case
def CI47_closed_wait_and_quiet_job_print_the_system_message_only():
    """CI47. a closed wait and a quiet background job: the systemMessage lists the job, and no block is printed.
    This is the green control for CI46"""
    base = new_dir()
    output_file(base, "bci601", 600)
    rc, out, err = run_stop(transcript(moved("bci601") + [ready(), prompt(GREEN)]), base, remote=True)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += listed_once(msg, "bci601")
    problems += expect("decision" not in out, f"a closed wait printed a block: {out[:200]!r}")
    return problems


def start_job(command, path):
    """Start `command` in the background, as the harness does: its stdout is the job's output file. The job
    has its own process group, so a case can end every process under it. The command may use `{sync}`, the
    fd it writes one byte to once it is busy. Return (process, read end of the sync pipe)."""
    r, w = os.pipe()
    with open(path, "ab") as out:
        proc = subprocess.Popen(["sh", "-c", command.format(sync=w)], stdin=subprocess.DEVNULL, stdout=out,
                                stderr=subprocess.STDOUT, start_new_session=True, pass_fds=(w,))
    os.close(w)
    return proc, r


def end_job(proc, r):
    """Kill the job's process group, and close the read end of its sync pipe."""
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except OSError:
        pass
    proc.wait()
    os.close(r)


def stub_tool(folder, name, body, log):
    """An executable sh stub `name` in folder. Before its body it appends its name to log, so a case can
    tell the stub was reached. run_stop(path_first=folder) puts folder first on PATH."""
    path = os.path.join(folder, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write("#!/bin/sh\necho %s >> %s\n%s\n" % (name, shlex.quote(log), body))
    os.chmod(path, 0o755)
    return path


def stub_calls(log):
    """The names of the stubs that ran, in the order they were reached. [] when none ran."""
    try:
        with open(log, encoding="utf-8") as f:
            return f.read().split()
    except OSError:
        return []


def stop_under_hook_timeout(elapsed):
    """Problems when a Stop run took elapsed seconds, over the Stop row's timeout in settings.json, or over the app's
    command-hook limit when the row sets none (decision hang-stop). The cases time each run with time.monotonic:
    a time bound is the property under test."""
    rows = stop_watch_rows()
    if len(rows) != 1:
        return [f"{len(rows)} Stop rows run stall_watch.py --stop, want 1"]
    hook = float(rows[0]["timeout"]) if "timeout" in rows[0] else float(limits.limit(limits.COMMAND_HOOK_ROW))
    return expect(elapsed < hook, f"Stop took {elapsed:.1f} s, over the {hook:g} s hook timeout")


@case
def busy_job_with_no_output_is_not_listed():
    """S21a. a background `| tail -1` job whose child spins a CPU, with no output and its output file quiet 600 s:
    not listed, since its CPU time is life. A job that only sleeps, quiet 600 s, is listed (control)"""
    if os.name != "posix" or not shutil.which("sh"):
        raise Skip("needs sh and process groups, which this host lacks")
    base = new_dir()
    busy_path = output_file(base, "bmcpu600", 600)
    sleep_path = output_file(base, "bmsleep600", 600)
    busy_cmd = "while :; do :; done | tail -1"
    sleep_cmd = "sleep 60 | tail -1"
    busy, busy_r = start_job("echo x >&{sync}; " + busy_cmd, busy_path)
    sleeper, sleep_r = start_job(sleep_cmd, sleep_path)
    try:
        if os.read(busy_r, 1) != b"x":  # the child is spinning now, so the Stop check runs while it is busy
            return ["the busy job did not start its spin"]
        recs = log_job("bmcpu600", busy_cmd) + log_job("bmsleep600", sleep_cmd)
        rc, out, err = run_stop(transcript(recs), base)
        problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
        msg = system_message(out, problems)
        problems += expect("bmcpu600" not in msg, f"a job whose child spins a CPU is listed as quiet: {msg!r}")
        problems += listed_once(msg, "bmsleep600")
        return problems
    finally:
        end_job(busy, busy_r)
        end_job(sleeper, sleep_r)


@case
def unresolved_log_is_named_as_not_watched():
    """S21b. `cd "$REPO" && make > build.log`, with build.log grown 10 s ago: its directory is unknown, so the Stop
    check does not watch the log, as the watcher does (27e in test_stall_watch.py). The job is still listed, and
    its row says the log is not watched. A plain quiet job is listed (control)"""
    base, d = new_dir(), new_dir()
    output_file(base, "bmenv600", 600)
    output_file(base, "bmplain600", 600)
    log_at(os.path.join(d, "build.log"), 10)
    recs = log_job("bmenv600", 'cd "$REPO" && make > build.log', cwd=d) + moved("bmplain600")
    rc, out, err = run_stop(transcript(recs), base)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    problems += listed_once(msg, "bmplain600")
    problems += listed_once(msg, "bmenv600")
    problems += expect(any("not watched" in line and "build.log" in line for line in msg.splitlines()),
                       f"the job's log build.log is not named as not watched: {msg!r}")
    return problems


def reads_only_the_transcript(records, remote=True, silent=False):
    """The problems with the CI check's cost on a transcript of records: it blocks (or, with silent, prints nothing),
    starts no process but the one PR state read of a block (pr_state, which answers open here; none when silent),
    opens no network, writes no file, and reads no file but the transcript. Scope first: the
    transcript was opened, and the check ran, so the calls counted below come from the check. remote as in ci_run (a
    cloud session by default)."""
    folder = new_dir()
    path = transcript(records, folder=folder)
    spies, reads = [], []

    def still_open(repo, number, *rest):
        reads.append(str(number))
        return "open"

    rc, out, stats, opens = stop_in_process(path, spies, patch={"pr_state": still_open}, remote=remote)
    want = [] if silent else [CI_PR]
    problems = expect(reads == want, f"the PR state was read {reads!r}, want {want!r}")
    problems += expect(any(os.path.basename(p) == "session.jsonl" for p in opens),
                      f"scope: stop() did not open the session transcript: opens {opens}")
    problems += expect(rc == 0, f"exit {rc}, want 0")
    if silent:
        problems += expect(out.strip() == "", f"the CI check printed where it should be silent: {out[:200]!r}")
    elif out.strip() == "":
        problems.append("no CI block printed, so the cost is not measured on the check")
    else:
        block_reason(out, problems)
    problems += expect(spies == [], f"the CI check made calls it must not make: {spies}")
    stray = [p for p in opens if p.startswith(folder) and os.path.basename(p) != "session.jsonl"]
    problems += expect(stray == [], f"the CI check read files other than the transcript: {stray}")
    return problems


@case
def CI48_check_reads_only_the_transcript():
    """CI48. cost: the CI check starts no process but one PR state read, opens no network and writes no file, and it
    reads no file but the transcript. Scope first: the transcript was opened, and the check blocked, so the calls counted below
    come from the check"""
    return reads_only_the_transcript([prompt("merge when green"), ready()])


@case
def stalled_lsof_does_not_hang_stop():
    """S21c. a lsof that stays silent past the silence window (cut to 2 s; the stub sleeps 15 s) is stopped: the stub
    never gets to its end, a quiet job is still listed once, the stub was reached, and the Stop ends inside the
    hook timeout"""
    if os.name != "posix" or not shutil.which("sh"):
        raise Skip("needs sh for the lsof stub, which this host lacks")
    base, bindir = new_dir(), new_dir()
    log = os.path.join(bindir, "calls.log")
    output_file(base, "bstalllsof600", 600)
    stub_tool(bindir, "lsof", "sleep 15 && echo lsof-finished >> %s" % shlex.quote(log), log)
    recs = moved("bstalllsof600")
    start = time.monotonic()
    rc, out, err = run_stop(transcript(recs), base, path_first=bindir, window=2)
    elapsed = time.monotonic() - start
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    calls = stub_calls(log)
    if "lsof" not in calls:  # the scope first: a stub that PATH never reached proves nothing
        return problems + [f"the lsof stub was not reached (stubs that ran: {calls})"]
    problems += expect("lsof-finished" not in calls, "the silent lsof ran to its end: the silence window did not stop it")
    problems += listed_once(msg, "bstalllsof600")
    problems += stop_under_hook_timeout(elapsed)
    return problems


@case
def CI49_gh_pr_merge_closes_the_wait_only_for_its_own_pr():
    """CI49. gh pr merge in Bash closes the wait only when it names the waited PR. Another PR's merge blocks, and
    the reason names only the waited PR. Control: the merge of the waited PR passes"""
    return closer_pair(shell("gh pr merge %s --squash --delete-branch" % CI_PR),
                       shell("gh pr merge %s --squash" % CI_OTHER_PR), "gh pr merge")


@case
def CI50_gh_pr_close_closes_the_wait_only_for_its_own_pr():
    """CI50. gh pr close in Bash, or a GitHub MCP update_pull_request with state closed (ruling
    own-translator-every-family), closes the wait only when it names the waited PR. Another PR's close blocks, and
    the reason names only the waited PR. Control: the close of the waited PR passes. The connector's close is read
    before its draft field, so state closed with draft false opens no wait. State open closes nothing"""
    problems = closer_pair(shell("gh pr close %s" % CI_PR), shell("gh pr close %s" % CI_OTHER_PR), "gh pr close")
    problems += closer_pair(mcp_pr(MCP_READY, state="closed"), mcp_pr(MCP_READY, CI_OTHER_PR, state="closed"),
                            "GitHub MCP close")
    problems += ["state closed with draft false: " + p
                 for p in expect_silent([ready(), mcp_pr(MCP_READY, state="closed", draft=False)])]
    return problems + ["state open: " + p for p in expect_block([ready(), mcp_pr(MCP_READY, state="open")])]


@case
def CI51_powershell_gh_pr_merge_closes_the_wait_only_for_its_own_pr():
    """CI51. a PowerShell gh pr merge closes the wait only when it names the waited PR. Another PR's merge blocks,
    and the reason names only the waited PR. Control: the merge of the waited PR passes"""
    def ps(number):
        return tool_call("PowerShell", {"command": "gh pr merge %s --squash" % number, "description": "Merge the PR"})
    return closer_pair(ps(CI_PR), ps(CI_OTHER_PR), "PowerShell gh pr merge")


@case
def CI52_gh_pr_merge_in_quotes_closes_nothing():
    """CI52. gh pr merge inside double or single quotes is text, so it blocks. Control: the real merge of the
    waited PR passes"""
    problems = []
    for template, label in (('echo "gh pr merge %s"', "double quotes"), ("echo 'gh pr merge %s'", "single quotes")):
        problems += ["%s: %s" % (label, p) for p in expect_block([ready(), shell(template % CI_PR)])]
    problems += ["real merge (control): " + p
                 for p in expect_silent([ready(), shell("gh pr merge %s" % CI_PR)])]
    return problems


@case
def stalled_ps_ends_the_busy_check():
    """S21d. lsof names a quiet job's output file, then ps never answers: that ps call is cut by its own cap, the
    first one ends the busy check (no second ps), and the job is still listed once"""
    if os.name != "posix" or not shutil.which("sh"):
        raise Skip("needs sh for the lsof and ps stubs, which this host lacks")
    base, bindir = new_dir(), new_dir()
    log = os.path.join(bindir, "calls.log")
    path = output_file(base, "bdeadline600", 600)
    holder = "printf 'p4242424\\nf1\\nn%s\\n' " + shlex.quote(os.path.realpath(path))
    stub_tool(bindir, "lsof", holder, log)
    stub_tool(bindir, "ps", "exec sleep 30", log)
    recs = moved("bdeadline600")
    start = time.monotonic()
    rc, out, err = run_stop(transcript(recs), base, path_first=bindir)
    elapsed = time.monotonic() - start
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    calls = stub_calls(log)
    if "lsof" not in calls or "ps" not in calls:  # the scope first: both stubs must be reached
        return problems + [f"the lsof or ps stub was not reached (stubs that ran: {calls})"]
    problems += expect(calls.count("ps") == 1, f"a ps that gave no answer was run {calls.count('ps')} times, want 1")
    problems += expect(elapsed < 30, f"Stop took {elapsed:.1f} s: it waited out the hung ps")
    problems += listed_once(msg, "bdeadline600")
    return problems


@case
def CI53_gh_pr_merge_in_a_heredoc_body_closes_nothing():
    """CI53. gh pr merge in a heredoc body is text, so it blocks. Control: the real merge of the waited PR passes"""
    text = "cat > notes.md <<'EOF'\ngh pr merge %s\nEOF" % CI_PR
    return expect_block([ready(), shell(text)]) + [
        "real merge (control): " + p for p in expect_silent([ready(), shell("gh pr merge %s" % CI_PR)])]


@case
def CI54_gh_pr_merge_after_a_hash_comment_closes_nothing():
    """CI54. gh pr merge after a # comment is a comment, so it blocks. Control: the real merge of the waited PR
    passes"""
    return expect_block([ready(), shell("ls -la  # gh pr merge %s" % CI_PR)]) + [
        "real merge (control): " + p for p in expect_silent([ready(), shell("gh pr merge %s" % CI_PR)])]


@case
def CI55_hash_inside_quotes_does_not_hide_a_real_merge():
    """CI55. a # inside quotes does not hide a real merge of the waited PR after it: passes. Control: the
    waited PR's wait with no merge blocks"""
    return silent_with_control([ready(), shell('echo "# not a comment" && gh pr merge %s' % CI_PR)], [ready()])


@case
def CI56_lone_apostrophe_does_not_hide_a_real_merge():
    """CI56. a lone apostrophe in an earlier word does not hide a real merge of the waited PR after it: passes.
    Control: the waited PR's wait with no merge blocks"""
    return silent_with_control([ready(), shell("echo don't; gh pr merge %s" % CI_PR)], [ready()])


@case
def CI57_merge_on_a_middle_line_of_quoted_text_closes_nothing():
    """CI57. gh pr merge on a middle line of a quoted string is text, so it blocks. Control: the real merge of the
    waited PR passes"""
    text = 'echo "first line\ngh pr merge %s\nlast line"' % CI_PR
    return expect_block([ready(), shell(text)]) + [
        "real merge (control): " + p for p in expect_silent([ready(), shell("gh pr merge %s" % CI_PR)])]


@case
def CI58_gh_pr_merge_chained_after_git_push_closes_the_wait():
    """CI58. a real gh pr merge of the waited PR chained after git push in one command: passes. Control: the
    waited PR's wait with no merge blocks"""
    return silent_with_control([ready(), shell("git push origin HEAD && gh pr merge %s" % CI_PR)], [ready()])


@case
def CI59_bare_gh_pr_merge_or_close_closes_the_wait():
    """CI59. gh pr merge or gh pr close with no PR number aims at the current branch's PR, so it closes the wait:
    passes. A GitHub MCP merge with no pullNumber names no PR, so it blocks. Control: gh pr merge of another PR
    blocks, and the reason names only the waited PR"""
    return (["bare gh pr merge: " + p for p in expect_silent([ready(), shell("gh pr merge --squash")])]
            + ["bare gh pr close: " + p
               for p in expect_silent([ready(), shell("gh pr close --delete-branch")])]
            + ["MCP merge with no pullNumber: " + p
               for p in expect_block([ready(), tool_call(MCP_MERGE, {"owner": CI_OWNER, "repo": CI_REPO})])]
            + ["control, other PR: " + p
               for p in expect_block([ready(), shell("gh pr merge %s --squash" % CI_OTHER_PR)],
                                     not_named=[CI_OTHER_PR])])


@case
def CI60_queued_unknown_verdict_leaves_the_wait_open():
    """CI60. a CI unknown verdict that arrives as a queued_command attachment closes nothing, so it blocks. Control:
    the same queued form with a green verdict passes"""
    return ["queued unknown verdict: " + p for p in expect_block([ready(), queued(UNKNOWN)])] + [
        "control: " + p for p in expect_silent([ready(), queued(GREEN)])]


@case
def CI61_checkin_with_an_error_result_does_not_count():
    """CI61. a check-in whose result is an error does not count, so the wait blocks. Control: a good check-in
    after the error one counts, and a good check-in alone passes"""
    err = checkin_answered(SEND_LATER, is_error=True)
    ok = checkin_answered(SEND_LATER, is_error=False)
    return ["error check-in alone: " + p for p in expect_block([ready()] + err)] + [
        "error check-in, then a good one: " + p for p in expect_silent([ready()] + err + ok)] + [
        "good check-in alone (control): " + p for p in expect_silent([ready()] + ok)]


@case
def CI62_merge_tool_forms_close_only_their_own_pr():
    """CI62. the merge tool called bare (merge N --confirm), and bin/merge without --confirm, close the wait only
    when they name the waited PR. Another PR's merge blocks, and the reason names only the waited PR"""
    return closer_pair(merge_bin(CI_PR, cmd="merge"), merge_bin(CI_OTHER_PR, cmd="merge"), "bare merge") + (
        closer_pair(merge_bin(CI_PR, confirm=False), merge_bin(CI_OTHER_PR, confirm=False),
                    "bin/merge without --confirm"))


@case
def CI63_full_size_named_merges_close_their_own_prs():
    """CI63. full size: 2000 text records, then 30 PRs each closed by gh pr merge of its own number, then one open
    ready call. It blocks and names only the open PR. Control: the same session without the open ready call is
    silent"""
    items = [prompt("start")] + [assistant_text("step %d" % n) for n in range(2000)]
    for i in range(30):
        items += [ready(str(1000 + i)), shell("gh pr merge %d --squash" % (1000 + i))]
    items.append(ready())
    closed = [str(1000 + i) for i in range(30)]
    return expect_block(items, not_named=closed) + ["control: " + p for p in expect_silent(items[:-1])]


def bare_wait_closed_by(closer, label):
    """A bare gh pr ready, which names no PR, opens a wait. A merge or close of any PR closes it, so the check is
    silent. Control: the bare wait alone blocks, and its reason names no PR number"""
    bare = [ready(command="gh pr ready")]
    return ["%s: %s" % (label, p) for p in silent_with_control(bare + [closer], bare, pr=None)]


def numbered_wait_closed_by(command, label):
    """A gh pr ready of PR 5 opens a wait. command closes it, so the check is silent. Control: the wait alone
    blocks on PR 5"""
    wait = [ready("5")]
    return ["%s: %s" % (label, p) for p in silent_with_control(wait + [shell(command)], wait, pr="5")]


@case
def CI64_bare_ready_closed_by_bin_merge_of_any_pr():
    """CI64. a bare gh pr ready opens a wait with no PR number, and bin/merge of PR 5 closes it: passes. Control:
    the bare wait alone blocks"""
    return bare_wait_closed_by(merge_bin("5"), "bin/merge of PR 5")


@case
def CI65_bare_ready_closed_by_gh_pr_merge_of_any_pr():
    """CI65. a bare gh pr ready opens a wait with no PR number, and gh pr merge of PR 5 closes it: passes. Control:
    the bare wait alone blocks"""
    return bare_wait_closed_by(shell("gh pr merge 5"), "gh pr merge of PR 5")


@case
def CI66_bare_ready_closed_by_gh_pr_close_of_any_pr():
    """CI66. a bare gh pr ready opens a wait with no PR number, and gh pr close of PR 5 closes it: passes. Control:
    the bare wait alone blocks"""
    return bare_wait_closed_by(shell("gh pr close 5"), "gh pr close of PR 5")


@case
def CI67_bare_ready_closed_by_mcp_merge_of_any_pr():
    """CI67. a bare gh pr ready opens a wait with no PR number, and a GitHub MCP merge_pull_request of PR 5 closes
    it: passes. Control: the bare wait alone blocks"""
    return bare_wait_closed_by(mcp_pr(MCP_MERGE, "5"), "GitHub MCP merge of PR 5")


@case
def CI68_merge_tool_with_repo_flag_closes_its_own_pr():
    """CI68. the merge tool called by path, with -C <repo> before the PR number, closes the wait on PR 5: passes.
    Control: the wait alone blocks"""
    return numbered_wait_closed_by("~/.claude/bin/merge -C /repo 5 --confirm", "merge tool with -C")


@case
def CI69_merge_tool_with_session_flag_closes_its_own_pr():
    """CI69. the merge tool with --session <name> before the PR number closes the wait on PR 5: passes. Control:
    the wait alone blocks"""
    return numbered_wait_closed_by("merge --session lane 5 --confirm", "merge tool with --session")


@case
def CI70_gh_pr_merge_with_body_flag_closes_its_own_pr():
    """CI70. gh pr merge with a --body value before the PR number closes the wait on PR 5: passes. Control: the
    wait alone blocks"""
    return numbered_wait_closed_by('gh pr merge --body "x" 5', "gh pr merge with --body")


@case
def CI71_gh_pr_merge_with_repo_flag_closes_its_own_pr():
    """CI71. gh pr merge with -R <owner/repo> before the PR number closes the wait on PR 5: passes. Control: the
    wait alone blocks"""
    return numbered_wait_closed_by("gh pr merge -R o/r 5", "gh pr merge with -R")


@case
def CI72_gh_pr_merge_by_url_closes_its_own_pr():
    """CI72. gh pr merge given a pull request URL closes the wait on the PR number in it, PR 5: passes. Control: the
    wait alone blocks"""
    return numbered_wait_closed_by("gh pr merge https://github.com/o/r/pull/5", "gh pr merge by URL")


@case
def CI73_gh_pr_merge_with_body_flag_of_another_pr_blocks():
    """CI73. gh pr merge with a --body value, then PR 6, does not close the wait on PR 5, so it blocks and the reason
    names only PR 5. Control: gh pr merge of PR 5 passes"""
    wait = [ready("5")]
    return (expect_block(wait + [shell('gh pr merge --body "x" 6')], pr="5", not_named=["6"])
            + ["control: " + p for p in expect_silent(wait + [shell("gh pr merge 5 --squash")])])


@case
def CI74_two_space_gh_pr_close_closes_its_own_pr():
    """CI74. gh  pr  close with two spaces between the words, then PR 5, closes the wait on PR 5: passes. Control:
    the wait alone blocks"""
    return numbered_wait_closed_by("gh  pr  close 5", "gh  pr  close with two spaces")


@case
def CI75_full_size_bare_wait_closed_by_a_merge_of_any_pr():
    """CI75. full size: 2000 text records, then a bare gh pr ready, then gh pr merge of PR 5. The merge closes the
    wait: passes. Control: the same session without the merge blocks, and its reason names no PR number"""
    items = [prompt("start")] + [assistant_text("step %d" % n) for n in range(2000)]
    items.append(ready(command="gh pr ready"))
    return silent_with_control(items + [shell("gh pr merge 5 --squash")], items, pr=None)


@case
def CI76_branch_name_merge_closes_no_numbered_wait():
    """CI76. gh pr merge <branch>, and bin/merge <branch> --confirm, name a branch and no PR, so each closes no
    numbered wait: it blocks on PR 5, and the reason names only PR 5. Control: gh pr merge 5 of the same wait passes"""
    wait = [ready("5")]
    return (["gh pr merge feature-x: " + p
             for p in expect_block(wait + [shell("gh pr merge feature-x")], pr="5", not_named=["feature-x"])]
            + ["bin/merge feature-x: " + p
               for p in expect_block(wait + [merge_bin("feature-x")], pr="5", not_named=["feature-x"])]
            + ["control, gh pr merge 5: " + p for p in expect_silent(wait + [shell("gh pr merge 5")])])


@case
def CI77_bare_ready_closed_by_a_branch_merge_of_any_pr():
    """CI77. a bare gh pr ready opens a wait with no PR number, and gh pr merge <branch> closes it, as a merge of any
    PR does: passes. Control: the bare wait alone blocks, and its reason names no PR number"""
    return bare_wait_closed_by(shell("gh pr merge feature-x"), "gh pr merge of a branch")


@case
def CI78_gh_global_flag_before_pr_opens_a_wait():
    """CI78. gh -R <repo> pr ready N and gh --repo <repo> pr ready N open a wait on PR N: blocks, and the reason
    names PR N. Control: the plain gh pr ready N blocks"""
    repo = "%s/%s" % (CI_OWNER, CI_REPO)
    return (["gh -R, ready: " + p
             for p in expect_block([ready(command="gh -R %s pr ready %s" % (repo, CI_PR))])]
            + ["gh --repo, ready: " + p
               for p in expect_block([ready(command="gh --repo %s pr ready %s" % (repo, CI_PR))])]
            + ["control, plain ready: " + p for p in expect_block([ready()])])


@case
def CI79_gh_global_flag_before_pr_closes_the_wait_on_a_merge():
    """CI79. gh pr ready N, then gh -R <repo> pr merge N, or gh --repo <repo> pr merge N, closes the wait on N:
    passes. Control: the wait alone blocks"""
    repo = "%s/%s" % (CI_OWNER, CI_REPO)
    wait = [ready()]
    return (["gh -R, merge: " + p
             for p in silent_with_control(wait + [shell("gh -R %s pr merge %s" % (repo, CI_PR))], wait)]
            + ["gh --repo, merge: " + p
               for p in silent_with_control(wait + [shell("gh --repo %s pr merge %s" % (repo, CI_PR))], wait)])


@case
def CI80_ready_with_repo_flag_before_the_number_waits_on_the_number():
    """CI80. gh pr ready -R <repo> N waits on PR N, not on the repo: blocks, and the reason names PR N. Control:
    the plain gh pr ready N blocks"""
    repo = "%s/%s" % (CI_OWNER, CI_REPO)
    return (expect_block([ready(command="gh pr ready -R %s %s" % (repo, CI_PR))])
            + ["control, plain ready: " + p for p in expect_block([ready()])])


@case
def CI81_ready_and_merge_with_repo_flag_close_the_wait_on_the_number():
    """CI81. gh pr ready -R <repo> N, then gh pr merge -R <repo> N, closes the wait on N: passes. Control: the -R
    wait alone blocks, and a merge of another PR with -R does not close it"""
    repo = "%s/%s" % (CI_OWNER, CI_REPO)
    wait = [ready(command="gh pr ready -R %s %s" % (repo, CI_PR))]
    return (["merge with -R of the waited PR: " + p
             for p in expect_silent(wait + [shell("gh pr merge -R %s %s" % (repo, CI_PR))])]
            + ["control, the -R wait alone: " + p for p in expect_block(wait, pr=None)]
            + ["control, merge with -R of PR %s: " % CI_OTHER_PR + p
               for p in expect_block(wait + [shell("gh pr merge -R %s %s" % (repo, CI_OTHER_PR))], pr=None,
                                     not_named=[CI_OTHER_PR])])


@case
def CI82_ready_by_pull_url_waits_on_the_number_in_it():
    """CI82. gh pr ready <pull URL> waits on the PR number in the URL, so gh pr merge N closes it, and so does a
    merge by the same URL: passes. Control: the URL wait alone blocks on PR N"""
    url = "https://github.com/%s/%s/pull/%s" % (CI_OWNER, CI_REPO, CI_PR)
    wait = [ready(command="gh pr ready %s" % url)]
    return (["merge by number: " + p for p in silent_with_control(wait + [shell("gh pr merge %s" % CI_PR)], wait)]
            + ["merge by the same URL: " + p
               for p in silent_with_control(wait + [shell("gh pr merge %s" % url)], wait)])


@case
def CI83_merge_with_only_flags_and_flag_values_is_bare_and_closes_the_wait():
    """CI83. gh pr merge with only flags and their values, and no PR number, is bare, so it closes the wait on N:
    --squash --body "x", --squash --body-file notes.md and --squash --subject "Fix" each pass. Control: a merge
    with --body "x" and another PR's number closes nothing, and the wait on N blocks"""
    wait = [ready()]
    problems = []
    for flags in ('--squash --body "x"', "--squash --body-file notes.md", '--squash --subject "Fix"'):
        problems += ["gh pr merge %s: %s" % (flags, p)
                     for p in silent_with_control(wait + [shell("gh pr merge " + flags)], wait)]
    problems += ["control, --body then PR %s: %s" % (CI_OTHER_PR, p)
                 for p in expect_block(wait + [shell('gh pr merge --squash --body "x" %s' % CI_OTHER_PR)],
                                       not_named=[CI_OTHER_PR])]
    return problems


@case
def CI84_merge_with_auto_closes_nothing():
    """CI84. gh pr merge N --auto, gh pr merge N --auto --squash and a bare gh pr merge --auto close nothing, since
    nothing has merged yet: each leaves the wait on N open, so it blocks and names PR N. Control: gh pr merge N
    --squash closes the wait"""
    wait = [ready()]
    return (["gh pr merge N --auto: " + p
             for p in expect_block(wait + [shell("gh pr merge %s --auto" % CI_PR)])]
            + ["gh pr merge N --auto --squash: " + p
               for p in expect_block(wait + [shell("gh pr merge %s --auto --squash" % CI_PR)])]
            + ["bare gh pr merge --auto: " + p for p in expect_block(wait + [shell("gh pr merge --auto")])]
            + ["control, gh pr merge N --squash: " + p
               for p in expect_silent(wait + [shell("gh pr merge %s --squash" % CI_PR)])])


@case
def CI85_ready_on_a_shell_variable_is_closed_by_a_merge_or_close_of_any_pr():
    """CI85. gh pr ready $PR opens a wait on an unknown number, which a merge or close of any PR closes, as a bare
    wait is: gh pr merge N and gh pr close N each pass. Control: the wait alone blocks"""
    wait = [ready(command="gh pr ready $PR")]
    return (["gh pr merge N: " + p
             for p in silent_with_control(wait + [shell("gh pr merge %s" % CI_PR)], wait, pr=None)]
            + ["gh pr close N: " + p
               for p in silent_with_control(wait + [shell("gh pr close %s" % CI_PR)], wait, pr=None)])


@case
def CI86_merge_on_a_shell_variable_is_bare_and_closes_a_numbered_wait():
    """CI86. gh pr merge $PR, whose PR word is a shell variable, is bare, so it closes the wait on PR N, as a merge
    of any PR does: passes. Control: the wait on PR N alone blocks"""
    wait = [ready()]
    return silent_with_control(wait + [shell("gh pr merge $PR")], wait)


@case
def CI87_full_size_flags_only_merge_closes_the_wait():
    """CI87. full size: 2000 text records, then a ready call of PR N, then gh pr merge --squash --body "x", which is
    bare and closes the wait: passes. Control: the same session without the merge blocks on PR N"""
    items = [prompt("start")] + [assistant_text("step %d" % n) for n in range(2000)]
    items.append(ready())
    return silent_with_control(items + [shell('gh pr merge --squash --body "x"')], items)


@case
def CI88_close_with_an_unquoted_comment_value_closes_the_wait():
    """CI88. gh pr close -c done and gh pr close --comment superseded, with the comment unquoted, are bare: the value
    is the comment, not the PR, so each closes the wait on N: passes. Control: the wait alone blocks"""
    wait = [ready()]
    return ["gh pr close %s: %s" % (flags, p)
            for flags in ("-c done", "--comment superseded")
            for p in silent_with_control(wait + [shell("gh pr close " + flags)], wait)]


@case
def CI89_merge_with_disable_auto_closes_nothing():
    """CI89. gh pr merge N --disable-auto, and a bare gh pr merge --disable-auto, merge nothing, so each leaves the
    wait on N open: it blocks and names PR N. Control: gh pr merge N --squash closes the wait"""
    wait = [ready()]
    return (["gh pr merge N --disable-auto: " + p
             for p in expect_block(wait + [shell("gh pr merge %s --disable-auto" % CI_PR)])]
            + ["bare gh pr merge --disable-auto: " + p
               for p in expect_block(wait + [shell("gh pr merge --disable-auto")])]
            + ["control, gh pr merge N --squash: " + p
               for p in expect_silent(wait + [shell("gh pr merge %s --squash" % CI_PR)])])


@case
def CI90_unquoted_subject_and_body_values_are_skipped_and_the_merge_closes_the_wait():
    """CI90. gh pr merge --subject Fix and gh pr merge --body x, with the values unquoted, are bare: each value is a
    flag's value, not the PR, so each closes the wait on N: passes. Control: the wait alone blocks"""
    wait = [ready()]
    return ["gh pr merge %s: %s" % (flags, p)
            for flags in ("--subject Fix", "--body x")
            for p in silent_with_control(wait + [shell("gh pr merge " + flags)], wait)]


@case
def CI91_short_value_flags_and_author_email_skip_their_value_and_the_merge_closes_the_wait():
    """CI91. gh pr merge -b x, -t Fix, -A dev@example.com and --author-email dev@example.com, with no PR word, are
    bare: each value is a flag's value, so each closes the wait on N: passes. Control: the wait alone blocks"""
    wait = [ready()]
    return ["gh pr merge %s: %s" % (flags, p)
            for flags in ("-b x", "-t Fix", "-A dev@example.com", "--author-email dev@example.com")
            for p in silent_with_control(wait + [shell("gh pr merge " + flags)], wait)]


@case
def CI92_session_value_is_not_read_as_the_pr():
    """CI92. merge --session 12 N (the merge tool) and gh pr merge --session 12 N read N as the PR, not 12: on the
    wait on N each closes it, passes. On the wait on another PR neither closes it: it blocks and names that PR, not N"""
    wait, other = [ready()], [ready(number=CI_OTHER_PR)]
    problems = []
    for call_text in ("merge --session 12 %s" % CI_PR, "gh pr merge --session 12 %s" % CI_PR):
        problems += ["%s, wait on N: %s" % (call_text, p)
                     for p in silent_with_control(wait + [shell(call_text)], wait)]
        problems += ["%s, wait on PR %s: %s" % (call_text, CI_OTHER_PR, p)
                     for p in expect_block(other + [shell(call_text)], pr=CI_OTHER_PR, not_named=[CI_PR])]
    return problems


@case
def CI93_match_head_commit_value_is_not_read_as_the_pr():
    """CI93. gh pr merge --match-head-commit 1234567 N reads N as the PR, not the SHA prefix: on the wait on N it
    closes it, passes. On the wait on another PR it leaves it open: blocks and names that PR, not N"""
    wait, other = [ready()], [ready(number=CI_OTHER_PR)]
    call_text = "gh pr merge --match-head-commit 1234567 %s" % CI_PR
    return (["wait on N: " + p for p in silent_with_control(wait + [shell(call_text)], wait)]
            + ["wait on PR %s: %s" % (CI_OTHER_PR, p)
               for p in expect_block(other + [shell(call_text)], pr=CI_OTHER_PR, not_named=[CI_PR])])


@case
def fast_lsof_busy_holder_still_spares_job():
    """S21e. also: reads that each finish are never cut by their sum (slow_busy_reads). And the control for S21d: a fast lsof that names a process as the holder of a job's output file, and a ps
    whose child of that process gains CPU time between the two reads, spares the job, through the same stubs. A
    quiet job that no holder names is still listed. The CPU time is the stub's: a real spin's whole-second tick
    depends on the machine's load, so S21a holds the real spin"""
    if os.name != "posix" or not shutil.which("sh"):
        raise Skip("needs sh for the lsof and ps stubs, which this host lacks")
    base, bindir = new_dir(), new_dir()
    log = os.path.join(bindir, "calls.log")
    busy_path = output_file(base, "bfastbusy600", 600)
    output_file(base, "bfastquiet600", 600)
    count = shlex.quote(os.path.join(bindir, "ps.count"))
    # ps rows are pid, ppid, state, CPU time. The first read shows child 4001 at 0 s, the second at 1 s.
    ps_body = ("n=$(cat " + count + " 2>/dev/null || echo 0)\n"
               "echo $((n + 1)) > " + count + "\n"
               "if [ \"$n\" -eq 0 ]; then printf '4000 1 S 00:00\\n4001 4000 S 00:00\\n';"
               " else printf '4000 1 S 00:00\\n4001 4000 S 00:01\\n'; fi")
    holder = "printf 'p4000\\nf1\\nn%s\\n' " + shlex.quote(os.path.realpath(busy_path))
    stub_tool(bindir, "lsof", holder, log)
    stub_tool(bindir, "ps", ps_body, log)
    recs = log_job("bfastbusy600", "sleep 600") + moved("bfastquiet600")
    rc, out, err = run_stop(transcript(recs), base, path_first=bindir)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    msg = system_message(out, problems)
    calls = stub_calls(log)
    if "lsof" not in calls or "ps" not in calls:  # the scope first: without both stubs, the spare proves nothing
        return problems + [f"the lsof or ps stub was not reached (stubs that ran: {calls})"]
    problems += expect("bfastbusy600" not in msg,
                       f"a job whose holder's child gains CPU time is listed: {msg!r}")
    problems += listed_once(msg, "bfastquiet600")
    return problems + slow_busy_reads()


def slow_busy_reads():
    """S21e, slow reads: lsof and each ps take 4 s of a fake clock, each under the ps cap and together over any small
    total. The busy job is still spared. lsof stops on the hook's silence window and has no time cap of its own; each
    ps gets its whole cap, since the hang stop itself reads ps. No process starts and no time passes."""
    base = new_dir()
    busy_path = output_file(base, "bslowbusy600", 600)
    quiet_path = output_file(base, "bslowquiet600", 600)
    now, lsofs, ps_reads = [0.0], [], []

    class Clock:
        monotonic = staticmethod(lambda: now[0])

        @staticmethod
        def sleep(seconds):
            now[0] += seconds

    def run(args, **kwargs):
        now[0] += 4.0
        if args[0] == "lsof":
            lsofs.append(kwargs.get("hang"))
            out = "p4000\nf1\nn%s\n" % os.path.realpath(busy_path)
        else:
            ps_reads.append((kwargs.get("timeout"), kwargs.get("hang")))
            out = "4000 1 S 00:00\n4001 4000 S 00:0%d\n" % (len(ps_reads) - 1)
        return subprocess.CompletedProcess(args, 0, out, "")

    mod = load_module("stall_watch_slow_busy")
    mod.time, mod.reaped_seconds = Clock, lambda pid: 0.0
    with mock.patch.object(mod._nowindow, "run", run), mock.patch.object(shutil, "which", lambda name, *a, **k: name):
        busy = mod.busy_outputs([busy_path, quiet_path])
    if not lsofs or not ps_reads:
        return [f"scope: lsof ran {len(lsofs)} times and ps {len(ps_reads)} under the fake clock, want both"]
    problems = expect(busy == {busy_path}, f"slow reads that each finished did not spare the busy job: busy {busy!r}")
    want = float(limits.limit("hook-read-silence-seconds"))
    problems += expect(lsofs == [want], f"lsof must stop on the {want:g} s silence window: hang= was {lsofs!r}")
    problems += expect(ps_reads == [(mod.TOOL_TIMEOUT, None)] * 2, f"each ps keeps its own cap: (timeout, hang) {ps_reads!r}")
    return problems


@case
def CI94_cloud_red_comment_voids_the_checkin():
    """CI94. the red line the ci-done comment posts (actions/ci-done-comment/comment.sh, read from its own dry
    run, not copied) is a red verdict: after a check-in it re-opens the wait, so it blocks. Control: the check-in
    without the red line passes"""
    if os.name != "posix" or not shutil.which("bash") or not shutil.which("jq"):
        raise Skip("needs bash and jq to run the comment emitter")
    emitter = os.path.join(os.path.dirname(os.path.dirname(MODULE)), "actions", "ci-done-comment", "comment.sh")
    env = dict(os.environ, CI_DONE_DRY="1", SHA=CI_SHA, RUN_URL="https://example.invalid/run/1",
               NEEDS=json.dumps({"lint": {"result": "failure"}}))
    proc = subprocess.run(["bash", emitter], env=env, capture_output=True, text=True, timeout=30)
    line = next((l for l in proc.stdout.splitlines() if l.startswith("CI ")), "")
    if not line:
        return ["scope: the emitter printed no CI line: %r %r" % (proc.stdout[:120], proc.stderr[:120])]
    items = [ready(), checkin(SEND_LATER), prompt(proc.stdout)]
    return expect_block(items) + ["control: " + p for p in expect_silent(items[:2])]


@case
def CI95_ready_undo_closes_the_wait():
    """CI95. gh pr ready N --undo puts the PR back to draft, so it closes the wait on N: passes. Control: the
    wait alone blocks. The undo of another PR closes nothing"""
    wait = [ready()]
    other = shell("gh pr ready %s --undo" % CI_OTHER_PR)
    return (["undo of N: " + p for p in silent_with_control(wait + [shell("gh pr ready %s --undo" % CI_PR)], wait)]
            + ["undo of another PR: " + p for p in expect_block(wait + [other])])


@case
def CI96_mcp_draft_true_closes_the_wait():
    """CI96. an MCP update_pull_request with draft true for N puts the PR back to draft, so it closes the wait on
    N: passes. Control: the wait alone blocks. The same call for another PR closes nothing"""
    wait = [mcp_pr(MCP_READY, draft=False)]
    return (["draft true for N: " + p
             for p in silent_with_control(wait + [mcp_pr(MCP_READY, draft=True)], wait)]
            + ["draft true for another PR: " + p
               for p in expect_block(wait + [mcp_pr(MCP_READY, number=CI_OTHER_PR, draft=True)])])


@case
def CI97_branch_named_wait_closes_on_a_merge_of_any_pr():
    """CI97. a wait whose ready call named a branch (gh pr ready my-branch) names no number, so a merge of any PR
    closes it, as a bare wait does: passes. Control: the wait alone blocks"""
    wait = [ready(command="gh pr ready my-branch")]
    return expect_silent(wait + [merge_bin(CI_PR)]) + ["control: " + p for p in expect_block(wait, pr="my-branch")]


NO_CI_REPO = "%s/no-ci-repo" % CI_OWNER  # a repo with no active workflow, as the fake gh answers for it
HAS_CI_REPO = "%s/%s" % (CI_OWNER, CI_REPO)  # a repo with a workflow
EMPTY_LIST = (0, "", "")  # gh 2.89.0 for a repo with no workflow: exit 0, 0 bytes on stdout, no "[]"
NO_WORKFLOWS_JSON = (0, "[]\n", "")
WITH_WORKFLOW = (0, '[{"id":1}]\n', "")  # the default answer: a repo with a workflow


def repo_flag(args):
    """The repo a gh call names with -R, or None when it names none."""
    return args[args.index("-R") + 1] if "-R" in args else None


def asked_workflow_list(calls, repo):
    """True when the check asked gh for the workflow list of repo (None: the call named no repo)."""
    return any(c[:2] == ["workflow", "list"] and repo_flag(c) == repo for c in calls)


def pr_body(repo, number=CI_PR):
    """The REST pull request that gh api answers for a PR of repo, with the fields ci_wake reads."""
    return {"number": int(number), "draft": False, "head": {"ref": "my-branch", "sha": CI_SHA},
            "html_url": "https://github.com/%s/pull/%s" % (repo, number), "state": "open"}


def ci_wake_gh(answers, pr_repo):
    """A stand-in for ci_wake.gh. The PR lives in pr_repo, so its REST read answers that PR. The PR's file list
    (repos/O/R/pulls/N/files) answers no files. `workflow list` answers by the repo its -R names, from answers,
    each answer (rc, stdout, stderr) as gh returns it. Every other call answers an empty run list. Return
    (gh, calls): calls collects the args of each call."""
    calls = []

    def gh(args, cwd, timeout=None):
        calls.append(list(args))
        # ci_wake may put a flag before the path (--method GET), so the path is the repos/ argument, wherever it sits.
        path = next((a for a in args[1:] if a.startswith("repos/")), "")
        if args[:1] == ["api"] and path.endswith("/files"):
            return 0, "[]\n", ""
        if args[:1] == ["api"]:
            return 0, json.dumps(pr_body(pr_repo)), ""
        if args[:2] == ["workflow", "list"]:
            return answers.get(repo_flag(args), WITH_WORKFLOW)
        return 0, "[]\n", ""
    return gh, calls


@contextlib.contextmanager
def gh_repo_unset():
    """GH_REPO out of the environment for the block, so each gh call reads the repo it names, and the restore is
    the caller's environment again."""
    with mock.patch.dict(os.environ):
        os.environ.pop("GH_REPO", None)
        yield


def ci_wake_wake_line(command, answers, pr_repo=NO_CI_REPO):
    """Run ci_wake in this process on one PostToolUse call of command, as the harness runs it. The PR is in
    pr_repo. Return (rc, stderr, gh calls). The wake line is the stderr of an exit-2 run: exit 2 wakes the
    session, and its stderr shows in the transcript (the module's contract). The deadline is 0, so no wait
    sleeps, and each run takes its own lock folder."""
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": new_dir()}
    gh, calls = ci_wake_gh(answers, pr_repo)
    held = []
    err = io.TextIOWrapper(io.BytesIO(), encoding="utf-8", write_through=True)
    env = {"CI_WAKE_DEADLINE": "0", "CI_WAKE_LOCK_DIR": new_dir()}
    try:
        with gh_repo_unset(), mock.patch.dict(os.environ, env), mock.patch.object(ci_wake, "gh", gh), \
                mock.patch.object(ci_wake, "HELD", held), \
                mock.patch.object(sys, "stdin", io.StringIO(json.dumps(payload))), \
                mock.patch.object(sys, "stdout", io.StringIO()), mock.patch.object(sys, "stderr", err):
            rc = ci_wake.main()
    except Exception as e:  # a crash of the hook reads as a missing wake line, and names its cause
        rc = "raised %s: %s" % (type(e).__name__, e)
    finally:
        for fd in held:
            os.close(fd)
    return rc, err.buffer.getvalue().decode("utf-8", "replace"), calls


@case
def CI98_no_ci_wake_line_closes_the_wait_and_the_stop_starts_no_process():
    """CI98. a `gh pr ready` in a repo with no active workflow: ci_wake writes its wake line, exit 2 on stderr, and
    that line closes the CI wait in the transcript. Scope first: ci_wake read the workflow list of the PR's repo.
    Subject: the Stop prints nothing for the transcript with the wake line, and starts no process. Control: the same
    transcript without the wake line still blocks, and names the PR"""
    command = "gh pr ready -R %s %s" % (NO_CI_REPO, CI_PR)
    rc, wake, calls = ci_wake_wake_line(command, {NO_CI_REPO: EMPTY_LIST})
    problems = expect(asked_workflow_list(calls, NO_CI_REPO),
                      f"scope: ci_wake did not read the workflow list of {NO_CI_REPO}: {calls!r}")
    if problems:
        return problems
    problems += expect(rc == 2 and wake.strip() != "",
                       f"ci_wake wrote no wake line (rc={rc}, stderr {wake[:200]!r})")
    if problems:
        return problems
    spies = []
    rc, out, _, _ = stop_in_process(transcript([prompt("merge when green"), ready(command=command), prompt(wake.strip())]),
                                    spies, remote=True)
    problems += expect(rc == 0, f"exit {rc}, want 0")
    problems += expect(out.strip() == "", f"subject: the wake line did not close the wait, the Stop blocked: {out[:200]!r}")
    problems += expect(spies == [], f"subject: the Stop made calls it must not make: {spies}")
    _, out, _, _ = stop_in_process(transcript([prompt("merge when green"), ready(command=command)]), remote=True)
    return problems + ["control: " + p for p in block_problems(out)]


@case
def CI99_no_ci_repo_wake_line_closes_the_wait_on_empty_or_empty_list_answers():
    """CI99. a repo with no active workflow closes its CI wait. The answers are gh's: 0 bytes on stdout with exit 0
    (gh 2.89.0, probed on shivinate7/session-mailbox, which has no workflow), and "[]". Rows: the PR's repo named by
    -R, with each answer; and the form with no repo flag, where ci_wake reads the PR's own repo from its url. Scope
    first: the workflow list of that repo was read. Subject: the wake line, in the transcript, closes the wait"""
    rows = (
        ("empty stdout, -R", "gh pr ready -R %s %s" % (NO_CI_REPO, CI_PR), {NO_CI_REPO: EMPTY_LIST}),
        ("[], -R", "gh pr ready -R %s %s" % (NO_CI_REPO, CI_PR), {NO_CI_REPO: NO_WORKFLOWS_JSON}),
        ("empty stdout, no repo flag", "gh pr ready %s" % CI_PR, {NO_CI_REPO: EMPTY_LIST}),
    )
    problems = []
    for label, command, answers in rows:
        rc, wake, calls = ci_wake_wake_line(command, answers)
        if not asked_workflow_list(calls, NO_CI_REPO):
            problems.append(f"{label}: scope: no workflow list read for {NO_CI_REPO}, calls {calls!r}")
            continue
        if rc != 2 or wake.strip() == "":
            problems.append(f"{label}: ci_wake wrote no wake line (rc={rc}, stderr {wake[:200]!r})")
            continue
        _, out, _, _ = stop_in_process(transcript([prompt("merge when green"), ready(command=command), prompt(wake.strip())]), remote=True)
        if out.strip():
            problems.append(f"{label}: subject: the wake line did not close the wait, the Stop blocked: {out[:200]!r}")
    return problems


@case
def CI100_a_workflow_or_an_unreadable_answer_leaves_the_wait_open():
    """CI100. control: a repo with workflows, and a failed or non-JSON workflow list, write no closing wake line. The
    watch ends unknown, an unknown line leaves the wait open, and the Stop still blocks with the PR named. Rows: one
    workflow; seven workflows (full size); exit 1 and non-JSON, read from the repo with no workflow, so only an answer
    read as no workflows could hide the wait. Green on the old code too: the wait is open there as well"""
    seven = json.dumps([{"id": n} for n in range(1, 8)]) + "\n"
    rows = (
        ("one workflow", HAS_CI_REPO, {HAS_CI_REPO: (0, '[{"id":1}]\n', "")}),
        ("seven workflows", HAS_CI_REPO, {HAS_CI_REPO: (0, seven, "")}),
        ("exit 1", NO_CI_REPO, {NO_CI_REPO: (1, "", "HTTP 401: Bad credentials\n")}),
        ("non-JSON", NO_CI_REPO, {NO_CI_REPO: (0, "<html>not json</html>\n", "")}),
    )
    problems = []
    for label, repo, answers in rows:
        command = "gh pr ready -R %s %s" % (repo, CI_PR)
        rc, wake, calls = ci_wake_wake_line(command, answers, pr_repo=repo)
        if not asked_workflow_list(calls, repo):
            problems.append(f"{label}: scope: no workflow list read for {repo}, calls {calls!r}")
            continue
        records = [prompt("merge when green"), ready(command=command)]
        if wake.strip():
            records.append(prompt(wake.strip()))
        _, out, _, _ = stop_in_process(transcript(records), remote=True)
        problems += [f"{label}: control: {p}" for p in block_problems(out)]
    return problems


@case
def CI101_a_none_line_closes_the_wait():
    """CI101. the wake line for a head no run can start for is ci_wake.NO_CI_LINE, `CI none on <sha>: ...`. A
    later none line closes the CI wait, as a green line does, and the Stop prints nothing. Control: an unknown
    line leaves the wait open, and the Stop blocks with the PR named"""
    command = "gh pr ready -R %s %s" % (NO_CI_REPO, CI_PR)
    line = ci_wake.NO_CI_LINE % CI_SHA
    _, out, _, _ = stop_in_process(transcript([prompt("merge when green"), ready(command=command), prompt(line)]), remote=True)
    problems = expect(out.strip() == "", f"subject: the none line did not close the wait, the Stop blocked: {out[:200]!r}")
    _, out, _, _ = stop_in_process(transcript([prompt("merge when green"), ready(command=command),
                                               prompt("CI unknown on %s: no run yet" % CI_SHA)]), remote=True)
    return problems + ["control: " + p for p in block_problems(out)]


# The first sentence of a real ready-mark refusal, from a session transcript, with the PR number filled in.
REFUSED_READY_TEXT = ("PreToolUse:mcp__github__update_pull_request hook error: ready-mcp-mark-guard: Rule (Git, "
                      "ready-mcp-mark-guard): no `merge %s --ready` run in this session passed its ready checks.")


def ready_answer(call_rec, number, refused):
    """The result of a ready call on number. A refusal is the result a PreToolUse guard leaves: is_error true,
    the text as a string, and a toolUseResult that starts with Error:."""
    call_id = call_rec["message"]["content"][0]["id"]
    if not refused:
        return tool_result(call_id, "Pull request %s marked ready" % number)
    text = REFUSED_READY_TEXT % number
    return tool_result(call_id, text, is_error=True, tool_use_result="Error: " + text)


def ready_mark(number, refused):
    """A GitHub MCP ready call on number (draft false), with its result (see ready_answer)."""
    call_rec = mcp_pr(MCP_READY, number, draft=False)
    return [call_rec, ready_answer(call_rec, number, refused)]


def ready_marks_together(*marks):
    """The ready calls of one message, each a (number, refused) pair: every call comes first, then every result in
    the same order, as parallel calls land in a transcript."""
    calls = [mcp_pr(MCP_READY, number, draft=False) for number, _ in marks]
    return calls + [ready_answer(c, number, refused) for c, (number, refused) in zip(calls, marks)]


@case
def CI102_refused_ready_mark_asks_nothing():
    """CI102. a ready mark that a PreToolUse guard refused marks nothing, so the Stop asks nothing. Control: the
    same mark with an error-free result blocks and names the PR"""
    return silent_with_control(ready_mark(CI_PR, refused=True), ready_mark(CI_PR, refused=False))


@case
def CI103_successful_ready_mark_still_asks():
    """CI103. a ready mark whose result is error-free opens the wait, so the Stop blocks and names the PR"""
    return expect_block(ready_mark(CI_PR, refused=False))


@case
def CI104_refused_then_retried_and_passed_asks():
    """CI104. a refused ready mark, then the same mark retried and passed: the passed call opens the wait, so the
    Stop blocks and names the PR"""
    return expect_block(ready_mark(CI_PR, refused=True) + ready_mark(CI_PR, refused=False))


@case
def CI105_refused_mark_for_a_second_pr_leaves_the_first_wait():
    """CI105. a good ready mark for one PR, then a refused one for another: the wait stays on the first PR, so the
    Stop blocks and names that PR only"""
    items = ready_mark(CI_PR, refused=False) + ready_mark(CI_OTHER_PR, refused=True)
    return expect_block(items, pr=CI_PR, not_named=[CI_OTHER_PR])


def failed_ready(command, text):
    """A Bash ready call of command, and an error result whose text is text, as a failed Bash call leaves it: is_error
    true, and a toolUseResult that starts with Error:."""
    call_rec = ready(command=command)
    call_id = call_rec["message"]["content"][0]["id"]
    return [call_rec, tool_result(call_id, text, is_error=True, tool_use_result="Error: " + text)]


@case
def CI106_ready_call_that_ran_and_failed_still_asks():
    """CI106. `gh pr ready N && false` ran, so the mark landed and its result is an error that starts `Exit code 1`,
    no hook refusal: the Stop blocks and names the PR. Control: the same call with a PreToolUse:Bash hook refusal
    for its result marks nothing, so the Stop asks nothing"""
    command = "gh pr ready %s && false" % CI_PR
    ran = failed_ready(command, "Exit code 1")
    refused = failed_ready(command, "PreToolUse:Bash hook error: ready-mark-guard: no `merge %s --ready` run "
                                    "passed." % CI_PR)
    return expect_block(ran) + ["control: " + p for p in expect_silent(refused)]


@case
def CI107_two_refused_ready_calls_in_one_message_ask_nothing():
    """CI107. two ready calls in one message, both refused by a PreToolUse hook: neither marked anything, so the
    Stop asks nothing. Control: the same two calls with the second passing block and name that PR"""
    return silent_with_control(ready_marks_together((CI_PR, True), (CI_OTHER_PR, True)),
                               ready_marks_together((CI_PR, True), (CI_OTHER_PR, False)), pr=CI_OTHER_PR)


@case
def CI108_first_of_two_ready_calls_refused_leaves_the_second():
    """CI108. two ready calls in one message, the first refused and the second passing: the wait is on the second PR
    alone, so the Stop blocks and names it only"""
    return expect_block(ready_marks_together((CI_PR, True), (CI_OTHER_PR, False)),
                        pr=CI_OTHER_PR, not_named=[CI_PR])


@case
def CI109_second_of_two_ready_calls_refused_leaves_the_first():
    """CI109. two ready calls in one message, the first passing and the second refused: the wait is on the first PR
    alone, so the Stop blocks and names it only"""
    return expect_block(ready_marks_together((CI_PR, False), (CI_OTHER_PR, True)),
                        pr=CI_PR, not_named=[CI_OTHER_PR])


@case
def CI110_two_refused_ready_calls_in_one_message_restore_the_earlier_wait():
    """CI110. a ready call for an earlier PR passed, then two ready calls in one message were both refused: the
    wait is back on the earlier PR, so the Stop blocks and names it only"""
    items = ready_mark(CI_EARLIER_PR, refused=False) + ready_marks_together((CI_PR, True), (CI_OTHER_PR, True))
    return expect_block(items, pr=CI_EARLIER_PR, not_named=[CI_PR, CI_OTHER_PR])


def wrapped_closer(wrapped, other, plain, label):
    """closer_pair for a merge form with a wrapper in front (verdict, env, cd). wrapped names the waited PR and
    closes the wait; other names another PR and blocks. plain is the same merge with the wrapper left out: it must
    be silent, so the red is the wrapper alone. label names the form in each problem."""
    return closer_pair(wrapped, other, label) + [
        "%s without the wrapper (control): %s" % (label, p) for p in expect_silent([ready(), plain])]


@case
def CI111_verdict_wrapper_merge_closes_the_wait_only_for_its_own_pr():
    """CI111. verdict merge N --confirm closes the wait only when it names the waited PR, as the merge tool does
    without the wrapper. Another PR's merge blocks, and the reason names only the waited PR. Controls: merge N
    --confirm without the wrapper is silent; verdict merge N --ready and verdict merge N --lane-lint are not
    merges, and echo merge N --confirm is text: each blocks"""
    problems = wrapped_closer(merge_bin(CI_PR, cmd="verdict merge"), merge_bin(CI_OTHER_PR, cmd="verdict merge"),
                              merge_bin(CI_PR, cmd="merge"), "verdict merge")
    for command in ("verdict merge %s --ready" % CI_PR, "verdict merge %s --lane-lint" % CI_PR,
                    "echo merge %s --confirm" % CI_PR):
        problems += ["%s: %s" % (command, p) for p in expect_block([ready(), shell(command)])]
    return problems


@case
def CI112_absolute_path_verdict_and_merge_close_the_wait_only_for_its_own_pr():
    """CI112. /Users/x/.claude/bin/verdict /Users/x/.claude/bin/merge N --confirm, with made-up absolute paths,
    closes the wait only when it names the waited PR. Another PR's merge blocks, and the reason names only the
    waited PR. Control: /Users/x/.claude/bin/merge N --confirm without the verdict wrapper is silent"""
    both = "/Users/x/.claude/bin/verdict /Users/x/.claude/bin/merge"
    return wrapped_closer(merge_bin(CI_PR, cmd=both), merge_bin(CI_OTHER_PR, cmd=both),
                          merge_bin(CI_PR, cmd="/Users/x/.claude/bin/merge"), "absolute-path verdict merge")


@case
def CI113_env_unset_then_verdict_merge_closes_the_wait_only_for_its_own_pr():
    """CI113. env -u AI_AGENT -u CLAUDECODE verdict merge N --confirm, the form of the Nov 28 incident, closes the
    wait only when it names the waited PR. Another PR's merge blocks, and the reason names only the waited PR.
    Control: merge N --confirm without the wrapper is silent"""
    form = "env -u AI_AGENT -u CLAUDECODE verdict merge"
    return wrapped_closer(merge_bin(CI_PR, cmd=form), merge_bin(CI_OTHER_PR, cmd=form),
                          merge_bin(CI_PR, cmd="merge"), "env -u verdict merge")


@case
def CI114_env_unset_then_bare_merge_closes_the_wait_only_for_its_own_pr():
    """CI114. env -u A merge N --confirm closes the wait only when it names the waited PR. Another PR's merge
    blocks, and the reason names only the waited PR. Control: merge N --confirm without the env wrapper is silent"""
    form = "env -u A merge"
    return wrapped_closer(merge_bin(CI_PR, cmd=form), merge_bin(CI_OTHER_PR, cmd=form),
                          merge_bin(CI_PR, cmd="merge"), "env -u merge")


@case
def CI115_cd_then_verdict_merge_closes_the_wait_only_for_its_own_pr():
    """CI115. cd /tmp/x && verdict merge N --confirm closes the wait only when it names the waited PR. Another PR's
    merge blocks, and the reason names only the waited PR. Control: cd /tmp/x && merge N --confirm without the
    verdict wrapper is silent"""
    form = "cd /tmp/x && verdict merge"
    return wrapped_closer(merge_bin(CI_PR, cmd=form), merge_bin(CI_OTHER_PR, cmd=form),
                          merge_bin(CI_PR, cmd="cd /tmp/x && merge"), "cd then verdict merge")


@case
def CI116_env_then_gh_pr_merge_closes_the_wait_only_for_its_own_pr():
    """CI116. env gh pr merge N closes the wait only when it names the waited PR. Another PR's merge blocks, and the
    reason names only the waited PR. Control: gh pr merge N without the env wrapper is silent"""
    return wrapped_closer(shell("env gh pr merge %s" % CI_PR), shell("env gh pr merge %s" % CI_OTHER_PR),
                          shell("gh pr merge %s" % CI_PR), "env gh pr merge")


# The merge tool's check modes merge nothing, so a wait for PR N stays open after one of them, wrapped or bare.
# CI_FULL_SHA has letters, so the value of --head is never read as an all-digit PR word.
CI_FULL_SHA = "9f8e7d6" + "c" * 33
CHECK_MODE_TAILS = ("--fast-checks", "--reviewed", "--review-record --head " + CI_FULL_SHA,
                    "--release-check " + CI_PR, "--idle-lanes", "--draft-idle", "--audit-prs")


def owed_wait_problems(forms):
    """Each form, after a bare ready call for CI_PR, leaves the wait open: the Stop blocks, names CI_PR and names no
    other PR. One problem per form that does not."""
    return ["%s: %s" % (form, p)
            for form in forms
            for p in expect_block([ready(), shell(form)], pr=CI_PR, not_named=[CI_OTHER_PR])]


def ready_mode_controls():
    """Green controls beside the owed forms. verdict merge N --confirm closes the wait for its own PR, and
    verdict merge N --ready, a check mode the skip list already holds, still blocks."""
    return (["control, verdict merge --confirm: " + p
             for p in expect_silent([ready(), shell("verdict merge %s --confirm" % CI_PR)])]
            + ["control, verdict merge --ready: " + p
               for p in expect_block([ready(), shell("verdict merge %s --ready" % CI_PR)], pr=CI_PR)])


@case
def CI117_check_mode_flags_leave_the_wait_open_wrapped_or_bare():
    """CI117. verdict merge N and bare merge N with a check-mode flag (--fast-checks, --reviewed, --review-record
    --head SHA, --release-check N, --idle-lanes, --draft-idle, --audit-prs) merge nothing, so the wait for PR N
    stays open: the Stop blocks and names PR N only. Controls: verdict merge N --confirm closes the wait, and
    verdict merge N --ready still blocks"""
    forms = ["verdict merge %s %s" % (CI_PR, tail) for tail in CHECK_MODE_TAILS]
    forms += ["merge %s %s" % (CI_PR, tail) for tail in CHECK_MODE_TAILS]
    return owed_wait_problems(forms) + ready_mode_controls()


@case
def CI118_read_prefix_of_ready_leaves_the_wait_open():
    """CI118. merge N --read, wrapped or bare, merges nothing. merge.py turns argparse prefixes off (allow_abbrev),
    so --read is an unknown flag that errors, not a prefix of --ready. The wait for PR N stays open: the Stop
    blocks and names PR N only. Controls: as CI117"""
    return owed_wait_problems(["verdict merge %s --read" % CI_PR, "merge %s --read" % CI_PR]) + ready_mode_controls()


@case
def CI119_command_lookup_of_merge_leaves_the_wait_open():
    """CI119. command -v merge N only looks up the merge tool and runs nothing, so the wait for PR N stays open: the
    Stop blocks and names PR N only. Control: command merge N --confirm, the same wrapper on a real merge, closes
    the wait for its own PR. Controls: as CI117"""
    return (owed_wait_problems(["command -v merge %s" % CI_PR]) + ready_mode_controls()
            + ["control, command merge --confirm: " + p
               for p in expect_silent([ready(), shell("command merge %s --confirm" % CI_PR)])])


@case
def CI120_sudo_timeout_nohup_and_time_in_front_of_a_merge_close_the_wait_only_for_its_own_pr():
    """CI120. sudo, timeout 60, nohup and time in front of a merge N --confirm are read through, as the merge is:
    each closes the wait only when it names the waited PR. Another PR's merge blocks, and the reason names only the
    waited PR"""
    problems = []
    for prefix in ("sudo merge", "timeout 60 verdict merge", "nohup merge", "time merge"):
        problems += closer_pair(merge_bin(CI_PR, cmd=prefix), merge_bin(CI_OTHER_PR, cmd=prefix), prefix)
    return problems


def gh_open_path():
    """A folder holding a gh that answers `open` to every call, for path_first: a PR-state read that a Stop check
    starts gets that answer and no network. Posix only, as the read is."""
    folder = new_dir()
    stub = os.path.join(folder, "gh")
    with open(stub, "w") as f:
        f.write("#!/bin/sh\necho open\n")
    os.chmod(stub, 0o755)
    return folder


def gh_merge(number=CI_PR):
    """A Bash call of gh pr merge for the PR."""
    return shell("gh pr merge %s --squash" % number)


def answered(call_rec, text):
    """A Bash call and its stdout, in file order."""
    return [call_rec, bash_result(call_rec["message"]["content"][0]["id"], text)]


def cron_set(returned, fires_in=UNFIRED_AHEAD, pr=CI_PR, text=None):
    """A CronCreate check-in with its result (checkin_answered), and the call's own tool_use id."""
    recs = checkin_answered("CronCreate", False, returned=returned, fires_in=fires_in, pr=pr, text=text)
    return recs, recs[0]["message"]["content"][0]["id"]


def stop_notice(out, problems):
    """The text of the one notice line the Stop check prints: hookSpecificOutput.additionalContext of a JSON object
    whose hookSpecificOutput names hookEventName "Stop". A problem is added when the output is not one such line.
    '' when the output is empty or is not such a line."""
    if out.strip() == "":
        return ""
    if len(out.strip().splitlines()) != 1:
        problems.append(f"the Stop output is not one line: {out[:200]!r}")
    try:
        body = json.loads(out)
    except ValueError:
        problems.append(f"the Stop output is not JSON: {out[:200]!r}")
        return ""
    spec = body.get("hookSpecificOutput") if isinstance(body, dict) else None
    if not isinstance(spec, dict) or spec.get("hookEventName") != "Stop" \
            or not isinstance(spec.get("additionalContext"), str):
        problems.append("the Stop output has no hookSpecificOutput with hookEventName \"Stop\" and an "
                        f"additionalContext string: {out[:200]!r}")
        return ""
    return spec["additionalContext"]


def cancel_text_problems(msg, pr, ids=(), tool="", not_named=(), says=()):
    """The problems with the text of a cancel line: it names pr as a whole token, names each id in ids as the tool
    returned it, names tool, has each phrase in says (case-blind), and names no id in not_named."""
    problems = expect(re.search(r"\b%s\b" % pr, msg) is not None, f"cancel line does not name PR {pr}: {msg!r}")
    for rid in ids:
        problems += expect(rid in msg, f"cancel line does not name check-in id {rid} as the tool returned it: {msg!r}")
    problems += expect(tool in msg, f"cancel line does not name the tool {tool} that set the check-in: {msg!r}")
    for phrase in says:
        problems += expect(phrase.lower() in msg.lower(), f"cancel line does not say {phrase!r}: {msg!r}")
    for other in not_named:
        problems += expect(other not in msg, f"cancel line names {other}, which is not this check-in's call: {msg!r}")
    return problems


def cancel_problems(out, pr, ids=(), tool="", not_named=(), says=()):
    """The problems with out as the cancel line of pr: one Stop notice (see stop_notice) that holds the cancel text
    (cancel_text_problems), and no block. The line tells the session; it does not stop it."""
    problems = []
    msg = stop_notice(out, problems)
    if msg == "":
        return problems or ["no cancel line printed, but the PR's CI wait closed with an unfired check-in: %r" % out[:200]]
    if '"decision"' in out:
        problems.append("the cancel line blocks the Stop, want a notice only: %r" % out[:200])
    return problems + cancel_text_problems(msg, pr, ids=ids, tool=tool, not_named=not_named, says=says)


def cancel_line(source, pr, **want):
    """Run the Stop check on source, with no network (path_first), and return the problems with its output as the
    cancel line of pr."""
    problems, out = ci_run(source, path_first=gh_open_path())
    return problems + cancel_problems(out, pr, **want)


@case
def CI121_gh_pr_merge_names_the_pr_and_the_id_the_tool_returned():
    """CI121. a gh pr merge that closes a CI wait with an unfired CronCreate check-in prints one notice line in
    hookSpecificOutput.additionalContext that names the PR, the id the tool returned (and not the call's own tool_use
    id), and CronCreate, and says to delete it. Control: the same session without the merge prints nothing, so the
    merge is what prints the line"""
    recs, call_id = cron_set(RET_A)
    base = [ready()] + recs
    problems = cancel_line(base + [gh_merge()], CI_PR, ids=[RET_A], tool="CronCreate",
                           not_named=[call_id], says=["delete"])
    return problems + ["control: " + p for p in expect_silent(base, path_first=gh_open_path())]


@case
def CI122_merge_tool_names_the_pr_and_the_id_the_tool_returned():
    """CI122. the merge tool (bin/merge N --confirm) that closes a CI wait with an unfired CronCreate check-in prints
    the same line, though its result reads "merged as <sha>": open_ci_wait reads the call, not that result. Control:
    the same session without the merge prints nothing"""
    recs, call_id = cron_set(RET_A)
    base = [ready()] + recs
    problems = cancel_line(base + answered(merge_bin(CI_PR), "merged as %s" % CI_SHA), CI_PR, ids=[RET_A],
                           tool="CronCreate", not_named=[call_id], says=["delete"])
    return problems + ["control: " + p for p in expect_silent(base, path_first=gh_open_path())]


RET_OTHER = "5c1e0a33"  # the id of a CronCreate check-in whose text names CI_OTHER_PR (CI123 to CI125)
RET_BOTH = "5c1e0a34"  # the id of a CronCreate check-in whose text names CI_PR and CI_OTHER_PR (CI123, CI124)
RET_LATE, RET_AGAIN, RET_DRAFT = "5c1e0a35", "5c1e0a36", "5c1e0a37"  # CI125: set after an enqueue, after a second ready call, and under a draft wait


@case
def CI123_merge_lists_no_checkin_whose_text_names_another_pr():
    """CI123. a merge of CI_PR by bin/merge lists no CronCreate check-in set while CI_PR's ready wait was open whose text
    names CI_OTHER_PR: the owed rows of a wait that names a number skip the text test, so that check-in was listed under
    CI_PR. A check-in that names CI_PR and CI_OTHER_PR is not listed either while only CI_PR merged: it may still be the
    wake of CI_OTHER_PR. It is listed once the turn holds a merge of both, in either order. "PRs <other>" and
    "PR: <other>" name CI_OTHER_PR too, and "PRs <n>, <other>" names both, so it is listed only once both merged. The
    repo forms "owner/repo#<other>" and "repo#<other>" name CI_OTHER_PR too, alone or beside "PR <n>", while
    "owner/repo#<n>" alone names CI_PR and is listed. A check-in that names both is listed at the second merge when the two
    merged in different turns. Control: a check-in that names CI_PR, set in the same wait, is listed,
    and the line names no other id"""
    other, _ = cron_set(RET_OTHER, pr=CI_OTHER_PR)
    problems = expect_silent([ready()] + other + answered(merge_bin(CI_PR), "merged as %s" % CI_SHA),
                             path_first=gh_open_path())
    both, both_call = cron_set(RET_BOTH, text="CI check on PR %s and PR %s" % (CI_PR, CI_OTHER_PR))
    problems += ["names both, one merged: " + p for p in expect_silent(
        [ready()] + both + answered(merge_bin(CI_PR), "merged as %s" % CI_SHA), path_first=gh_open_path())]
    for order in ((CI_PR, CI_OTHER_PR), (CI_OTHER_PR, CI_PR)):
        merges = [r for n in order for r in answered(merge_bin(n), "merged as %s" % CI_SHA)]
        problems += ["names both, both merged, %s then %s: " % order + p for p in cancel_line(
            [ready()] + both + merges, CI_PR, ids=[RET_BOTH], tool="CronCreate", not_named=[both_call], says=["delete"])]
    for form in ("PRs %s", "PR: %s"):
        worded, _ = cron_set(RET_OTHER, text="CI check on " + form % CI_OTHER_PR)
        problems += ['names "%s", not merged: ' % (form % CI_OTHER_PR) + p for p in expect_silent(
            [ready()] + worded + answered(merge_bin(CI_PR), "merged as %s" % CI_SHA), path_first=gh_open_path())]
    listed, listed_call = cron_set(RET_BOTH, text="CI check on PRs %s, %s" % (CI_PR, CI_OTHER_PR))
    problems += ["list form, one merged: " + p for p in expect_silent(
        [ready()] + listed + answered(merge_bin(CI_PR), "merged as %s" % CI_SHA), path_first=gh_open_path())]
    problems += ["list form, both merged: " + p for p in cancel_line(
        [ready()] + listed + answered(merge_bin(CI_PR), "merged as %s" % CI_SHA)
        + answered(merge_bin(CI_OTHER_PR), "merged as %s" % CI_SHA), CI_PR, ids=[RET_BOTH], tool="CronCreate",
        not_named=[listed_call], says=["delete"])]
    for repo_form in ("%s/%s#" % (CI_OWNER, CI_REPO), "%s#" % CI_REPO):
        for text in (repo_form + CI_OTHER_PR, "PR %s and %s%s" % (CI_PR, repo_form, CI_OTHER_PR)):
            worded, _ = cron_set(RET_OTHER, text="CI check on " + text)
            problems += ['names "%s", not merged: ' % text + p for p in expect_silent(
                [ready()] + worded + answered(merge_bin(CI_PR), "merged as %s" % CI_SHA), path_first=gh_open_path())]
    mine, mine_call = cron_set(RET_A, text="CI check on %s" % PR_REF)
    problems += ["repo form of the merged PR: " + p for p in cancel_line(
        [ready()] + mine + answered(merge_bin(CI_PR), "merged as %s" % CI_SHA), CI_PR, ids=[RET_A], tool="CronCreate",
        not_named=[mine_call], says=["delete"])]
    first = [ready()] + both + answered(merge_bin(CI_PR), "merged as %s" % CI_SHA)
    problems += ["different turns, at the second merge: " + p for p in cancel_line(
        first + [prompt("now the other one")] + answered(merge_bin(CI_OTHER_PR), "merged as %s" % CI_SHA),
        "(?:%s|%s)" % (CI_PR, CI_OTHER_PR), ids=[RET_BOTH], tool="CronCreate", not_named=[both_call], says=["delete"])]
    own, own_call = cron_set(RET_A)
    return problems + ["control: " + p for p in cancel_line(
        [ready()] + other + own + answered(merge_bin(CI_PR), "merged as %s" % CI_SHA), CI_PR, ids=[RET_A],
        tool="CronCreate", not_named=[RET_OTHER, own_call], says=["delete"])]


@case
def CI124_merged_by_hand_lists_no_checkin_whose_text_names_another_pr():
    """CI124. a wait on CI_PR that the transcript leaves open, with pr_state reading CI_PR merged and no merge call in the
    transcript, lists a CronCreate check-in set for CI_OTHER_PR: the live wait's check-ins are read whole, with no text
    test. A check-in that names CI_PR and CI_OTHER_PR is not listed while pr_state reads CI_OTHER_PR open. Control: a
    check-in that names CI_PR, in the same live wait, prints the cancel line"""
    other, _ = cron_set(RET_OTHER, pr=CI_OTHER_PR)
    _, out, _, _ = stop_in_process(transcript([ready()] + other), patch={"pr_state": state_reader("merged", [])},
                                   remote=True)
    problems = expect(out.strip() == "",
                      f"a PR merged by hand listed a check-in whose text names another PR: {out[:200]!r}")
    both, _ = cron_set(RET_BOTH, text="CI check on PR %s and PR %s" % (CI_PR, CI_OTHER_PR))
    _, out, _, _ = stop_in_process(transcript([ready()] + both),
                                   patch={"pr_state": state_reader({CI_PR: "merged"}, [])}, remote=True)
    problems += expect(out.strip() == "",
                       f"a PR merged by hand listed a check-in that also names an open PR: {out[:200]!r}")
    own, own_call = cron_set(RET_A)
    _, out, _, _ = stop_in_process(transcript([ready()] + other + own), patch={"pr_state": state_reader("merged", [])},
                                   remote=True)
    return problems + ["control: " + p for p in cancel_problems(out, CI_PR, ids=[RET_A], tool="CronCreate",
                                                                 not_named=[RET_OTHER, own_call], says=["delete"])]


@case
def CI125_enqueued_merge_lists_no_checkin_and_prints_no_cancel_line():
    """CI125. a bin/merge whose result is the merge tool's enqueue line (MERGE_ENQUEUED_LINE in hooks/shared_names.py,
    "merge: enqueued, not merged.") merged nothing, so the Stop lists no check-in and prints no cancel line. A
    `merge N --confirm` run in the background is no merge either: its launch result shows no outcome, and it may end at an
    enqueue or a refusal. A later turn's foreground `merge N --confirm` that prints "merged as <sha>" after the enqueue is
    the merge, so the check-in is listed then. So is a check-in that names CI_PR and was set after the enqueue line with no
    new ready call. A PR enqueued twice, with a new ready call and check-in between, lists both check-ins at its merge (the
    second enqueue also as a `gh pr merge` that names no number, run in the background, which keeps the first one's wait), and
    a draft wait's check-in that both of those waits hold is listed once. Control: the same call in the foreground with
    "merged as <sha>" prints the cancel line (CI122's shape). The claim line of a confirm (testing/claim_line.py) merged
    nothing either, so it lists no check-in. In a cloud session the claim line of a merge call also opens a wait for the new
    head, whatever came before it: a `gh pr ready` and its green line, a `merge N --ready` with or without its green line,
    or nothing. With no later check-in it blocks for one, naming CI_PR; a check-in set after it, or a later enqueue line,
    keeps the Stop silent. A desktop session opens no such wait: the CI watcher covers it. The claim line in the output of a
    call that is no merge call opens no wait"""
    recs, call_id = cron_set(RET_A)
    queued = "merge: enqueued, not merged. The merge queue merges the pull request when its group run is green."
    problems = expect_silent([ready()] + recs + answered(merge_bin(CI_PR), queued), path_first=gh_open_path())
    claimed = claim_line(CI_PR, "feat-own", GU_PUSHED_SHA) + " (the claim step's cite)"
    run_problems, out = ci_run([ready()] + recs + answered(merge_bin(CI_PR), claimed), path_first=gh_open_path())
    problems += ["the claim line: " + p for p in run_problems
                 + expect(RET_A not in out, "a confirm that only pushed a claim lists the check-in: %r" % out[:400])]
    green = [ready(), prompt(green_on(CI_SHA))]
    problems += ["green, no claim line: " + p for p in expect_silent(green, path_first=gh_open_path())]
    marked = merge_ready(READY_NOW)
    for label, before in (("`gh pr ready` and its green line", green), ("`merge --ready`", marked),
                          ("`merge --ready` and its green line", marked + [prompt(green_on(CI_SHA))]),
                          ("nothing", [])):
        step = before + answered(merge_bin(CI_PR), claimed)
        shape = ["the claim line: " + p for p in expect_block(step)]
        shape += ["a check-in after the claim line: " + p
                  for p in expect_silent(step + cron_set(RET_LATE)[0], path_first=gh_open_path())]
        shape += ["the claim line, then the enqueue line: " + p
                  for p in expect_silent(step + answered(merge_bin(CI_PR), queued), path_first=gh_open_path())]
        shape += ["the claim line on desktop: " + p
                  for p in expect_silent(desktop(step), path_first=gh_open_path(), remote=False)]
        problems += ["after %s, %s" % (label, p) for p in shape]
    problems += ["the claim line in the output of a call that is no merge: " + p for p in expect_silent(
        marked + answered(shell("cat /tmp/merge.log"), claimed), path_first=gh_open_path())]
    launch = merge_bin(CI_PR, background=True)
    job = "bgconfirm%s" % CI_PR
    launched = started(launch["message"]["content"][0]["id"], job, win_path(job), False)
    problems += ["merge run in the background: " + p for p in expect_silent(
        [ready()] + recs + [launch, launched, attachment_notice(job)], path_first=gh_open_path())]
    problems += ["enqueued, then merged in a later turn: " + p for p in cancel_line(
        [ready()] + recs + answered(merge_bin(CI_PR), queued) + [prompt("is it in yet?")]
        + answered(merge_bin(CI_PR), "merged as %s" % CI_SHA), CI_PR, ids=[RET_A], tool="CronCreate",
        not_named=[call_id], says=["delete"])]
    late, late_call = cron_set(RET_LATE)
    problems += ["check-in set after the enqueue line: " + p for p in cancel_line(
        [ready()] + answered(merge_bin(CI_PR), queued) + late + [prompt("is it in yet?")]
        + answered(merge_bin(CI_PR), "merged as %s" % CI_SHA), CI_PR, ids=[RET_LATE], tool="CronCreate",
        not_named=[late_call], says=["delete"])]
    drafted, drafted_call = cron_set(RET_DRAFT)
    again, again_call = cron_set(RET_AGAIN)
    bare = call(cid(), "gh pr merge --squash", background=True, desc="Merge the PR")
    bare_job = "bgbare%s" % CI_PR
    bare_started = started(bare["message"]["content"][0]["id"], bare_job, win_path(bare_job), False)
    # "check CI" names no PR, so only the kept first wait can list it.
    plain, plain_call = cron_set(RET_A, text="check CI")
    for label, first, first_call, second in (
            ("by number", recs, call_id, answered(merge_bin(CI_PR), queued)),
            ("with no number", plain, plain_call, [bare, bare_started, attachment_notice(bare_job)])):
        twice = (opened("gh", check_in=False) + drafted + [ready()] + first + answered(merge_bin(CI_PR), queued)
                 + [ready()] + again + second + [prompt("is it in yet?")]
                 + answered(merge_bin(CI_PR), "merged as %s" % CI_SHA))
        run_problems, out = ci_run(twice, path_first=gh_open_path())
        run_problems += cancel_problems(out, CI_PR, ids=[RET_A, RET_AGAIN, RET_DRAFT], tool="CronCreate",
                                        not_named=[first_call, again_call, drafted_call], says=["delete"])
        run_problems += expect(out.count(RET_DRAFT) <= 1,
                               "a check-in that two waits hold is listed more than once: %r" % out[:400])
        problems += ["enqueued twice, the second %s: " % label + p for p in run_problems]
    return problems + ["control, merged: " + p for p in cancel_line(
        [ready()] + recs + answered(merge_bin(CI_PR), "merged as %s" % CI_SHA), CI_PR, ids=[RET_A],
        tool="CronCreate", not_named=[call_id], says=["delete"])]


RET_GLUED, RET_GLUED_LOWER = "5c1e0a26", "5c1e0a27"  # the ids of check-ins whose text names CI_PR glued to its letters (CI126)
RET_BARE, RET_SHORT, RET_LONG = "5c1e0a28", "5c1e0a29", "5c1e0a2a"  # CI126's controls: a check-in with no PR number, one naming the short number, one naming the longer number that starts with it
RET_DASH_CI, RET_DASH_PR, RET_UNDERSCORE = "5c1e0a2b", "5c1e0a2c", "5c1e0a2d"  # the ids of check-ins that name CI_PR with a hyphen or an underscore before its number, and CI_OTHER_PR in spaced form (CI126)
RET_STALL, RET_PLAIN = "5c1e0a2e", "5c1e0a2f"  # CI126: a stall check-in that names an open agent, and "check CI"
PR_SHORT, PR_LONG = "45", "4525"  # PR_SHORT is a token of no text that names PR_LONG, so only the number boundary tells them apart


@case
def CI126_checkin_naming_the_merged_pr_glued_to_its_letters_is_listed():
    """CI126. a check-in whose text names the merged PR glued to its letters ("CI check on PR<n>", "pr<n>", with <n> the
    merged number) waits on that PR, so a merge of that PR lists it as it lists a spaced "PR <n>" check-in. names_pr needs
    a non-word character before the digits, so the glued form reads as a PR the check-in waits on instead, and it is not
    listed. The controls also hold: the spaced form is listed; a check-in that names no PR is listed; and on a
    merge of the short number, the check-in that names the longer number is not listed while the one that names the short
    number is. A hyphen or an underscore before the number is a mention too: "CI-<n> and PR <other>", "PR-<n> and PR <other>"
    and "PR_<n> and PR <other>" name both, so a merge of <n> alone lists none of them, and merges of <n> and <other> in one
    turn list all three. A check-in that names only <other>, as "PR <other>", "PR-<other>" or "PR_<other>", is not listed
    on a merge of <n>. A stall check-in, which names an open agent and no PR, waits on the agent, so a merge of <n> does
    not list it, while "check CI" beside it is listed"""
    problems = []
    glued, glued_call = cron_set(RET_GLUED, text="CI check on PR%s" % CI_PR)
    lower, lower_call = cron_set(RET_GLUED_LOWER, text="pr%s" % CI_PR)
    merged = answered(merge_bin(CI_PR), "merged as %s" % CI_SHA)
    problems += cancel_line([ready()] + glued + lower + merged, CI_PR, ids=[RET_GLUED, RET_GLUED_LOWER],
                            tool="CronCreate", not_named=[glued_call, lower_call], says=["delete"])
    other = " and PR %s" % CI_OTHER_PR
    dash_ci, dash_ci_call = cron_set(RET_DASH_CI, text="CI-%s%s" % (CI_PR, other))
    dash_pr, dash_pr_call = cron_set(RET_DASH_PR, text="PR-%s%s" % (CI_PR, other))
    under, under_call = cron_set(RET_UNDERSCORE, text="PR_%s%s" % (CI_PR, other))
    only_other, only_other_call = cron_set(RET_OTHER, pr=CI_OTHER_PR)
    dashed = [ready()] + dash_ci + dash_pr + under
    problems += ["hyphen or underscore before the number, one merged: " + p for p in expect_silent(
        dashed + only_other + merged, path_first=gh_open_path())]
    problems += ["hyphen or underscore before the number, both merged: " + p for p in cancel_line(
        dashed + merged + answered(merge_bin(CI_OTHER_PR), "merged as %s" % CI_SHA), CI_PR,
        ids=[RET_DASH_CI, RET_DASH_PR, RET_UNDERSCORE], tool="CronCreate",
        not_named=[dash_ci_call, dash_pr_call, under_call], says=["delete"])]
    for form in ("PR-%s", "PR_%s"):
        alone, _ = cron_set(RET_OTHER, text=form % CI_OTHER_PR)
        problems += ['"%s" alone, not merged: ' % (form % CI_OTHER_PR) + p for p in expect_silent(
            [ready()] + alone + merged, path_first=gh_open_path())]
    aid = agent_id(1)
    stall, _ = cron_set(RET_STALL, text="check agent %s" % aid)
    plain, plain_call = cron_set(RET_PLAIN, text="check CI")
    folder = new_dir()
    launch, spec = background_agent(folder, aid, agent_step(aid), 0)
    path = transcript([ready()] + stamped(launch, 60) + stall + plain + merged, agents=[spec], folder=folder)
    problems += ["stall check-in beside check CI: " + p for p in cancel_line(
        path, CI_PR, ids=[RET_PLAIN], tool="CronCreate", not_named=[RET_STALL, plain_call], says=["delete"])]
    spaced, spaced_call = cron_set(RET_A, text="CI check on PR %s" % CI_PR)
    problems += ["control, spaced: " + p for p in cancel_line(
        [ready()] + spaced + merged, CI_PR, ids=[RET_A], tool="CronCreate", not_named=[spaced_call], says=["delete"])]
    bare, bare_call = cron_set(RET_BARE, text="CI check")
    problems += ["control, no PR number: " + p for p in cancel_line(
        [ready()] + bare + merged, CI_PR, ids=[RET_BARE], tool="CronCreate", not_named=[bare_call], says=["delete"])]
    short, short_call = cron_set(RET_SHORT, text="CI check on PR %s" % PR_SHORT)
    long_, long_call = cron_set(RET_LONG, text="CI check on PR %s" % PR_LONG)
    merged_short = answered(merge_bin(PR_SHORT), "merged as %s" % CI_SHA)
    problems += ["control, PR 45 with PR 4525 open: " + p for p in cancel_line(
        [ready(PR_SHORT)] + long_ + short + merged_short, PR_SHORT, ids=[RET_SHORT], tool="CronCreate",
        not_named=[RET_LONG, short_call, long_call], says=["delete"])]
    return problems


@case
def CI127_block_names_every_checkin_tool_from_the_constant():
    """CI127. a ready call with no check-in blocks, and the block's reason names every tool in CI_CHECKIN_TOOLS, read
    from the module under test (hooks/stall_watch.py), not send_later alone. The block itself is CI02's control, which
    passes on the code as it is"""
    names = load_module("stall_watch_names").CI_CHECKIN_TOOLS
    problems = expect(len(names) > 0, "CI_CHECKIN_TOOLS is empty, so the block has no tool to name")
    run_problems, out = ci_run([prompt("merge when green"), ready()])
    problems += run_problems
    reason = block_reason(out, problems)
    if reason is None:
        return problems
    for tool in names:
        problems += expect(tool in reason, f"block reason does not name check-in tool {tool}: {reason!r}")
    return problems


PR_REF = "%s/%s#%s" % (CI_OWNER, CI_REPO, CI_PR)  # how the app names the PR in its results
OTHER_REF = "%s/%s#%s" % (CI_OWNER, CI_REPO, CI_OTHER_PR)
PR_URL = "https://github.com/%s/%s/pull/%s" % (CI_OWNER, CI_REPO, CI_PR)
OTHER_URL = "https://github.com/%s/%s/pull/%s" % (CI_OWNER, CI_REPO, CI_OTHER_PR)


def desktop(items):
    """The records of a desktop session: each carries "entrypoint": "claude-desktop", as the app writes them."""
    return [dict(rec, entrypoint="claude-desktop") if isinstance(rec, dict) else rec for rec in items]


def app_call(name, inp, text, is_error=False):
    """A call of the app's PR watcher (mcp__ccd_pr__<name>) and its result, in file order. text is the one text block
    the app returns."""
    rec = tool_call("mcp__ccd_pr__" + name, inp)
    call_id = rec["message"]["content"][0]["id"]
    result = {"type": "user", "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": call_id, "content": [{"type": "text", "text": text}],
         "is_error": is_error}]}}
    return [rec, result]


def bind_text(ref):
    """bind_pr's result for a PR ref (owner/repo#n), as the app words it."""
    return ("Bound %s to this session. To have the app watch it, turn on Auto-fix with set_monitor if the user asked "
            "for that." % ref)


def monitor_text(ref):
    """set_monitor's result for a PR ref, as the app words it."""
    return ("Auto-fix is on for %s: the app will wake this session with a `<ci-monitor-event>` on CI failures, merge "
            "conflicts and new review comments. No need to poll CI." % ref)


def status_text(monitored):
    """get_status's result for the bound PR: the keys the app returns, with auto_fix on or off."""
    return json.dumps({"bound": True, "pr": {"number": int(CI_PR), "url": PR_URL, "repo": "%s/%s" % (CI_OWNER, CI_REPO),
                                             "host": "github.com", "state": "open", "draft": False},
                       "monitor": {"auto_fix": monitored, "address_comments": monitored, "auto_merge": False,
                                   "auto_archive_on_close": False}}, indent=2)


def desktop_wait(*app, ready_rec=None):
    """A desktop session: the prompt, the PR opened and marked ready (ready_rec, or a bare gh pr ready), then the
    app's records in app."""
    return desktop([prompt("merge when green"), ready() if ready_rec is None else ready_rec] + list(app))


# The desktop app has no create_trigger on macOS (measured: none in 1348 sessions) and no send_later. Its green check-in is a timer:
# CronCreate with recurring false first, ScheduleWakeup where CronCreate is not there. A live timer makes the app refuse
# start_session, so the block says to delete a CronCreate with CronDelete first (decision ci-wait-reads-run-status).
# A block may say "no send_later", the one absent mention, and names no other check-in route.
DESKTOP_CHECKIN_TOOLS = ("CronCreate", "ScheduleWakeup")
DESKTOP_ABSENT_CHECKIN = "send_later"
DESKTOP_NOT_A_ROUTE = "create_trigger"


def desktop_remedy_problems(out, pr=CI_PR, not_named=()):
    """The problems with the one block a desktop session prints, read for the remedy: block_problems (one block that
    names pr and a desktop timer), then the reason names Auto-fix, and Auto-fix comes before any check-in tool. The
    first check-in tool the reason names is CronCreate, ScheduleWakeup is named too, and the reason says recurring is
    false and names CronDelete once, between CronCreate and ScheduleWakeup. create_trigger is named nowhere. The one
    absent mention, "no send_later", is not a check-in. Any other mention of send_later fails."""
    problems = block_problems(out, pr, not_named, must_name=DESKTOP_CHECKIN_TOOLS)
    if out.strip() == "":
        return problems  # no block printed: that one cause is the whole report
    reason = block_reason(out, problems)
    if reason is None:
        return problems
    tools = load_module("stall_watch_names").CI_CHECKIN_TOOLS
    asked = reason.replace("no " + DESKTOP_ABSENT_CHECKIN, "absent")
    problems += expect(DESKTOP_ABSENT_CHECKIN not in asked,
                       f"desktop block reason names send_later other than as absent: {reason!r}")
    problems += expect(DESKTOP_NOT_A_ROUTE not in reason,
                       f"desktop block reason names create_trigger, which the desktop app does not have: {reason!r}")
    auto = asked.find("Auto-fix")
    problems += expect(auto >= 0, f"desktop block reason does not name Auto-fix: {reason!r}")
    named = sorted((asked.find(tool), tool) for tool in tools if tool in asked)
    problems += expect(bool(named) and named[0][1] == DESKTOP_CHECKIN_TOOLS[0],
                       f"desktop block reason does not name CronCreate as its first check-in tool: {reason!r}")
    problems += expect(DESKTOP_CHECKIN_TOOLS[1] in reason,
                       f"desktop block reason does not name ScheduleWakeup as the timer where CronCreate is absent: {reason!r}")
    problems += expect(re.search(r"recurring\W+(?:is\W+)?false", reason) is not None,
                       f"desktop block reason does not say the CronCreate timer has recurring false: {reason!r}")
    delete_at = reason.find("CronDelete")
    problems += expect(reason.find(DESKTOP_CHECKIN_TOOLS[0]) < delete_at < reason.find(DESKTOP_CHECKIN_TOOLS[1]),
                       f"desktop block reason does not name CronDelete in the CronCreate clause, before ScheduleWakeup: {reason!r}")
    problems += expect(reason.count("CronDelete") == 1,
                       f"desktop block reason does not name CronDelete exactly once: {reason!r}")
    if auto >= 0 and named:
        problems += expect(auto < named[0][0], f"desktop block reason names a check-in tool before Auto-fix: {reason!r}")
    return problems


def covers_red(reason):
    """True when one sentence of the reason names Auto-fix and red together. Sentences end at a ., ! or ? followed by a
    space, so a colon or a semicolon does not split one."""
    return any("Auto-fix" in sentence and re.search(r"\bred\b", sentence)
               for sentence in re.split(r"(?<=[.!?])\s+", reason))


def covers_red_problems(out):
    """The problems with the block's reason saying Auto-fix covers red. The detector's scope is checked first, on two
    literals: a good sentence passes, and today's unwatched remedy text does not. Then the reason itself."""
    good = "Auto-fix is on for this PR: it covers red CI, merge conflicts and review comments, with no timer."
    unwatched = ("First turn on Auto-fix for this PR: call mcp__ccd_pr__set_monitor with auto_fix true. It arms no timer, "
                 "so the app still takes start_session, and it wakes this session on a red check, a merge conflict or a "
                 "review comment. A push that Auto-fix makes is a new head.")
    problems = expect(covers_red(good) and not covers_red(unwatched),
                      "scope: covers_red does not tell a sentence that names Auto-fix covers red from the unwatched text")
    reason = block_reason(out, [])
    if reason is None:
        return problems
    return problems + expect(covers_red(reason), f"block reason does not say Auto-fix covers red: {reason!r}")


def uncovered_red_problems(out):
    """The problems with an unwatched desktop block's reason saying Auto-fix covers red. Auto-fix is off for this PR (no
    watcher, Auto-fix off, or another repo's PR with the same number), so no wake on red: the reason must not say it."""
    reason = block_reason(out, [])
    if reason is None:
        return []
    return expect(not covers_red(reason), f"unwatched block reason says Auto-fix covers red: {reason!r}")


def desktop_block(source, pr=CI_PR, not_named=(), watched=False):
    """The one timer block of a desktop session in a cloud run (ci_run, remote by default), then the remedy checks of
    desktop_remedy_problems. A local or desktop run prints the Auto-fix ask instead (autofix_ask). watched: the app
    watches this PR (Auto-fix on), so the reason must also say Auto-fix covers red (covers_red_problems). Unwatched,
    the reason must not say it (uncovered_red_problems)."""
    run_problems, out = ci_run(source)
    problems = run_problems + desktop_remedy_problems(out, pr, not_named)
    return problems + (covers_red_problems(out) if watched else uncovered_red_problems(out))


def watched_block_problems(source, pr=CI_PR, remote=True):
    """The problems with the one block of a desktop wait that has a check-in and no Auto-fix on (the app's watch is
    off, or was never turned on). The block names pr and Auto-fix. It names no check-in tool, since one is set, and it
    does not say no check-in is set, which would be false here. A check-in does not turn Auto-fix on, so the block
    stays."""
    run_problems, out = ci_run(source, remote=remote)
    return run_problems + watched_out_problems(out, pr)


def watched_out_problems(out, pr=CI_PR):
    """The problems with out as the one block of a desktop wait that has a check-in and no Auto-fix on (see
    watched_block_problems, which runs the check). A case that stubs pr_state runs the check in process and reads out
    here. pr is the PR the block names, or THIS_BRANCH for a wait from a bare ready call."""
    if out.strip() == "":
        return ["no CI block printed, want one naming %s and Auto-fix" % pr]
    problems = []
    reason = block_reason(out, problems)
    if reason is None:
        return problems
    problems += expect(re.search(r"(?<!\w)%s(?!\w)" % re.escape(pr), reason) is not None,
                       f"block reason does not name {pr}: {reason!r}")
    problems += expect("Auto-fix" in reason, f"block reason does not name Auto-fix: {reason!r}")
    problems += expect("no check-in is set" not in reason,
                       f"block reason says no check-in is set, though one is: {reason!r}")
    return problems


CHECKIN_WORDS = ("send_later", "create_trigger", "CronCreate", "CronDelete", "ScheduleWakeup")  # the check-in tool names, short


def autofix_ask_problems(out, pr=CI_PR, not_named=()):
    """The problems with out as the one block of a desktop wait that has no check-in and no Auto-fix on: the Auto-fix
    ask (CI_REMEDY_DESKTOP_AUTOFIX, for pr), which the Stop prints in place of the timer. The reason holds the ask's text
    for pr and names no check-in tool, since the ask arms no timer. pr is the PR it names, or "(this branch)" for a bare
    ready call. No number in not_named appears in the reason."""
    if out.strip() == "":
        return ["no Auto-fix ask printed, want one naming %s" % pr]
    problems = []
    reason = block_reason(out, problems)
    if reason is None:
        return problems
    ask = load_module().CI_REMEDY_DESKTOP_AUTOFIX % pr
    problems += expect(ask in reason, f"block reason does not hold the Auto-fix ask for {pr}: {reason!r}")
    for other in not_named:
        problems += expect(re.search(r"\b%s\b" % other, reason) is None,
                           f"block reason names PR {other}, which has a closed wait: {reason!r}")
    named = [word for word in CHECKIN_WORDS if word in reason]
    problems += expect(not named, f"the Auto-fix ask block names a check-in tool {named}: {reason!r}")
    return problems


def autofix_ask(source, pr=CI_PR, not_named=()):
    """The one block of a desktop wait that has no check-in and no Auto-fix on, run as a local or desktop session
    (remote False). The block is the Auto-fix ask (autofix_ask_problems)."""
    run_problems, out = ci_run(source, remote=False)
    return run_problems + autofix_ask_problems(out, pr, not_named)


def unavailable_text(ref):
    """set_monitor's error when Auto-fix cannot be enabled for a PR ref: the app's own wording, a PreToolUse hook error
    with is_error true, as local transcripts hold it. A check-in cannot clear this block, so the Stop must not hold."""
    return ("PreToolUse:mcp__ccd_pr__set_monitor hook error: %s is shown in this session, but its repository could "
            "not be matched to this session's folders, so Auto-fix can't be enabled for it. Tell the user that they can "
            "count it as this session's work themselves (\"Linked by Claude\" on its row in the app), which works at "
            "once." % ref)


@case
def CI128_bind_of_this_pr_alone_still_blocks():
    """CI128. a desktop session whose app binds this PR (mcp__ccd_pr__bind_pr, no error) and turns nothing on has no
    watcher: the bind's own result says Auto-fix needs set_monitor. The ready wait is open with no check-in, so the one
    block is the Auto-fix ask for this PR (autofix_ask_problems), and it names no timer. Desktop session (remote False)"""
    return autofix_ask(desktop_wait(*app_call("bind_pr", {"url": PR_URL}, bind_text(PR_REF))), pr=CI_PR)


@case
def CI129_set_monitor_of_this_pr_in_a_desktop_session_is_silent_for_green_and_red():
    """CI129. a desktop session whose app turns on Auto-fix for this PR (mcp__ccd_pr__set_monitor, no error) and a
    ready wait with no check-in: the watcher covers the wait (Auto-fix on, and the watcher wakes on green), so the Stop
    prints nothing. Desktop session (remote False). With a CronCreate check-in it stays silent. Control: with no watcher
    call, the same session gets the Auto-fix ask (autofix_ask)"""
    inp = {"url": PR_URL, "auto_fix": True, "address_comments": True}
    problems = expect_silent(desktop_wait(*app_call("set_monitor", inp, monitor_text(PR_REF))), remote=False)
    checked = desktop_wait(*app_call("set_monitor", inp, monitor_text(PR_REF)), checkin("CronCreate"))
    problems += ["with a CronCreate check-in: " + p for p in expect_silent(checked, remote=False)]
    return problems + ["control, no watcher call: " + p for p in autofix_ask(desktop_wait(), pr=CI_PR)]


@case
def CI130_pr_merged_by_hand_closes_the_wait_before_the_ask():
    """CI130. the owner merged the PR by hand, so no merge is in the transcript. A wait with an unfired check-in reads
    the PR's state once (pr_state, injected here): merged closes the wait, so no block prints and the check-in gets the
    cancel line. Control: a desktop wait with no check-in reads the PR state once, and with the PR open its one block is
    the Auto-fix ask (autofix_ask_problems), run as a desktop session (remote False). Second control: an uncovered block, a
    cloud ready wait with no check-in, reads the PR state once, and with the PR open prints its block"""
    recs, call_id = cron_set(RET_A)
    reads = []

    def merged(repo, number):
        reads.append(str(number))
        return "merged"

    _, out, _, _ = stop_in_process(transcript([ready()] + recs), patch={"pr_state": merged}, remote=True)
    problems = expect('"block"' not in out, f"a block printed for a PR merged by hand: {out[:200]!r}")
    problems += expect(reads == [CI_PR], f"the PR state was read {reads!r}, want one read of PR {CI_PR}")
    problems += cancel_problems(out, CI_PR, ids=[RET_A], tool="CronCreate", not_named=[call_id], says=["delete"])
    bare_reads = []

    def still_open(repo, number):
        bare_reads.append(str(number))
        return "open"

    _, bare_out, _, _ = stop_in_process(transcript(desktop([ready()])), patch={"pr_state": still_open}, remote=False)
    problems += ["control, desktop with no check-in: " + p for p in autofix_ask_problems(bare_out, pr=CI_PR)]
    problems += expect(bare_reads == [CI_PR],
                       f"the PR state was read {bare_reads!r} for a desktop wait with no check-in, want one read of PR {CI_PR}")
    uncovered_reads = []

    def open_pr(repo, number):
        uncovered_reads.append(str(number))
        return "open"

    _, uncovered_out, _, _ = stop_in_process(transcript([ready()]), patch={"pr_state": open_pr}, remote=True)
    problems += expect('"block"' in uncovered_out, f"a cloud ready wait with no check-in printed no block: {uncovered_out[:200]!r}")
    return problems + expect(uncovered_reads == [CI_PR],
                             f"the PR state was read {uncovered_reads!r} for an uncovered wait, want one read of PR {CI_PR}")


@case
def CI131_get_status_bound_and_monitored_is_silent():
    """CI131. a desktop session whose get_status (mcp__ccd_pr__get_status, no error) reports this PR bound with
    monitor.auto_fix on: the watcher covers the ready wait, so the Stop prints nothing, with no check-in. Desktop
    session (remote False). Control: with no watcher call, the same session gets the Auto-fix ask (autofix_ask)"""
    problems = expect_silent(desktop_wait(*app_call("get_status", {}, status_text(True))), remote=False)
    return problems + ["control, no watcher call: " + p for p in autofix_ask(desktop_wait(), pr=CI_PR)]


@case
def CI132_bind_of_another_pr_asks_for_this_one():
    """CI132. a desktop session that binds a different PR does not watch this one: the ready wait for this PR is open
    with no check-in, so the one block is the Auto-fix ask for this PR, and it does not name the other"""
    return autofix_ask(desktop_wait(*app_call("bind_pr", {"url": OTHER_URL}, bind_text(OTHER_REF))),
                       pr=CI_PR, not_named=[CI_OTHER_PR])


@case
def CI133_errored_bind_of_this_pr_still_asks_for_auto_fix():
    """CI133. a desktop session whose bind_pr of this PR returned an error did not bind it: the open ready wait gets the
    Auto-fix ask (autofix_ask)"""
    rec = app_call("bind_pr", {"url": PR_URL}, "bind_pr failed: no access to %s" % PR_REF, is_error=True)
    return autofix_ask(desktop_wait(*rec), pr=CI_PR)


@case
def CI134_get_status_with_nothing_bound_still_asks_for_auto_fix():
    """CI134. a desktop session whose get_status reports no PR bound (bound false) has no watcher: the open ready wait
    gets the Auto-fix ask (autofix_ask)"""
    text = json.dumps({"bound": False, "message": "No pull request is bound to this session.",
                       "monitor": {"auto_archive_on_close": False}}, indent=2)
    return autofix_ask(desktop_wait(*app_call("get_status", {}, text)), pr=CI_PR)


@case
def CI135_bound_pr_without_auto_fix_asks_then_a_check_in_still_blocks():
    """CI135. a desktop session whose get_status reports this PR bound with monitor.auto_fix off is bound but not
    watched: with no check-in the Stop asks for Auto-fix (autofix_ask). With a CronCreate check-in set it still blocks,
    naming Auto-fix: a timer does not turn Auto-fix on (watched_block_problems)"""
    status = app_call("get_status", {}, status_text(False))
    problems = autofix_ask(desktop_wait(*status), pr=CI_PR)
    checked = desktop_wait(*status, checkin("CronCreate"))
    return problems + ["with a check-in: " + p for p in watched_block_problems(checked, remote=False)]


@case
def CI136_local_ready_with_a_bind_is_silent_and_desktop_asks():
    """CI136. a local session (no "entrypoint": "claude-desktop") that binds this PR and then marks it ready has a
    watched wait, opened by the ready call: the Stop prints nothing, since the bind is not what the wait needs. Desktop
    session (remote False). Control: the same bind and ready in a desktop session gets the Auto-fix ask (autofix_ask)"""
    items = [prompt("merge when green"), ready()] + app_call("bind_pr", {"url": PR_URL}, bind_text(PR_REF))
    problems = expect_silent(items, remote=False)
    return problems + ["control, desktop: " + p for p in autofix_ask(desktop(items), pr=CI_PR)]


@case
def CI137_open_wait_in_a_desktop_session_with_no_watcher_call_asks_for_auto_fix():
    """CI137. an open CI wait, no app watcher call, in a desktop session: the Auto-fix ask still fires. Two waits: a
    ready PR's (desktop_wait), and a draft PR the session opened with no check-in, whose create opens the wait the same
    way (CI151). Both run as a desktop session (remote False). The ready PR's wait with a CronCreate check-in set still
    blocks, since no call turned Auto-fix on (watched_block_problems)"""
    draft = desktop([prompt("merge when green")] + opened("gh", head=OWN_HEAD, check_in=False))
    problems = autofix_ask(desktop_wait(), pr=CI_PR) + ["draft create: " + p for p in autofix_ask(draft, pr=CI_PR)]
    checked = desktop_wait(checkin("CronCreate"))
    return problems + ["ready, with a check-in: " + p for p in watched_block_problems(checked, remote=False)]


def monitor_off_text(ref):
    """set_monitor's result when Auto-fix is turned off for a PR ref. No real sample was found in local transcripts, so
    this wording is a fixture, unverified against the app."""
    return "Auto-fix is off for %s; the app will not wake this session on CI or review events." % ref


def state_reader(state, log):
    """A pr_state stand-in that answers state and records each PR number it is asked for in log. state is one answer for
    every PR, or a dict of PR number to answer, where a PR the dict leaves out is open."""
    def read(repo, number):
        log.append(str(number))
        return state.get(str(number), "open") if isinstance(state, dict) else state
    return read


@case
def CI138_set_monitor_turning_auto_fix_off_asks_then_a_check_in_still_blocks():
    """CI138. a desktop session whose set_monitor turns Auto-fix off for this PR leaves no watcher: with no check-in the
    Stop asks for Auto-fix (autofix_ask). The off result's wording is a fixture (see monitor_off_text). The Auto-fix-on
    case is CI129. With a CronCreate check-in set it still blocks (watched_block_problems)"""
    off = {"url": PR_URL, "auto_fix": False, "address_comments": False}
    problems = autofix_ask(desktop_wait(*app_call("set_monitor", off, monitor_off_text(PR_REF))), pr=CI_PR)
    checked = desktop_wait(*app_call("set_monitor", off, monitor_off_text(PR_REF)), checkin("CronCreate"))
    return problems + ["with a check-in: " + p for p in watched_block_problems(checked, remote=False)]


@case
def CI139_errored_set_monitor_of_this_pr_still_asks_for_auto_fix():
    """CI139. a desktop session whose set_monitor of this PR returned an error did not turn the watcher on: with no
    check-in the open ready wait gets the Auto-fix ask. With a CronCreate check-in set, the app's real refusal
    (unavailable_text) is silent: Auto-fix cannot be turned on for this PR, so a block could never clear"""
    inp = {"url": PR_URL, "auto_fix": True, "address_comments": True}
    rec = app_call("set_monitor", inp, "set_monitor failed: no access to %s" % PR_REF, is_error=True)
    problems = autofix_ask(desktop_wait(*rec), pr=CI_PR)
    refused = app_call("set_monitor", inp, unavailable_text(PR_REF), is_error=True)
    return problems + ["refused, with a check-in: "
                       + p for p in expect_silent(desktop_wait(*refused, checkin("CronCreate")), remote=False)]


@case
def CI140_pr_closed_by_hand_prints_no_cancel_line():
    """CI140. the PR was closed by hand, so no close is in the transcript, and pr_state reads it closed. The owner's
    rule is that a close prints no line (merge only), so the Stop prints nothing: no block and no cancel line.
    A closed PR with no check-in prints nothing too, on one read. Control: with that PR open its block prints"""
    recs, _ = cron_set(RET_A)
    reads = []
    _, out, _, _ = stop_in_process(transcript([ready()] + recs), patch={"pr_state": state_reader("closed", reads)}, remote=True)
    problems = expect(out.strip() == "", f"a PR closed by hand printed output, want none: {out[:200]!r}")
    bare_out, bare_reads = stop_reading([ready()], "closed")
    problems += expect(bare_out.strip() == "", f"a closed PR with no check-in printed, want none: {bare_out[:200]!r}")
    problems += expect(bare_reads == [CI_PR], f"no check-in: the PR state was read {bare_reads!r}, want one read")
    open_out, open_reads = stop_reading([ready()], "open")
    problems += ["control, open with no check-in: " + p for p in block_problems(open_out, pr=CI_PR)]
    return problems + expect(open_reads == [CI_PR], f"control: the PR state was read {open_reads!r}, want one read")


@case
def CI141_gh_pr_close_and_return_to_draft_print_no_cancel_line():
    """CI141. a gh pr close, or an MCP update_pull_request with state closed or draft true,
    closes or returns the PR while its CI wait holds an unfired check-in, and prints no cancel line: the line is for a merge only (owner task, 11:15 CST Nov 25).
    The merge that prints the line is CI121's case"""
    recs, _ = cron_set(RET_A)
    base = [ready()] + recs
    problems = ["gh pr close: " + p
                for p in expect_silent(base + [shell("gh pr close %s" % CI_PR)], path_first=gh_open_path())]
    problems += ["GitHub MCP close: " + p
                 for p in expect_silent(base + [mcp_pr(MCP_READY, state="closed")], path_first=gh_open_path())]
    return problems + ["return to draft: " + p
                       for p in expect_silent(base + [mcp_pr(MCP_READY, draft=True)], path_first=gh_open_path())]


@case
def CI142_fired_checkin_prints_no_cancel_line_and_no_gh_read():
    """CI142. a check-in whose fire time has passed (FIRED_AHEAD) is no timer still to delete: a live wait that holds
    it reads the PR's state for nothing and prints nothing, and a merge that closes that wait prints no cancel line
    for it. Control: the same live wait with an unfired check-in reads the state once and prints the cancel line"""
    problems = []
    recs, _ = cron_set(RET_A, fires_in=FIRED_AHEAD)
    reads = []
    _, out, _, _ = stop_in_process(transcript([ready()] + recs), patch={"pr_state": state_reader("merged", reads)}, remote=True)
    problems += expect(out.strip() == "", f"a fired check-in printed output on a live wait, want none: {out[:200]!r}")
    problems += expect(reads == [], f"a fired check-in read the PR state on a live wait: {reads!r}")
    merged_reads = []
    _, out, _, _ = stop_in_process(transcript([ready()] + recs + [gh_merge()]),
                                   patch={"pr_state": state_reader("merged", merged_reads)}, remote=True)
    problems += expect(out.strip() == "", f"a merge closed a wait with a fired check-in and printed: {out[:200]!r}")
    problems += expect(merged_reads == [], f"a merge with a fired check-in read the PR state: {merged_reads!r}")
    recs, call_id = cron_set(RET_A)
    reads = []
    _, out, _, _ = stop_in_process(transcript([ready()] + recs), patch={"pr_state": state_reader("merged", reads)}, remote=True)
    problems += ["control, unfired check-in: " + p
                 for p in cancel_problems(out, CI_PR, ids=[RET_A], tool="CronCreate", not_named=[call_id], says=["delete"])]
    return problems + expect(reads == [CI_PR], f"control: the PR state was read {reads!r}, want one read of PR {CI_PR}")


@case
def CI143_app_watch_of_another_repos_pr_with_the_same_number_does_not_silence_a_named_ready():
    """CI143. a desktop session whose ready call names its repo (gh pr ready N -R owner/repo, or an MCP
    update_pull_request with owner and repo) and whose app watches another repo's PR with the same number (set_monitor
    or get_status of other-org/other-repo#N, auto_fix on) does not watch this repo's PR, so the Stop asks for Auto-fix
    for this PR. Desktop session (remote False). Control: this repo's own set_monitor (auto_fix on) is silent, with no
    check-in, and stays silent after a CronCreate check-in"""
    other_url = "https://github.com/other-org/other-repo/pull/%s" % CI_PR
    other_ref = "other-org/other-repo#%s" % CI_PR
    inp = {"url": other_url, "auto_fix": True, "address_comments": True}
    status = json.dumps({"bound": True, "pr": {"number": int(CI_PR), "url": other_url, "repo": "other-org/other-repo",
                                               "host": "github.com", "state": "open", "draft": False},
                         "monitor": {"auto_fix": True, "address_comments": True, "auto_merge": False,
                                     "auto_archive_on_close": False}}, indent=2)
    named = [("gh pr ready -R", ready(command="gh pr ready %s -R %s/%s" % (CI_PR, CI_OWNER, CI_REPO))),
             ("MCP update_pull_request", mcp_pr(MCP_READY, draft=False))]
    problems = []
    for label, rec in named:
        problems += ["%s, set_monitor: %s" % (label, p)
                     for p in autofix_ask(desktop_wait(*app_call("set_monitor", inp, monitor_text(other_ref)),
                                                       ready_rec=rec), pr=CI_PR)]
        problems += ["%s, get_status: %s" % (label, p)
                     for p in autofix_ask(desktop_wait(*app_call("get_status", {}, status), ready_rec=rec), pr=CI_PR)]
    own = {"url": PR_URL, "auto_fix": True, "address_comments": True}
    problems += ["control, this repo's PR: " + p
                 for p in expect_silent(desktop_wait(*app_call("set_monitor", own, monitor_text(PR_REF)),
                                                     ready_rec=named[0][1]), remote=False)]
    checked = desktop_wait(*app_call("set_monitor", own, monitor_text(PR_REF)), checkin("CronCreate"),
                           ready_rec=named[0][1])
    return problems + ["control, this repo's PR with CronCreate: " + p
                       for p in expect_silent(checked, remote=False)]


@case
def CI144_cron_delete_after_the_merge_ends_the_cancel_line():
    """CI144. after a merge prints the cancel line for an unfired CronCreate check-in, a CronDelete of that id ends
    it: the next Stop prints nothing. Control: the Stop before the CronDelete prints the line"""
    recs, call_id = cron_set(RET_A)
    base = [ready()] + recs + [gh_merge()]
    problems = cancel_line(base, CI_PR, ids=[RET_A], tool="CronCreate", not_named=[call_id], says=["delete"])
    delete = tool_call("CronDelete", {"id": RET_A})
    result = tool_result(delete["message"]["content"][0]["id"], "Cancelled scheduled task %s." % RET_A)
    return problems + ["after CronDelete: " + p
                       for p in expect_silent(base + [delete, result], path_first=gh_open_path())]


@case
def CI145_bare_ready_call_matches_the_number_in_any_repo():
    """CI145. a bare gh pr ready N names no repo, so the app's set_monitor of another repo's PR with the same number
    (auto_fix on) matches it, and the Stop is silent for this PR, with no check-in. The match is the known gap of
    decision ci-wait-reads-run-status, pinned so that a change to it is a deliberate one. Desktop session (remote
    False). Control: the same bare ready call with no watcher call gets the Auto-fix ask (autofix_ask)"""
    other_url = "https://github.com/other-org/other-repo/pull/%s" % CI_PR
    other_ref = "other-org/other-repo#%s" % CI_PR
    inp = {"url": other_url, "auto_fix": True, "address_comments": True}
    problems = expect_silent(desktop_wait(*app_call("set_monitor", inp, monitor_text(other_ref))), remote=False)
    return problems + ["control, no watcher call: " + p for p in autofix_ask(desktop_wait(), pr=CI_PR)]


@case
def CI146_opened_pr_then_pending_checks_read_blocks_and_names_the_pr():
    """CI146. a PR this session opened with gh pr create, then a pending gh pr checks read of its number: the running
    read opens the wait, so Stop blocks and names the PR"""
    return expect_block(opened("gh", head=OWN_HEAD) + status_read("checks", CI_PR, "pending"))


@case
def CI147_mcp_opened_pr_then_in_progress_check_runs_on_its_head_sha_blocks():
    """CI147. a PR opened by the GitHub create_pull_request; a gh pr view of it names its head sha; then an in_progress
    check-runs read of that sha. The transcript shows the sha as the PR branch's head, so Stop blocks and names it"""
    return expect_block(opened("mcp", head=OWN_HEAD) + head_read(CI_PR, OWN_SHA)
                        + status_read("check_runs", OWN_SHA, "in_progress"))


@case
def CI148_mcp_opened_pr_then_queued_check_runs_on_its_head_sha_blocks():
    """CI148. as CI147 with a queued run: queued is a running status too, so Stop blocks and names the PR"""
    return expect_block(opened("mcp", head=OWN_HEAD) + head_read(CI_PR, OWN_SHA)
                        + status_read("check_runs", OWN_SHA, "queued"))


@case
def CI149_gh_opened_pr_then_in_progress_check_runs_on_its_head_branch_blocks():
    """CI149. a PR opened with --head feat-own, then an in_progress check-runs read of that branch: the read ties to the
    PR by its branch, so Stop blocks and names it"""
    return expect_block(opened("gh", head=OWN_HEAD) + status_read("check_runs", OWN_HEAD, "in_progress"))


@case
def CI150_mcp_opened_pr_then_run_view_naming_its_head_branch_blocks():
    """CI150. a PR opened by the GitHub create_pull_request, then an in_progress gh run view --json whose output names
    the PR's head branch and sha: the output ties the run to the PR, so Stop blocks and names it"""
    return expect_block(opened("mcp", head=OWN_HEAD)
                        + status_read("run_view", RUN_ID, "in_progress", tie=(OWN_HEAD, OWN_SHA)))


@case
def CI151_opened_draft_pr_alone_starts_a_wait():
    """CI151. a draft PR this session opened, with no check-in and no read after it, starts a wait: Stop blocks and
    names the PR. Control: the same create with a check-in after it is silent, since the check-in covers that wait"""
    run = opened("gh", head=OWN_HEAD, check_in=False)
    return expect_block(run) + ["control: " + p for p in expect_silent(run + [checkin(SEND_LATER)])]


@case
def CI152_chained_push_and_create_then_running_read_blocks():
    """CI152. a push and a gh pr create chained in one command open the PR; an in_progress check-runs read of its branch
    after that blocks and names it. A chained create is a real create, as CI39 holds for ready"""
    command = 'git push -u origin %s && gh pr create --draft --head %s --title "Lane" --body "x"' % (OWN_HEAD, OWN_HEAD)
    out = "branch '%s' set up to track 'origin/%s'.\n%s\n" % (OWN_HEAD, OWN_HEAD, OPENED_URL)
    return expect_block(opened("gh", head=OWN_HEAD, command=command, out=out)
                        + status_read("check_runs", OWN_HEAD, "in_progress"))


@case
def CI153_full_size_open_and_read_blocks_and_names_only_the_open_pr():
    """CI153. full size: 2000 text records, then 30 PRs each opened, read pending and merged, then one PR opened and read
    pending. It blocks and names only the open PR. Control: the same session without that read is silent"""
    base = [prompt("start")] + [assistant_text("step %d" % n) for n in range(2000)]
    closed = []
    for i in range(30):
        number = str(1000 + i)
        closed.append(number)
        base += opened("gh", number=number, head="feat-%d" % i) + status_read("checks", number, "pending")
        base.append(shell("gh pr merge %s --squash" % number))
    base += opened("gh", head=OWN_HEAD)
    return expect_block(base + status_read("checks", CI_PR, "pending"), not_named=closed) \
        + ["control: " + p for p in expect_silent(base)]


@case
def CI154_completed_checks_read_of_the_same_pr_closes_the_wait():
    """CI154. a completed gh pr checks read of the same PR closes the running wait: silent. Control: the running read
    alone blocks and names the PR"""
    run = opened("gh", head=OWN_HEAD) + status_read("checks", CI_PR, "pending")
    return silent_with_control(run + status_read("checks", CI_PR, "pass"), run)


@case
def CI155_completed_check_runs_read_closes_the_wait():
    """CI155. a completed check-runs read of the same branch closes the running wait: silent. Control: the running read
    alone blocks and names the PR"""
    run = opened("gh", head=OWN_HEAD) + status_read("check_runs", OWN_HEAD, "in_progress")
    return silent_with_control(run + status_read("check_runs", OWN_HEAD, "completed"), run)


@case
def CI156_gh_pr_merge_of_the_pr_closes_the_wait():
    """CI156. gh pr merge of the waited PR closes the running wait: silent. Control: the running read alone blocks"""
    run = opened("gh", head=OWN_HEAD) + status_read("checks", CI_PR, "pending")
    return silent_with_control(run + [shell("gh pr merge %s --squash" % CI_PR)], run)


@case
def CI157_mcp_merge_of_the_pr_closes_the_wait():
    """CI157. a GitHub merge_pull_request of the waited PR closes the running wait: silent. Control: the running read
    alone blocks"""
    run = opened("gh", head=OWN_HEAD) + status_read("checks", CI_PR, "pending")
    merge = tool_call("mcp__github__merge_pull_request",
                      {"owner": CI_OWNER, "repo": CI_REPO, "pullNumber": int(CI_PR)})
    return silent_with_control(run + [merge], run)


@case
def CI158_gh_return_to_draft_closes_the_wait():
    """CI158. gh pr ready N --undo, a return to draft, closes the running wait: silent. Control: the running read alone
    blocks"""
    run = opened("gh", head=OWN_HEAD) + status_read("checks", CI_PR, "pending")
    return silent_with_control(run + [shell("gh pr ready %s --undo" % CI_PR)], run)


@case
def CI159_mcp_return_to_draft_closes_the_wait():
    """CI159. an MCP update_pull_request with draft true, a return to draft, closes the running wait: silent. Control:
    the running read alone blocks"""
    run = opened("gh", head=OWN_HEAD) + status_read("checks", CI_PR, "pending")
    return silent_with_control(run + [mcp_pr(MCP_READY, draft=True)], run)


@case
def CI160_checkin_after_the_running_read_closes_the_wait():
    """CI160. a check-in set after the running read covers it: silent. Control: the running read alone blocks"""
    run = opened("gh", head=OWN_HEAD) + status_read("checks", CI_PR, "pending")
    return silent_with_control(run + [checkin(SEND_LATER)], run)


@case
def CI161_completed_read_of_another_pr_closes_nothing():
    """CI161. a completed checks read of another PR does not close the running wait of this PR: it blocks and names
    this PR"""
    run = opened("gh", head=OWN_HEAD) + status_read("checks", CI_PR, "pending")
    return expect_block(run + status_read("checks", CI_OTHER_PR, "pass"))


@case
def CI162_running_completed_running_again_blocks():
    """CI162. a running read, then a completed read of the same PR, then a running read again: the newest running read
    opens the wait again, so Stop blocks and names the PR"""
    return expect_block(opened("gh", head=OWN_HEAD) + status_read("checks", CI_PR, "pending")
                        + status_read("checks", CI_PR, "pass") + status_read("checks", CI_PR, "pending"))


@case
def CI163_ready_after_the_running_read_leaves_one_block_naming_the_pr():
    """CI163. a ready call after the running read: the ready call opens its own wait, so Stop blocks once and names the
    PR. Stop cannot see a ready closer apart from the wait a ready call opens (CI02)"""
    run = opened("gh", head=OWN_HEAD) + status_read("checks", CI_PR, "pending")
    return expect_block(run + [ready()])


@case
def CI164_ready_then_checkin_after_the_running_read_is_silent():
    """CI164. a gh pr ready after the running read, then a check-in: silent. Control: the running read and the ready
    call block"""
    run = opened("gh", head=OWN_HEAD) + status_read("checks", CI_PR, "pending")
    return silent_with_control(run + [ready(), checkin(SEND_LATER)], run + [ready()])


@case
def CI165_mcp_ready_then_checkin_after_the_running_read_is_silent():
    """CI165. as CI164 with the MCP ready route: update_pull_request with draft false, then a check-in"""
    run = opened("gh", head=OWN_HEAD) + status_read("checks", CI_PR, "pending")
    return silent_with_control(run + [mcp_pr(MCP_READY, draft=False), checkin(SEND_LATER)],
                               run + [mcp_pr(MCP_READY, draft=False)])


@case
def CI166_running_read_of_another_pr_opens_no_wait():
    """CI166. a running read of another PR, in a session that opened this one, opens no wait. Control: the same session
    with a ready call blocks and names this PR"""
    run = opened("gh", head=OWN_HEAD) + status_read("checks", CI_OTHER_PR, "pending")
    return silent_with_control(run, run + [ready()])


@case
def CI167_running_check_runs_of_main_opens_no_wait():
    """CI167. a running check-runs read of main is no run of this PR, so it opens no wait. Control: as CI166"""
    run = opened("gh", head=OWN_HEAD) + status_read("check_runs", "main", "in_progress")
    return silent_with_control(run, run + [ready()])


@case
def CI168_running_read_with_no_pr_opened_opens_no_wait():
    """CI168. a running read of a PR this session did not open, such as another lane's or main's run, opens no wait.
    Control: the same session with a ready call blocks"""
    run = status_read("checks", CI_PR, "pending")
    return silent_with_control(run, run + [ready()])


@case
def CI169_completed_read_of_own_pr_opens_no_wait():
    """CI169. a completed read of the opened PR, with no running read before it, opens no wait. Control: as CI166"""
    run = opened("gh", head=OWN_HEAD) + status_read("checks", CI_PR, "pass")
    return silent_with_control(run, run + [ready()])


@case
def CI170_failed_create_opens_no_pr_even_with_its_url_in_the_error():
    """CI170. a gh pr create that failed because the branch's PR already exists opens no PR, though its error text holds
    that PR's URL on its own line, so a running read of that number opens no wait. Silent in a cloud, local and desktop
    session, with no Auto-fix ask. Control: as CI166 in a cloud session, and a create that printed its URL and then
    exited non-zero demands a check-in locally (CI215's shape, run here)"""
    run = opened("gh", head=OWN_HEAD, ok=False) + status_read("checks", CI_PR, "pending")
    problems = silent_with_control(run, run + [ready()])
    problems += ["local: " + p for p in expect_silent(run, remote=False)]
    problems += ["desktop: " + p for p in expect_silent(desktop(run), remote=False)]
    failed = failed_create('gh pr create --draft --head %s --title "Lane" --body "x" && false' % OWN_HEAD,
                           "%s\nExit code 1" % OPENED_URL)
    return problems + ["control, create that printed its URL then failed: " + p
                       for p in expect_block(failed, remote=False)]


@case
def CI171_running_read_before_the_create_opens_no_wait():
    """CI171. a running read made before the create has no opened PR to tie to, so it opens no wait. Control: the same
    calls in the same session with a ready call blocks"""
    run = status_read("checks", CI_PR, "pending") + opened("gh", head=OWN_HEAD)
    return silent_with_control(run, run + [ready()])


@case
def CI172_checkin_before_the_running_read_does_not_cover_it():
    """CI172. a check-in set before the running read does not cover it, since the read is the newer anchor: Stop blocks
    and names the PR. Control: the same read with a check-in after it is silent"""
    run = opened("gh", head=OWN_HEAD) + status_read("checks", CI_PR, "pending")
    return expect_block([checkin(SEND_LATER)] + run) \
        + ["control: " + p for p in expect_silent(run + [checkin(SEND_LATER)])]


@case
def CI173_bare_gh_pr_checks_after_a_head_flag_create_opens_no_wait():
    """CI173. a bare gh pr checks after a create that named its branch with --head. The transcript shows no checkout of
    this folder, so the bare checks ties to no branch and opens no wait. Control: the same session with a ready call
    blocks"""
    run = opened("gh", head=OWN_HEAD) + status_read("checks", "", "pending")
    return silent_with_control(run, run + [ready()])


@case
def CI174_bare_create_then_bare_checks_on_the_checked_out_branch_blocks():
    """CI174. a bare gh pr create, with no --head, on the branch the transcript shows checked out in this folder (git
    switch -c), then a bare gh pr checks. Both tie to that branch, so Stop blocks and names the PR. A likely common form"""
    return expect_block(checked_out(OWN_HEAD) + opened("gh", head=None) + status_read("checks", "", "pending"))


@case
def CI175_run_view_naming_neither_the_branch_nor_the_sha_opens_no_wait():
    """CI175. a gh run view whose output names neither the PR's head branch nor its head sha is no tie: no wait.
    Control: as CI173"""
    run = opened("gh", head=OWN_HEAD) + status_read("run_view", RUN_ID, "in_progress")
    return silent_with_control(run, run + [ready()])


@case
def CI176_check_runs_on_a_sha_no_call_ties_to_the_pr_opens_no_wait():
    """CI176. an in_progress check-runs read of a sha that no call or result ties to the PR is no tie: no wait.
    Control: as CI173"""
    run = opened("gh", head=OWN_HEAD) + status_read("check_runs", UNTIED_SHA, "in_progress")
    return silent_with_control(run, run + [ready()])


@case
def CI177_quoted_heredoc_and_comment_text_is_no_call_for_the_opener_or_the_read():
    """CI177. one table, a row per form (rule building-scanner-respects-strings). Quoted text, a heredoc body and text
    after a # comment are no call, for the opener and for the read: Stop is silent, and a ready call in the same session
    blocks as the live control. A # inside quotes, and a lone apostrophe, hide no real call after them: Stop blocks and
    names the PR. Each problem names its form"""
    opener = opened("gh", head=OWN_HEAD)
    read = status_read("checks", CI_PR, "pending")
    silent_rows = [
        ("read in double quotes", opener + quoted('echo "gh pr checks %s"' % CI_PR, PENDING_LINE)),
        ("read in a heredoc body", opener + quoted("cat <<'EOF'\ngh pr checks %s\nEOF" % CI_PR, PENDING_LINE)),
        ("read after a # comment", opener + quoted("echo ok # gh pr checks %s" % CI_PR, PENDING_LINE)),
        ("opener in double quotes", quoted('echo "gh pr create --draft --head %s"' % OWN_HEAD, OPENED_URL) + read),
        ("opener in a heredoc body",
         quoted("cat <<'EOF'\ngh pr create --draft --head %s\nEOF" % OWN_HEAD, OPENED_URL) + read),
        ("opener after a # comment", quoted("true # gh pr create --draft --head %s" % OWN_HEAD, OPENED_URL) + read),
    ]
    block_rows = [
        ("read after a # inside quotes",
         opener + status_read("checks", CI_PR, "pending", command='echo "# status" && gh pr checks %s' % CI_PR)),
        ("read after a lone apostrophe",
         opener + status_read("checks", CI_PR, "pending", command="echo don't; gh pr checks %s" % CI_PR)),
        ("opener after a # inside quotes",
         opened("gh", head=OWN_HEAD, command='echo "# step" && gh pr create --draft --head %s --title "Lane" --body "x"'
                % OWN_HEAD) + read),
        ("opener after a lone apostrophe",
         opened("gh", head=OWN_HEAD, command="echo don't; gh pr create --draft --head %s --title \"Lane\" --body \"x\""
                % OWN_HEAD) + read),
    ]
    problems = []
    for form, records in silent_rows:
        problems += [form + ": " + p for p in silent_with_control(records, records + [ready()])]
    for form, records in block_rows:
        problems += [form + ": " + p for p in expect_block(records)]
    return problems


@case
def CI178_opened_pr_running_read_costs_the_transcript_alone():
    """CI178. cost: a running read of a PR this session opened blocks on the transcript and one PR state read, with the
    same measure as CI48: no other process, no network, no write, and no file read but the transcript"""
    return reads_only_the_transcript([prompt("open the PR and read its checks")]
                                     + opened("gh", head=OWN_HEAD) + status_read("checks", CI_PR, "pending"))


@case
def CI179_head_sha_from_pr_view_ties_its_check_runs_and_blocks():
    """CI179. a PR this session opened on feat-own; a gh pr view of it names head sha S (headRefOid); an in_progress
    check-runs read of S blocks and names the PR. A sha ties only as the transcript shows it as the PR branch's head"""
    return expect_block(opened("gh", head=OWN_HEAD) + head_read(CI_PR, OWN_SHA)
                        + status_read("check_runs", OWN_SHA, "in_progress"))


@case
def CI180_rev_parse_of_the_pr_branch_ties_its_check_runs_and_blocks():
    """CI180. a PR this session opened on feat-own; git rev-parse origin/feat-own names sha S; an in_progress check-runs
    read of S blocks and names the PR"""
    return expect_block(opened("gh", head=OWN_HEAD) + rev_parse(OWN_HEAD, OWN_SHA)
                        + status_read("check_runs", OWN_SHA, "in_progress"))


@case
def CI181_push_result_of_the_pr_branch_ties_its_check_runs_and_blocks():
    """CI181. a PR this session opened on feat-own; a git push of feat-own prints old..new feat-own with the new sha S,
    shortened as git prints it; an in_progress check-runs read of the full S blocks and names the PR"""
    return expect_block(opened("gh", head=OWN_HEAD) + pushed(OWN_HEAD, OLD_SHA, OWN_SHA)
                        + status_read("check_runs", OWN_SHA, "in_progress"))


@case
def CI182_incident_form_first_10_characters_of_the_pr_head_sha_blocks():
    """CI182. the incident form. The session opened the PR CI_PR on feat-own; a later gh pr view of it --json headRefOid shows
    sha S; an in_progress check-runs read of S's first 10 characters returns in_progress. It blocks and names the PR"""
    return expect_block(opened("gh", head=OWN_HEAD) + head_read(CI_PR, OWN_SHA)
                        + status_read("check_runs", OWN_SHA[:10], "in_progress"))


@case
def CI183_push_result_of_another_branch_ties_nothing():
    """CI183. a push of feat-other that names sha S is no sign of the PR branch's head, so a check-runs read of S opens
    no wait. Control: the same session with a ready call blocks"""
    run = opened("gh", head=OWN_HEAD) + pushed("feat-other", OLD_SHA, OWN_SHA) \
        + status_read("check_runs", OWN_SHA, "in_progress")
    return silent_with_control(run, run + [ready()])


@case
def CI184_rev_parse_of_main_ties_nothing():
    """CI184. git rev-parse origin/main naming sha S is no sign of the PR branch's head, so a check-runs read of S opens
    no wait. Control: as CI183"""
    run = opened("gh", head=OWN_HEAD) + rev_parse("main", OWN_SHA) + status_read("check_runs", OWN_SHA, "in_progress")
    return silent_with_control(run, run + [ready()])


@case
def CI185_head_sha_of_another_pr_ties_nothing():
    """CI185. a gh pr view of CI_OTHER_PR, which this session did not open, naming sha S does not tie S to CI_PR, so a
    check-runs read of S opens no wait. Control: as CI183"""
    run = opened("gh", head=OWN_HEAD) + head_read(CI_OTHER_PR, OWN_SHA) \
        + status_read("check_runs", OWN_SHA, "in_progress")
    return silent_with_control(run, run + [ready()])


@case
def CI186_bare_checks_with_no_create_opens_no_wait():
    """CI186. a bare gh pr checks with no create in the session is untied, even on a checked-out branch: no wait.
    Control: as CI183"""
    run = checked_out(OWN_HEAD) + status_read("checks", "", "pending")
    return silent_with_control(run, run + [ready()])


@case
def CI187_ready_checkin_then_running_read_of_the_same_pr_is_silent():
    """CI187. a PR this session opened, a ready call on it (the wait), a one-time CronCreate check-in that covers
    that wait, then a pending checks read of the same PR. The read keeps the open wait and its check-in, so Stop is
    silent. Scope first: the same records without the read are silent. Control: CI188, no check-in, blocks"""
    recs, _ = cron_set(RET_A)
    before = opened("gh", head=OWN_HEAD) + [ready()] + recs
    _, out, _, _ = stop_in_process(transcript(before), patch={"pr_state": state_reader("open", [])}, remote=True)
    problems = expect(out.strip() == "",
                      f"scope: the check-in does not cover the ready wait, Stop printed: {out[:200]!r}")
    _, out, _, _ = stop_in_process(transcript(before + status_read("checks", CI_PR, "pending")),
                                   patch={"pr_state": state_reader("open", [])}, remote=True)
    return problems + expect(out.strip() == "",
                             f"a pending read of PR {CI_PR}, which the open wait names, cleared its check-in: "
                             f"{out[:200]!r}")


@case
def CI188_ready_then_running_read_with_no_checkin_blocks_and_names_the_pr():
    """CI188. control for CI187: the same PR, ready call and pending checks read, with no check-in. The read keeps the
    wait open, so Stop blocks and names the PR"""
    return expect_block(opened("gh", head=OWN_HEAD) + [ready()] + status_read("checks", CI_PR, "pending"))


OTHER_CI_REPO = "other-repo"  # a second repo of the same owner, for CI193 and CI194
FOLDER_PR = "3297"  # the PR CI193 and CI194 open in CI_REPO; no fixture holds this number
OTHER_REPO_PR = "4482"  # the PR a session opens in OTHER_CI_REPO from FOLDER_B, which shows FOLDER_B is in that repo
FOLDER_A, FOLDER_B = "/work/repo-a", "/work/repo-b"  # where the two PRs are opened; no case reads these folders


def in_folder(records, folder):
    """The records with folder as the cwd of each call. A track event takes the folder of its call from its record."""
    for rec in records:
        rec["cwd"] = folder
    return records


def ci_in_process(records, remote=True, states="open"):
    """The Stop check's output on records, run in this process with pr_state stubbed. A numbered wait that holds an
    unfired check-in would read GitHub with gh api (pr_state), so a case with a check-in runs here, not as a
    subprocess. A cloud session by default, as ci_run (remote). states is state_reader's answer: one state for every
    PR, or a dict of PR number to state."""
    _, out, _, _ = stop_in_process(transcript(records), patch={"pr_state": state_reader(states, [])}, remote=remote)
    return out


@case
def CI189_completed_read_of_another_pr_keeps_the_ready_wait_on_this_one():
    """CI189. A ready call opens a wait on CI_PR, with no check-in. Then CI_OTHER_PR, which this session opened with no
    check-in, gets a pending read and a completed read. Both name another PR, so neither may close or replace the wait on
    CI_PR: Stop blocks and names CI_PR. The other create has no check-in, since a check-in after it would cover the open
    ready wait on CI_PR. Scope first: the ready call alone blocks on CI_PR. Control: CI190"""
    run = opened("gh", head=OWN_HEAD) + [ready()]
    other = opened("gh", number=CI_OTHER_PR, head="feat-other", check_in=False) \
        + status_read("checks", CI_OTHER_PR, "pending") + status_read("checks", CI_OTHER_PR, "pass")
    return ["scope: " + p for p in expect_block(run)] \
        + ["subject: " + p for p in expect_block(run + other, not_named=(CI_OTHER_PR,))]


@case
def CI190_completed_read_of_the_wait_pr_keeps_the_ready_wait():
    """CI190. Control for CI189: the same two reads, of CI_PR, the wait's own PR. The pending read keeps the wait.
    The completed read does not close it either, since scan_ci_wait closes only a wait that a read opened, so a ready
    wait stays until its own closer. Stop blocks and names CI_PR. Scope first: the ready call alone blocks"""
    run = opened("gh", head=OWN_HEAD) + [ready()]
    reads = status_read("checks", CI_PR, "pending") + status_read("checks", CI_PR, "pass")
    return ["scope: " + p for p in expect_block(run)] + ["control: " + p for p in expect_block(run + reads)]


@case
def CI191_bare_ready_then_bare_pending_read_of_the_same_pr_keeps_its_wait_and_checkin():
    """CI191. The session opened CI_PR on feat-own and checked feat-own out here. A bare `gh pr ready` opens a
    wait that names no number (stored as ''). A one-time check-in covers that wait. Then a bare pending `gh pr checks`
    in this folder: the branch ties it to CI_PR, the wait's own PR, so the read keeps the wait and the check-in, and
    Stop is silent. Scope first: the bare read with no check-in blocks on CI_PR, so the tie holds; and the check-in alone
    covers the bare ready. Control: CI192"""
    recs, _ = cron_set(RET_A)
    bare = opened("gh", head=OWN_HEAD) + checked_out(OWN_HEAD) + [ready(command="gh pr ready")]
    problems = ["scope: " + p for p in expect_block(bare + status_read("checks", "", "pending"))]
    problems += expect(ci_in_process(bare + recs).strip() == "", "scope: a check-in does not cover the bare ready wait")
    out = ci_in_process(bare + recs + status_read("checks", "", "pending"))
    return problems + expect(out.strip() == "", "subject: a bare pending read of PR %s, the wait's own PR, cleared its "
                             "check-in: %r" % (CI_PR, out[:200]))


@case
def CI192_numbered_ready_then_bare_pending_read_of_the_same_pr_keeps_its_wait_and_checkin():
    """CI192. Control for CI191: a numbered `gh pr ready 4217` in place of the bare call, with the same check-in and the
    same bare pending read. The wait names the PR by number and the branch ties the read to that PR, so the read keeps
    the wait and its check-in: Stop is silent. Scope first: the check-in covers the numbered ready, and without the
    check-in the same records block on CI_PR, so the tie holds"""
    recs, _ = cron_set(RET_A)
    numbered = opened("gh", head=OWN_HEAD) + checked_out(OWN_HEAD) + [ready()]
    problems = ["scope: " + p for p in expect_block(numbered + status_read("checks", "", "pending"))]
    problems += expect(ci_in_process(numbered + recs).strip() == "",
                       "scope: a check-in does not cover the numbered ready wait")
    out = ci_in_process(numbered + recs + status_read("checks", "", "pending"))
    return problems + expect(out.strip() == "", "control: a bare pending read of PR %s, the wait's own PR, cleared its "
                             "check-in: %r" % (CI_PR, out[:200]))


@case
def CI193_read_without_r_from_another_repos_folder_opens_no_wait():
    """CI193. The session opened FOLDER_PR in CI_REPO from FOLDER_A, and OTHER_REPO_PR in OTHER_CI_REPO from FOLDER_B, so
    FOLDER_B is in another repo. A pending `gh pr checks` of FOLDER_PR in FOLDER_B with no -R names no PR of FOLDER_B's
    repo, so it opens no wait and Stop is silent. Scope first: the same read with -R of CI_REPO blocks on FOLDER_PR.
    Control: CI194"""
    base = in_folder(opened("gh", number=FOLDER_PR, head=OWN_HEAD), FOLDER_A) \
        + in_folder(opened("gh", number=OTHER_REPO_PR, head="feat-b", repo=OTHER_CI_REPO), FOLDER_B)
    with_r = in_folder(status_read("checks", FOLDER_PR, "pending",
                                   command="gh pr checks %s -R %s/%s" % (FOLDER_PR, CI_OWNER, CI_REPO)), FOLDER_B)
    plain = in_folder(status_read("checks", FOLDER_PR, "pending"), FOLDER_B)
    return ["scope: " + p for p in expect_block(base + with_r, pr=FOLDER_PR)] \
        + ["subject: " + p for p in expect_silent(base + plain)]


@case
def CI194_read_without_r_from_the_prs_own_folder_opens_the_wait():
    """CI194. Control for CI193: the same records, and the same plain read with no -R, from FOLDER_A, where FOLDER_PR was
    opened, so the folder is in CI_REPO. The read ties to FOLDER_PR, the wait opens, and Stop blocks and names it"""
    base = in_folder(opened("gh", number=FOLDER_PR, head=OWN_HEAD), FOLDER_A) \
        + in_folder(opened("gh", number=OTHER_REPO_PR, head="feat-b", repo=OTHER_CI_REPO), FOLDER_B)
    return expect_block(base + in_folder(status_read("checks", FOLDER_PR, "pending"), FOLDER_A), pr=FOLDER_PR,
                        not_named=(OTHER_REPO_PR,))


@case
def CI195_push_of_the_pr_branch_alone_opens_a_wait():
    """CI195. a draft PR this session opened on feat-own, with no check-in, then a push of feat-own that moves its head.
    The push is the newer anchor, so Stop blocks and names the PR with no read after it. Control: the same push with a
    check-in after it is silent, since the check-in covers the push's wait"""
    run = opened("gh", head=OWN_HEAD, check_in=False) + pushed(OWN_HEAD, OLD_SHA, OWN_SHA)
    return expect_block(run) + ["control: " + p for p in expect_silent(run + [checkin(SEND_LATER)])]


@case
def CI196_push_of_another_branch_alone_opens_no_wait():
    """CI196. a draft PR the session opened, its create covered by its check-in, then a push of feat-other, a branch
    with no PR: the push ties to no PR, so Stop is silent. Control: the same create with a push of feat-own blocks (CI198)"""
    base = opened("gh", head=OWN_HEAD)
    return silent_with_control(base + pushed("feat-other", OLD_SHA, OWN_SHA),
                               base + pushed(OWN_HEAD, OLD_SHA, OWN_SHA))


@case
def CI197_rejected_push_of_the_pr_branch_opens_no_wait():
    """CI197. a draft PR the session opened, its create covered by its check-in, then a push of feat-own that the remote
    refuses: git prints `! [rejected]` and no new commit reaches the branch, so no run starts and Stop is silent.
    Control: the same create with a push that lands blocks (CI198)"""
    base = opened("gh", head=OWN_HEAD)
    return silent_with_control(base + pushed_rejected(OWN_HEAD), base + pushed(OWN_HEAD, OLD_SHA, OWN_SHA))


@case
def CI198_push_after_the_create_checkin_opens_a_new_wait():
    """CI198. a draft PR this session opened, its create covered by a check-in, then a later push of feat-own: the push
    is a newer anchor than the check-in, so Stop blocks and names the PR. A check-in covers only the anchors before it.
    Control: a check-in after that push is silent"""
    run = opened("gh", head=OWN_HEAD) + pushed(OWN_HEAD, OLD_SHA, OWN_SHA)
    return expect_block(run) + ["control: " + p for p in expect_silent(run + [checkin(SEND_LATER)])]


@case
def CI199_desktop_push_of_the_pr_branch_blocks_and_names_auto_fix_first():
    """CI199. a desktop session opened a draft PR with no check-in, then pushed feat-own. The push moves the draft's
    branch, a watched call, so the one block is the Auto-fix ask for this PR (autofix_ask, as CI137). Desktop session
    (remote False)"""
    run = desktop([prompt("merge when green")] + opened("gh", head=OWN_HEAD, check_in=False)
                  + pushed(OWN_HEAD, OLD_SHA, OWN_SHA))
    return autofix_ask(run, pr=CI_PR)


@case
def CI200_push_anchored_wait_costs_the_transcript_alone():
    """CI200. cost: the block for a push of a draft PR's branch reads the transcript and one PR state, measured as CI48
    and CI178 measure their blocks: no other process, no network, no write, and no file read but the transcript. A push-path check
    that asks git or gh would fail this one and pass CI178"""
    return reads_only_the_transcript([prompt("push the lane branch")]
                                     + opened("gh", head=OWN_HEAD, check_in=False)
                                     + pushed(OWN_HEAD, OLD_SHA, OWN_SHA))


CI_CREATED_PR = "4773"  # a draft PR a session opens while CI_PR's ready wait is open (CI201); no fixture holds it
RET_B = "5c1e0a22"  # the id of the CronCreate check-in on CI_CREATED_PR (CI201)
RET_C = "5c1e0a33"  # the id of the CronCreate check-in set after a running read of CI_CREATED_PR (CI201)
RET_D = "5c1e0a44"  # the id of the CronCreate check-in on CI_OTHER_PR, a non-draft PR read while a draft parks CI_PR (CI203)
THIS_BRANCH = "(this branch)"  # how a wait from a bare ready call, which names no PR number, appears in a block (CI202)


def names_problems(out, text):
    """The problems with the one block out prints when its reason does not hold text."""
    problems = []
    reason = block_reason(out, problems)
    if reason is None:
        return problems
    return problems + expect(text in reason, f"block reason does not name {text!r}: {reason!r}")


def read_kind_waits():
    """The three desktop waits a PR this session opens can take, as (label, the records that build it after the prompt):
    'draft', a draft this session opened; 'coveredread', a running read of that draft's PR, which replaces its own draft
    wait; and 'read', a running read of a non-draft PR this session opened, which has no draft wait before it. Shared by
    CI203, CI206, CI208 and CI209, so each builds these waits one way."""
    return (("draft", opened("gh", head=OWN_HEAD, check_in=False)),
            ("coveredread", opened("gh", head=OWN_HEAD, check_in=False) + status_read("checks", CI_PR, "pending")),
            ("read", opened("gh", head=OWN_HEAD, draft=False, check_in=False) + status_read("checks", CI_PR, "pending")))


def uncovered_read_problems(out):
    """The problems with what a local desktop wait with no check-in printed, when the fixture was meant to build an uncovered
    read. The timer block of an uncovered wait names a check-in tool. A covered wait prints the Auto-fix ask alone, which
    names none (autofix_ask_problems), so a named tool shows the read is uncovered and the label is right."""
    problems = []
    reason = block_reason(out, problems)
    if reason is None:
        return problems
    return problems + expect(any(word in reason for word in CHECKIN_WORDS),
                             f"the read wait printed no check-in tool, so the fixture built a covered wait: {reason!r}")


def parked_by_draft(ready_checkin):
    """The records of a ready wait on CI_PR whose check-in records are ready_checkin, then a draft create of CI_CREATED_PR
    with no check-in of its own. The draft replaces the ready wait and parks it, so the ready wait still owes its Auto-fix
    ask (CI201, CI203)."""
    return desktop_wait(*ready_checkin) + opened("gh", number=CI_CREATED_PR, check_in=False)


def parked_routes(fires_in):
    """The three ways a parked ready wait (parked_by_draft) gets an open wait of its own, as (label, records, the PR that
    open wait names). 'draft': the draft's own check-in, with no read. 'coveredread': a running read of that draft, then
    its check-in. 'read': a non-draft PR this session opened (CI_OTHER_PR) and read while running, which replaces the
    draft wait and holds its own check-in. Every check-in fires at fires_in."""
    ready = cron_set(RET_A, fires_in=fires_in)[0]
    draft = cron_set(RET_B, fires_in=fires_in, pr=CI_CREATED_PR)[0]
    read = cron_set(RET_C, fires_in=fires_in, pr=CI_CREATED_PR)[0]
    other = cron_set(RET_D, fires_in=fires_in, pr=CI_OTHER_PR)[0]
    parked = parked_by_draft(ready)
    other_read = (opened("gh", number=CI_OTHER_PR, head="feat-other", draft=False, check_in=False)
                  + status_read("checks", CI_OTHER_PR, "pending"))
    return (("draft", desktop(parked + draft), CI_CREATED_PR),
            ("coveredread", desktop(parked + status_read("checks", CI_CREATED_PR, "pending") + read), CI_CREATED_PR),
            ("read", desktop(parked + draft + other_read + other), CI_OTHER_PR))


@case
def CI201_draft_create_of_another_pr_keeps_the_ready_wait_auto_fix_ask():
    """CI201. Finding F1: a draft create of another PR replaces a desktop ready wait and drops its Auto-fix ask. A running
    read of that draft replaces its draft wait, and the ready wait the draft parked keeps its ask through that read too
    (ruling owner, 19:17 CST Dec 13, 2026: "give draft PR the same setup as ready PR please")."""
    recs, _ = cron_set(RET_A)
    # Scope: the ready wait with its CronCreate check-in alone prints the Auto-fix block naming CI_PR.
    problems = ["scope: " + p for p in watched_out_problems(ci_in_process(desktop_wait(*recs)), CI_PR)]
    # Subject: the create opens CI_CREATED_PR, which gets its own check-in. The ready wait on CI_PR is still open,
    # with Auto-fix off, so the block naming CI_PR must still print.
    draft_recs, _ = cron_set(RET_B, pr=CI_CREATED_PR)
    records = desktop(parked_by_draft(recs) + draft_recs)
    problems += ["after the draft create: " + p for p in watched_out_problems(ci_in_process(records), CI_PR)]
    # Subject, read arm: a running read of CI_CREATED_PR replaces its draft wait. A check-in set before that read does not
    # cover it, so the check-in comes after the read. The read wait holds it, and the parked ready wait still owes its ask.
    read_recs, _ = cron_set(RET_C, pr=CI_CREATED_PR)
    read = desktop(parked_by_draft(recs) + status_read("checks", CI_CREATED_PR, "pending") + read_recs)
    return problems + ["after a running read of that draft: " + p for p in watched_out_problems(ci_in_process(read), CI_PR)]


@case
def CI202_bare_ready_with_checkin_asks_auto_fix_for_this_branch():
    """CI202. Finding F2: an open desktop wait from a bare `gh pr ready` with a check-in gets no Auto-fix ask. Scope:
    with no check-in the bare ready's one block is the Auto-fix ask for (this branch). Subject: the same wait with a
    CronCreate check-in set names (this branch) and Auto-fix. Desktop session (remote False)"""
    bare = ready(command="gh pr ready")
    # Scope: the same bare ready with no check-in prints the Auto-fix ask for (this branch).
    problems = ["scope: " + p for p in autofix_ask(desktop_wait(ready_rec=bare), pr=THIS_BRANCH)]
    # Subject: the same wait with a CronCreate check-in set. The block must name (this branch) and Auto-fix.
    recs, _ = cron_set(RET_A)
    checked = ci_in_process(desktop_wait(*recs, ready_rec=bare), remote=False)
    return problems + ["with a check-in: " + p for p in watched_out_problems(checked, THIS_BRANCH)]


@case
def CI203_fired_checkin_on_a_pr_merged_or_closed_by_hand_prints_no_auto_fix_block():
    """CI203. Finding F3: a desktop wait with fired check-ins still asks for Auto-fix once its PR is merged or closed. The
    ready wait and the two read waits of read_kind_waits (coveredread, read) each read the same way.
    Finding F1: a ready wait that a draft parked (parked_routes) asks for nothing once its PR is merged or closed by hand.
    The open wait that replaced the draft still owes its own Auto-fix ask (CI206), so the subject names that wait's PR and
    no block names CI_PR. Each parked route has two controls: every PR open, which names CI_PR; and the open wait's PR
    merged by hand, which still names CI_PR."""
    recs, _ = cron_set(RET_A, fires_in=FIRED_AHEAD)
    arms = [("ready", desktop_wait(*recs))]
    arms += [(label, desktop([prompt("open the PR")] + wait + recs)) for label, wait in read_kind_waits()[1:]]
    problems = []
    for label, records in arms:
        # Scope: with the PR open, the block naming CI_PR prints.
        problems += ["%s, scope: " % label + p for p in watched_out_problems(ci_in_process(records), CI_PR)]
        # Subject: pr_state reads the PR as merged, then as closed. The PR has no run to wait on, so Stop prints nothing.
        for state in ("merged", "closed"):
            _, out, _, _ = stop_in_process(transcript(records), patch={"pr_state": state_reader(state, [])}, remote=True)
            problems += expect(out.strip() == "",
                               f"{label}: PR {CI_PR} is {state} by hand and its check-in has fired, Stop printed: {out[:200]!r}")
    for label, records, open_pr in parked_routes(FIRED_AHEAD):
        # Scope: every PR open, so the block names CI_PR, the parked ready PR.
        problems += ["parked, %s route, scope: " % label + p
                     for p in watched_out_problems(ci_in_process(records), CI_PR)]
        # Subject: CI_PR merged or closed by hand. The block names the open wait's PR, and no block names CI_PR.
        for state in ("merged", "closed"):
            out = ci_in_process(records, states={CI_PR: state})
            problems += ["parked, %s route, PR %s %s by hand, the open wait: " % (label, CI_PR, state) + p
                         for p in watched_out_problems(out, open_pr)]
            named = block_reason(out, []) or ""
            problems += expect(re.search(r"\b%s\b" % CI_PR, named) is None,
                               f"parked, {label} route: PR {CI_PR} is {state} by hand, the block still names it: {named[:200]!r}")
        # Control: the open wait's PR merged by hand, CI_PR open: the block still names CI_PR.
        out = ci_in_process(records, states={CI_PR: "open", open_pr: "merged"})
        problems += ["parked, %s route, PR %s merged by hand, control: " % (label, open_pr) + p
                     for p in watched_out_problems(out, CI_PR)]
    return problems


@case
def CI204_bare_ready_with_checkin_then_set_monitor_or_refusal_asks_no_auto_fix():
    """CI204. Finding F5: a bare `gh pr ready` with a CronCreate check-in, then the app's answer to set_monitor for this PR:
    Auto-fix on, or refused. The bare wait's Auto-fix ask must then go, and the Stop prints nothing. app_watches and
    app_refused match no bare wait, since its number is '', so the ask stays and the Stop still blocks.
    Scope: with no set_monitor, the same wait blocks and names (this branch), as CI202 does.
    Control: a numbered ready with the same check-in and Auto-fix on is silent, as CI129 does"""
    bare = ready(command="gh pr ready")
    recs, _ = cron_set(RET_A)
    on = {"url": PR_URL, "auto_fix": True, "address_comments": True}
    problems = ["scope: " + p
                for p in watched_out_problems(ci_in_process(desktop_wait(*recs, ready_rec=bare)), THIS_BRANCH)]
    numbered = ci_in_process(desktop_wait(*recs, *app_call("set_monitor", on, monitor_text(PR_REF))))
    problems += expect(numbered.strip() == "",
                       f"control: numbered ready with a check-in and Auto-fix on printed: {numbered[:200]!r}")
    arms = (("Auto-fix on", app_call("set_monitor", on, monitor_text(PR_REF))),
            ("refused", app_call("set_monitor", on, unavailable_text(PR_REF), is_error=True)))
    for label, app in arms:
        out = ci_in_process(desktop_wait(*recs, *app, ready_rec=bare))
        problems += expect(out.strip() == "",
                           f"bare ready with a check-in, then set_monitor {label}, the Stop printed: {out[:200]!r}")
    return problems


@case
def CI205_refused_auto_fix_with_no_checkin_prints_nothing():
    """CI205. ruling `ci-wait-reads-run-status` (owner, 10:13 CST Dec 17, 2026: "Print nothing in that case"): a desktop ready
    wait with no check-in, whose set_monitor the app refused for this PR (unavailable_text, the app's refusal wording), prints
    nothing. Scope: the same wait with no set_monitor blocks for CI_PR. Control: the app refused OTHER_URL instead, so the block
    for CI_PR stays. CI139 covers an other error, and CI204 covers a refusal with a check-in."""
    inp = {"url": PR_URL, "auto_fix": True, "address_comments": True}
    problems = ["scope: " + p for p in desktop_block(desktop_wait(), pr=CI_PR)]
    refused = app_call("set_monitor", inp, unavailable_text(PR_REF), is_error=True)
    problems += ["refused, no check-in: " + p for p in expect_silent(desktop_wait(*refused))]
    other = dict(inp, url=OTHER_URL)
    refused_other = app_call("set_monitor", other, unavailable_text(OTHER_REF), is_error=True)
    return problems + ["control, refusal of another PR: "
                       + p for p in desktop_block(desktop_wait(*refused_other), pr=CI_PR)]


@case
def CI206_desktop_draft_and_read_waits_with_their_own_checkin_ask_auto_fix():
    """CI206. decision `ci-wait-reads-run-status`, ruling owner 19:17 CST Dec 13, 2026 ("give draft PR the same setup as ready
    PR please"), extended to read waits: a desktop wait with its own CronCreate check-in and no ready wait parked asks for
    Auto-fix on its PR, as a ready wait does (watched_out_problems), whichever wait of read_kind_waits it is. Per wait, scope:
    the same wait with no check-in blocks for CI_PR. The plain read wait's scope also proves it was built uncovered, since a
    covered wait prints the Auto-fix ask alone. The check-in arms run in process (ci_in_process), so no live gh read runs."""
    problems = []
    for label, wait in read_kind_waits():
        problems += ["scope, %s wait with no check-in: " % label + p
                     for p in desktop_block(desktop([prompt("open the PR")] + wait), pr=CI_PR)]
        if label == "read":
            probe = ci_in_process(desktop([prompt("open the PR")] + wait), remote=False)
            problems += ["scope, read wait built uncovered: " + p for p in uncovered_read_problems(probe)]
        recs, _ = cron_set(RET_A)
        out = ci_in_process(desktop([prompt("open the PR")] + wait + recs))
        problems += ["%s wait with its own CronCreate check-in: " % label + p for p in watched_out_problems(out, CI_PR)]
    return problems


@case
def CI207_bare_ready_refused_for_another_pr_still_blocks():
    """CI207. A bare `gh pr ready` names no PR number, so the app's refusal of Auto-fix for another PR (OTHER_REF) is not
    known to be for this wait's PR: with no check-in, the Stop still blocks and names (this branch). CI205 keeps the
    numbered wait silent for a refusal of its own PR. Scope: the bare wait with no set_monitor blocks and names
    (this branch), as CI202 pins. Subject: the same wait after the app refused OTHER_URL."""
    bare = ready(command="gh pr ready")
    scope_run, scope_out = ci_run(desktop_wait(ready_rec=bare))
    problems = ["scope: " + p for p in scope_run + names_problems(scope_out, THIS_BRANCH)]
    refused = app_call("set_monitor", {"url": OTHER_URL, "auto_fix": True, "address_comments": True},
                       unavailable_text(OTHER_REF), is_error=True)
    run_problems, out = ci_run(desktop_wait(*refused, ready_rec=bare))
    problems += ["refused for another PR: " + p for p in run_problems]
    if out.strip() == "":
        return problems + ["refused for another PR: the Stop printed nothing, want the block that names (this branch)"]
    return problems + ["refused for another PR: " + p for p in names_problems(out, THIS_BRANCH)]


@case
def CI208_desktop_draft_wait_with_its_own_checkin_prints_nothing_when_the_app_refused_auto_fix_for_it():
    """CI208. decision `ci-wait-reads-run-status`: a PR the app refused Auto-fix for gets no Auto-fix ask. Per wait of
    read_kind_waits (draft, coveredread, read), a desktop wait with its own CronCreate check-in, whose set_monitor for CI_PR
    the app refused (unavailable_text, is_error), prints nothing. Control, per wait: the same wait and check-in, with the
    app's refusal for OTHER_URL instead, asks for Auto-fix on CI_PR (watched_out_problems)."""
    inp = {"url": PR_URL, "auto_fix": True, "address_comments": True}
    recs, _ = cron_set(RET_A)
    refused = app_call("set_monitor", inp, unavailable_text(PR_REF), is_error=True)
    refused_other = app_call("set_monitor", dict(inp, url=OTHER_URL), unavailable_text(OTHER_REF), is_error=True)
    problems = []
    for label, wait in read_kind_waits():
        out = ci_in_process(desktop([prompt("open the PR")] + wait + refused + recs))
        problems += expect(out.strip() == "",
                           f"the app refused Auto-fix for CI_PR, {label} wait with a check-in, Stop printed: {out[:200]!r}")
        control = ci_in_process(desktop([prompt("open the PR")] + wait + refused_other + recs))
        problems += ["control, the app refused another PR, %s wait: " % label + p
                     for p in watched_out_problems(control, CI_PR)]
    return problems


@case
def CI209_desktop_draft_wait_with_its_own_checkin_prints_nothing_when_auto_fix_is_on_for_it():
    """CI209. decision `ci-wait-reads-run-status`, the ask's rule for a draft wait (owner 19:17 CST Dec 13, 2026, as CI206): a
    desktop wait with its own CronCreate check-in, whose PR the app already watches (set_monitor turns auto_fix on for CI_PR,
    no error), prints nothing: there is no Auto-fix to ask for. Per wait of read_kind_waits (draft, coveredread, read). Control,
    per wait: the same wait and check-in, with Auto-fix turned on for OTHER_URL instead, asks for Auto-fix on CI_PR
    (watched_out_problems)."""
    inp = {"url": PR_URL, "auto_fix": True, "address_comments": True}
    recs, _ = cron_set(RET_A)
    on = app_call("set_monitor", inp, monitor_text(PR_REF))
    on_other = app_call("set_monitor", dict(inp, url=OTHER_URL), monitor_text(OTHER_REF))
    problems = []
    for label, wait in read_kind_waits():
        out = ci_in_process(desktop([prompt("open the PR")] + wait + on + recs))
        problems += expect(out.strip() == "",
                           f"Auto-fix on for CI_PR, {label} wait with a check-in, Stop printed: {out[:200]!r}")
        control = ci_in_process(desktop([prompt("open the PR")] + wait + on_other + recs))
        problems += ["control, Auto-fix on for another PR, %s wait: " % label + p
                     for p in watched_out_problems(control, CI_PR)]
    return problems


def paused_job(job_id, command):
    """A Bash call started with run_in_background that runs `command`, and its result."""
    cid = "toolu_" + job_id
    return [call(cid, command, background=True), started(cid, job_id, win_path(job_id), False)]


@case
def S30_leading_pause_is_quiet_time_at_stop():
    """S30. `sleep 600; echo done` idle 350 s is not listed: its pause adds 600 s to the 300 s quiet time.
    Controls, run first: a command with no pause at 350 s is listed, and the same pause at 950 s is listed"""
    base = new_dir()
    problems = []
    steps = [
        ("control, no pause at 350 s", "echo done", "sctl350", 350, True),
        ("pause of 600 s at 350 s", "sleep 600; echo done", "spz350", 350, False),
        ("pause of 600 s at 950 s", "sleep 600; echo done", "spz950", 950, True),
    ]
    for label, command, job_id, idle, want_listed in steps:
        output_file(base, job_id, idle)
        rc, out, err = run_stop(transcript(paused_job(job_id, command)), base)
        problems += expect(rc == 0, f"{label}: exit {rc}, want 0: {err.strip()[:200]}")
        msg = system_message(out, problems)
        if want_listed:
            problems += [f"{label}: {p}" for p in listed_once(msg, job_id)]
        else:
            problems += expect(msg == "", f"{label}: listed as quiet, want no listing: {msg!r}")
    return problems


@case
def CI233_local_draft_create_is_silent_and_cloud_still_blocks():
    """CI233. a local session that opens a draft PR with no check-in (gh pr create --draft, or the GitHub
    create_pull_request with draft true) starts a watched wait, which the CI watcher covers, so the Stop prints nothing.
    Local session (remote False). Control: the same transcript in a cloud session blocks, naming the PR"""
    problems = []
    for label, route in (("gh", "gh"), ("MCP create_pull_request", "mcp")):
        run = opened(route, head=OWN_HEAD, check_in=False)
        problems += ["%s: %s" % (label, p) for p in expect_silent(run, remote=False)]
        problems += ["%s, cloud control: %s" % (label, p) for p in expect_block(run)]
    return problems


@case
def CI234_local_push_of_a_draft_branch_is_silent_and_cloud_still_blocks():
    """CI234. a local session that opens a draft PR with no check-in, then pushes its branch: the push moves the draft's
    branch, a watched call, and the CI watcher covers the wait, so the Stop prints nothing. Local session (remote
    False). Control: the same transcript in a cloud session blocks, naming the PR"""
    run = opened("gh", head=OWN_HEAD, check_in=False) + pushed(OWN_HEAD, OLD_SHA, OWN_SHA)
    return expect_silent(run, remote=False) + ["cloud control: " + p for p in expect_block(run)]


@case
def CI235_desktop_auto_fix_on_silences_a_draft_create_and_a_push():
    """CI235. a desktop session whose app turns Auto-fix on for this PR (set_monitor, no error) covers the wait a
    draft create opens and the wait a push of its branch keeps, with no check-in: the Stop prints nothing. Desktop
    session (remote False). Control: the same create and push with no set_monitor get the Auto-fix ask (autofix_ask)"""
    inp = {"url": PR_URL, "auto_fix": True, "address_comments": True}
    moves = [prompt("merge when green")] + opened("gh", head=OWN_HEAD, check_in=False) \
        + pushed(OWN_HEAD, OLD_SHA, OWN_SHA)
    problems = expect_silent(desktop(moves + app_call("set_monitor", inp, monitor_text(PR_REF))), remote=False)
    return problems + ["control, no set_monitor: " + p for p in autofix_ask(desktop(moves), pr=CI_PR)]


@case
def CI247_silent_wait_reads_only_the_transcript():
    """CI247. cost: a Stop that prints nothing for a watched wait starts no process, opens no network, writes no file,
    and reads no file but the transcript, as CI48 holds for a block. Two runs: a local ready with no check-in, and a
    desktop ready with Auto-fix on"""
    problems = reads_only_the_transcript([prompt("merge when green"), ready()], remote=False, silent=True)
    inp = {"url": PR_URL, "auto_fix": True, "address_comments": True}
    watched = desktop_wait(*app_call("set_monitor", inp, monitor_text(PR_REF)))
    return problems + ["desktop, Auto-fix on: " + p
                       for p in reads_only_the_transcript(watched, remote=False, silent=True)]


@case
def CI248_local_ready_is_silent_until_a_verdict_then_demands_again():
    """CI248. a local ready wait prints nothing, and a CI unknown line (still running) or a red verdict ends that: the
    wait is open again and blocks, and the reason names the PR. Local session (remote False). Control: a local ready
    then a green verdict is silent"""
    problems = expect_silent([ready()], remote=False)
    problems += ["after unknown: " + p for p in expect_block([ready(), prompt(UNKNOWN)], remote=False)]
    problems += ["after red: " + p for p in expect_block([ready(), prompt(RED)], remote=False)]
    return problems + ["control, green: " + p for p in expect_silent([ready(), prompt(GREEN)], remote=False)]


NEXT_HEAD = "feat-next"  # the head branch of CI_CREATED_PR, the PR the folder is switched to (CI254-CI257)


def unnumbered_wait(shape, form, created=True, switched=False, command=None):
    """(records, stubbed-check names the ask may use) of a desktop wait from a `gh pr ready` that names no number. form
    'bare' is `gh pr ready`, 'branch' is `gh pr ready feat-own`. shape 'open' is that ready wait with its CronCreate
    check-in. 'parked' is the same, then a draft create of CI_CREATED_PR with its own check-in, which parks it.
    created: the transcript shows this session opened CI_PR on feat-own. False: it shows no create for it, and a PR on
    another branch was opened first, so a guess has a number to take. switched: the folder is switched to feat-next
    after the ready call. command, when given, is the ready call's text, in place of form's plain one."""
    records = [prompt("merge when green")]
    if created:
        if shape == "open" and switched:  # the PR checked out at the Stop: opened by this session, on the other branch
            records += opened("gh", number=CI_CREATED_PR, head=NEXT_HEAD, draft=False, check_in=False)
        records += checked_out(OWN_HEAD) + opened("gh", head=OWN_HEAD, check_in=False)
    else:
        records += opened("gh", number=CI_OTHER_PR, head="feat-other", draft=False, check_in=False)
    records += [ready(command=command or ("gh pr ready" if form == "bare" else "gh pr ready %s" % OWN_HEAD))]
    records += cron_set(RET_A, fires_in=FIRED_AHEAD)[0]
    if switched:
        records += checked_out(NEXT_HEAD)
    if shape == "parked":
        records += opened("gh", number=CI_CREATED_PR, head=None if switched else NEXT_HEAD, check_in=False)
        records += cron_set(RET_B, fires_in=FIRED_AHEAD, pr=CI_CREATED_PR)[0]
    names = (THIS_BRANCH, CI_PR) if form == "bare" else (OWN_HEAD, CI_PR)
    return desktop(records), names


def stop_reading(records, states):
    """(stdout, the PR numbers read from GitHub) of one Stop on records, with pr_state answering states."""
    log = []
    _, out, _, _ = stop_in_process(transcript(records), patch={"pr_state": state_reader(states, log)}, remote=True)
    return out, log


def read_bound_problems(log):
    """The problems with one Stop's GitHub reads: more than the two the hook may make."""
    return expect(len(log) <= 2, f"one Stop made {len(log)} GitHub reads, want at most 2: {log!r}")


def ask_names_problems(out, names):
    """The problems with out as the Auto-fix block of a wait that may be named by any of names."""
    found = [watched_out_problems(out, name) for name in names]
    return [] if [] in found else found[0]


def silent_on_ready_pr_problems(out, shape, names):
    """The problems with what a Stop printed once the ready PR is merged or closed by hand. An open wait asks for nothing.
    A parked one leaves the draft's wait, so the block names CI_CREATED_PR and none of names."""
    if shape == "open":
        return expect(out.strip() == "", f"the Stop still printed: {out[:200]!r}")
    problems = watched_out_problems(out, CI_CREATED_PR)
    named = block_reason(out, []) or ""
    return problems + expect(not any(re.search(r"(?<!\w)%s(?!\w)" % re.escape("PR " + n), named) for n in names),
                             f"the block still names the ready wait: {named[:200]!r}")


@case
def CI254_bare_or_branch_wait_on_a_pr_merged_or_closed_by_hand_prints_no_auto_fix_block():
    """CI254. decision `ci-wait-reads-run-status`, "A ready PR merged or closed by hand gets no ask": a desktop wait from a
    bare or branch `gh pr ready`, open or parked by another PR's draft, whose PR the transcript shows (this session opened
    it on that branch), asks for nothing once GitHub reads that PR merged or closed (CI203 covers a numbered wait)."""
    problems = []
    for shape, form in itertools.product(("parked", "open"), ("bare", "branch")):
        records, names = unnumbered_wait(shape, form)
        for state in ("merged", "closed"):
            out, log = stop_reading(records, {CI_PR: state})
            label = "%s %s wait, PR %s %s by hand: " % (shape, form, CI_PR, state)
            problems += [label + p for p in silent_on_ready_pr_problems(out, shape, names) + read_bound_problems(log)]
    return problems


@case
def CI255_bare_or_branch_wait_on_a_pr_still_open_keeps_its_auto_fix_block():
    """CI255. Control for CI254: the same four waits with GitHub reading every PR open still print the ask for the ready
    wait, in at most two reads."""
    problems = []
    for shape, form in itertools.product(("parked", "open"), ("bare", "branch")):
        records, names = unnumbered_wait(shape, form)
        out, log = stop_reading(records, "open")
        label = "%s %s wait, every PR open: " % (shape, form)
        problems += [label + p for p in ask_names_problems(out, names) + read_bound_problems(log)]
    return problems


@case
def CI256_bare_or_branch_wait_with_no_create_seen_keeps_the_ask_and_reads_no_guessed_pr():
    """CI256. The same four waits where the transcript shows no create for the ready PR: its number is unknown, so the ask
    stays even with GitHub reading every number merged except the draft's, and no number is read for it. A parked wait's
    Stop may read only CI_CREATED_PR, the draft wait's own PR."""
    problems = []
    for shape, form in itertools.product(("parked", "open"), ("bare", "branch")):
        records, names = unnumbered_wait(shape, form, created=False)
        states = {CI_PR: "merged", CI_OTHER_PR: "merged"}
        out, log = stop_reading(records, states)
        label = "%s %s wait, no create seen: " % (shape, form)
        allowed = {CI_CREATED_PR} if shape == "parked" else set()
        problems += [label + p for p in ask_names_problems(out, names[:1]) + read_bound_problems(log)]
        problems += expect(set(log) <= allowed, label + f"GitHub was read for a guessed number: {log!r}")
    return problems


@case
def CI257_bare_wait_after_a_branch_switch_reads_the_pr_that_was_ready():
    """CI257. A bare `gh pr ready` on feat-own, then `git switch` to feat-next (open wait), then also the draft create there
    (parked wait). The PR read for the bare wait is CI_PR, the one that was ready, never CI_CREATED_PR, now checked out."""
    problems = []
    for shape in ("parked", "open"):
        records, names = unnumbered_wait(shape, "bare", switched=True)
        out, log = stop_reading(records, {CI_PR: "merged"})
        label = "%s wait, the ready PR merged: " % shape
        problems += [label + p for p in silent_on_ready_pr_problems(out, shape, names) + read_bound_problems(log)]
        problems += expect(CI_PR in log, label + f"GitHub was not read for PR {CI_PR}: {log!r}")
        out, log = stop_reading(records, {CI_CREATED_PR: "merged"})
        label = "%s wait, only the PR now checked out merged: " % shape
        problems += [label + p for p in ask_names_problems(out, names) + read_bound_problems(log)]
        if shape == "open":
            problems += expect(CI_CREATED_PR not in log, label + f"GitHub was read for the PR checked out now: {log!r}")
    return problems


REDIRECTED_READY = (("bare", "gh pr ready 2>&1"), ("bare", "gh pr ready >/dev/null"),
                    ("branch", "gh pr ready %s 2>&1" % OWN_HEAD))  # (unnumbered_wait form, call) for CI258 and CI259


@case
def CI258_redirected_bare_or_branch_wait_on_a_pr_merged_or_closed_by_hand_prints_no_auto_fix_block():
    """CI258. CI254 for a ready call with a redirect: the redirect word is no branch name, so the wait is still tied to
    its PR, and GitHub reading that PR merged or closed leaves no ask for it."""
    problems = []
    for shape, (form, command) in itertools.product(("parked", "open"), REDIRECTED_READY):
        records, names = unnumbered_wait(shape, form, command=command)
        for state in ("merged", "closed"):
            out, log = stop_reading(records, {CI_PR: state})
            label = "%s wait, `%s`, PR %s %s by hand: " % (shape, command, CI_PR, state)
            problems += [label + p for p in silent_on_ready_pr_problems(out, shape, names) + read_bound_problems(log)]
    return problems


@case
def CI259_redirected_bare_or_branch_wait_on_a_pr_still_open_asks_as_the_plain_call_does():
    """CI259. CI255 for a ready call with a redirect: with every PR open, the ask reads the same as the one the call
    prints without the redirect, so no redirect word is named as the PR."""
    problems = []
    for shape, (form, command) in itertools.product(("parked", "open"), REDIRECTED_READY):
        label = "%s wait, `%s`, every PR open: " % (shape, command)
        reasons = []
        for text in (None, command):
            records, names = unnumbered_wait(shape, form, command=text)
            out, log = stop_reading(records, "open")
            problems += [label + p for p in ask_names_problems(out, names) + read_bound_problems(log)]
            reasons.append(block_reason(out, []))
        problems += expect(reasons[0] == reasons[1], label + f"the ask differs from the plain call's: {reasons[1]!r}")
    return problems


@case
def CI260_redirected_numbered_wait_still_names_the_number():
    """CI260. Guard for CI258: a redirect after `gh pr ready <number>` leaves the ask naming that number. A redirect
    glued to a word leaves that word, as bash reads `5&>log` as `5` and then the redirect: the ready call names PR 5, a
    merge of PR 5 is no bare merge (it leaves a wait on PR 6 open, and closes one on PR 5), and a draft create with
    `--draft&>log` or `--draft>log` opens a draft's wait, as the plain draft create does. A `>` glued to a word that is
    not all digits also ends the word: a failed `merge --ready>&2` that marked the PR leaves its wait open. `5>log` alone
    names no PR, since bash reads that 5 as the file descriptor, and a quoted or escaped `>` stays in its word"""
    command = "gh pr ready %s 2>&1" % CI_PR
    records, _ = unnumbered_wait("open", "bare", command=command)
    out, log = stop_reading(records, "open")
    problems = [f"`{command}`: " + p for p in ask_names_problems(out, (CI_PR,)) + read_bound_problems(log)]
    ready_call = "gh pr ready 5&>/dev/null"
    problems += ["`%s`: " % ready_call + p for p in expect_block([ready(command=ready_call)], pr="5")]
    merge = "gh pr merge 5&>log"
    problems += ["`%s`, PR 6 waits: " % merge + p
                 for p in expect_block([ready("6"), shell(merge)], pr="6", not_named=["5"])]
    problems += ["`%s`, PR 5 waits: " % merge + p for p in expect_silent([ready("5"), shell(merge)])]
    for create in ("gh pr create --draft", "gh pr create --draft&>log", "gh pr create --draft>log"):
        problems += ["`%s`: " % create + p for p in expect_block(opened("gh", command=create, check_in=False))]
    marked = "merge %s --ready>&2 && false" % CI_PR
    problems += ["`%s`: " % marked + p for p in expect_block(failed_ready(marked, READY_NOW + "Exit code 1"))]
    for word in ('"--ready>&2"', "--ready\\>log"):   # one word to bash, and it is not --ready
        other = "merge %s %s && false" % (CI_PR, word)
        problems += ["`%s`: " % other + p for p in expect_silent(failed_ready(other, "Exit code 1"))]
    descriptor = "gh pr ready 5>log"
    problems += ["`%s`: " % descriptor + p
                 for p in expect_block([ready(command=descriptor)], pr=None, not_named=["5"])]
    return problems


def guessed_rows():
    """(label, records between this session's create of CI_PR on feat-own and the ready call, the ready call's text, the PR
    number a guess would take) for CI261."""
    bare = "gh pr ready"
    merge = call(cid(), "gh pr merge %s --squash" % CI_PR, desc="Merge the PR")
    merged = [merge, bash_result(merge["message"]["content"][0]["id"], "Merged pull request #%s\n" % CI_PR)]
    create = 'gh pr create -R %s/other-repo --head %s --title "Lane" --body "x"' % (CI_OWNER, OWN_HEAD)
    second_repo = opened("gh", number=CI_CREATED_PR, head=OWN_HEAD, draft=False, repo="other-repo", command=create,
                         check_in=False)
    pending_create = 'gh pr create --draft --head %s --title "Lane" --body "x"' % NEXT_HEAD
    return (
        ("a switch with no result yet", [call(cid(), "git switch %s" % NEXT_HEAD)], bare, CI_PR),
        ("a create with no result yet", [call(cid(), pending_create)], bare, CI_PR),
        ("a switch in the ready call's own command", [], "git switch %s && %s" % (NEXT_HEAD, bare), CI_PR),
        ("a gh pr checkout in the same command", [], "gh pr checkout %s && %s" % (CI_OTHER_PR, bare), CI_PR),
        ("a variable as the PR word", [], 'gh pr ready "$branch"', CI_PR),
        ("a quoted name as the PR word", [], "gh pr ready 'feat-other'", CI_PR),
        ("a -R that does not read", [], 'gh pr ready -R "$repo"', CI_PR),
        ("a folder in doubt", [], 'cd "$dir" && gh pr ready', CI_PR),
        ("a PR this session already merged", merged, bare, CI_PR),
        ("the same branch name in a second repo", second_repo, bare, CI_CREATED_PR),
    )


@case
def CI261_bare_wait_whose_pr_cannot_be_told_keeps_the_ask_and_reads_no_guessed_pr():
    """CI261. Each way a ready call that names no number cannot be tied to a PR, or must not be: with GitHub reading the
    guessed number merged, the Stop still asks and never reads that number."""
    problems = []
    for label, between, command, guess in guessed_rows():
        records = [prompt("merge when green")] + checked_out(OWN_HEAD) + opened("gh", head=OWN_HEAD, check_in=False)
        records += between + [ready(command=command)] + cron_set(RET_A, fires_in=FIRED_AHEAD)[0]
        out, log = stop_reading(desktop(records), {guess: "merged"})
        problems += [f"{label}: " + p for p in read_bound_problems(log)]
        problems += expect("Auto-fix" in (block_reason(out, []) or ""), f"{label}: no Auto-fix ask: {out[:200]!r}")
        problems += expect(guess not in log, f"{label}: GitHub was read for the guessed PR {guess}: {log!r}")
    return problems


@case
def CI210_local_wait_opened_only_by_a_running_read_still_blocks():
    """CI210. a local session whose open wait comes only from a read that showed checks running: this session created its
    PR ready (gh pr create with no --draft, which no watched call opens), then a pending gh pr checks of this PR. The read
    opens a wait no watch covers, so the Stop still blocks and names the PR. Local session (remote False). Control: a
    local ready with no read is silent"""
    run = opened("gh", head=OWN_HEAD, draft=False, check_in=False) + status_read("checks", CI_PR, "pending")
    return expect_block(run, remote=False) + ["control, local ready: " + p
                                              for p in expect_silent([ready()], remote=False)]


@case
def CI211_cloud_desktop_wait_keeps_the_timer_block():
    """CI211. a cloud session (CLAUDE_CODE_REMOTE true) with a desktop ready wait and no watcher call keeps the timer
    block of decision ci-wait-reads-run-status: the reason names CronCreate and ScheduleWakeup and says recurring is
    false (desktop_remedy_problems). The Auto-fix ask is for a local or desktop run only, so it must not print here"""
    run_problems, out = ci_run(desktop_wait())
    ask = load_module().CI_REMEDY_DESKTOP_AUTOFIX % CI_PR
    problems = run_problems + desktop_remedy_problems(out) + uncovered_red_problems(out)
    return problems + expect(ask not in out, f"a cloud session printed the Auto-fix ask, want the timer block: {out[:200]!r}")


@case
def CI212_pending_read_of_a_draft_wait_stays_silent_when_watched():
    """CI212. a local session, or a desktop session with Auto-fix on, whose draft PR a watched call opened: a draft create
    with no check-in, or a create then a push of the draft's branch, then a pending gh pr checks of the same PR. The CI
    watcher covers the draft's wait, and a running read of its PR keeps that cover, so the Stop prints nothing. Scope
    first: a cloud session blocks on the same records. Controls: a CI unknown line or a red verdict between the create
    and the read still blocks. A green verdict closes the draft's wait, so a later read that shows checks running again
    (a rerun, which starts no watch) blocks"""
    create = opened("gh", head=OWN_HEAD, check_in=False)
    create_and_push = create + pushed(OWN_HEAD, OLD_SHA, OWN_SHA)
    read = status_read("checks", CI_PR, "pending")
    inp = {"url": PR_URL, "auto_fix": True, "address_comments": True}
    problems = []
    for label, moves in (("create", create), ("create and push", create_and_push)):
        problems += ["%s, cloud: %s" % (label, p) for p in expect_block(moves + read)]
        problems += ["%s, local: %s" % (label, p) for p in expect_silent(moves + read, remote=False)]
        auto_fix = [prompt("merge when green")] + moves + app_call("set_monitor", inp, monitor_text(PR_REF))
        problems += ["%s, desktop with Auto-fix on: %s" % (label, p)
                     for p in expect_silent(desktop(auto_fix + read), remote=False)]
    for label, verdict in (("CI unknown line", UNKNOWN), ("red verdict", RED)):
        problems += ["control, %s between the create and the read: %s" % (label, p)
                     for p in expect_block(create + [prompt(verdict)] + read, remote=False)]
    rerun = create + [prompt(GREEN)] + read
    return problems + ["green verdict, then a read that shows checks running again: " + p
                       for p in expect_block(rerun, remote=False)]


MID_SHA = "3d6a9e0f1b2c4d5e6f708192a3b4c5d6e7f80912"  # the branch head after the first of two pushes to a draft (CI218, CI219)
OLDER_RED = "CI red on %s: lint, unit" % MID_SHA[:7]
OLDER_UNKNOWN = "CI unknown on %s: still running" % MID_SHA[:7]
OLDER_GREEN = "CI green on %s: no failing jobs" % MID_SHA[:7]
NEWEST_RED = "CI red on %s: lint, unit" % OWN_SHA[:7]
NEWEST_GREEN = "CI green on %s: no failing jobs" % OWN_SHA[:7]


def failed_create(command, text):
    """A Bash call of command that ran and exited non-zero, and its error result, whose text is text: is_error true, as a
    failed Bash call leaves it. The text is what the create printed, so it names the PR the create made."""
    rec = call(cid(), command, desc="Open the PR")
    return [rec, tool_result(rec["message"]["content"][0]["id"], text, is_error=True, tool_use_result="Error: " + text)]


def failed_push(branch, old, new):
    """A `git push origin <branch> && false` call that moved the branch from old to new, then exited non-zero: git's
    old..new line is its error result, with is_error true."""
    rec = call(cid(), "git push origin %s && false" % branch, desc="Push the lane branch")
    text = "   %s..%s  %s -> %s\nExit code 1" % (old[:7], new[:7], branch, branch)
    return [rec, tool_result(rec["message"]["content"][0]["id"], text, is_error=True, tool_use_result="Error: " + text)]


@case
def CI213_local_ready_that_ran_and_failed_has_no_watch_and_blocks():
    """CI213. a local session whose `gh pr ready N && false` ran, so the PR is ready, and whose result is an error that is no
    refusal: no PostToolUse hook runs for a failed call, so no watch covers the wait, and the Stop demands a check-in naming
    the PR. Local session (remote False). Control: the same local ready that succeeds is silent, since the watch covers it"""
    failed = failed_ready("gh pr ready %s && false" % CI_PR, "Exit code 1")
    return expect_block(failed, remote=False) + ["control, ready that succeeds: " + p
                                                 for p in expect_silent([ready()], remote=False)]


@case
def CI214_desktop_ready_that_ran_and_failed_demands_a_checkin():
    """CI214. a desktop session whose `gh pr ready N && false` ran, with an error result that is no refusal: the wait has no
    watch (CI213), so the Stop demands a check-in, and its block names CronCreate or ScheduleWakeup (DESKTOP_CHECKIN_TOOLS).
    Desktop session (remote False). Control: the same desktop ready that succeeds gets the Auto-fix ask (autofix_ask), since
    the watch covers it"""
    failed = desktop([prompt("merge when green")] + failed_ready("gh pr ready %s && false" % CI_PR, "Exit code 1"))
    run_problems, out = ci_run(failed, remote=False)
    return run_problems + block_problems(out, must_name=DESKTOP_CHECKIN_TOOLS) \
        + ["control, ready that succeeds: " + p for p in autofix_ask(desktop_wait())]


@case
def CI215_local_draft_create_that_ran_and_failed_with_its_url_blocks():
    """CI215. a local session whose `gh pr create --draft --head <branch> && false` made the PR and printed its URL, then
    exited non-zero: the PR is open, but the failed call starts no watch, so the Stop demands a check-in naming the PR.
    Local session (remote False). Control: the same create that exits zero is silent (CI233). CI170 holds the other failed
    create, whose error names a PR that already existed: that one opens nothing"""
    command = 'gh pr create --draft --head %s --title "Lane" --body "x" && false' % OWN_HEAD
    failed = failed_create(command, "%s\nExit code 1" % OPENED_URL)
    return expect_block(failed, remote=False) + ["control, create that exits zero: " + p
                                                 for p in expect_silent(opened("gh", head=OWN_HEAD, check_in=False),
                                                                        remote=False)]


@case
def CI216_local_push_that_ran_and_failed_with_its_moved_ref_blocks():
    """CI216. a local session whose draft PR this session opened, then `git push origin <branch> && false` moved the branch
    and exited non-zero: the new head has no watch, since the failed push's PostToolUse hook did not run, so the Stop demands
    a check-in naming the PR. Local session (remote False). Scope: the draft create alone is silent. Control: the same push
    that exits zero is silent (CI234)"""
    made = opened("gh", head=OWN_HEAD, check_in=False)
    problems = ["scope, the draft create alone: " + p for p in expect_silent(made, remote=False)]
    problems += expect_block(made + failed_push(OWN_HEAD, OLD_SHA, OWN_SHA), remote=False)
    return problems + ["control, push that exits zero: " + p
                       for p in expect_silent(made + pushed(OWN_HEAD, OLD_SHA, OWN_SHA), remote=False)]


@case
def CI217_draft_marked_ready_then_pushed_demands_a_checkin():
    """CI217. a draft PR this session opened, marked ready with `gh pr ready N`, then pushed to its branch. No
    watch covers the new head (ci_wake.py starts none for a push to a ready PR), so the Stop demands a check-in. Local
    session (remote False), then a desktop session, whose block names CronCreate or ScheduleWakeup (DESKTOP_CHECKIN_TOOLS).
    Scope and control: the same draft and ready with no later push is silent locally"""
    ready_only = opened("gh", head=OWN_HEAD, check_in=False) + [ready()]
    problems = ["scope, ready with no later push: " + p for p in expect_silent(ready_only, remote=False)]
    pushed_later = ready_only + pushed(OWN_HEAD, OLD_SHA, OWN_SHA)
    problems += expect_block(pushed_later, remote=False)
    run_problems, out = ci_run(desktop([prompt("merge when green")] + pushed_later), remote=False)
    return problems + ["desktop: " + p for p in run_problems + block_problems(out, must_name=DESKTOP_CHECKIN_TOOLS)]


@case
def CI218_verdict_on_an_older_head_does_not_touch_the_newer_heads_wait():
    """CI218. a draft this session opened, then two pushes to its branch (old..mid, mid..new), so its wait is on
    the newest head. A red or unknown verdict for the older head (mid) does not touch that wait, which the watch still covers,
    so the Stop is silent. Local session (remote False). Scope: the two pushes alone are silent. Controls: a red verdict for
    the newest head demands, and with no push (the wait's head unknown) a red verdict demands, as today"""
    created = opened("gh", head=OWN_HEAD, check_in=False)
    drafted = created + pushed(OWN_HEAD, OLD_SHA, MID_SHA) + pushed(OWN_HEAD, MID_SHA, OWN_SHA)
    problems = ["scope, two pushes and no verdict: " + p for p in expect_silent(drafted, remote=False)]
    for label, verdict in (("red", OLDER_RED), ("unknown", OLDER_UNKNOWN)):
        problems += ["%s for the older head: %s" % (label, p)
                     for p in expect_silent(drafted + [prompt(verdict)], remote=False)]
    problems += ["control, red for the newest head: " + p
                 for p in expect_block(drafted + [prompt(NEWEST_RED)], remote=False)]
    return problems + ["control, head unknown, red: " + p
                       for p in expect_block(created + [prompt(NEWEST_RED)], remote=False)]


@case
def CI219_green_on_an_older_head_does_not_close_the_newer_heads_wait():
    """CI219. the same two pushes to a draft, in a cloud session, where the wait has no check-in
    and blocks. A green verdict for the older head (mid) does not close that wait, so the Stop still blocks and names the
    PR. Scope: the cloud wait blocks before any verdict. Control: a green verdict for the newest head closes it, so the Stop
    is silent"""
    drafted = opened("gh", head=OWN_HEAD, check_in=False) + pushed(OWN_HEAD, OLD_SHA, MID_SHA) \
        + pushed(OWN_HEAD, MID_SHA, OWN_SHA)
    problems = ["scope, two pushes and no verdict: " + p for p in expect_block(drafted)]
    problems += ["after green for the older head: " + p for p in expect_block(drafted + [prompt(OLDER_GREEN)])]
    return problems + ["control, green for the newest head: " + p
                       for p in expect_silent(drafted + [prompt(NEWEST_GREEN)])]


def ready_and_green():
    """A draft PR this session opened with no check-in (its watch covers it), marked ready, and a green verdict for it.
    The ready call has its result: a real result marks the PR ready in the watcher, and a push to its branch after that
    moves a head no watch covers, so the result is what the cases below test."""
    marked = answered(ready(), 'Pull request %s/%s#%s is marked as "ready for review"\n' % (CI_OWNER, CI_REPO, CI_PR))
    return opened("gh", head=OWN_HEAD, check_in=False) + marked + [prompt(GREEN)]


def merged_by_gh(number=CI_PR):
    """A Bash call of `gh pr merge N --squash` and its stdout."""
    return answered(shell("gh pr merge %s --squash" % number), "Squashed and merged pull request #%s\n" % number)


def merged_bare():
    """A Bash call of `gh pr merge --squash` with no PR number, which merges the current branch's PR, and its stdout."""
    return answered(shell("gh pr merge --squash"), "Squashed and merged pull request #%s\n" % CI_PR)


def closed_by_gh(number=CI_PR):
    """A Bash call of `gh pr close N` and its stdout."""
    return answered(shell("gh pr close %s" % number), "Closed pull request #%s\n" % number)


@case
def CI220_push_after_ready_green_and_merge_is_silent_and_a_push_with_no_merge_demands():
    """CI220. a draft PR this session opened, marked ready, a green verdict, then `gh pr merge N`, then a push of the PR's
    branch: the merge leaves no wait for the push, so the Stop is silent. Row: a bare `gh pr merge --squash` (no number),
    which merges the current branch's PR, ends the same wait, so its push is silent too. Local session (remote False).
    Control: the same ready, green and push with no merge demands a check-in naming the PR (CI217's rule)"""
    merged = ready_and_green() + merged_by_gh() + pushed(OWN_HEAD, OLD_SHA, OWN_SHA)
    problems = expect_silent(merged, remote=False) + ["cloud: " + p for p in expect_silent(merged)]
    problems += ["desktop: " + p for p in expect_silent(desktop(merged), remote=False)]
    problems += ["bare merge, no number: " + p for p in expect_silent(
        ready_and_green() + merged_bare() + pushed(OWN_HEAD, OLD_SHA, OWN_SHA), remote=False)]
    return problems + ["control, no merge: " + p for p in expect_block(
        ready_and_green() + pushed(OWN_HEAD, OLD_SHA, OWN_SHA), remote=False)]


@case
def CI221_push_after_ready_green_and_close_is_silent_and_a_push_with_no_close_demands():
    """CI221. as CI220, with `gh pr close N` in place of the merge: the closed PR leaves no wait for the push, so the Stop
    is silent. Local session (remote False). Control: the same ready, green and push with no close demands a check-in
    naming the PR (CI217's rule)"""
    closed = ready_and_green() + closed_by_gh() + pushed(OWN_HEAD, OLD_SHA, OWN_SHA)
    problems = expect_silent(closed, remote=False) + ["cloud: " + p for p in expect_silent(closed)]
    problems += ["desktop: " + p for p in expect_silent(desktop(closed), remote=False)]
    return problems + ["control, no close: " + p for p in expect_block(
        ready_and_green() + pushed(OWN_HEAD, OLD_SHA, OWN_SHA), remote=False)]


@case
def CI222_replacement_draft_after_the_merge_has_a_covered_wait_that_a_push_leaves_silent():
    """CI222. a draft PR this session opened, marked ready, a green verdict, and merged with `gh pr merge N`; then a
    replacement draft PR, number CI_OTHER_PR, on the same branch, and a push of that branch. The replacement's own wait is
    covered by its watch in a local session, so the Stop is silent. Scope, cloud (remote True): the same records block and
    name CI_OTHER_PR and not CI_PR, so the replacement opens a wait the Stop can see. Control: the same ready, green and
    push with no merge demands a check-in naming CI_PR (CI217's rule)"""
    merged = ready_and_green() + merged_by_gh()
    replaced = opened("gh", number=CI_OTHER_PR, head=OWN_HEAD, check_in=False) + pushed(OWN_HEAD, OLD_SHA, OWN_SHA)
    problems = ["scope, cloud: " + p for p in expect_block(merged + replaced, pr=CI_OTHER_PR, not_named=(CI_PR,))]
    problems += ["local: " + p for p in expect_silent(merged + replaced, remote=False)]
    return problems + ["control, no merge: " + p for p in expect_block(
        ready_and_green() + pushed(OWN_HEAD, OLD_SHA, OWN_SHA), remote=False)]


@case
def CI223_desktop_wait_merged_by_hand_prints_no_auto_fix_block():
    """CI223. a desktop session with Auto-fix off (no watcher call), whose ready wait was merged by hand: pr_state reads
    the PR as merged (faked as CI203 fakes it). With no check-in the Stop must print no block, so no Auto-fix ask. With an
    unfired CronCreate check-in, which covers the wait, it prints no block either, only the cancel line (CI130).
    Desktop session (remote False). Scope: the same no-check-in records with the PR open print the Auto-fix ask"""
    def stop_out(records, state):
        _, out, _, _ = stop_in_process(transcript(records), patch={"pr_state": state_reader(state, [])}, remote=False)
        return out
    problems = ["scope, PR open: " + p for p in autofix_ask_problems(stop_out(desktop_wait(), "open"), pr=CI_PR)]
    no_checkin = stop_out(desktop_wait(), "merged")
    problems += expect('"block"' not in no_checkin, f"PR {CI_PR} merged by hand with no check-in, the Stop blocked: "
                                                     f"{no_checkin[:200]!r}")
    checked = stop_out(desktop_wait(*cron_set(RET_A)[0]), "merged")
    return problems + expect('"block"' not in checked, f"PR {CI_PR} merged by hand with a check-in, the Stop blocked: "
                                                       f"{checked[:200]!r}")


# ---- Stop gaps the watcher's real cover shows (CI226 to CI232): the Stop may be silent only for a wait ci_wake.py watches ----
GIT_C_HEAD = "4e7a9d2b1c3f5e6a7b8c9d0e1f2a3b4c5d6e7f80"  # the head a `git -C <folder> push` moves the branch to (CI227, CI228)
LANE_FOLDER = "/work/lane"  # the worktree that push runs in
MARKED_READY = 'Pull request %s/%s#%s is marked as "ready for review"\n' % (CI_OWNER, CI_REPO, CI_PR)
READY_NOW = ("merge: #%s is ready now. No pull request was merged. When its run is green, run --confirm again to merge.\n"
             % CI_PR)  # merge/merge.py, the --ready branch, when host.ready(n) marks the PR
STAYS_DRAFT = ("merge: #%s stays a draft (no reason given). Mark it ready after its draft run shows, then run --confirm "
               "again to merge. No pull request was merged.\n" % CI_PR)
R_READY = "gh -R %s/%s pr ready %s" % (CI_OWNER, CI_REPO, CI_PR)
R_CREATE = 'gh -R %s/%s pr create --draft --title "Lane" --body "x"' % (CI_OWNER, CI_REPO)


def green_on(sha):
    """A user message with a green verdict line for sha, as the watcher prints it."""
    return "CI green on %s: no failing jobs" % sha[:7]


def red_on(sha):
    """A user message with a red verdict line for sha, as the watcher prints it."""
    return "CI red on %s: lint, unit" % sha[:7]


def pushed_from(folder, branch, old, new):
    """A `git -C <folder> push origin <branch>` call and its result in git's form, old..new branch -> branch. The check
    reads no -C call (git_sub returns None for one), so the new head is not among its heads."""
    rec = call(cid(), "git -C %s push origin %s" % (folder, branch), desc="Push the lane branch from its worktree")
    text = "   %s..%s  %s -> %s\n" % (old[:7], new[:7], branch, branch)
    return [rec, bash_result(rec["message"]["content"][0]["id"], text)]


def merge_ready(text):
    """A Bash call of `merge N --ready`, the merge tool's check mode that marks the PR ready, and its stdout."""
    return answered(shell("merge %s --ready" % CI_PR), text)


def watcher_prefilter(draft, matchers=("Bash",)):
    """The shell prefilter patterns of the settings.json PostToolUse rows that run hooks/ci_wake.py for a ready call
    (draft False) or a draft create or push (draft True), in the matchers given (Bash by default). The hook runs ci_wake.py
    only when the call's input matches one of them, so a case reads the file's own rows and never a copy of the pattern."""
    with open(SETTINGS, encoding="utf-8") as f:
        cfg = json.load(f)
    want = '"draft": *%s' % ("true" if draft else "false")
    pats = set()
    for entry in cfg.get("hooks", {}).get("PostToolUse", []):
        if entry.get("matcher") not in matchers:
            continue
        for h in entry.get("hooks", []):
            command = h.get("command", "")
            found = re.findall(r"p='((?:[^'\\]|\\.)*)'", command) if "ci_wake.py" in command else []
            if found and found[0] == want:
                pats.add(found[-1])
    return sorted(pats)


def watcher_accepts(draft, command):
    """True when a watcher row's Bash prefilter matches the call's command, so the hook runs ci_wake.py for it."""
    subject = json.dumps({"command": command})
    return any(re.search(p, subject) for p in watcher_prefilter(draft))


def watcher_matchers():
    """The matcher of each PostToolUse settings.json row that runs hooks/ci_wake.py."""
    with open(SETTINGS, encoding="utf-8") as f:
        cfg = json.load(f)
    return [entry.get("matcher", "") for entry in cfg.get("hooks", {}).get("PostToolUse", [])
            if any("ci_wake.py" in h.get("command", "") for h in entry.get("hooks", []))]


@case
def CI226_merge_ready_then_a_push_to_the_ready_pr_demands_a_checkin():
    """CI226. a draft this session opened, a push and a green verdict, then `merge N --ready` whose result says the PR is
    ready now (the merge tool marked it ready), a red verdict, and a push to its branch. The push lands on a ready PR,
    which hooks/ci_wake.py starts no watch for, so the Stop blocks and names the PR. Local session (remote False). Scope:
    the same records block in a cloud session. Controls: the same flow with `gh pr ready N` and its marked-ready result
    blocks (CI217's rule); with merge's result saying the PR stays a draft, the push is watched and the Stop is silent"""
    created = opened("gh", head=OWN_HEAD, check_in=False)
    drafted = created + pushed(OWN_HEAD, OLD_SHA, MID_SHA) + [prompt(OLDER_GREEN)]
    final = pushed(OWN_HEAD, MID_SHA, OWN_SHA)
    run = drafted + merge_ready(READY_NOW) + [prompt(OLDER_RED)] + final
    problems = ["scope, cloud: " + p for p in expect_block(run)]
    problems += ["local: " + p for p in expect_block(run, remote=False)]
    via_gh = drafted + answered(ready(), MARKED_READY) + [prompt(OLDER_RED)] + final
    problems += ["control, gh pr ready: " + p for p in expect_block(via_gh, remote=False)]
    stays = drafted + merge_ready(STAYS_DRAFT) + [prompt(OLDER_RED)] + final
    return problems + ["control, stays a draft: " + p for p in expect_silent(stays, remote=False)]


@case
def CI227_red_on_a_head_pushed_by_git_C_blocks_the_ready_wait():
    """CI227. a draft this session opened, its push of head A (the transcript shows the range), a `git -C <folder> push`
    of head B (git prints B's range, but the check reads no -C call, so it learns no B), `gh pr ready N`, a check-in, then
    a red verdict for B. The red is for the newest head, so the wait is open again and the Stop blocks, naming the PR.
    Local session (remote False). Controls: a red for head A, which the check knows, blocks; the same records with no
    verdict are silent, since the ready wait is covered"""
    created = opened("gh", head=OWN_HEAD, check_in=False)
    heads = created + pushed(OWN_HEAD, OLD_SHA, OWN_SHA) + pushed_from(LANE_FOLDER, OWN_HEAD, OWN_SHA, GIT_C_HEAD)
    waiting = [prompt("merge when green")] + heads + answered(ready(), MARKED_READY) + [checkin(SEND_LATER)]
    problems = ["red on head B: " + p for p in expect_block(waiting + [prompt(red_on(GIT_C_HEAD))], remote=False)]
    problems += ["control, red on head A: " + p for p in expect_block(waiting + [prompt(red_on(OWN_SHA))], remote=False)]
    return problems + ["control, no verdict: " + p for p in expect_silent(waiting, remote=False)]


@case
def CI228_green_on_a_head_pushed_by_git_C_closes_the_ready_wait():
    """CI228. as CI227 with no check-in after the ready call: a cloud session blocks, and a desktop session with Auto-fix
    off gets the Auto-fix ask. Then a green verdict for head B closes the wait, since it is B's own, so the cloud session
    is silent and the desktop session prints nothing (no Auto-fix ask, no timer block). Controls: with no verdict, the
    cloud session blocks and the desktop session asks for Auto-fix"""
    created = opened("gh", head=OWN_HEAD, check_in=False)
    heads = created + pushed(OWN_HEAD, OLD_SHA, OWN_SHA) + pushed_from(LANE_FOLDER, OWN_HEAD, OWN_SHA, GIT_C_HEAD)
    waiting = [prompt("merge when green")] + heads + answered(ready(), MARKED_READY)
    green = waiting + [prompt(green_on(GIT_C_HEAD))]
    problems = ["cloud, green on head B: " + p for p in expect_silent(green)]
    problems += ["desktop, green on head B: " + p for p in expect_silent(desktop(green), remote=False)]
    problems += ["control, cloud, no verdict: " + p for p in expect_block(waiting)]
    run_problems, out = ci_run(desktop(waiting), remote=False)
    return problems + run_problems + ["control, desktop, no verdict: " + p
                                      for p in autofix_ask_problems(out, pr=CI_PR)]


@case
def CI229_gh_R_ready_blocks_locally_since_the_watcher_prefilter_rejects_it():
    """CI229. `gh -R <repo> pr ready N` in a local session. The settings.json row that runs hooks/ci_wake.py for a Bash
    call matches only when `gh`, up to 16 characters, `pr`, up to 16 characters and `ready` sit in the command
    (watcher_prefilter). The -R value is longer than that gap, so the watcher starts nothing and the Stop blocks, naming
    the PR. Scope: the prefilter rejects the call, which is the cause. Control: the plain `gh pr ready N`, which the
    prefilter accepts, is silent locally, since the watch covers it"""
    problems = expect(watcher_accepts(False, "gh pr ready %s" % CI_PR),
                      "scope: the parsed ready prefilter does not accept a plain gh pr ready, so the read of settings.json is wrong")
    problems += expect(not watcher_accepts(False, R_READY),
                       "scope: the watcher's ready prefilter accepts %r, so ci_wake.py watches it and this block no longer "
                       "holds" % R_READY)
    problems += expect_block([ready(command=R_READY)], remote=False)
    return problems + ["control, plain ready: " + p for p in expect_silent([ready()], remote=False)]


@case
def CI230_gh_R_draft_create_blocks_locally_since_the_watcher_prefilter_rejects_it():
    """CI230. `gh -R <repo> pr create --draft` in a local session, with its URL in the result. As CI229, the watcher's
    draft-create prefilter rejects the call (watcher_prefilter), so the draft's wait has no watch and the Stop blocks,
    naming the PR. Scope: the prefilter rejects the call. Control: the plain `gh pr create --draft`, which the prefilter
    accepts, is silent locally (CI233)"""
    problems = expect(watcher_accepts(True, "gh pr create --draft --title Lane"),
                      "scope: the parsed draft prefilter does not accept a plain gh pr create --draft, so the read of "
                      "settings.json is wrong")
    problems += expect(not watcher_accepts(True, R_CREATE),
                       "scope: the watcher's draft prefilter accepts %r, so ci_wake.py watches it and this block no longer "
                       "holds" % R_CREATE)
    problems += expect_block(opened("gh", command=R_CREATE, check_in=False), remote=False)
    return problems + ["control, plain draft create: " + p
                       for p in expect_silent(opened("gh", head=OWN_HEAD, check_in=False), remote=False)]


@case
def CI231_plugin_prefixed_mcp_ready_blocks_locally_since_no_watcher_row_matches_it():
    """CI231. `mcp__plugin_github_github__update_pull_request` with draft false marks a PR ready. The PostToolUse rows of
    settings.json that run hooks/ci_wake.py match only `mcp__github__update_pull_request` (watcher_matchers), so no watch
    starts and the Stop blocks, naming the PR. Local session (remote False). Scope: no row's matcher matches the plugin
    name. Control: `mcp__github__update_pull_request` with draft false is matched and silent locally"""
    name = "mcp__plugin_github_github__update_pull_request"
    matched = [m for m in watcher_matchers() if re.fullmatch(m, name)]
    problems = expect("mcp__github__update_pull_request" in watcher_matchers(),
                      "scope: no watcher row's matcher is mcp__github__update_pull_request, so the read of settings.json "
                      "is wrong")
    problems += expect(not matched, "scope: a watcher row's matcher %r matches %s, so ci_wake.py watches it and this block "
                                    "no longer holds" % (matched, name))
    problems += expect_block([mcp_pr(name, draft=False)], remote=False)
    return problems + ["control, mcp__github__: " + p
                       for p in expect_silent([mcp_pr(MCP_READY, draft=False)], remote=False)]


@case
def CI232_second_ready_after_a_push_to_the_ready_pr_with_no_verdict_blocks():
    """CI232. a draft this session opened and marked ready, a push of its branch (ci_wake.py starts no watch for a push to
    a ready PR), then `gh pr ready N` again with no verdict between. The first ready watch still runs and holds the PR's
    lock (hooks/ci_wake.py, lock_pr), so the second ready starts no watch and the pushed head is unwatched. The Stop
    blocks, naming the PR. Local session (remote False). The lock is not in the transcript; the case reads the sequence
    the transcript shows. Controls: two ready calls with no push between are silent, since the first watch covers the same
    head; and a green verdict for the first watch's head before the push releases the lock, so the second ready is silent"""
    marked = opened("gh", head=OWN_HEAD, check_in=False) + answered(ready(), MARKED_READY)
    problems = expect_block(marked + pushed(OWN_HEAD, OLD_SHA, OWN_SHA) + [ready()], remote=False)
    problems += ["control, no push between: " + p for p in expect_silent(marked + [ready()], remote=False)]
    released = marked + [prompt(green_on(OLD_SHA))] + pushed(OWN_HEAD, OLD_SHA, OWN_SHA) + [ready()]
    return problems + ["control, green before the push: " + p for p in expect_silent(released, remote=False)]


# ---- Stop gaps (CI236 to CI239): a verdict on a sha no call shows, a merge --ready of a PR this session did not open, and the
# copy of the watcher's prefilter patterns that the Stop keeps ----
UNSHOWN_SHA = "9999999"  # a sha that no call, result or prompt of these cases shows, as the watcher's verdict names it
MERGED_READY_7 = ("merge: #7 is ready now. No pull request was merged. "  # merge/merge.py's --ready line
                  "When its run is green, run --confirm again to merge.\n")


def ready_marked(number):
    """`gh pr ready <number>` and its marked-ready result, for a PR this session opened."""
    return answered(ready(number), 'Pull request %s/%s#%s is marked as "ready for review"\n' % (CI_OWNER, CI_REPO, number))


def merge_ready_7():
    """`merge 7 --ready` and the merge tool's line that PR 7 is ready now."""
    return answered(shell("merge 7 --ready"), MERGED_READY_7)


def lane_flow_to_push():
    """PR 5, a draft this session opened and marked ready, and its branch pushed from 1111111 to 2222222. No watch covers
    that push: ci_wake.py starts none for a push to a PR marked ready."""
    return opened("gh", number="5", head="lane5", check_in=False) + ready_marked("5") + pushed("lane5", "1111111", "2222222")


@case
def CI236_green_on_a_sha_no_call_shows_does_not_close_the_ready_wait_of_a_pushed_head():
    """CI236. PR 5 this session opened and marked ready, then its branch pushed to 2222222 (no watch covers that push), then
    `merge 7 --ready` for PR 7, which this session did not open, and a green verdict on 9999999, a sha no call shows. The
    verdict names no head of PR 5, so it closes nothing: the Stop blocks, naming PR 5 and not PR 7. Local session (remote
    False). Control: the same records with no verdict block too"""
    run = lane_flow_to_push() + merge_ready_7()
    problems = expect_block(run + [prompt(green_on(UNSHOWN_SHA))], pr="5", not_named=("7",), remote=False)
    return problems + ["control, no verdict: " + p for p in expect_block(run, pr="5", not_named=("7",), remote=False)]


@case
def CI237_second_ready_after_a_green_on_an_unshown_sha_and_another_pr_push_still_blocks():
    """CI237. the flow of CI236 up to the push: PR 5 opened and marked ready, its branch pushed to 2222222. Then draft PR 6
    this session opens on lane6 and pushes it (3333333..4444444), a green verdict on 9999999 (a sha no call shows), and
    `gh pr ready 5` again. The first ready watch of PR 5 still holds PR 5's lock with no verdict from it, so the second ready
    starts no watch and the pushed head is unwatched: the Stop blocks, naming PR 5. The green names no head of PR 5, so it
    cannot release that lock. Local session (remote False). Control: the same records with no verdict block too"""
    flow = lane_flow_to_push() + opened("gh", number="6", head="lane6", check_in=False) + pushed("lane6", "3333333", "4444444")
    problems = expect_block(flow + [prompt(green_on(UNSHOWN_SHA)), ready("5")], pr="5", not_named=("6",), remote=False)
    return problems + ["control, no verdict: " + p for p in expect_block(flow + [ready("5")], pr="5", not_named=("6",),
                                                                          remote=False)]


@case
def CI238_merge_ready_of_a_pr_this_session_did_not_open_then_a_push_to_its_branch_blocks():
    """CI238. `merge 7 --ready` says PR 7 is ready now, a PR this session did not open, so no call of the session ties
    its branch to it. Then `git push origin lane7` (aaaaaaa..bbbbbbb): the push lands on the PR the merge tool marked
    ready, which starts no watch, so the Stop blocks and names PR 7. Local session (remote False). Control: the same merge
    with no push is silent, so the push is the cause"""
    marked = merge_ready_7()
    problems = expect_block(marked + pushed("lane7", "aaaaaaa", "bbbbbbb"), pr="7", remote=False)
    return problems + ["control, no push: " + p for p in expect_silent(marked, remote=False)]


@case
def CI239_stop_prefilter_constants_equal_the_settings_rows_of_the_watcher():
    """CI239. the two prefilter patterns hooks/stall_watch.py keeps for the Stop, CI_WAKE_READY and CI_WAKE_DRAFT, are a copy
    of the shell prefilters of the settings.json PostToolUse rows that run hooks/ci_wake.py: the Stop reads only the
    transcript, so it cannot read the rows. This check keeps the copy equal to its home (decision copied-lists-fail). Each
    route's Bash and PowerShell rows hold exactly the pattern the constant holds. Scope: the draft rows do not hold the
    ready pattern, so one shared value cannot pass both routes"""
    mod = load_module("stall_watch_prefilters")
    problems = []
    for draft, const, name in ((False, mod.CI_WAKE_READY, "CI_WAKE_READY"), (True, mod.CI_WAKE_DRAFT, "CI_WAKE_DRAFT")):
        rows = watcher_prefilter(draft, matchers=("Bash", "PowerShell"))
        problems += expect(rows == [const.pattern],
                           f"{name} holds {const.pattern!r}, but the settings.json rows that run hooks/ci_wake.py hold {rows!r}")
    draft_rows = watcher_prefilter(True, matchers=("Bash", "PowerShell"))
    return problems + expect(draft_rows != [mod.CI_WAKE_READY.pattern],
                             "scope: the draft rows hold the ready pattern, so the check cannot tell the two routes apart")


# ---- Stop gaps (CI240 to CI246): a ready call on a shell variable, a push no record ties to a PR, a verdict that releases
# the ready hold, a ready call that failed or ran in the background, and the print strings
# the TOOL_* patterns read ----
REPO = os.path.join(HERE, "..")  # the checkout whose merge tool source files the print scan reads
OTHER_BRANCH = "feat-other"  # the head branch of CI_OTHER_PR, a PR this session opened as a non-draft (CI242)
UNTIED_BRANCH = "feat-untied"  # a branch no call shows as a PR's head, the one a push of an untied ready PR names (CI241)
FORMAT_SLOT = "1234567"  # what a format slot of a print string reads as: a number every TOOL_* pattern matches
PRINT_PATTERNS = ("TOOL_READY_HEAD", "TOOL_MARKED_READY", "TOOL_KEPT_DRAFT")  # read merge prints (CI246)


def ready_forms():
    """The three ready calls of a PR whose branch no call shows: bare, by the branch UNTIED_BRANCH, and by number CI_PR,
    each with gh's marked line. Each is (its label, its records, the PR the block names: None when it names none)."""
    return [("bare gh pr ready", answered(ready(command="gh pr ready"), MARKED_READY), None),
            ("gh pr ready %s" % UNTIED_BRANCH,
             answered(ready(command="gh pr ready %s" % UNTIED_BRANCH), MARKED_READY), None),
            ("gh pr ready %s" % CI_PR, answered(ready(), MARKED_READY), CI_PR)]


def merge_print_strings():
    """The text of each print the merge tool makes, in merge/merge.py and each family file it loads (merge_tool_copy.source_texts),
    with each format slot filled with FORMAT_SLOT: the string arguments of its say(...), _m.say(...) and print(...) calls, and of each
    *_FMT constant it formats. A docstring or a comment is no print. Each file is read as text and never run."""
    out = []
    for rel, text in merge_tool_copy.source_texts(REPO):
        tree = ast.parse(text, rel)
        inside = {id(child) for top in ast.walk(tree) if isinstance(top, ast.JoinedStr)
                  for child in ast.walk(top) if child is not top}
        nodes = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and _print_call(node.func):
                nodes += [n for arg in node.args for n in ast.walk(arg)]
            elif isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id.endswith("_FMT") for t in node.targets):
                nodes.append(node.value)
        for node in nodes:
            if id(node) in inside:
                continue
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                out.append(re.sub(r"\{[A-Za-z_]\w*\}", FORMAT_SLOT, node.value))
            elif isinstance(node, ast.JoinedStr):
                out.append("".join(v.value if isinstance(v, ast.Constant) else FORMAT_SLOT for v in node.values))
    return out


def _print_call(func):
    """True for the callee of a print: `print(...)`, `say(...)`, or `<view>.say(...)`, the form a family file uses through its `_m` view."""
    return (isinstance(func, ast.Name) and func.id in ("say", "print")) or (isinstance(func, ast.Attribute) and func.attr == "say")


@case
def CI240_ready_on_a_shell_variable_blocks_locally_since_no_watch_starts():
    """CI240. A ready call whose PR word is a shell variable starts no watch, so a local Stop blocks and names no PR. Two
    forms: a loop of merge-tool ready calls over "$n", and `gh pr ready "$pr"`. Each result is the line the call prints
    for PR CI_PR. A redirect's target is no PR word: `gh pr ready "$n" > log` blocks as well, and `gh pr ready > "$log"`
    is the bare call, which is watched and silent. Local session (remote False). Control: the numbered gh pr ready, whose
    watch covers it, is silent"""
    loop = answered(shell('for n in %s %s; do merge "$n" --ready; done' % (CI_PR, CI_OTHER_PR)), READY_NOW)
    gh = answered(ready(command='gh pr ready "$pr"'), MARKED_READY)
    problems = ["merge --ready over $n: " + p for p in expect_block(loop, pr=None, remote=False)]
    problems += ["gh pr ready $pr: " + p for p in expect_block(gh, pr=None, remote=False)]
    redirected = answered(ready(command='gh pr ready "$n" > log'), MARKED_READY)
    problems += ['gh pr ready "$n" > log: ' + p for p in expect_block(redirected, pr=None, remote=False)]
    to_variable = answered(ready(command='gh pr ready > "$log"'), MARKED_READY)
    problems += ['gh pr ready > "$log": ' + p for p in expect_silent(to_variable, remote=False)]
    return problems + ["control, gh pr ready N: " + p
                       for p in expect_silent(answered(ready(), MARKED_READY), remote=False)]


@case
def CI241_untied_push_after_a_ready_call_with_no_visible_branch_blocks_locally():
    """CI241. A ready call on a PR whose branch no call shows, then a push of UNTIED_BRANCH, which no record ties to any PR.
    The push is taken to be on that ready call, which moved its head with no watch, so a local Stop blocks. Three forms
    (ready_forms): bare, by branch, and by number, which names CI_PR. Local session (remote False). Control: each ready
    call alone is silent, since its watch covers it"""
    problems = []
    for label, marked, pr in ready_forms():
        problems += ["%s, untied push: " % label + p
                     for p in expect_block(marked + pushed(UNTIED_BRANCH, OLD_SHA, OWN_SHA), pr=pr, remote=False)]
        problems += ["%s, control, no push: " % label + p for p in expect_silent(marked, remote=False)]
    return problems


@case
def CI242_push_tied_to_another_known_pr_after_a_ready_call_blocks_nothing_locally():
    """CI242. A PR this session opened as a non-draft on OTHER_BRANCH (CI_OTHER_PR: no wait), then a ready call on a PR
    whose branch no call shows (ready_forms), then a push of OTHER_BRANCH. The push ties to CI_OTHER_PR, so no push is
    taken to be on the ready call and a local Stop prints nothing. Local session (remote False). Control: the same
    records with a push of UNTIED_BRANCH block on the ready PR, and do not name CI_OTHER_PR"""
    problems = []
    for label, marked, pr in ready_forms():
        other = opened("gh", number=CI_OTHER_PR, head=OTHER_BRANCH, draft=False, check_in=False)
        problems += ["%s, push tied to CI_OTHER_PR: " % label + p
                     for p in expect_silent(other + marked + pushed(OTHER_BRANCH, OLD_SHA, OWN_SHA), remote=False)]
        problems += ["%s, control, untied push: " % label + p
                     for p in expect_block(other + marked + pushed(UNTIED_BRANCH, OLD_SHA, OWN_SHA), pr=pr,
                                           not_named=(CI_OTHER_PR,), remote=False)]
    return problems


@case
def CI243_green_on_the_old_head_after_a_later_push_releases_the_hold_for_a_second_ready():
    """CI243. The ready hold of CI232, released by a verdict the transcript ties to its PR. PR CI_PR opened as a draft and
    marked ready, its branch pushed from OLD_SHA to OWN_SHA, a green verdict for OLD_SHA (the old end of that push, a head
    shown for the PR), then `gh pr ready` again. The verdict ends the first watch's hold, so the second ready starts its
    own watch and a local Stop prints nothing. Control: the same records with no verdict block, since the hold stands"""
    flow = opened("gh", head=OWN_HEAD, check_in=False) + answered(ready(), MARKED_READY)
    flow += pushed(OWN_HEAD, OLD_SHA, OWN_SHA)
    problems = expect_silent(flow + [prompt(green_on(OLD_SHA)), ready()], remote=False)
    return problems + ["control, no verdict: " + p for p in expect_block(flow + [ready()], remote=False)]


def ready_head_line(branch):
    """The line `merge N --ready` prints for CI_PR on this branch, built from READY_HEAD_FMT as the merge tool's source holds it."""
    formats = [ast.literal_eval(node.value) for rel, text in merge_tool_copy.source_texts(REPO) for node in ast.parse(text, rel).body
               if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant)
               and any(isinstance(t, ast.Name) and t.id == "READY_HEAD_FMT" for t in node.targets)]
    if len(formats) != 1:
        raise AssertionError("scope: the merge tool holds %d READY_HEAD_FMT lines, not one" % len(formats))
    return formats[0].format(n=CI_PR, sha=OLD_SHA[:9], branch=branch) + "\n"


@case
def CI244_head_line_of_a_merge_tool_ready_ties_a_later_push_to_its_pr():
    """CI244. `merge N --ready` on a PR this session did not open prints the PR's head and branch, so the Stop knows which later
    push is on it. A push of another branch is not, and a local Stop is silent. A push of that branch is, and a local Stop blocks and
    names CI_PR. Local session (remote False). Control: with no head line, the push of the other branch is taken to be on the PR"""
    tied = merge_ready(ready_head_line(UNTIED_BRANCH) + READY_NOW)
    other = pushed(OTHER_BRANCH, UNTIED_SHA, OWN_SHA)  # it leaves a sha that is not the PR's head, which would tie it too
    problems = ["another branch: " + p for p in expect_silent(tied + other, remote=False)]
    problems += ["its branch: " + p for p in expect_block(tied + pushed(UNTIED_BRANCH, OLD_SHA, OWN_SHA), remote=False)]
    windows = merge_ready((ready_head_line(UNTIED_BRANCH) + READY_NOW).replace("\n", "\r\n"))  # as Python prints on Windows
    problems += ["another branch, CRLF: " + p for p in expect_silent(windows + other, remote=False)]
    return problems + ["control, no head line: " + p for p in expect_block(merge_ready(READY_NOW) + other, remote=False)]


@case
def CI245_merge_tool_ready_that_failed_after_its_mark_or_ran_in_the_background_blocks_locally():
    """CI245. Two merge-tool ready calls whose watch the Stop does not see. (a) `merge N --ready && false`: the tool
    printed its ready line, then the call failed, and no PostToolUse hook runs for a failed call. (b) `merge N --ready`
    run in the background: `hooks/ci_wake.py` watches the PR once it reads ready, but the launch result shows no mark,
    so the Stop reads the run as not covered. A local Stop blocks and names CI_PR in each.
    Local session (remote False). Controls: (a) the same failure without the ready line, so no mark, is silent; (b) the
    foreground call with its ready line is silent"""
    failed = failed_ready("merge %s --ready && false" % CI_PR, READY_NOW + "Exit code 1")
    unmarked = failed_ready("merge %s --ready && false" % CI_PR, "Exit code 1")
    rec = call(cid(), "merge %s --ready" % CI_PR, background=True, desc="Mark the PR ready")
    job = started(rec["message"]["content"][0]["id"], "bready4217", win_path("bready4217"), False)
    background = [rec, job, notice("bready4217")]
    problems = ["failed after its mark: " + p for p in expect_block(failed, remote=False)]
    problems += ["ran in the background: " + p for p in expect_block(background, remote=False)]
    problems += ["control, failed before its mark: " + p for p in expect_silent(unmarked, remote=False)]
    return problems + ["control, foreground with its ready line: " + p
                       for p in expect_silent(merge_ready(READY_NOW), remote=False)]


@case
def CI246_each_tool_pattern_matches_a_print_string_of_the_merge_tool():
    """CI246. Each TOOL_* pattern of hooks/stall_watch.py matches a print string of the merge tool (merge/merge.py and the family
    files it loads), so the Stop still reads the merge tool's own lines: the PR's head and branch, the ready mark and
    the kept draft. A pattern that no print matches reads a line the tool no longer prints. Scope: the scan finds TOOL_* names and a
    ready line, so it searches a real list. Reads the source as text; no merge run."""
    mod = load_module("stall_watch_tool_patterns")
    strings = merge_print_strings()
    # the TOOL_* values that are patterns: a regex or a str. TOOL_TIMEOUT (a number) and TOOL_RESULT_MARKS (bytes) are no print match.
    names = sorted(n for n in vars(mod) if n.startswith("TOOL_")
                   and (hasattr(vars(mod)[n], "search") or isinstance(vars(mod)[n], str)))
    problems = expect(set(PRINT_PATTERNS) <= set(names),
                      "scope: the TOOL_* print patterns are %s, not all of %s" % (names, PRINT_PATTERNS))
    problems += expect(any("is ready now" in s for s in strings),
                       "scope: the merge tool's prints hold no ready line, so the scan reads no print")
    for name in names:
        pattern = getattr(mod, name)
        if hasattr(pattern, "search"):
            hit, shown = any(pattern.search(s) for s in strings), pattern.pattern
        else:
            hit, shown = any(pattern in s for s in strings), pattern
        problems += expect(hit, "%s (%r) matches no print string of the merge tool (merge/merge.py and its family files)" % (name, shown))
    return problems


@case
def CI249_second_ready_after_a_background_merge_ready_and_a_push_blocks_locally():
    """CI249. a draft this session opened, `merge N --ready` run in the background, a push of its branch, then `gh pr ready N`
    again. The background watch waits with no lock until the PR reads ready, then takes the PR's lock (hooks/ci_wake.py,
    watch_pr with background true). The push lands on a ready PR, which starts no watch, and the second ready finds the lock
    held, so it starts no watch either. A local Stop blocks and names CI_PR. The lock is not in the transcript; the case reads
    the sequence the transcript shows. Local session (remote False). Control: the same records with a green verdict for
    OLD_SHA, the head the push moved from, placed before the second ready. The verdict ends the background watch's hold, so
    the second ready's watch starts and the Stop is silent"""
    job = "bgmerge%s" % CI_PR
    launch = call(cid(), "merge %s --ready" % CI_PR, background=True, desc="Mark the PR ready")
    launched = started(launch["message"]["content"][0]["id"], job, win_path(job), False)
    flow = opened("gh", head=OWN_HEAD, check_in=False) + [launch, launched, notice(job)]
    flow += pushed(OWN_HEAD, OLD_SHA, OWN_SHA)
    problems = expect_block(flow + [ready()], remote=False)
    return problems + ["control, green on the pushed-from head: " + p
                       for p in expect_silent(flow + [prompt(green_on(OLD_SHA)), ready()], remote=False)]


@case
def CI251_parked_ready_wait_merged_by_hand_prints_the_cancel_line_for_its_checkin():
    """CI251. stall-parked-cancel-not-read: a ready wait that a draft or read wait parked holds an unfired check-in. The PR was
    merged by hand, so no merge is in the transcript. Only the open numbered wait is read for the cancel line, so the parked
    check-in gets none and the session leaves a timer set for a PR that is done. The wanted behaviour: the Stop prints the
    cancel line for the parked check-in (CI142 does it for the open wait), in the notice of the same output that holds the
    block for the open wait. Per parked route (parked_routes, all check-ins unfired), scope: every PR open, no line. Subject:
    CI_PR merged by hand, the line names CI_PR, the id RET_A and CronCreate, and no id of the open wait's check-in.
    A check-in that the open wait also holds (set in the turn of the draft create, before its result, so both waits hold
    it) is the open wait's: its CI run still needs it. The parked wait's cancel line never names it, whether its text is
    generic or names both PRs. Scope per text: the Stop asks for CI_PR while it reads open and for CI_CREATED_PR once it
    reads merged, so both waits hold a check-in. Control: the parked wait's own check-in is still listed beside it.
    A third draft PR (CI_EARLIER_PR) that replaces the CI_CREATED_PR wait changes nothing: the replaced draft wait still
    holds the shared check-in. Scope: the third wait has no check-in, so the Stop asks for it"""
    problems = []
    for label, records, open_pr in parked_routes(UNFIRED_AHEAD):
        scope = ci_in_process(records)
        problems += expect("hookSpecificOutput" not in scope, f"{label} route, scope: every PR open and a cancel line printed: {scope[:200]!r}")
        out = ci_in_process(records, states={CI_PR: "merged"})
        problems += ["%s route, the open wait: " % label + p for p in watched_out_problems(out, open_pr)]
        try:
            msg = json.loads(out)["hookSpecificOutput"]["additionalContext"]
        except (ValueError, KeyError, TypeError):
            problems.append(f"{label} route: PR {CI_PR} is merged by hand with an unfired check-in and no cancel line printed: {out[:200]!r}")
            continue
        problems += ["%s route: " % label + p
                     for p in cancel_text_problems(msg, CI_PR, ids=[RET_A], tool="CronCreate",
                                                   not_named=[RET_B, RET_C, RET_D], says=["delete"])]
    create_call, create_result = opened("gh", number=CI_CREATED_PR, head="feat-made", check_in=False)
    texts = (("generic", "check the CI run"), ("both PRs", "CI check on PR %s and PR %s" % (CI_PR, CI_CREATED_PR)))
    for text_label, text in texts:
        for own_label, own in (("shared check-in only", []), ("with its own check-in", cron_set(RET_A)[0])):
            label = f"{text_label}, {own_label}"
            shared_call, shared_result = cron_set(RET_SHARED, text=text)[0]
            records = desktop([prompt("merge when green"), ready()] + own
                              + [prompt("open the next one"), create_call, shared_call, create_result, shared_result])
            scope = ci_in_process(records)
            problems += ["%s, scope, both open: " % label + p for p in watched_out_problems(scope, CI_PR)]
            out = ci_in_process(records, states={CI_PR: "merged"})
            problems += ["%s, scope, the open wait holds a check-in: " % label + p
                         for p in watched_out_problems(out, CI_CREATED_PR)]
            try:
                msg = json.loads(out)["hookSpecificOutput"]["additionalContext"]
            except (ValueError, KeyError, TypeError):
                msg = ""
            problems += expect(RET_SHARED not in msg,
                               f"{label}: the cancel line of PR {CI_PR} names check-in {RET_SHARED}, which the open wait on "
                               f"PR {CI_CREATED_PR} holds: {msg!r}")
            if own:
                problems += ["%s, control: " % label + p
                             for p in cancel_text_problems(msg, CI_PR, ids=[RET_A], tool="CronCreate", says=["delete"])]
    third = opened("gh", number=CI_EARLIER_PR, head="feat-third", check_in=False)
    for text_label, text in texts:
        label = f"{text_label}, the open wait replaced by a third draft"
        shared_call, shared_result = cron_set(RET_SHARED, text=text)[0]
        records = desktop([prompt("merge when green"), ready()] + cron_set(RET_A)[0]
                          + [prompt("open the next one"), create_call, shared_call, create_result, shared_result,
                             prompt("and one more")] + third)
        out = ci_in_process(records, states={CI_PR: "merged"})
        try:
            body = json.loads(out)
            reason, msg = body["reason"], body["hookSpecificOutput"]["additionalContext"]
        except (ValueError, KeyError, TypeError):
            problems.append(f"{label}: no block with a cancel line printed: {out[:200]!r}")
            continue
        problems += expect(re.search(r"\b%s\b" % CI_EARLIER_PR, reason) is not None,
                           f"{label}, scope: the block does not ask for PR {CI_EARLIER_PR}: {reason!r}")
        problems += expect(RET_SHARED not in msg,
                           f"{label}: the cancel line of PR {CI_PR} names check-in {RET_SHARED}, which the replaced draft "
                           f"wait on PR {CI_CREATED_PR} holds: {msg!r}")
        problems += ["%s, control: " % label + p
                     for p in cancel_text_problems(msg, CI_PR, ids=[RET_A], tool="CronCreate", says=["delete"])]
    return problems


@case
def CI252_stop_reads_each_pr_once_and_a_failed_read_keeps_the_ask():
    """CI252. stall-read-limits-unpinned: two limits of the Stop's PR reads. (1) The cache: a Stop reads each PR once, so two
    PRs cost two reads at most. The draft route of parked_routes with unfired check-ins reads CI_CREATED_PR for its cancel
    check (the open wait), then CI_PR for the parked ask (merged), then CI_CREATED_PR again for the open wait's ask: a third
    read when nothing caches. The reads must be one per PR, in that set. (2) A failed read (gh missing, a timeout, an exit,
    an unreadable answer) is unknown: the numbered ready wait with an unfired check-in keeps its Auto-fix ask, prints no cancel
    line, and the failure is not read again. Scope: the same wait with the PR open prints the same block"""
    problems = []
    route = next(r for r in parked_routes(UNFIRED_AHEAD) if r[0] == "draft")
    reads = []
    out = stop_in_process(transcript(route[1]), patch={"pr_state": state_reader({CI_PR: "merged"}, reads)}, remote=True)[1]
    problems += expect(sorted(reads) == sorted([CI_PR, CI_CREATED_PR]),
                       f"the Stop read the PR state {reads!r}, want one read of each of {CI_PR} and {CI_CREATED_PR}")
    problems += ["cache arm, the open wait: " + p for p in watched_out_problems(out, CI_CREATED_PR)]
    recs, _ = cron_set(RET_A)
    wait = desktop_wait(*recs)
    open_out = ci_in_process(wait)
    problems += ["scope, PR open: " + p for p in watched_out_problems(open_out, CI_PR)]
    failures = (("gh missing", OSError("no gh")), ("timeout", subprocess.TimeoutExpired("gh", 2)),
                ("unreadable answer", ValueError("gh api answered neither open nor closed")))
    for label, error in failures:
        failed = []

        def broken(repo, number, *rest, error=error, failed=failed):
            failed.append(str(number))
            raise error

        out = stop_in_process(transcript(wait), patch={"pr_state": broken}, remote=True)[1]
        problems += ["read failed, %s: " % label + p for p in watched_out_problems(out, CI_PR)]
        problems += expect(out == open_out, f"read failed, {label}: the output differs from the open PR's: {out[:200]!r} vs {open_out[:200]!r}")
        problems += expect(failed == [CI_PR], f"read failed, {label}: the Stop read the PR {failed!r}, want one try for {CI_PR}")
    return problems


REPO_A_NAME, REPO_B_NAME = "example-org/repo-a", "example-org/repo-b"  # the repos of the Stop's folder and of the ready call's folder
REPO_C_NAME = "example-org/repo-c"  # a third repo: the folder of a second ready call, or the repo a PR URL or -R names


def gh_by_folder(answers, folder_repos, log):
    """A stand-in for the module's _nowindow that answers the `gh api repos/<repo>/pulls/<n>` read of pr_state as gh does:
    a named repo is used as it is, and the placeholder `{owner}/{repo}` is the repo of the folder the call runs in
    (folder_repos: folder -> repo). answers: (repo, number) -> state. log gets (repo, number, folder) per read. Every other
    call goes to the real module."""
    real = load_module("stall_watch_gh_probe")._nowindow
    reply = {"open": "open ", "merged": "closed 2026-12-20T00:00:00Z", "closed": "closed "}
    home = {os.path.realpath(k): v for k, v in folder_repos.items()}

    def answer(argv, cwd):
        """The stdout of the state read argv, or None for any other call."""
        m = next((m for m in (re.match(r"repos/(.+)/pulls/(\d+)$", str(a)) for a in argv) if m), None)
        if not m:
            return None
        repo, number = m.group(1), m.group(2)
        if repo == "{owner}/{repo}":
            repo = home.get(os.path.realpath(cwd)) if cwd else None
        log.append((repo, number, cwd))
        return reply[answers[repo, number]]

    def run(argv, **kwargs):
        out = answer(argv, kwargs.get("cwd"))
        if out is None:
            return real.run(argv, **kwargs)
        return types.SimpleNamespace(returncode=0, stdout=out, stderr="")

    def run_until_hang(args, hang=None, cwd=None, env=None, stdin=None, stderr=None):
        out = answer(args, cwd)
        if out is None:
            return real.run_until_hang(args, hang, cwd, env, stdin, stderr)
        return 0, out, False

    class Seam:  # the real module with run replaced, so a call the Stop makes for another read still works
        def __getattr__(self, name):
            return getattr(real, name)

    seam = Seam()
    seam.run = run
    seam.run_until_hang = run_until_hang
    return seam


@case
def CI253_state_read_names_the_repo_of_the_asked_pr_not_the_stops_folder():
    """CI253. stall-state-read-repo-from-cwd: a numbered desktop ready wait whose call ran in another repo's folder (repo B)
    than the Stop's (repo A), with `gh pr ready N` naming no repo. pr_state reads N in the Stop's folder, which is repo A, so
    a same-numbered PR of repo A decides the wait. The stand-in for gh (gh_by_folder) answers as gh does, by the repo the
    call resolves to. Subject 1: A's N is merged, B's N is open: the ask for B's N must stay. Subject 2: A's N is open, B's N
    is merged by hand: no block. Scope: the ready call ran in the Stop's folder (repo A) and A's N is merged: no block, as
    CI203 reads. A fix may pass the folder or name the repo, so the stand-in answers either.
    Two ready calls in one command: the wait is on the last one, so it reads that call's own folder or repo, after a `cd` of
    its own (repo C, not repo B), or after a first call that named another repo by a PR URL or -R (the record's folder, repo
    A, not that repo). A -R call after a cd reads the repo -R names, not the folder's. A ready call that names its PR by URL reads the
    URL's repo. A `(` in quotes or in a comment is no
    subshell: the read stays in the folder of the cd. Control: a real subshell's cd is not read.
    A cd that may not have run, or that may not have moved the shell the ready call runs in, is doubt: with every repo's N
    merged, the ask stays. A move written behind `command`, an assignment, `{` or `env -C` does not read the record's folder
    as certain: with its N merged and B's open, the ask stays. Controls: a cd that `|| exit 1` or `&&` guards, or a pushd,
    is read, and operators and keywords in quoted text or a comment raise no doubt"""
    folder_b, folder_c = new_dir(), new_dir()
    recs, _ = cron_set(RET_A)
    folders = {SCRATCH: REPO_A_NAME, folder_b: REPO_B_NAME, folder_c: REPO_C_NAME}
    problems = []

    def run(ready_folder, a_state, b_state):
        log = []
        answers = {(REPO_A_NAME, CI_PR): a_state, (REPO_B_NAME, CI_PR): b_state}
        wait = desktop_wait(*recs, ready_rec=dict(ready(), cwd=ready_folder))
        stub = gh_by_folder(answers, folders, log)
        out = stop_in_process(transcript(wait), patch={"_nowindow": stub}, remote=True)[1]
        return out, log

    out, log = run(SCRATCH, "merged", "open")
    problems += expect('"decision"' not in out, f"scope, ready call in the Stop's folder, PR merged: a block printed: {out[:200]!r}")
    problems += expect(bool(log), "scope: the Stop read no PR through gh api")
    out, log = run(folder_b, "merged", "open")
    problems += ["A's PR merged, B's open: " + p for p in watched_out_problems(out, CI_PR)]
    out, log = run(folder_b, "open", "merged")
    problems += expect('"decision"' not in out,
                       f"B's PR {CI_PR} is merged by hand and A's is open, a block printed: {out[:200]!r}")

    def stop_with(command, answers, log):
        wait = [prompt("merge when green"), ready(command=command)] + recs
        return stop_in_process(transcript(desktop([dict(r, cwd=SCRATCH) for r in wait])),
                               patch={"_nowindow": gh_by_folder(answers, folders, log)}, remote=True)[1]

    def arm(label, command, own, other):
        """command's wait on CI_PR is of the repo `own`; `other` is the repo a wrong read takes. Each is merged in turn."""
        found = []
        for merged in (own, other):
            answers = {(r, n): "open" for r in (REPO_A_NAME, REPO_B_NAME, REPO_C_NAME) for n in (CI_PR, CI_OTHER_PR)}
            answers[merged, CI_PR] = "merged"
            out = stop_with(command, answers, [])
            if merged == own:
                found += expect('"decision"' not in out,
                                f"{label}: {own} PR {CI_PR} is merged and {other}'s is open, a block printed: {out[:200]!r}")
            else:
                found += ["%s, %s merged, %s open: " % (label, other, own) + p for p in watched_out_problems(out, CI_PR)]
        return found

    problems += arm("two ready calls, each after its own cd",
                    "cd %s && gh pr ready %s && cd %s && gh pr ready %s" % (folder_b, CI_OTHER_PR, folder_c, CI_PR),
                    REPO_C_NAME, REPO_B_NAME)
    url = "https://github.com/%s/pull/%s" % (REPO_C_NAME, CI_OTHER_PR)
    problems += arm("a PR URL ready, then a numbered ready", "gh pr ready %s && gh pr ready %s" % (url, CI_PR),
                    REPO_A_NAME, REPO_C_NAME)
    problems += arm("a PR URL ready", "gh pr ready https://github.com/%s/pull/%s" % (REPO_C_NAME, CI_PR),
                    REPO_C_NAME, REPO_A_NAME)
    problems += arm("a -R ready, then a numbered ready",
                    "gh pr ready -R %s %s && gh pr ready %s" % (REPO_C_NAME, CI_OTHER_PR, CI_PR), REPO_A_NAME, REPO_C_NAME)
    problems += arm("a -R ready after a cd", "cd %s && gh pr ready -R %s %s" % (folder_b, REPO_C_NAME, CI_PR),
                    REPO_C_NAME, REPO_B_NAME)
    for label, tail in (("a ( in double quotes", ' && echo "(ok)"'), ("a ( in single quotes", " && echo '/* ('"),
                        ("a ( in a comment", " # (ok)")):
        problems += arm(label, "cd %s && gh pr ready %s%s" % (folder_b, CI_PR, tail), REPO_B_NAME, REPO_A_NAME)

    def stays(label, command, answers):
        """command's wait on CI_PR stays asked under answers: the Stop read no repo whose CI_PR is merged."""
        log = []
        out = stop_with(command, answers, log)
        return ["%s: " % label + p + f" (reads: {log!r})" for p in watched_out_problems(out, CI_PR)]

    every = {(r, CI_PR): "merged" for r in (REPO_A_NAME, REPO_B_NAME, REPO_C_NAME)}
    ready_call = "gh pr ready %s" % CI_PR
    for label, command in (
            ("a cd after a test and &&", '[ -n "" ] && cd {b}; {r}'),
            ("a cd after false &&", "false && cd {b}; {r}"),
            ("a cd after true ||", "true || cd {b}; {r}"),
            ("a cd inside a one-line if", 'if [ -n "" ]; then cd {b}; fi; {r}'),
            ("a cd inside a multi-line if", 'if [ -n "" ]; then\n  cd {b}\nfi\n{r}'),
            ("a cd in a pipe", "cd {b} | cat; {r}"),
            ("a cd in the background", "cd {b} & {r}"),
            ("a cd with another cd as its fallback", "cd {b} || cd {c}; {r}"),
            ("a pushd then popd", "pushd {b} && popd && {r}")):
        problems += stays(label, command.format(b=folder_b, c=folder_c, r=ready_call), every)

    a_merged = dict(every)
    a_merged[REPO_B_NAME, CI_PR] = "open"
    for label, command in (("command cd", "command cd {b} && {r}"), ("an assignment before cd", "X=1 cd {b} && {r}"),
                           ("env -C on the ready call", "env -C {b} {r}"), ("a cd in braces", "{{ cd {b}; }}; {r}")):
        problems += stays(label, command.format(b=folder_b, r=ready_call), a_merged)

    for label, command in (("a cd with || exit 1", "cd {b} || exit 1; {r}"), ("a cd then &&", "cd {b} && {r}"),
                           ("a pushd", "pushd {b} && {r}"),
                           ("operators in a multi-line string", 'echo "false && cd {c}\nif x; then | &"\ncd {b} && {r}'),
                           ("operators in a comment", "# true || cd {c} | if\ncd {b} && {r}"),
                           ("a lone quote in text", "echo don't\ncd {b} && {r}"),
                           ("a comment opener in a string", "echo '# /* //' ; cd {b} && {r}")):
        problems += arm(label, command.format(b=folder_b, c=folder_c, r=ready_call), REPO_B_NAME, REPO_A_NAME)

    log = []
    stop_with("(cd %s) && gh pr ready %s" % (folder_b, CI_PR), {(r, CI_PR): "merged" for r in (REPO_A_NAME, REPO_B_NAME)}, log)
    problems += expect(folder_b not in [cwd for _, _, cwd in log],
                       f"control, a real subshell's cd: the Stop read in the subshell's folder: {log!r}")
    return problems

@case
def CI264_quoted_redirect_sign_before_a_separator_hides_no_ready_call():
    """CI264. A quoted `>` is text, so the `&` or `|` after its closing quote separates two commands: the
    `gh pr ready "$pr"` after it is still read, and a local Stop blocks and names no PR, as in CI240. Both separators,
    in both quote kinds. Local session (remote False)"""
    problems = []
    for quoted, separator in itertools.product(('"x>"', "'x>'"), ("&", "|")):
        command = 'echo %s%s gh pr ready "$pr"' % (quoted, separator)
        marked = answered(ready(command=command), MARKED_READY)
        problems += ["`%s`: " % command + p for p in expect_block(marked, pr=None, remote=False)]
    return problems


def slow_gh(body):
    """(folder for path_first, call log) of a stand-in gh whose body runs after it logs its own call. Posix only, as sh is."""
    if os.name != "posix" or not shutil.which("sh"):
        raise Skip("needs sh for the gh stub, which this host lacks")
    bindir = new_dir()
    log = os.path.join(bindir, "calls.log")
    stub_tool(bindir, "gh", body, log)
    return bindir, log


@case
def CI262_state_read_that_answers_after_two_seconds_still_counts():
    """CI262 state-read. the PR state read stops only on a hang (decision hang-stop), never on a total time: a gh that is
    alive and answers closed after 3 s ends the Auto-fix ask, and the Stop prints nothing. The delay is real, since the
    limit under test is wall time on a real child, and 3 s is above the old 2 s bound and far below the silence window.
    Control: a gh that answers open keeps the ask"""
    wait = desktop_wait(*cron_set(RET_A)[0])
    bindir, log = slow_gh("echo 'open '")
    problems, out = ci_run(wait, path_first=bindir)
    problems += ["control, gh answers open: " + p for p in watched_out_problems(out, CI_PR)]
    problems += expect(stub_calls(log) == ["gh"], f"control: the gh stand-in ran {stub_calls(log)!r}, want one call")
    bindir, log = slow_gh("sleep 3\necho 'closed '")
    run_problems, out = ci_run(wait, path_first=bindir)
    problems += run_problems
    problems += expect(stub_calls(log) == ["gh"], f"the gh stand-in ran {stub_calls(log)!r}, want one call")
    return problems + expect(out.strip() == "", f"gh answered closed after 3 s and the Stop still printed: {out[:200]!r}")


@case
def CI263_state_read_of_a_hung_gh_ends_and_keeps_the_ask():
    """CI263 state-read. a gh that prints nothing and burns no CPU past the silence window (cut to 1 s) is stopped: the
    state is unknown, never closed, so the ask stays"""
    bindir, log = slow_gh('sleep 15 && echo finished >> "$0.end" && echo "closed "')
    start = time.monotonic()
    rc, out, err = run_stop(transcript(desktop_wait(*cron_set(RET_A)[0])), path_first=bindir, remote=True, window=1)
    elapsed = time.monotonic() - start
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    problems += expect(stub_calls(log) == ["gh"], f"the gh stand-in ran {stub_calls(log)!r}, want one call")
    problems += expect(not os.path.exists(os.path.join(bindir, "gh.end")), "the hung gh ran to its end: nothing stopped it")
    problems += watched_out_problems(out, CI_PR)
    return problems + stop_under_hook_timeout(elapsed)


@case
def CI266_wait_that_names_no_pr_number_blocks_and_reads_nothing():
    """CI266 state-read. a bare `gh pr ready` with no create in the transcript names no PR number: the Stop still blocks,
    and starts no gh read"""
    bindir, log = slow_gh("echo 'closed '")
    problems, out = ci_run([ready(command="gh pr ready")], path_first=bindir)
    problems += block_problems(out, pr=None)
    return problems + expect(stub_calls(log) == [], f"a wait with no PR number ran gh {stub_calls(log)!r}, want no call")


# GREEN, UNQUEUED (rule green-unqueued; owner, 15:42 CST Dec 24, 2026: a session adds no check of its own before the merge
# queue). A PR this session marked ready, whose watcher line reads green and ends `; run merge N --confirm`, is owed to the
# queue: the Stop blocks until the call is made. The debt ends for good only on the merge tool's enqueued line, a merge, a
# close, a return to draft, a push to the PR, or a red or unknown verdict on that head. A refusal by the merge tool, and a
# call with no outcome yet, quiet it until the next user turn or the next verdict. A call a hook refused clears nothing.
GU_WORDS = "Green, unqueued check"  # the words only this block holds
# The watcher's line as a real wake carries it: asyncRewake shows the hook's text after the hook's own prefix.
GU_WAKE = ('<task-notification>\n<summary>Stop hook feedback</summary>\n</task-notification>\n<system-reminder>\n'
           'Stop hook blocking error from command "PostToolUse:%s": %s\n\n</system-reminder>')
GU_OWN = "swlshiv/example-repo"  # a repo of the owner's merge grant
GU_PUSHED_SHA = "0c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f60718293"
GU_HEAD = CI_SHA + "0" * 33
GU_ENQUEUED = MERGE_ENQUEUED_LINE + " The queue runs the checks on the merged result."
GU_HOOK_REFUSAL = "PreToolUse:Bash hook error: pipe-hides-git-failure: Rule (Git, pipe-hides-git-failure): refused."
GU_TOOL_REFUSAL = "Exit code 1\nmerge: refused: the run of this head is red."
GU_CLAIM_STEP = claim_line(CI_PR, "feat-own", GU_PUSHED_SHA) + " (the claim step's cite)"


def gu_repo(slug=GU_OWN, stamp=None):
    """A checkout whose origin is the GitHub repo slug. stamp, when given, is its .github/stamp.json."""
    folder = new_dir()
    for args in (["init", "-q"], ["remote", "add", "origin", "https://github.com/%s.git" % slug]):
        subprocess.run(["git", "-C", folder] + args, check=True, capture_output=True, timeout=60)
    if stamp is not None:
        os.makedirs(os.path.join(folder, ".github"))
        with open(os.path.join(folder, ".github", "stamp.json"), "w", encoding="utf-8") as f:
            json.dump(stamp, f)
    return folder


def wake(line, tool="Bash"):
    """line as the wake of a PostToolUse hook of tool puts it in a user message."""
    return prompt(GU_WAKE % (tool, line))


def gu_green(number=CI_PR, sha=CI_SHA, bare=False):
    """The watcher's green line for a ready PR, which names the next step (hooks/ci_wake.py), in a real wake. bare True is
    the line alone."""
    line = "CI green on %s: no failing jobs; run merge %s --confirm" % (sha, number)
    return prompt(line) if bare else wake(line)


def gu_owed(repo, number=CI_PR, sha=CI_SHA):
    """A `gh pr ready` of number run in repo, and the watcher's green line for it."""
    rec = ready(number)
    rec["cwd"] = repo
    return [rec, gu_green(number, sha)]


def gu_call(repo, result=None, is_error=False, number=CI_PR, command=None):
    """`merge N --confirm` (or command) run in repo, with its result when one is given."""
    rec = merge_bin(number, cmd="merge") if command is None else call(cid(), command)
    rec["cwd"] = repo
    if result is None:
        return [rec]
    return [rec, tool_result(rec["message"]["content"][0]["id"], result, is_error=is_error)]


def gu_prefixed(line):
    """line as a result that reads it from a file holds it, each (label, text): the Read tool's line number with a tab or
    an arrow, `grep -n`, and grep over files without and with -n, a Windows path with a drive letter included."""
    path = "/tmp/tasks/bgu.output"
    drive = "C:\\x\\m.log"
    return (("Read tool", "     1\tmerge: reading the run.\n     2\t%s\n" % line), ("grep -n", "2:%s\n" % line),
            ("Read tool, arrow form", "     1\u2192merge: reading the run.\n     2\u2192%s\n" % line),
            ("Windows path", "%s:%s\n" % (drive, line)), ("Windows path -n", "%s:2:%s\n" % (drive, line)),
            ("grep of files", "%s:%s\n" % (path, line)), ("grep -n of files", "%s:2:%s\n" % (path, line)))


def gu_job(repo, job, number=CI_PR, then="", timed_out=False, first="", command=None, path=None):
    """A background `merge <number> --confirm` run in repo, and its launch result. Its tool_use id is the one the notice
    of job names. first and then are what the command line runs before and after the merge call. timed_out True is a foreground call that its
    timeout moved to the background. command, when given, is the whole command line in place of those. path, when
    given, is the output file the launch names."""
    call_id = "toolu_" + job
    line = "%smerge %s --confirm%s" % (first, number, then) if command is None else command
    rec = call(call_id, line, background=not timed_out, desc="Merge the PR")
    rec["cwd"] = repo
    return [rec, started(call_id, job, path or win_path(job), timed_out)]


def gu_tracked_chains(number=CI_PR):
    """(label, gu_job words) for each line that chains the merge call with a command the Stop tracks by its own result."""
    return (("a read after it", {"then": "; gh pr view %s --json state,headRefOid" % number}),
            ("a push before it", {"first": "git push origin HEAD && "}))


def gu_task_ends(job):
    """(label, records) for each way job ends with no completion notice: a TaskStop, whose result is the JSON string, a
    text block or the bare text, and a container restart that lists the task, as a system reminder or a queued notice. No
    line of them holds a CI word."""
    said = 'The following background tasks were running and are now stopped: "sleep 600" (task %s).' % job
    note = ("<task-notification>\n<status>stopped</status>\n<summary>The container running this session was restarted "
            'before background work reported back: "sleep 600" (task %s).</summary>\n</task-notification>' % job)
    stop = stop_call("toolu_stop_" + job, job)
    call_id = "toolu_stop_" + job
    return (("TaskStop, JSON result", [stop, stop_result(call_id, job)]),
            ("TaskStop, text block", [stop, stop_result(call_id, job, blocks=True)]),
            ("TaskStop, bare text", [stop, tool_result(call_id, "Successfully stopped task: %s (sleep 600)" % job)]),
            ("restart reminder", [prompt("<system-reminder>\n%s\n</system-reminder>" % said)]),
            ("restart queued notice", [queued(note)]))


def gu_queued_text(number=CI_PR, sha=CI_SHA):
    """The output of a `merge N --confirm` that queued number at the head that starts with sha."""
    return "merge: #%s enqueued at %s.\n%s\n" % (number, sha + "00", GU_ENQUEUED)


def gu_out(base, job, text):
    """Write <base>/<job>.output, the output file of a background job, and return its path. text None writes none."""
    path = os.path.join(base, job + ".output")
    if text is not None:
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
    return path


def gu_judge(rows):
    """Problems for each row (label, owes, items, {job: output text}): the Stop on items, with those output files, asks
    for CI_PR when owes is true and asks for no enqueue when it is false."""
    problems = []
    for label, owes, items, outputs in rows:
        base = new_dir()
        for job, text in outputs.items():
            gu_out(base, job, text)
        check = gu_demand if owes else gu_no_demand
        problems += ["%s: %s" % (label, p) for p in check(items, outputs_base=base)]
    return problems


def gu_gh(per=None, fail=(), heads=None, **pr):
    """(folder for path_first, call log) of a gh that answers every call with the REST object of one PR. It applies the
    call's own --jq filter with jq, so it answers whatever fields the check asks `gh api repos/<o>/<r>/pulls/<n>` for.
    pr sets the fields of the object; per is {number: fields} for the PRs that differ; a PR number in fail exits 1.
    heads is {number: sha}: the head of a PR whose fields name none, GU_HEAD for a PR it lacks."""
    if not shutil.which("jq"):
        raise Skip("needs jq for the gh stub, which this host lacks")

    def body(state="open", merged_at=None, draft=False, base="main", default="main", head=GU_HEAD):
        own = dict(full_name=GU_OWN)
        return shlex.quote(json.dumps(dict(state=state, merged_at=merged_at, merged=merged_at is not None, draft=draft,
                                           base=dict(ref=base, repo=dict(own, default_branch=default)),
                                           head=dict(ref=OWN_HEAD, sha=head, repo=own))))

    arms = "".join("*pulls/%s*) exit 1;;\n" % number for number in fail)
    heads, per = heads or {}, per or {}
    arms += "".join("*pulls/%s*) body=%s;;\n" % (number, body(**{"head": heads.get(number, GU_HEAD), **per.get(number, pr)}))
                    for number in {**heads, **per})
    return slow_gh("case \"$*\" in\n%s*) body=%s;;\nesac\n" % (arms, body(**pr))
                   + "expr=; prev=\nfor a in \"$@\"; do case \"$prev\" in --jq|-q) expr=$a;; esac; prev=$a; done\n"
                     "if [ -n \"$expr\" ]; then printf '%s' \"$body\" | jq -r \"$expr\"; else printf '%s' \"$body\"; fi")


def gu_run(items, stop_hook_active=False, remote=True, outputs_base=None, **pr):
    """Run the Stop on items with a gh that answers for the PRs (gu_gh(**pr)). Return (problems, the block's reason or
    "", the gh calls made). Each PR's head is the sha of its last green line in items, unless pr or per names a head. outputs_base, when given, is the folder
    that holds the job output files (STALL_WATCH_OUTPUT_BASE)."""
    greens = re.findall(r"CI green on ([0-9a-f]+): no failing jobs; run merge ([0-9]+) --confirm", json.dumps(items))
    bindir, log = gu_gh(heads={number: sha + "0" * (40 - len(sha)) for sha, number in greens}, **pr)
    problems, out = ci_run(items, stop_hook_active=stop_hook_active, base=outputs_base, path_first=bindir, remote=remote)
    reason = ""
    if out.strip():
        try:
            body = json.loads(out)
            reason = body.get("reason", "") if body.get("decision") == "block" else ""
        except ValueError:
            problems.append(f"stop output is not JSON: {out[:200]!r}")
    return problems, reason, stub_calls(log)


def gu_demand(items, number=CI_PR, not_named=(), **how):
    """The Stop blocks and asks for `merge <number> --confirm`."""
    problems, reason, _ = gu_run(items, **how)
    if GU_WORDS not in reason:
        return problems + ["no block for a green PR that is not queued (PR %s): %r" % (number, reason[:200])]
    problems += expect("merge %s --confirm" % number in reason, f"the block does not name merge {number} --confirm: {reason!r}")
    for other in not_named:
        problems += expect("merge %s --confirm" % other not in reason, f"the block asks for PR {other}: {reason!r}")
    return problems


def gu_no_demand(items, **how):
    """The Stop asks for no enqueue. Another arm of the check may still speak."""
    problems, reason, _ = gu_run(items, **how)
    return problems + expect(GU_WORDS not in reason, f"the Stop asks for an enqueue where none is owed: {reason!r}")


@case
def GU01_green_ready_pr_with_no_confirm_blocks_and_names_the_call():
    """GU01. green-unqueued: a green ready PR with no confirm blocks and names merge N --confirm, in a cloud session and a
    local one, for the wake line of any PostToolUse hook. The text says this session has not queued it, tells the session
    to finish an owed review and to run no check of its own. Before the merge call it names the owner's hold, a return to
    draft. It says never to hold on the session's own judgment, names the owner's typed override and offers no --undo"""
    repo = gu_repo()
    problems = []
    for remote in (True, False):
        run_problems, reason, _ = gu_run(gu_owed(repo), remote=remote)
        problems += run_problems
        for piece in ("PR %s" % CI_PR, "merge %s --confirm" % CI_PR, "this session has not queued it", "review",
                      "no check of your own", "If the owner told you to hold it", "override green-unqueued 2h",
                      "return it to draft", "never hold it on your own judgment"):
            problems += expect(piece in reason, f"remote={remote}: the block lacks {piece!r}: {reason!r}")
        for piece in ("only its refusal", "it is not in the merge queue", "--undo"):
            problems += expect(piece not in reason, f"remote={remote}: the block holds {piece!r}: {reason!r}")
        hold, merge = reason.find("return it to draft"), reason.find("merge %s --confirm" % CI_PR)
        problems += expect(hold < merge, f"remote={remote}: the merge call stands before the owner's hold: {reason!r}")
    said = "CI green on %s: no failing jobs; run merge %s --confirm" % (CI_SHA, CI_PR)
    other_tool = [gu_owed(repo)[0], wake(said, "mcp__github__update_pull_request")]
    return problems + ["another tool's wake: " + p for p in gu_demand(other_tool)]


@case
def GU02_of_two_green_prs_the_unconfirmed_one_is_named():
    """GU02. green-unqueued: two green PRs, one enqueued: the block names the other one"""
    repo = gu_repo()
    items = gu_owed(repo) + gu_owed(repo, CI_OTHER_PR, "1a2b3c4") + gu_call(repo, GU_ENQUEUED, number=CI_OTHER_PR)
    return gu_demand(items, not_named=[CI_OTHER_PR])


@case
def GU03_blocks_again_with_stop_hook_active():
    """GU03. green-unqueued: the Stop after a block blocks again: one nag does not end the turn"""
    return gu_demand(gu_owed(gu_repo()), stop_hook_active=True)


@case
def GU04_an_open_background_test_job_does_not_lift_it():
    """GU04. green-unqueued: a background test run that is still open does not lift the block"""
    repo = gu_repo()
    return gu_demand(gu_owed(repo) + flagged("bgu04", desc="python3 hooks/test_guard.py"))


@case
def GU05_queued_green_line_and_the_tool_ready_route_owe():
    """GU05. green-unqueued: the green line owes with no hook prefix, when it arrives as a queued_command attachment, and
    when the session marked the PR ready by the merge tool's own ready step (the cloud's route, which sends the ready mark
    itself)"""
    repo = gu_repo()
    rec, green = gu_owed(repo)
    problems = ["queued line: " + p for p in gu_demand([rec, queued(green["message"]["content"])])]
    problems += ["bare line: " + p for p in gu_demand([rec, gu_green(bare=True)])]
    said = "merge: the head of #%s is %s on %s.\n#%s is ready now.\n" % (CI_PR, GU_HEAD, OWN_HEAD, CI_PR)
    items = gu_call(repo, said, command=" ".join(("merge", CI_PR, "--ready"))) + [gu_green()]
    return problems + ["the tool's ready step: " + p for p in gu_demand(items)]


@case
def GU06_the_enqueued_line_merge_close_and_return_to_draft_clear_for_good():
    """GU06. green-unqueued: the merge tool's enqueued line, a merge, a close (gh pr close or the
    connector's state closed) and a return to draft each end the debt, at
    this Stop and after the next user turn. A merged line of the merge tool that names the PR ends it in any result that
    is no error, whichever call printed it, also behind a line-number or path prefix. Controls: the same session without
    it blocks, and so do a merged line in an error result, one a sentence quotes and another PR's"""
    repo = gu_repo()
    closers = (("enqueued", gu_call(repo, GU_ENQUEUED)),
               ("merged by the tool", gu_call(repo, MERGED_AS_LINE.format(n=CI_PR, commit="1234abc"))),
               ("merged by the queue", gu_call(repo, MERGED_BY_QUEUE_LINE.format(n=CI_PR, commit="1234abc"))),
               ("merged by hand", [shell("gh pr merge %s --squash" % CI_PR)]), ("closed", [shell("gh pr close %s" % CI_PR)]),
                ("closed by the connector", [mcp_pr(MCP_READY, state="closed")]),
                ("returned to draft", [ready(command="gh pr ready %s --undo" % CI_PR)]),
                ("returned to draft by MCP", [mcp_pr(MCP_READY, draft=True)]))
    problems = ["control: " + p for p in gu_demand(gu_owed(repo))]
    for label, closer in closers:
        problems += ["%s: %s" % (label, p) for p in gu_no_demand(gu_owed(repo) + closer + [prompt("go on")])]
    read_back = "cat /tmp/tasks/bgu06.output"
    for form, template in (("tool", MERGED_AS_LINE), ("queue", MERGED_BY_QUEUE_LINE)):
        line = template.format(n=CI_PR, commit="1234abc")
        for label, text in (("no prefix", line + "\n"),) + gu_prefixed(line):
            items = gu_owed(repo) + gu_call(repo, text, command=read_back) + [prompt("go on")]
            problems += ["%s merged line read back, %s: %s" % (form, label, p) for p in gu_no_demand(items)]
        kept = (("error result", line, True), ("quoted mid-text", "the tool prints %s" % line, False),
                ("another PR's line", "2:" + template.format(n=CI_OTHER_PR, commit="1234abc"), False))
        for label, text, is_error in kept:
            items = gu_owed(repo) + gu_call(repo, text, is_error=is_error, command=read_back) + [prompt("go on")]
            problems += ["control, %s merged line, %s: %s" % (form, label, p) for p in gu_demand(items)]
    return problems


# The busy-title backstop (decision session-title-status): a Stop under a `bz` title with no own agent or workflow open
# blocks once and asks for the end code.

BUSY_TITLE = "bz [cs]: Wake Fixes"


def titled(title):
    """A desktop session's title record."""
    return {"type": "custom-title", "customTitle": title, "sessionId": "test-stall-watch-stop"}


def workflow_launch(task):
    """A Workflow launch: its tool_use, then a result with a taskId and taskType, no isAsync and no agentId."""
    cid = "toolu_" + task
    use = {"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": cid, "name": "Workflow", "input": {"script": "s"}}]}}
    result = {"type": "user", "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": cid, "content": "Workflow launched in background. Task ID: %s" % task}]},
        "toolUseResult": {"status": "async_launched", "taskId": task, "taskType": "local_workflow"}}
    return [use, result]


def title_block(records, agents=(), folder=None, stop_hook_active=False, entrypoint="claude-desktop", remote=False):
    """One Stop over the records. -> (problems, the block reason, "" when the Stop does not block)."""
    path = transcript(records, agents, folder)
    with mock.patch.dict(os.environ, {"CLAUDE_CODE_REMOTE_SESSION_ID": "cse_abc"}):
        rc, out, err = run_stop(path, new_dir(), stop_hook_active=stop_hook_active, entrypoint=entrypoint, remote=remote)
    problems = expect(rc == 0, f"exit {rc}, want 0: {err.strip()[:200]}")
    try:
        body = json.loads(out) if out.strip() else {}
    except ValueError:
        return problems + [f"stop output is not JSON: {out[:200]!r}"], ""
    return problems, body.get("reason", "") if body.get("decision") == "block" else ""


def asks_for_end_code(reason):
    return expect("bz" in reason and "fin" in reason, f"the Stop did not block for the end code: {reason!r}")


@case
def BZ1_stale_busy_title_blocks_once():
    """BZ1. a `bz` title with nothing open blocks, and the run after that block is silent. While the compaction audit
    holds the session the title asks nothing"""
    problems, reason = title_block([titled(BUSY_TITLE)])
    problems += asks_for_end_code(reason)
    more, again = title_block([titled(BUSY_TITLE)], stop_hook_active=True)
    problems += more + expect(again == "", f"the Stop after a block blocked again: {again!r}")
    for flag, records in (("paused", []), ("sent", audit_spawn_records())):
        with audit_hold(flag):
            more, held = title_block([titled(BUSY_TITLE)] + records)
        problems += more + expect(held == "", f"flag {flag}: the title asks during the audit hold: {held!r}")
    return problems


@case
def BZ2_other_titles_and_a_terminal_session_do_not_block():
    """BZ2. silent for another code, no code, or a terminal session. Control: `bz` blocks"""
    problems, reason = title_block([titled("rev [cs]: Wake Fixes"), titled(BUSY_TITLE)])
    problems += asks_for_end_code(reason)
    for name, records, entrypoint in (
            ("rev", [titled(BUSY_TITLE), titled("rev [cs]: Wake Fixes")], "claude-desktop"),
            ("no code", [titled("[cs]: Wake Fixes")], "claude-desktop"),
            ("terminal", [titled(BUSY_TITLE)], "cli")):
        more, reason = title_block(records, entrypoint=entrypoint)
        problems += more + expect(reason == "", f"{name}: blocked: {reason!r}")
    return problems


@case
def GU07_red_or_unknown_on_that_head_clears_and_on_another_head_does_not():
    """GU07. green-unqueued: a red or unknown verdict on the green head ends the debt. A red verdict on another head does
    not"""
    repo = gu_repo()
    problems = ["control, red on another head: " + p
                for p in gu_demand(gu_owed(repo) + [prompt("CI red on 1a2b3c4: lint")])]
    for verdict in (RED, UNKNOWN):
        for label, line in (("bare", prompt(verdict)), ("wake", wake(verdict))):
            problems += ["%s `%s`: %s" % (label, verdict, p) for p in gu_no_demand(gu_owed(repo) + [line])]
    return problems


@case
def GU08_a_push_to_the_pr_clears_it():
    """GU08. green-unqueued: a push to the PR's branch after the green line ends the debt: the green head is gone. A push
    of another branch whose old tip is that head, as a stacked branch's is, keeps it. A PR whose live head is not the
    green sha is not asked for. Control: the same session with no push blocks"""
    repo = gu_repo()
    made = opened("gh", head=OWN_HEAD, check_in=False, owner="swlshiv")
    made[0]["cwd"] = repo
    items = made + gu_owed(repo, sha=OWN_SHA[:7])
    problems = ["control: " + p for p in gu_demand(items)]
    problems += gu_no_demand(items + pushed(OWN_HEAD, OWN_SHA, GU_PUSHED_SHA))
    for label, stacked in (("branch unknown", gu_owed(repo) + pushed("feat-child", GU_HEAD, GU_PUSHED_SHA)),
                           ("branch known", items + pushed("feat-child", OWN_SHA, GU_PUSHED_SHA))):
        problems += ["stacked branch pushed, PR %s: %s" % (label, p) for p in gu_demand(stacked)]
    return problems + ["live head moved, no push seen: " + p for p in gu_no_demand(gu_owed(repo), head=GU_PUSHED_SHA)]


@case
def GU09_a_refusal_by_the_merge_tool_quiets_it_until_the_next_turn_or_verdict():
    """GU09. green-unqueued: a refusal by the merge tool, its claim step, a call with no result yet and a background call
    each quiet the debt for the turn, so the Stop never traps"""
    repo = gu_repo()
    background = merge_bin(cmd="merge", background=True)
    background["cwd"] = repo
    back_id = background["message"]["content"][0]["id"]
    calls = (("tool refusal", gu_call(repo, GU_TOOL_REFUSAL, is_error=True)),
             ("claim step", gu_call(repo, GU_CLAIM_STEP)),
             ("no result yet", gu_call(repo)),
             ("background", [background, started(back_id, "bgu09", win_path("bgu09"), False)]))
    problems = ["control: " + p for p in gu_demand(gu_owed(repo))]
    for label, made in calls:
        problems += ["%s: %s" % (label, p) for p in gu_no_demand(gu_owed(repo) + made)]
    return problems


@case
def GU10_a_quieted_debt_comes_back_at_the_next_turn_or_verdict():
    """GU10. green-unqueued: after a refusal by the merge tool the debt is owed again at the next user turn and at the next
    verdict of another of the session's PRs. A claim step moves the head, so its next turn asks nothing until a green line
    on the new head, which makes the PR owed again"""
    repo = gu_repo()
    refused = gu_owed(repo) + gu_call(repo, GU_TOOL_REFUSAL, is_error=True)
    problems = ["next turn: " + p for p in gu_demand(refused + [prompt("go on")])]
    other = ready(CI_OTHER_PR)
    other["cwd"] = repo
    problems += ["another PR's verdict: " + p for p in gu_demand(refused + [other, prompt("CI red on 1a2b3c4: lint")])]
    claim = gu_owed(repo) + gu_call(repo, GU_CLAIM_STEP)
    problems += ["claim step: " + p for p in gu_no_demand(claim + [prompt("go on")], head=GU_PUSHED_SHA)]
    return problems + ["claim step, then green on the new head: " + p
                       for p in gu_demand(claim + [gu_green(sha=GU_PUSHED_SHA[:7])], head=GU_PUSHED_SHA)]


@case
def GU11_a_call_that_never_ran_clears_nothing():
    """GU11. green-unqueued: a call a hook refused, a merge call with no --confirm and a quoted call clear nothing"""
    repo = gu_repo()
    problems = []
    for label, made in (("hook refusal", gu_call(repo, GU_HOOK_REFUSAL, is_error=True)),
                        ("no --confirm", gu_call(repo, "merge: dry run.", command="merge %s" % CI_PR)),
                        ("quoted", gu_call(repo, "ok", command='echo "merge %s --confirm"' % CI_PR))):
        problems += ["%s: %s" % (label, p) for p in gu_demand(gu_owed(repo) + made + [prompt("go on")])]
    return problems + ["hook refusal, same turn: " + p
                       for p in gu_demand(gu_owed(repo) + gu_call(repo, GU_HOOK_REFUSAL, is_error=True))]


@case
def GU12_a_pr_the_read_shows_merged_closed_draft_or_stacked_is_not_owed():
    """GU12. green-unqueued: one gh read says the PR was merged or closed by hand, is a draft again, or has a base other
    than the default branch: no block, for one owed PR or for two. A read that fails skips that PR: the older, askable one
    is named. Control: an open, ready PR on the default branch blocks"""
    repo = gu_repo()
    problems = ["control: " + p for p in gu_demand(gu_owed(repo))]
    for label, pr in (("merged", dict(state="closed", merged_at="2026-12-24T00:00:00Z")), ("closed", dict(state="closed")),
                      ("draft", dict(draft=True)), ("base not the default", dict(base="lane/parent"))):
        problems += ["%s: %s" % (label, p) for p in gu_no_demand(gu_owed(repo), **pr)]
    two = gu_owed(repo) + gu_owed(repo, CI_OTHER_PR, "1a2b3c4")
    problems += ["both closed: " + p for p in gu_no_demand(two, state="closed")]
    problems += ["newest read fails: " + p for p in gu_demand(two, not_named=[CI_OTHER_PR], fail=(CI_OTHER_PR,))]
    return problems + ["failed read: " + p for p in expect_silent(gu_owed(repo))]


@case
def GU13_at_most_one_gh_read_and_none_when_nothing_is_owed():
    """GU13. green-unqueued cost: one gh read per Stop with two PRs owed and the newest askable; the reads go on, newest
    first, only past a PR that is not askable, and the first askable one is named; no gh call when nothing is owed, and
    none for a PR that a job's output file proves queued. With nothing owed, no job output file is opened"""
    repo = gu_repo()
    problems, reason, calls = gu_run(gu_owed(repo) + gu_owed(repo, CI_OTHER_PR, "1a2b3c4"))
    problems += expect(GU_WORDS in reason, f"two PRs owed and no block: {reason!r}")
    problems += expect(calls == ["gh"], f"two PRs owed ran gh {calls!r}, want one call")
    three = gu_owed(repo) + gu_owed(repo, CI_OTHER_PR, "1a2b3c4") + gu_owed(repo, CI_EARLIER_PR, "5d6e7f8")
    run_problems, reason, calls = gu_run(three, per={CI_EARLIER_PR: dict(state="closed"), CI_OTHER_PR: dict(draft=True)})
    problems += run_problems
    problems += expect("merge %s --confirm" % CI_PR in reason,
                       f"newest closed, next a draft: the block does not name the open PR {CI_PR}: {reason!r}")
    problems += expect(calls == ["gh"] * 3, f"two unaskable PRs before the open one ran gh {calls!r}, want three calls")
    for label, items in (("enqueued", gu_owed(repo) + gu_call(repo, GU_ENQUEUED)),
                         ("green line with no next step", [gu_owed(repo)[0], prompt(GREEN)])):
        run_problems, _, calls = gu_run(items)
        problems += run_problems + expect(calls == [], f"{label}: nothing is owed and gh ran {calls!r}")
    base = new_dir()
    path = gu_out(base, "bgu13", gu_queued_text())
    done = gu_job(repo, "bgu13", then="; echo done", path=path) + [notice("bgu13")]
    run_problems, _, calls = gu_run(gu_owed(repo) + done + [prompt("go on")], outputs_base=base)
    problems += run_problems + expect(calls == [], f"the output file proves the queue and gh ran {calls!r}")
    for label, items, opened in (("nothing owed", done + [prompt("go on")], False),
                                 ("control, a PR owed", gu_owed(repo) + done + [prompt("go on")], True)):
        rc, _, _, opens = stop_in_process(transcript(items), remote=True)
        got = any(name.endswith("bgu13.output") for name in opens)
        problems += expect(rc == 0 and got == opened,
                           f"{label}: exit {rc}, output file opened is {got}, want {opened}")
    return problems


@case
def GU14_only_a_green_line_of_a_pr_this_session_marked_ready_owes():
    """GU14. green-unqueued: a green line with no next step (a draft watch), a line for a PR the session never marked ready,
    a line printed inside a tool result, a line or a wake that a sentence quotes mid-text, and a line after a ready call a
    hook refused owe nothing, one whose line also quotes a confirm included"""
    repo = gu_repo()
    rec = gu_owed(repo)[0]
    line = gu_green()["message"]["content"]
    said = "CI green on %s: no failing jobs; run merge %s --confirm" % (CI_SHA, CI_PR)
    refused = [rec, tool_result(rec["message"]["content"][0]["id"], GU_HOOK_REFUSAL, is_error=True), gu_green()]
    quoting = ready(command='gh pr ready %s && echo "next: merge %s --confirm"' % (CI_PR, CI_PR))
    quoting["cwd"] = repo
    refused_quoting = [quoting, tool_result(quoting["message"]["content"][0]["id"], GU_HOOK_REFUSAL, is_error=True),
                       gu_green()]
    problems = ["control: " + p for p in gu_demand(gu_owed(repo))]
    problems += ["control, the quoting ready call ran: " + p for p in gu_demand([quoting, gu_green()])]
    for label, items in (("no next step", [rec, prompt(GREEN)]), ("never marked ready", [gu_green()]),
                         ("inside a tool result", [rec, prompt(GREEN)] + answered(call(cid(), "cat ci.log"), line)),
                         ("refused ready call", refused),
                         ("refused ready call that quotes a confirm", refused_quoting),
                         ("quoted line", [rec, prompt("the watcher printed %s" % said)]),
                         ("quoted wake", [rec, prompt('he pasted: Stop hook blocking error from command "PostToolUse:Bash": '
                                                      + said)])):
        problems += ["%s: %s" % (label, p) for p in gu_no_demand(items)]
    return problems


@case
def GU15_demanded_only_where_the_session_may_merge():
    """GU15. green-unqueued: a repo outside the merge grant, or one with merge.standingGrant false, is silent. The grant's
    repo under another account, compassdc/q_max, blocks"""
    problems = ["compassdc/q_max: " + p for p in gu_demand(gu_owed(gu_repo("compassdc/q_max")))]
    for label, repo in (("another owner's repo", gu_repo("example-org/example-repo")),
                        ("standingGrant false", gu_repo(stamp={"merge": {"standingGrant": False}}))):
        problems += ["%s: %s" % (label, p) for p in gu_no_demand(gu_owed(repo))]
    return problems


@case
def GU16_the_owners_typed_override_holds_it():
    """GU16. green-unqueued: the owner types `override green-unqueued 2h`: the grant is written and the Stop asks nothing.
    Once the 2h have passed the Stop asks again, and an override of another rule does not hold it"""
    repo = gu_repo()
    import override
    problems = []
    for typed, ago, holds in (("override green-unqueued 2h", 0, True), ("override green-unqueued 2h", 3 * 3600, False),
                              ("override agent-full-lint 2h", 0, False)):
        with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": new_dir()}):
            os.environ.pop(REMOTE_ENV, None)
            # hooks/local_time.py grant_override: a typed rule id with a length is granted by grant_override_ask
            at_time = datetime.datetime.fromtimestamp(NOW - ago, datetime.timezone.utc)
            granted = override.grant_override_ask("test-stall-watch-stop", typed, at_time)
            problems += expect(granted is not None, f"`{typed}` granted nothing")
            check = gu_no_demand if holds else gu_demand
            problems += ["after `%s` typed %d s ago: %s" % (typed, ago, p)
                         for p in check(gu_owed(repo), remote=False)]
    return problems


@case
def GU17_a_pr_the_queue_dropped_is_held():
    """GU17. green-unqueued: an enqueued PR that the queue dropped, with no merge since, is held: the Stop asks nothing.
    Control: the same session without the enqueue blocks"""
    repo = gu_repo()
    dropped = prompt("PR %s dropped from the merge queue, not merged" % CI_PR)
    return (["control: " + p for p in gu_demand(gu_owed(repo))]
            + gu_no_demand(gu_owed(repo) + gu_call(repo, GU_ENQUEUED) + [dropped]))


@case
def GU18_the_enqueue_line_in_any_good_result_clears_for_good():
    """GU18. green-unqueued: the merge tool's `merge: #N enqueued at <sha>` line in any tool result that is no error ends
    N's debt, whichever call printed it: a loop, a variable, a subshell, `bash -c`, or a background job's output read back.
    It stays ended after the next turn. The line counts behind a line-number or path prefix too: the Read tool, `grep -n`
    and grep over files. Controls: the same line in an error result, one a sentence quotes mid-text, and another PR's
    line, do not end it"""
    repo = gu_repo()
    line = "merge: #%s enqueued at %s.\n%s" % (CI_PR, GU_HEAD[:9], GU_ENQUEUED)
    read_back = "cat /tmp/tasks/bgu18.output"
    commands = (("loop", "for n in %s; do merge $n --confirm; done" % CI_PR), ("variable", 'merge "$PR" --confirm'),
                ("subshell", "(merge %s --confirm)" % CI_PR), ("bash -c", "bash -c 'merge %s --confirm'" % CI_PR),
                ("output read back", read_back))
    problems = []
    for label, command in commands:
        items = gu_owed(repo) + gu_call(repo, line, command=command) + [prompt("go on")]
        problems += ["%s: %s" % (label, p) for p in gu_no_demand(items)]
    for label, text in gu_prefixed(line.split("\n")[0]):
        items = gu_owed(repo) + gu_call(repo, text, command=read_back) + [prompt("go on")]
        problems += ["%s prefix: %s" % (label, p) for p in gu_no_demand(items)]
    for said in ("the tool prints %s" % line, "It said: %s" % line):
        items = gu_owed(repo) + gu_call(repo, said, command=read_back) + [prompt("go on")]
        problems += ["control, quoted `%s`: %s" % (said[:14], p) for p in gu_demand(items)]
    error = gu_owed(repo) + gu_call(repo, line, is_error=True, command=read_back) + [prompt("go on")]
    problems += ["control, error result: " + p for p in gu_demand(error)]
    other = gu_call(repo, "merge: #%s enqueued at 1a2b3c4d5." % CI_OTHER_PR, command=read_back)
    return problems + ["control, another PR's line: " + p for p in gu_demand(gu_owed(repo) + other + [prompt("go on")])]


def gu_blocked(reason):
    """The two records a blocked Stop leaves: the hook_blocking_error attachment, then the meta user message."""
    return [{"type": "attachment", "attachment": {"type": "hook_blocking_error", "hookName": "Stop", "hookEvent": "Stop",
                                                  "toolUseID": cid(), "blockingError": {"blockingError": reason,
                                                                                        "command": "stall_watch.py --stop"}}},
            {"type": "user", "isMeta": True, "hookFeedback": {"event": "Stop", "text_at": 20},
             "message": {"role": "user", "content": "Stop hook feedback:\n" + reason}}]


@case
def GU19_two_blocks_for_one_pr_in_one_turn_are_the_most():
    """GU19. green-unqueued: after two blocks of this rule for a PR in one turn, a third Stop asks nothing for it. The next
    turn and the next verdict start the count again. One block, blocks for another PR and another check's feedback do
    not count"""
    repo = gu_repo()
    owed = gu_owed(repo)
    _, reason, _ = gu_run(owed)
    if GU_WORDS not in reason:
        return ["control: the first Stop did not block: %r" % reason[:200]]
    problems = ["after one block: " + p for p in gu_demand(owed + gu_blocked(reason), stop_hook_active=True)]
    two = owed + gu_blocked(reason) + gu_blocked(reason)
    problems += ["after two blocks: " + p for p in gu_no_demand(two, stop_hook_active=True)]
    problems += ["next turn: " + p for p in gu_demand(two + [prompt("go on")])]
    problems += ["next verdict: " + p for p in gu_demand(two + [queued("CI red on 1a2b3c4: lint")])]
    elsewhere = reason.replace(CI_PR, CI_OTHER_PR)
    problems += ["two blocks for another PR: " + p
                 for p in gu_demand(owed + gu_blocked(elsewhere) + gu_blocked(elsewhere), stop_hook_active=True)]
    foreign = "CI-wait check: run `merge %s --confirm` for PR %s" % (CI_PR, CI_PR)
    return problems + ["another check's feedback: " + p
                       for p in gu_demand(owed + gu_blocked(foreign) + gu_blocked(foreign), stop_hook_active=True)]


def gu_tool_ready(cwd, command):
    """The merge tool's ready step for CI_PR, run in cwd as command, and the watcher's green line."""
    said = "merge: the head of #%s is %s on %s.\n#%s is ready now.\n" % (CI_PR, GU_HEAD, OWN_HEAD, CI_PR)
    return gu_call(cwd, said, command=command) + [gu_green()]


@case
def GU20_the_tool_ready_route_is_judged_by_the_folder_it_ran_in():
    """GU20. green-unqueued: `merge N --ready` owes by the repo of the folder it ran in, after `cd <dir> &&` or with
    `-C <dir>` (`--repo-dir`), not by the record's cwd. A folder that cannot be told asks for nothing"""
    own, foreign = gu_repo(), gu_repo("example-org/example-repo")
    ready_flag = "--ready"
    runs = (("cd to an owned repo", foreign, "cd %s && merge %s %s" % (own, CI_PR, ready_flag), True),
            ("-C before the number", foreign, "merge -C %s %s %s" % (own, CI_PR, ready_flag), True),
            ("--repo-dir after", foreign, "merge %s %s --repo-dir %s" % (CI_PR, ready_flag, own), True),
            ("cd to a repo outside the grant", own, "cd %s && merge %s %s" % (foreign, CI_PR, ready_flag), False),
            ("-C a repo outside the grant", own, "merge %s %s -C %s" % (CI_PR, ready_flag, foreign), False),
            ("cd to a folder a variable names", own, 'cd "$D" && merge %s %s' % (CI_PR, ready_flag), False),
            ("-C a folder a variable names", own, 'merge -C "$D" %s %s' % (CI_PR, ready_flag), False))
    problems = []
    for label, cwd, command, owes in runs:
        check = gu_demand if owes else gu_no_demand
        problems += ["%s: %s" % (label, p) for p in check(gu_tool_ready(cwd, command))]
    return problems


@case
def GU21_a_background_merge_that_has_not_ended_asks_nothing():
    """GU21. green-unqueued: a background `merge N --confirm` with no end notice asks nothing for N: not at a later user
    turn, not after a verdict, not after a notice of another call, and not when N's green line arrives after the call
    started. A foreground call that its timeout moved to the background counts the same. A new ready call for N forgets
    the call, so a later green line owes. Controls: the same session with no call blocks, a background call a hook refused
    changes nothing, a ready call a hook refused keeps the call, and a TaskStop or a restart of another task ends none"""
    repo = gu_repo()
    owed = gu_owed(repo)
    job = gu_job(repo, "bgu21")
    other = ready(CI_OTHER_PR)
    other["cwd"] = repo
    runs = (("next user turn", owed + job + [prompt("go on")]),
            ("another PR's verdict", owed + job + [other, queued("CI red on 1a2b3c4: lint")]),
            ("green line after the call", [owed[0]] + job + [owed[1]]),
            ("green line of another head after the call", owed + job + [gu_green(sha="1a2b3c4")]),
            ("another call's notice", owed + job + [notice("bgu21other")]),
            ("another call's queued notice, then a turn",
             owed + job + [attachment_notice("bgu21other", "failed"), prompt("go on")]))
    moved_job = gu_job(repo, "bgu21", timed_out=True)
    runs += (("timed out, next user turn", owed + moved_job + [prompt("go on")]),
             ("timed out, another PR's verdict", owed + moved_job + [other, queued("CI red on 1a2b3c4: lint")]),
             ("timed out, green line after the call", [owed[0]] + moved_job + [owed[1]]))
    runs += tuple(("another task's end, %s" % label, owed + job + end + [prompt("go on")])
                  for label, end in gu_task_ends("bgu21other"))
    again = ready()
    again["cwd"] = repo
    no_mark = tool_result(again["message"]["content"][0]["id"], GU_HOOK_REFUSAL, is_error=True)
    runs += (("a ready call a hook refused", owed + job + [again, no_mark, prompt("go on")]),
             ("a ready call a hook refused, then green", owed + job + [again, no_mark, gu_green(sha="1a2b3c4")]))
    problems = ["control: " + p for p in gu_demand(owed + [prompt("go on")])]
    said = "merge: the head of #%s is %s on %s.\n#%s is ready now.\n" % (CI_PR, GU_HEAD, OWN_HEAD, CI_PR)
    tool_ready = gu_call(repo, said, command="merge %s --ready" % CI_PR) + [gu_green()]
    for label, items in (("`gh pr ready` again", owed + job + gu_owed(repo)),
                         ("`merge N --ready` again", owed + job + tool_ready)):
        problems += ["%s: %s" % (label, p) for p in gu_demand(items)]
    for label, items in runs:
        problems += ["%s: %s" % (label, p) for p in gu_no_demand(items)]
    refused = [job[0], tool_result(job[0]["message"]["content"][0]["id"], GU_HOOK_REFUSAL, is_error=True)]
    for label, items in (("same turn", owed + refused), ("green after it", [owed[0]] + refused + [owed[1]])):
        problems += ["control, hook refused the call, %s: %s" % (label, p) for p in gu_demand(items)]
    return problems


@case
def GU22_a_completed_background_merge_ends_the_debt_of_that_head():
    """GU22. green-unqueued: the completed notice of a background `merge N --confirm`, as a user message or a
    queued_command attachment, ends the debt of that head with no output line read. A later green line on the same head
    owes nothing, and one on another head owes again. A job that ended before the first green line leaves that line
    owing nothing. A new `gh pr ready` starts afresh. A foreground call that its timeout moved to the background ends the
    same way. A background line that runs another command after the merge call asks nothing while it runs, and it ends
    with that command's status, so its completed notice alone ends nothing: with its output file missing or showing no
    enqueued line, N is asked for again in the same turn"""
    repo = gu_repo()
    owed = gu_owed(repo)
    job = gu_job(repo, "bgu22")
    problems = []
    for form, make in (("message", notice), ("queued", attachment_notice)):
        done = job + [make("bgu22", "completed")]
        for label, items, owes in (
                ("next turn", owed + done + [prompt("go on")], False),
                ("same head green again", owed + done + [gu_green()], False),
                ("another head green", owed + done + [gu_green(sha="1a2b3c4")], True),
                ("ended before the first green", [owed[0]] + done + [owed[1]], False),
                ("ended before the first green, then another head",
                 [owed[0]] + done + [owed[1], gu_green(sha="1a2b3c4")], True),
                ("ready again", owed + done + gu_owed(repo), True)):
            check = gu_demand if owes else gu_no_demand
            problems += ["%s notice, %s: %s" % (form, label, p) for p in check(items)]
        for then in (" | tail -5", " 2>&1 | tail -5", "; echo done"):
            items = owed + gu_job(repo, "bgu22", then=then) + [make("bgu22", "completed"), prompt("go on")]
            problems += ["%s notice, `%s` after the merge call: %s" % (form, then.strip(), p) for p in gu_demand(items)]
            chained = owed + gu_job(repo, "bgu22", then=then)
            problems += ["%s notice, `%s`, same turn: %s" % (form, then.strip(), p)
                         for p in gu_demand(chained + [make("bgu22", "completed")])]
            for label, items in (("next turn", chained + [prompt("go on")]),
                                 ("green after the call", [owed[0]] + gu_job(repo, "bgu22", then=then) + [owed[1]])):
                problems += ["`%s` still running, %s: %s" % (then.strip(), label, p) for p in gu_no_demand(items)]
        read = gu_tracked_chains()[0][1]
        problems += ["%s notice, a tracked read after the merge call: %s" % (form, p)
                     for p in gu_demand(owed + gu_job(repo, "bgu22", **read) + [make("bgu22", "completed")])]
        moved_done = gu_job(repo, "bgu22", timed_out=True) + [make("bgu22", "completed")]
        for label, items, owes in (("next turn", owed + moved_done + [prompt("go on")], False),
                                   ("same head green again", owed + moved_done + [gu_green()], False),
                                   ("another head green", owed + moved_done + [gu_green(sha="1a2b3c4")], True)):
            check = gu_demand if owes else gu_no_demand
            problems += ["%s notice, timed out call, %s: %s" % (form, label, p) for p in check(items)]
    return problems


@case
def GU23_a_background_merge_that_did_not_complete_is_owed_again():
    """GU23. green-unqueued: a failed, killed or stopped notice of the background `merge N --confirm` makes N owed and
    asked for again in the same turn, as a user message or a queued_command attachment. A job that ends with no
    completion notice does the same: a TaskStop of its task id, or a container restart that lists it. A foreground call
    that its timeout moved to the background ends the same ways"""
    repo = gu_repo()
    owed = gu_owed(repo)
    job = gu_job(repo, "bgu23")
    problems = []
    for status in ("failed", "killed", "stopped"):
        for form, make in (("message", notice), ("queued", attachment_notice)):
            for label, items in (("after the green line", owed + job + [make("bgu23", status)]),
                                 ("before the green line", [owed[0]] + job + [make("bgu23", status), owed[1]])):
                problems += ["%s %s notice, %s: %s" % (status, form, label, p) for p in gu_demand(items)]
    for kind, made in (("background", job), ("timed out", gu_job(repo, "bgu23", timed_out=True))):
        for how, end in gu_task_ends("bgu23"):
            for label, items in (("after the green line", owed + made + end),
                                 ("before the green line", [owed[0]] + made + end + [owed[1]])):
                problems += ["%s call, %s, %s: %s" % (kind, how, label, p) for p in gu_demand(items)]
    for label, words in gu_tracked_chains():
        for form, make in (("message", notice), ("queued", attachment_notice)):
            items = owed + gu_job(repo, "bgu23", **words) + [make("bgu23", "failed")]
            problems += ["chained line, %s, failed %s notice: %s" % (label, form, p) for p in gu_demand(items)]
    moved_failed = owed + gu_job(repo, "bgu23", timed_out=True) + [attachment_notice("bgu23", "failed")]
    return problems + ["timed out call, failed notice: " + p for p in gu_demand(moved_failed)]


@case
def GU24_the_output_file_of_a_confirm_proves_the_queue():
    """GU24. green-unqueued: the merge tool's enqueued line in the output file of an ended `merge N --confirm` job ends
    the ask for the head it names, whatever the shape of the call: a head that moved before the queue, a chain, a pipe,
    a loop, a loop its timeout moved to the background. Controls that ask: no confirm, a failed notice, an output with a
    refusal, a missing file, another PR's line, a line quoted mid-text, a line for another head, a new ready call after
    the queue, and a newer confirm of N that was refused, by name or in a loop. Control that stays quiet: the queue
    dropped the PR at the same head"""
    repo = gu_repo()
    owed = gu_owed(repo)
    turn = [prompt("go on")]
    new = "1a2b3c4"
    loop = "for n in %s; do merge $n --confirm; done" % CI_PR
    dropped = [prompt("PR %s dropped from the merge queue, not merged" % CI_PR)]
    queued_line = gu_queued_text()
    refused = GU_TOOL_REFUSAL + "\n"

    def job(name="bgu24", status="completed", **words):
        return gu_job(repo, name, **words) + [notice(name, status)]

    def one(text):
        return {"bgu24": text}

    chain = job(then="; echo done")
    two = {"bgu24": queued_line, "bgu24b": refused}
    rows = [
        ("debt on the old head, queued at the new one", False, owed + job() + [gu_green(sha=new)],
         one(gu_queued_text(sha=new))),
        ("`; echo done`", False, owed + chain + turn, one(queued_line)),
        ("`| tail -12`", False, owed + job(then=" 2>&1 | tail -12") + turn, one(queued_line)),
        ("loop", False, owed + job(command=loop) + turn, one(queued_line)),
        ("loop moved by its timeout", False, owed + job(command=loop, timed_out=True) + turn, one(queued_line)),
        ("control, no confirm", True, owed + turn, {}),
        ("control, failed notice", True, owed + job(status="failed") + turn, one(refused)),
        ("control, a chain whose output is a refusal", True, owed + chain + turn, one(refused)),
        ("control, output file missing", True, owed + chain + turn, {}),
        ("control, another PR's line", True, owed + chain + turn, one(gu_queued_text(number=CI_PR + "1"))),
        ("control, the line quoted mid-text", True, owed + chain + turn, one("it said: " + queued_line)),
        ("control, a line for another head", True, owed + chain + turn, one(gu_queued_text(sha=new))),
        ("control, dropped, then ready again and green", True, owed + chain + dropped + gu_owed(repo), one(queued_line)),
        ("control, a newer confirm refused", True, owed + chain + dropped + job("bgu24b", then="; echo x") + turn, two),
        ("control, a newer loop over N refused", True, owed + chain + dropped + job("bgu24b", command=loop) + turn, two),
        ("dropped at the same head", False, owed + chain + dropped + turn, one(queued_line)),
    ]
    return gu_judge(rows)


@case
def GU25_a_running_confirm_that_names_no_pr_asks_nothing():
    """GU25. green-unqueued: a background `merge --confirm` that names its PR by a variable or a loop, with no end
    notice, asks nothing: started in the background, or moved there by its timeout. It covers only the ready PRs its
    command holds, or every PR when it holds none, and never a PR marked ready after it started. Controls that ask: the
    same job after a failed or a completed notice with no enqueued line, a loop over another ready PR, and a new ready
    call after the job. A plain running confirm asks nothing"""
    repo = gu_repo()
    owed = gu_owed(repo)
    turn = [prompt("go on")]
    other = ready(CI_OTHER_PR)
    other["cwd"] = repo

    def job(command, **words):
        return gu_job(repo, "bgu25", command=command, **words)

    loop = "for n in %s; do merge $n --confirm; done" % CI_PR
    variable = 'merge "$PR" --confirm'
    over_other = "for n in %s; do merge $n --confirm; done" % CI_OTHER_PR
    silent = {"bgu25": ""}
    rows = [
        ("loop", False, owed + job(loop) + turn, silent),
        ("variable", False, owed + job(variable) + turn, silent),
        ("loop moved by its timeout", False, owed + job(loop, timed_out=True) + turn, silent),
        ("variable moved by its timeout", False, owed + job(variable, timed_out=True) + turn, silent),
        ("plain confirm", False, owed + gu_job(repo, "bgu25") + turn, silent),
        ("control, failed notice", True, owed + job(loop) + [notice("bgu25", "failed")] + turn, silent),
        ("control, completed notice and no line", True, owed + job(variable) + [notice("bgu25")] + turn, silent),
        ("control, a loop over another ready PR", True, owed + [other] + job(over_other) + turn, silent),
        ("control, ready again after the job", True, owed + job(variable) + gu_owed(repo), silent),
    ]
    return gu_judge(rows)


GU_HOLD_SPAWN = "2026-12-01T17:10:00.000Z"  # the Audit: spawn, six minutes before the Stop's clock GU_HOLD_NOW
GU_HOLD_NOW = "2026-12-01T17:16:00+00:00"
GU_HOLD_SID = "test-stall-watch-stop"  # the session run_stop's payload names
GU_HOLD_READ = ("import json, sys\nsys.path.insert(0, sys.argv[1])\nimport reread_check\n"
                "print(reread_check.audit_held(json.loads(sys.argv[2]))[0])\n")


@contextlib.contextmanager
def audit_hold(flag):
    """A config folder of its own whose audit flag holds the text flag (None: no flag file), and the Stop's clock at
    GU_HOLD_NOW. Yields the flag's path."""
    cfg = new_dir()
    path = os.path.join(cfg, "state", "handoff", GU_HOLD_SID + ".audit")
    os.makedirs(os.path.dirname(path))
    if flag is not None:
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(flag)
    with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": cfg, "LOCAL_TIME_NOW": GU_HOLD_NOW}):
        yield path


def audit_spawn_records(report=False):
    """The session's `Audit:` spawn, still running; report True adds its reply."""
    spawn = {"type": "assistant", "timestamp": GU_HOLD_SPAWN, "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": "toolu_audit", "name": "Agent",
         "input": {"prompt": "Audit: compare the handoff with this session's transcript."}}]}}
    reply = tool_result("toolu_audit", "MISSING\n- `#40001` no line in the handoff\nDONE\n- `#40002` merged\n")
    return [spawn] + ([reply] if report else [])


def audit_read(records):
    """reread_check.audit_held's state for the session of records, read in a child of its own."""
    payload = json.dumps({"session_id": GU_HOLD_SID, "transcript_path": transcript(records)})
    done = subprocess.run([PY, "-c", GU_HOLD_READ, HERE, payload], capture_output=True, text=True, timeout=60)
    return done.stdout.strip() if done.returncode == 0 else "crashed: " + done.stderr[-300:]


@case
def GU26_the_audit_hold_defers_the_ask():
    """GU26. green-unqueued: while the compaction audit holds the session (flag `sent` with a running `Audit:` agent, or
    `paused`) the Stop asks for no enqueue, stop_hook_active or not, and runs no gh. Controls: no flag asks, and the
    agent's report present asks. A PR that an output file proves queued asks nothing, and the hold is not read for it"""
    repo = gu_repo()
    owed = gu_owed(repo)
    problems = []
    for flag, state in (("sent", "held"), ("paused", "paused")):
        items = owed + audit_spawn_records()
        with audit_hold(flag):
            reads = audit_read(items)
            if reads != state:
                problems.append(f"the fixture with flag {flag} reads {reads!r}, want {state!r}")
                continue
            for active in (False, True):
                run_problems, reason, calls = gu_run(items, stop_hook_active=active)
                label = f"flag {flag}, stop_hook_active {active}"
                problems += [f"{label}: {p}" for p in run_problems]
                problems += expect(GU_WORDS not in reason, f"{label}: the Stop asks during the hold: {reason!r}")
                problems += expect(calls == [], f"{label}: the Stop ran gh {calls!r} during the hold")
    for label, flag, records in (("no flag", None, audit_spawn_records()),
                                 ("the report is in", "sent", audit_spawn_records(report=True))):
        with audit_hold(flag):
            problems += [f"control, {label}: {p}" for p in gu_demand(owed + records)]
    proven = owed + gu_job(repo, "bgu26", then="; echo done") + [notice("bgu26")] + audit_spawn_records(report=True)
    with audit_hold("sent") as path:
        problems += gu_judge([("proven queued", False, proven, {"bgu26": gu_queued_text()})])
        problems += expect(os.path.isfile(path), "nothing was due and the Stop read the hold: the flag is gone")
    return problems


@case
def CI270_a_real_wake_line_is_read_as_the_ci_verdict():
    """CI270. the verdict as a real wake carries it, after `Stop hook blocking error from command "PostToolUse:..."`, is
    read as the bare line is, in a user message or a queued_command attachment: green ends the CI wait, and red voids the
    check-in set before it. A sentence that quotes it mid-text is no verdict"""
    problems = []
    for form, make in (("message", wake), ("queued", lambda line: queued(wake(line, "PowerShell")["message"]["content"]))):
        problems += ["%s green: %s" % (form, p) for p in silent_with_control([ready(), make(GREEN)], [ready()])]
        covered = [ready(), checkin(SEND_LATER)]
        problems += ["%s red, control: %s" % (form, p) for p in expect_silent(covered)]
        problems += ["%s red: %s" % (form, p) for p in expect_block(covered + [make(RED)])]
    quoted = prompt('it said: Stop hook blocking error from command "PostToolUse:Bash": ' + GREEN)
    return problems + ["quoted mid-text: " + p for p in expect_block([ready(), quoted])]


@case
def BZ3_open_agent_keeps_busy_and_a_finished_one_does_not():
    """BZ3. silent while an own agent is open. Control: its completed notice brings the block"""
    folder, aid = new_dir(), agent_id(901)
    launch, spec = background_agent(folder, aid, [agent_step("t1")], 10)
    records = [titled(BUSY_TITLE)] + stamped(launch, 60)
    problems, reason = title_block(records + [notice(aid)], [spec], folder)
    problems += asks_for_end_code(reason)
    more, reason = title_block(records, [spec], folder)
    return problems + more + expect(reason == "", f"blocked with an agent open: {reason!r}")


@case
def BZ4_open_workflow_keeps_busy_and_a_background_shell_does_not():
    """BZ4. silent while a local workflow is open. Controls: a finished workflow, and an open shell, block"""
    launch = [titled(BUSY_TITLE)] + stamped(workflow_launch("wabc123"), 60)
    problems, reason = title_block(launch + [notice("wabc123")])
    problems += asks_for_end_code(reason)
    more, reason = title_block([titled(BUSY_TITLE)] + stamped(flagged("bsh901"), 60))
    problems += more + asks_for_end_code(reason)
    more, reason = title_block(launch)
    return problems + more + expect(reason == "", f"blocked with a workflow open: {reason!r}")


@case
def BZ5_cloud_title_comes_from_the_rename_call():
    """BZ5. a cloud session's `bz` title is its own rename call, and it blocks"""
    renamed = {"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": "t", "name": "mcp__claude-code-remote__set_session_title",
         "input": {"session_id": "session_abc", "title": "bz [cs-c]: Wake Fixes"}}]}}
    problems, reason = title_block([renamed], entrypoint="remote_desktop", remote=True)
    return problems + asks_for_end_code(reason)


def own_title(title, ok=True, then=None, cloud=False):
    """The session's own rename call of `title` and its result. A desktop call that worked also leaves a title record,
    and `then` is a later title record that no call of the session made."""
    tool = "mcp__claude-code-remote__set_session_title" if cloud else "mcp__ccd_session_mgmt__set_session_title"
    use = {"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": "toolu_title", "name": tool,
         "input": {"session_id": "session_abc" if cloud else "self", "title": title}}]}}
    records = [use, tool_result("toolu_title", "Renamed." if ok else "Title refused.", is_error=not ok)]
    if ok and not cloud:
        records.append(titled(title))
    return records + ([titled(then)] if then else [])


@case
def BZ6_own_title_out_of_shape_blocks_once():
    """BZ6. a title the session's own rename call set, out of shape, blocks with the reason, once"""
    # Each row: a title that breaks the shape and a token of its reason (owner, 03:40 to 04:06 CST Dec 25, 2026).
    problems = []
    for name, title, says in (("no kind", "rev [cs]: Wake Fixes", "Plumb"),
                              ("a kind outside the six", "rev [cs] Chore: Wake Fixes", "Plumb"),
                              ("a role title with words", "[cs] Triage: Wake Fixes", "Coordinator"),
                              ("over 35", "rev [cs] Plumb: Wake Fixes And Grants", "35"),
                              ("a PR number", "rev [cs] Fix: Wake PR 12", "number")):
        more, reason = title_block(own_title(title))
        problems += more + expect(says in reason, f"{name}: the Stop did not block with the reason: {reason!r}")
        more, again = title_block(own_title(title), stop_hook_active=True)
        problems += more + expect(again == "", f"{name}: the Stop after a block blocked again: {again!r}")
    more, reason = title_block(own_title("rev [cs-c]: Wake Fixes", cloud=True), entrypoint="remote_desktop", remote=True)
    return problems + more + expect("Plumb" in reason, f"cloud: the Stop did not block with the reason: {reason!r}")


@case
def BZ7_titles_in_shape_and_titles_no_own_call_set_do_not_block():
    """BZ7. silent for a title in shape, a refused call, and a title no rename call set. Control: a broken one blocks"""
    broken = "rev [cs]: Wake Fixes"
    problems, reason = title_block(own_title(broken))
    problems += expect("Plumb" in reason, f"control: the Stop did not block the broken title: {reason!r}")
    for name, records in (("a work title", own_title("rev [cs] Plumb: Title Shape")),
                          ("a role title with an ending", own_title("[cs] Triage - C1")),
                          ("no rename call", [titled(broken)]),
                          ("a refused call", own_title("rev [cs] Fix: Wake") + own_title(broken, ok=False)),
                          ("the owner's later title", own_title("rev [cs] Fix: Wake", then=broken))):
        more, reason = title_block(records)
        problems += more + expect(reason == "", f"{name}: blocked: {reason!r}")
    return problems


# A SESSION IN SEVERAL REPOSITORIES (rule git-ci-wait-checks-in). Two repositories hold a PR of the same number. A wait
# is on the PR of its own repository, and the Stop asks only while GitHub does not read that PR as merged or closed.
MAIL_NAME, HOME_NAME = "mailaudit", "home"
MAIL, HOME = "%s/%s" % (CI_OWNER, MAIL_NAME), "%s/%s" % (CI_OWNER, HOME_NAME)
UNKNOWN_READ = "GitHub could not be read for this PR, so whether it is still open is unknown."
UNKNOWN_REPO = "The transcript does not show which repository it is in, so whether it is still open is unknown."


def mcp_ready(number, repo):
    """A GitHub MCP ready call of a PR of the repo named repo, and its result, so the PR reads as marked ready."""
    rec = mcp_pr(MCP_READY, number, repo=repo, draft=False)
    return [rec, tool_result(rec["message"]["content"][0]["id"], "{}")]


def mail_ready(number=CI_PR):
    """mcp_ready of a PR of MAIL."""
    return mcp_ready(number, MAIL_NAME)


def moved_push(repo=None):
    """A push of UNTIED_BRANCH, which no record ties to a PR, whose output shows a moved ref in repo."""
    return pushed(UNTIED_BRANCH, OLD_SHA, OWN_SHA, repo=repo)


def claim_step(command):
    """A merge tool call, run from the Stop's folder, whose output is the claim line: it pushed a new head of CI_PR and
    merged nothing, so a cloud session has a run to wait on."""
    return answered(dict(shell(command), cwd=SCRATCH), claim_line(CI_PR, OWN_HEAD, GU_PUSHED_SHA) + "\n")


def stop_repos(records, answers, folders=None, remote=True):
    """Run the Stop in this process on records, with a gh that answers by repository (gh_by_folder). answers is
    {(repo, number): state}. folders is {folder: repo}, the Stop's own folder (SCRATCH) being HOME when left out.
    Return (stdout, the reads made as (repo, number, folder))."""
    log = []
    stub = gh_by_folder(answers, folders or {SCRATCH: HOME}, log)
    return stop_in_process(transcript(records), patch={"_nowindow": stub}, remote=remote)[1], log


def asks_of(out, subject, pr=CI_PR, not_named=(), says=()):
    """The problems with out as the block that names subject, the words between `PR <pr>` and `has`, and holds each
    sentence in says."""
    problems = block_problems(out, pr, not_named)
    if problems:
        return problems
    reason = block_reason(out, problems)
    want = " ".join(filter(None, ("PR", pr, subject, "has")))
    problems += expect(want in reason, f"the ask does not say {want!r}: {reason!r}")
    for sentence in says:
        problems += expect(sentence in reason, f"the ask lacks {sentence!r}: {reason!r}")
    return problems


def silent_of(out, what):
    return expect(out.strip() == "", f"{what}: the Stop printed where it should be silent: {out[:300]!r}")


@case
def CI271_push_in_another_repository_is_not_taken_for_a_ready_pr():
    """CI271. a ready PR of mailaudit (by MCP, by `gh pr ready` with gh's marked line, by -R), its green verdict, then a
    push whose `To` line names home: the push is not on that PR, so the Stop prints nothing and reads nothing. Quoted
    numbers and a line that is not UTF-8 change nothing. Control: the same push in mailaudit asks"""
    said = MARKED_READY.replace(CI_REPO, MAIL_NAME)
    forms = (("MCP ready", mail_ready()), ("gh pr ready, marked line", answered(ready(), said)),
             ("gh pr ready -R", answered(ready(command="gh pr ready -R %s %s" % (MAIL, CI_PR)), said)))
    noise = (quoted('echo "see PR #%s"' % CI_PR, "see PR #%s\n" % CI_PR)
             + quoted("cat > mail.md <<'EOF'\ngh pr ready %s\nEOF" % CI_PR, "")
             + quoted("ls  # merge #%s" % CI_PR, "") + [prompt("a mail quotes #%s" % CI_PR), b"\xff\xfe not UTF-8\n"])
    problems = []
    for label, marked in forms:
        base = marked + [prompt(GREEN)] + noise
        out, log = stop_repos(base + moved_push(HOME), {(MAIL, CI_PR): "open", (HOME, CI_PR): "open"})
        problems += silent_of(out, "%s, push in home" % label) + expect(log == [], f"{label}, push in home: reads {log!r}")
        out, _ = stop_repos(base + moved_push(MAIL), {(MAIL, CI_PR): "open"})
        problems += ["%s, control, push in mailaudit: " % label + p for p in block_problems(out)]
    return problems


@case
def CI272_one_branch_name_in_two_repositories_ties_only_its_own():
    """CI272. a PR this session opened in mailaudit on lane/x and marked ready with `merge N --ready`, then a push of
    lane/x whose `To` line names home: the Stop prints nothing. Control: the same push in mailaudit asks"""
    mine = opened("gh", head="lane/x", repo=MAIL_NAME, check_in=False) + merge_ready(ready_head_line("lane/x") + READY_NOW)
    mine += [prompt(GREEN)]
    out, _ = stop_repos(mine + pushed("lane/x", OLD_SHA, OWN_SHA, repo=HOME), {(MAIL, CI_PR): "open", (HOME, CI_PR): "open"})
    problems = silent_of(out, "lane/x pushed in home")
    out, _ = stop_repos(mine + pushed("lane/x", OLD_SHA, OWN_SHA, repo=MAIL), {(MAIL, CI_PR): "open"})
    return problems + ["control, lane/x pushed in mailaudit: " + p for p in block_problems(out)]


@case
def CI273_pr_of_an_unnamed_repository_is_read_in_the_folder_of_its_ready_call():
    """CI273. `cd <mailaudit> && gh pr ready N`, which names no repository, then a push of an untied branch: the Stop reads
    N in that folder, not in its own (home). Merged there and open in home: silent. Open there and merged in home: the
    ask names the folder. A push in mailaudit itself after a merge no call shows is silent too. A claim step of
    `merge N --confirm` there, by `cd` or `-C`, is read in that folder the same way; when the folder cannot be told the ask
    stays, unread. A ready call after this session opened and merged home's N is still read in its own folder"""
    folder = os.path.join(new_dir(), "mail audit")
    os.makedirs(folder)
    folders = {SCRATCH: HOME, folder: MAIL}
    wait = answered(dict(ready(command="cd '%s' && gh pr ready %s" % (folder, CI_PR)), cwd=SCRATCH), "")  # no line names a repo
    merged_there = {(MAIL, CI_PR): "merged", (HOME, CI_PR): "open"}
    out, log = stop_repos(wait + moved_push(), merged_there, folders)
    problems = silent_of(out, "merged in the ready call's folder, open in the Stop's")
    problems += expect([row[:2] for row in log] == [(MAIL, CI_PR)], f"want one read, of mailaudit: {log!r}")
    out, _ = stop_repos(wait + moved_push(), {(MAIL, CI_PR): "open", (HOME, CI_PR): "merged"}, folders)
    problems += ["open in the ready call's folder: " + p
                 for p in asks_of(out, "of the repository in %s" % folder)]
    in_mail = [dict(rec, cwd=folder) for rec in moved_push(MAIL)]
    out, _ = stop_repos(wait + in_mail, merged_there, folders)
    problems += silent_of(out, "a push in mailaudit after an unseen merge")
    open_there = {(MAIL, CI_PR): "open", (HOME, CI_PR): "merged"}
    for label, command in (("claim step after cd", "cd '%s' && merge %s --confirm" % (folder, CI_PR)),
                           ("claim step with -C", "merge -C '%s' %s --confirm" % (folder, CI_PR))):
        out, _ = stop_repos(claim_step(command), open_there, folders)
        problems += ["%s, open there: " % label + p for p in asks_of(out, "of the repository in %s" % folder)]
        out, _ = stop_repos(claim_step(command), merged_there, folders)
        problems += silent_of(out, "%s, merged there and open in the Stop's folder" % label)
    out, log = stop_repos(claim_step('cd "$LANE" && merge %s --confirm' % CI_PR), open_there, folders)
    problems += ["claim step in a folder that cannot be told: " + p for p in asks_of(out, "", says=[UNKNOWN_REPO])]
    problems += expect(log == [], f"claim step in a folder that cannot be told was read: {log!r}")
    earlier = (opened("gh", repo=HOME_NAME, check_in=False)
               + [shell("gh pr merge %s -R %s" % (CI_PR, HOME))])  # home's PR of the same number, opened and merged
    marked = answered(dict(shell("cd '%s' && merge %s --ready" % (folder, CI_PR)), cwd=SCRATCH), READY_NOW)
    for label, records in (("gh pr ready", wait + moved_push()), ("merge --ready and a push there", marked + in_mail)):
        out, log = stop_repos(earlier + records, open_there, folders)
        problems += ["%s after home's same number: " % label + p
                     for p in asks_of(out, "of the repository in %s" % folder)]
        problems += expect([row[:2] for row in log] == [(MAIL, CI_PR)],
                           f"{label} after home's same number: want one read, of mailaudit: {log!r}")
    return problems


@case
def CI274_checkin_that_names_the_pr_covers_a_later_guessed_push():
    """CI274. a ready PR of mailaudit and a check-in that names it, then a push no record ties to a PR, before the check-in
    fires: the Stop prints nothing. The check-in names it as #N, as `mailaudit N` or as `owner/mailaudit#N`, by CronCreate
    or send_later, or by the PR's URL. It covers after a green verdict closed the wait, and after a draft in another
    repository with its own check-in replaced the wait. Controls: a check-in that fired before the push asks, and one that
    names that number in home, as `owner/home#N` or by URL, does not cover"""
    answers = {(MAIL, CI_PR): "open", (HOME, CI_PR): "open", (HOME, CI_OTHER_PR): "open"}

    def later(text, minutes):
        return [tool_call(SEND_LATER, {"message": text, "delay_minutes": minutes})]

    def run(between, push=None):
        records = stamped(mail_ready() + between, 300) + stamped(push or moved_push(MAIL), 30)
        return stop_repos(records, answers)[0]

    texts = ("CI check on #%s" % CI_PR, "CI check on %s %s" % (MAIL_NAME, CI_PR), "CI check on %s#%s" % (MAIL, CI_PR),
             "CI check on https://github.com/%s/pull/%s" % (MAIL, CI_PR))
    problems = []
    for text in texts:
        problems += silent_of(run(cron_set(RET_A, text=text)[0]), "CronCreate %r, not yet fired" % text)
        problems += silent_of(run(later(text, 15)), "send_later %r, not yet fired" % text)
    text = texts[0]
    problems += silent_of(run(cron_set(RET_A, text=text)[0], moved_push()), "a push whose output names no repository")
    closed = cron_set(RET_A, text=text)[0] + [prompt(GREEN)]
    problems += silent_of(run(closed), "after the green verdict closed the wait")
    draft = opened("gh", number=CI_OTHER_PR, head=OWN_HEAD, repo=HOME_NAME, check_in=False)
    replaced = cron_set(RET_A, text=text)[0] + draft + cron_set(RET_B, pr=CI_OTHER_PR)[0]
    problems += silent_of(run(replaced), "after a draft in home with its own check-in replaced the wait")
    for label, between in (("CronCreate fired before the push", cron_set(RET_A, fires_in=FIRED_AHEAD, text=text)[0]),
                           ("send_later fired before the push", later(text, 1)),
                           ("fired, after a green verdict", cron_set(RET_A, fires_in=FIRED_AHEAD, text=text)[0]
                            + [prompt(GREEN)]),
                           ("a check-in of the same number in home", later("CI check on %s#%s" % (HOME, CI_PR), 15)),
                           ("a check-in of home's PR by URL",
                            later("CI check on https://github.com/%s/pull/%s" % (HOME, CI_PR), 15))):
        problems += ["control, %s: " % label + p for p in block_problems(run(between))]
    return problems


@case
def CI275_merge_or_close_in_another_repository_keeps_the_wait():
    """CI275. a merge, close or return to draft of the same number in home leaves the wait on mailaudit's PR: the Stop
    asks and names mailaudit. Control: the same call on mailaudit is silent"""
    def mcp(name, repo, **fields):
        return mcp_pr(name, repo=repo, **fields)

    forms = (("MCP merge", lambda r: mcp(MCP_MERGE, r)),
             ("MCP close", lambda r: mcp(MCP_READY, r, state="closed")),
             ("MCP return to draft", lambda r: mcp(MCP_READY, r, draft=True)),
             ("gh pr merge -R", lambda r: shell("gh pr merge %s -R %s/%s" % (CI_PR, CI_OWNER, r))),
             ("gh pr close by URL", lambda r: shell("gh pr close https://github.com/%s/%s/pull/%s" % (CI_OWNER, r, CI_PR))),
             ("gh pr ready --undo -R", lambda r: shell("gh pr ready --undo %s -R %s/%s" % (CI_PR, CI_OWNER, r))))
    problems = []
    for label, form in forms:
        out, _ = stop_repos(mail_ready() + [form(HOME_NAME)], {(MAIL, CI_PR): "open", (HOME, CI_PR): "merged"})
        problems += ["%s in home: " % label + p for p in asks_of(out, "of %s" % MAIL)]
        out, _ = stop_repos(mail_ready() + [form(MAIL_NAME)], {(MAIL, CI_PR): "open"})
        problems += silent_of(out, "control, %s in mailaudit" % label)
    return problems


@case
def CI276_merged_pr_hides_no_other_wait():
    """CI276. a PR merged with no call that shows it does not hide an older wait: the Stop asks for home's open PR, after
    one merged PR and after five, reading each once. All merged: silent. A claim step of a merged PR hides it no more. In a
    local session a push no record ties to a PR falls to the next ready PR when the newest is merged"""
    old = mcp_ready(CI_OTHER_PR, HOME_NAME)
    problems = []
    for count in (1, 5):
        numbers = [str(5001 + i) for i in range(count)]
        records = old + [rec for n in numbers for rec in mail_ready(n)]
        answers = {(MAIL, n): "merged" for n in numbers}
        answers[HOME, CI_OTHER_PR] = "open"
        out, log = stop_repos(records, answers)
        problems += ["%d merged: " % count + p
                     for p in asks_of(out, "of %s" % HOME, pr=CI_OTHER_PR, not_named=numbers)]
        problems += expect(sorted(row[1] for row in log) == sorted(numbers + [CI_OTHER_PR]),
                           f"{count} merged: want each PR read once, got {log!r}")
        answers[HOME, CI_OTHER_PR] = "merged"
        out, _ = stop_repos(records, answers)
        problems += silent_of(out, "%d merged and home's merged too" % count)
    records = old + claim_step("merge %s --confirm" % CI_PR)
    out, _ = stop_repos(records, {(HOME, CI_OTHER_PR): "open", (HOME, CI_PR): "merged"})
    problems += ["claim step of a merged PR: " + p
                 for p in asks_of(out, "of %s" % HOME, pr=CI_OTHER_PR, not_named=[CI_PR])]
    out, _ = stop_repos(records, {(HOME, CI_OTHER_PR): "merged", (HOME, CI_PR): "merged"})
    problems += silent_of(out, "claim step of a merged PR, and the other merged too")
    records = mail_ready(CI_OTHER_PR) + mail_ready() + moved_push(MAIL)
    out, _ = stop_repos(records, {(MAIL, CI_OTHER_PR): "open", (MAIL, CI_PR): "merged"}, remote=False)
    return problems + ["local push after the newest ready PR merged: " + p
                       for p in asks_of(out, "of %s" % MAIL, pr=CI_OTHER_PR, not_named=[CI_PR])]


def gh_that(answer):
    """(a stand-in for the module's _nowindow, the calls it got): its run_until_hang answers a gh call with answer(), and
    every other name is the real module's."""
    real = load_module("stall_watch_gh_probe")._nowindow
    calls = []

    class Seam:
        def __getattr__(self, name):
            return getattr(real, name)

        def run_until_hang(self, args, *rest, **kwargs):
            calls.append(args)
            return answer()

    return Seam(), calls


@case
def CI277_read_that_fails_keeps_the_ask_and_says_unknown():
    """CI277. a PR state read that fails (no gh, a non-zero exit, a hang, an answer that is no state) keeps the ask and
    says the state is unknown. A wait whose repository and folder no call shows is not read, and its ask says so"""
    def missing():
        raise FileNotFoundError("gh")

    problems = []
    for label, answer in (("gh missing", missing), ("non-zero exit", lambda: (1, "", False)),
                          ("hung", lambda: (-9, "", True)), ("unreadable answer", lambda: (0, "<html>", False))):
        seam, calls = gh_that(answer)
        out = stop_in_process(transcript(mail_ready()), patch={"_nowindow": seam}, remote=True)[1]
        problems += ["%s: " % label + p for p in asks_of(out, "of %s" % MAIL, says=[UNKNOWN_READ])]
        problems += expect(len(calls) == 1, f"{label}: want one gh call, got {len(calls)}")
    untold = [dict(ready(command="false && cd /nowhere; gh pr ready %s" % CI_PR), cwd=SCRATCH)]
    out, log = stop_repos(untold, {})
    problems += ["no repository or folder: " + p for p in asks_of(out, "", says=[UNKNOWN_REPO])]
    return problems + expect(log == [], f"a wait with no repository or folder was read: {log!r}")


@case
def CI278_rescan_after_a_merged_pr_counts_no_block_of_the_green_check_twice():
    """CI278. a green PR owed to the queue with one earlier block of that check, and a ready PR merged with no call that
    shows it: the CI ask goes, and the green, unqueued block is still printed, since its count is still one"""
    repo = gu_repo()
    head = load_module().UNQUEUED_HEAD
    before = {"type": "user", "isMeta": True, "message": {"role": "user", "content":
                                                          "Stop hook feedback:\n%s%s was blocked" % (head, CI_OTHER_PR)}}
    items = gu_owed(repo, CI_OTHER_PR) + [before] + mail_ready()
    problems, reason, _ = gu_run(items, per={CI_PR: {"state": "closed", "merged_at": "2026-12-20T00:00:00Z"}})
    problems += expect("merge %s --confirm" % CI_OTHER_PR in reason,
                       f"the green PR's block is gone after one earlier block: {reason!r}")
    return problems + expect("PR %s " % CI_PR not in reason, f"the merged PR {CI_PR} is still asked for: {reason!r}")


if __name__ == "__main__":
    sys.exit(run_cases(CASES))
