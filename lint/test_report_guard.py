#!/usr/bin/env python3
"""Fixture tests for report_guard.py (Stop) and the STE linter, lint/ste_lint.py.

Each test writes a fake transcript JSONL to a temp dir, builds the hook JSON, and runs the
guard as a subprocess, the way Claude Code's Stop hook does. Run with:

    python lint/test_report_guard.py -v
"""
import ast
import contextlib
import errno
import importlib.util
import io
import json
import os
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
REPORT_GUARD = os.path.join(HERE, "report_guard.py")
HOOKS = os.path.join(HERE, "..", "hooks")
GUARD_PY = os.path.join(HOOKS, "guard.py")

sys.path.insert(0, HERE)
sys.path.insert(0, HOOKS)  # guard_core, loaded by path below, imports its sibling modules
import ste_lint  # noqa: E402
import report_guard as RG  # noqa: E402  session_wording, the one detector for an order to the session (lint/report_guard.py)
import _transcript as TR  # noqa: E402  the transcript reads; the unit cases below call inactive_tool_use_ids (lint/_transcript.py)
import test_call_judge as tcj  # noqa: E402  the model stub and git fixtures (one home)
import store_proof_test as SP  # noqa: E402  the one fixture of a store_write.py run (hooks/store_proof_test.py)
import decision_watch as DW  # noqa: E402  JUDGE_CALL_RULE, the rule of each judge call's guard.log line (hooks/decision_watch.py)
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per test run (lint/_test_temp.py)
import test_refusal_note as hook_base  # noqa: E402  the route-rows seam name and fixture (one home, hooks/test_refusal_note.py)
sys.path.insert(0, os.path.join(HERE, "..", "testing"))
import cost_probe  # noqa: E402  the shared cost counters (testing/cost_probe.py)
import mail_fixture  # noqa: E402  the mail calls and output lines (testing/mail_fixture.py)
from shards import shard_loader  # noqa: E402  the one shard helper (testing/shards.py)
sys.path.insert(0, os.path.join(HERE, "..", "skills", "waiting-page"))
import question_source as QS  # noqa: E402  render: the one home of the chat form (`Page item:`, then `a) <label>` lines)

GOOD_REPORT = "> **Done** BUILT abc123\n> **Next** ship it"
# The shared correction tail (decision guard-remedy-not-to-owner). Each reply refusal but
# a missing report ends with it. Read with getattr, so a build without it fails on the assert that names it, not on
# the import.
CORRECTION_TAIL = getattr(RG, "CORRECTION_TAIL", "")
RUN_FOLDER = _test_temp.run_folder()  # the new cases take their temp folders from it, never from the system temp dir

# Isolation. Every spawned guard inherits this process's environment (env=None, or a copy
# of os.environ). Point CLAUDE_CONFIG_DIR at this run's folder for the whole module, so no test
# appends to the user's guard.log. tearDownModule restores the value it found and removes the folder.
# A test that sets its own folder (the config report) still wins.
_ISOLATION = {}


def setUpModule():
    _ISOLATION["dir"] = RUN_FOLDER  # the run's one folder, made at import (test-temp-standard); teardown removes it
    _ISOLATION["prev"] = os.environ.get("CLAUDE_CONFIG_DIR")  # None means unset
    os.environ["CLAUDE_CONFIG_DIR"] = _ISOLATION["dir"]
    stub = os.path.join(_ISOLATION["dir"], "stub")  # the stub lives in this run's folder
    os.makedirs(stub)
    _ISOLATION["stub"] = stub
    with open(os.path.join(stub, "sitecustomize.py"), "w", encoding="utf-8") as f:
        f.write(tcj.STUB_SITE)
    _ISOLATION["env"] = {k: os.environ.get(k) for k in MODEL_ENV}
    os.environ["PYTHONPATH"] = os.pathsep.join(p for p in (stub, os.environ.get("PYTHONPATH")) if p)
    os.environ.update(CJ_LOADED_DIR=stub, CJ_RECORD=os.path.join(stub, "calls.jsonl"),
                      CJ_ANSWER=tcj.ALLOW, CJ_DURATIONS=json.dumps(cost_probe.ENVELOPE_DURATIONS))
    os.environ.pop("CJ_MODEL_FAIL", None)
    # The route-rows seam points at a missing file, so no old case reads a real rows file.
    _ISOLATION["rows"] = os.environ.get(hook_base.ROUTE_ROWS_ENV)
    os.environ[hook_base.ROUTE_ROWS_ENV] = os.path.join(_ISOLATION["dir"], "no-route-rows.json")


def tearDownModule():
    prev = _ISOLATION.pop("prev")
    if prev is None:
        os.environ.pop("CLAUDE_CONFIG_DIR", None)
    else:
        os.environ["CLAUDE_CONFIG_DIR"] = prev
    for key, value in _ISOLATION.pop("env").items():
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value
    rows = _ISOLATION.pop("rows")
    if rows is None:
        os.environ.pop(hook_base.ROUTE_ROWS_ENV, None)
    else:
        os.environ[hook_base.ROUTE_ROWS_ENV] = rows
    shutil.rmtree(_ISOLATION.pop("dir"), ignore_errors=True)
    shutil.rmtree(RUN_FOLDER, ignore_errors=True)
    shutil.rmtree(hook_base.RUN, ignore_errors=True)  # the hook harness's run folder, made at its import


def human(text):
    return {"type": "user", "isSidechain": False, "message": {"role": "user", "content": text}}


def peer_msg(body, stamp=None, from_session="local_fixture"):
    """A cross-session reply in the shape a real transcript stores: type user, origin.kind peer,
    isMeta true. It lands mid-turn, so it is never the owner's last message. `from_session` is the
    id of the session that sent it."""
    rec = {"type": "user", "isSidechain": False, "isMeta": True,
           "origin": {"kind": "peer", "from": "uds:fixture-pipe", "msg_id": "m-" + body[:8],
                      "name": "peer-cf", "fromSession": from_session, "fromMode": "bypass",
                      "body": body},
           "message": {"role": "user", "content": "Another Claude session sent a message:\n"
                       '<cross-session-message from="uds:fixture-pipe" from-session="%s" '
                       'from-name="peer-cf" from-mode="bypass">%s</cross-session-message>' % (from_session, body)}}
    if stamp:
        rec["timestamp"] = stamp
    return rec


def tool_use_msg(name, input_=None, id_=None):
    block = {"type": "tool_use", "name": name, "input": input_ or {}}
    if id_ is not None:  # a result pairs to its call by this id
        block["id"] = id_
    return {"type": "assistant", "isSidechain": False, "message": {"role": "assistant", "content": [block]}}


def tool_result_msg(tool_use_id="tu_1", content="ok", is_error=False):
    block = {"type": "tool_result", "tool_use_id": tool_use_id, "content": content}
    if is_error:
        block["is_error"] = True
    return {"type": "user", "isSidechain": False, "message": {"role": "user", "content": [block]}}


def assistant_text(text):
    return {"type": "assistant", "isSidechain": False,
            "message": {"role": "assistant", "content": [{"type": "text", "text": text}]}}


def background_agent_launch(spawn, n=0):
    """A background spawn's launch: its Agent tool_use with run_in_background, then the async-launch result
    that names the agent. Its completion, when it has one, arrives later as a notice (background_agent_done).
    A launch with no notice after it is still running. The shape is the one hooks/stall_watch.py reads:
    isAsync, status async_launched, agentId."""
    cid = "toolu_bg%d" % n
    aid = "a%016x" % (0x51a7e0000 + n)
    use = {"type": "assistant", "isSidechain": False, "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": cid, "name": "Agent", "input": dict(spawn, run_in_background=True)}]}}
    result = {"type": "user", "isSidechain": False, "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": cid,
         "content": "Async agent launched successfully. agentId: %s." % aid}]},
        "toolUseResult": {"isAsync": True, "status": "async_launched", "agentId": aid}}
    return [use, result]


def background_agent_done(n, status="completed", summary=None):
    """The completion notice of background spawn n: a queued_command attachment whose prompt is a task
    notification. Its tool-use-id is the spawn's own id, and its status is terminal. `summary` is the notice's own
    summary text; unset, it is the status's default, so a case that names none reads the same notice as before."""
    cid = "toolu_bg%d" % n
    aid = "a%016x" % (0x51a7e0000 + n)
    if summary is None:
        summary = 'Agent "review" %s' % status
    prompt = ("<task-notification>\n<task-id>%s</task-id>\n<tool-use-id>%s</tool-use-id>\n"
              "<status>%s</status>\n<summary>%s</summary>\n</task-notification>"
              % (aid, cid, status, summary))
    return {"type": "attachment", "isSidechain": False,
            "attachment": {"type": "queued_command", "prompt": prompt}}


def background_agent_resume(launch):
    """A SendMessage that resumes the background agent that `launch` (background_agent_launch) started, and its result,
    whose toolUseResult names that agent as resumedAgentId: the shape hooks/stall_watch.py reads. It is written here,
    not imported from resume_records in hooks/test_stall_watch_stop.py, because importing that suite runs its module
    setup (an atexit run-folder removal and a clock read)."""
    aid = launch[1]["toolUseResult"]["agentId"]
    cid = "toolu_resume_" + aid[-6:]
    use = {"type": "assistant", "isSidechain": False, "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": cid, "name": "SendMessage",
         "input": {"to": aid, "summary": "Continue the review", "message": "Continue and report again."}}]}}
    body = {"success": True, "message": "Resuming agent %s" % aid[:7], "resumedAgentId": aid}
    result = {"type": "user", "isSidechain": False, "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": cid, "content": json.dumps(body)}]}, "toolUseResult": body}
    return [use, result]


def keyed_spawn(spawn, n=0):
    """A finished foreground spawn that carries its tool_use id, answered by a real result."""
    use = tool_use_msg("Agent", spawn)
    use["message"]["content"][0]["id"] = "toolu_fg%d" % n
    return [use, tool_result_msg("toolu_fg%d" % n)]


def file_pin(role, folder=os.path.join(HERE, "..", "agents")):
    """The model: key of <folder>/<role>.md's frontmatter, read from the file the way the guard reads it."""
    with open(os.path.join(folder, role + ".md"), encoding="utf-8") as f:
        front = f.read().split("---")[1].splitlines()
    for line in front:
        key, _, value = line.partition(":")
        if key.strip() == "model":
            return value.strip()
    return ""


def other_family(pin):
    """A model family other than `pin`, from the one list the guard reads (report_guard.MODEL_FAMILIES)."""
    return next(f for f in RG.MODEL_FAMILIES if f != pin)


def compact_boundary():
    """The system record Claude Code writes when a compaction finishes. Its token fields are as the
    hook-inputs-carry-token-counts decision measured them, top level; their nesting is unmeasured."""
    return {"type": "system", "subtype": "compact_boundary", "isSidechain": False,
            "preTokens": 37179, "postTokens": 6250, "cumulativeDroppedTokens": 30929}


def compact_summary():
    """The user record Claude Code writes after a boundary. Its string content makes is_last_human read
    it as a human message."""
    return {"type": "user", "isSidechain": False, "isCompactSummary": True,
            "message": {"role": "user", "content": "This session is being continued from a previous conversation."}}


def data_flow_records():
    """The data-flow-records record the session writes for its tool-event snapshot. Its keys are a real record's, with
    the ids and names fixed. It is no system and no isMeta record, so a reader that skips only those reads it as text."""
    return {"type": "data-flow-records", "v": 1, "sessionId": "fixture-session",
            "records": [{"tool_name": "ModLoaded", "event_id": "event_fixture"}], "snapshot": True}


def environment_attachment():
    """The environment attachment the session writes for its working folder. Its keys are a real record's, with the
    paths fixed. It is no system and no isMeta record."""
    return {"type": "attachment", "isSidechain": False, "parentUuid": "fixture-parent",
            "attachment": {"type": "environment", "snapshot": {"workingDirectory": "/fixture/work",
                                                               "isWorktree": False, "isGitRepo": False,
                                                               "platform": "darwin"}}}


def queue_operation():
    """The queue-operation record the harness writes when it enqueues a message. Its keys are a real record's, with the
    text fixed. It is no system and no isMeta record."""
    return {"type": "queue-operation", "operation": "enqueue", "timestamp": "2026-01-01T00:00:00.000Z",
            "sessionId": "fixture-session", "content": "fixture queued text"}


def write_transcript(records, tmpdir, name="transcript.jsonl"):
    path = os.path.join(tmpdir, name)
    with open(path, "w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec) + "\n")
    return path


# A guard run with the modules named in `block` set to None in sys.modules, so `import <name>` raises
# ImportError in that process. The guard's folder leads sys.path, as it does when run as a script.
BLOCK_IMPORTS_CODE = (
    "import json, os, runpy, sys\n"
    "sys.path.insert(0, os.path.dirname(sys.argv[1]))\n"
    "for name in json.loads(sys.argv[2]):\n"
    "    sys.modules[name] = None\n"
    "sys.argv = sys.argv[1:2]\n"
    "runpy.run_path(sys.argv[0], run_name='__main__')\n"
)


# The same run with subprocess.Popen refused, so a process start inside the hook fails the run instead of
# passing silently. The cost case reads it (refuse_process).
NO_PROCESS_CODE = (
    "import os, runpy, subprocess, sys\n"
    "sys.path.insert(0, os.path.dirname(sys.argv[1]))\n"
    "def _refuse(*args, **kwargs):\n"
    "    raise RuntimeError('the hook tried to start a process: %r' % (args,))\n"
    "subprocess.Popen = _refuse\n"
    "sys.argv = sys.argv[1:2]\n"
    "runpy.run_path(sys.argv[0], run_name='__main__')\n"
)


LANE_BRANCH = "lane/report-case"  # a branch the report guard reads as a lane's


def checkout_on(root, branch=LANE_BRANCH):
    """Make `root` a git checkout whose HEAD names `branch`. No commit is made: the lane read asks only for the name."""
    for argv in (["git", "init", "-q", root], ["git", "-C", root, "symbolic-ref", "HEAD", "refs/heads/" + branch]):
        subprocess.run(argv, check=True, capture_output=True)
    return root


def empty_cwd():
    """The working folder of a guard child: an empty folder of this run, with no .git in it or above it. A hook that
    names no cwd then stands in no repo, so no case reads, or pays for, the records of this checkout."""
    path = os.path.join(RUN_FOLDER, "empty-cwd")
    os.makedirs(path, exist_ok=True)
    return path


def run_guard(guard, hook, raw_stdin=None, env=None, block=(), refuse_process=False):
    stdin_text = raw_stdin if raw_stdin is not None else json.dumps(hook)
    argv = [sys.executable, guard]
    if block:
        argv = [sys.executable, "-c", BLOCK_IMPORTS_CODE, guard, json.dumps(list(block))]
    if refuse_process:
        argv = [sys.executable, "-c", NO_PROCESS_CODE, guard]
    run = subprocess.run(
        argv,
        input=stdin_text,
        capture_output=True,
        text=True,
        timeout=15,
        env=env,
        cwd=empty_cwd(),
    )
    return run


# A hook that has nothing to do for its input must not pay to import the modules that do the
# work: the shell parser (guard), the model caller (decision_watch) and the linter (ste_lint).
# This runs a hook file as __main__ in a fresh process, then reports which of them that process
# imported. The hook's own output comes first, and the PROBE line last.
GUARD_FAMILY = ("guard", "decision_watch", "ste_lint")
IMPORT_PROBE = (
    "import json, os, runpy, sys\n"
    "sys.path.insert(0, os.path.dirname(sys.argv[1]))\n"
    "try:\n"
    "    runpy.run_path(sys.argv[1], run_name='__main__')\n"
    "except SystemExit:\n"
    "    pass\n"
    "print('PROBE ' + json.dumps([m for m in %r if m in sys.modules]))\n" % (GUARD_FAMILY,)
)


def run_import_probe(script, hook):
    """Return (the hook's stdout, the GUARD_FAMILY modules its process imported)."""
    run = subprocess.run([sys.executable, "-c", IMPORT_PROBE, script], input=json.dumps(hook),
                         capture_output=True, text=True, timeout=15)
    out, mark, tail = run.stdout.rpartition("PROBE ")
    if not mark:
        raise AssertionError("the probe did not finish: %s" % run.stderr[-300:])
    return out, json.loads(tail)


# The config report is a section of hooks/decision_watch.py.
# This runs just that section, in a fresh process like the hook, so a case never reaches the git
# status and model judgment `decision_watch.run` makes. It prints what `main` would print for it.
CONFIG_REPORT_CODE = (
    "import json, sys; sys.path.insert(0, %r); import decision_watch; "
    "message = decision_watch.config_report(json.load(sys.stdin)); "
    "print(json.dumps({'systemMessage': message}) if message else '')" % HOOKS
)


def run_config_report(hook, env=None):
    return subprocess.run([sys.executable, "-c", CONFIG_REPORT_CODE], input=json.dumps(hook),
                          capture_output=True, text=True, timeout=15, env=env)


# The one home of the landing-turn drive: one human message, one Bash call (a git write unless the
# caller names another command), then the reply, run through main() as the Stop hook.
def landed_run(folder, reply, command="git commit -m x", cwd=None, extra=()):
    records = [human("do the task"), tool_use_msg("Bash", {"command": command}), tool_result_msg(),
               *extra, assistant_text(reply)]
    path = write_transcript(records, folder)
    hook = {"hook_event_name": "Stop", "transcript_path": path, "stop_hook_active": False}
    if cwd is not None:  # the repo the hook reads its waiting page from (the Pick guard)
        hook["cwd"] = cwd
    return run_guard(REPORT_GUARD, hook)


class ReportGuardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def hook_for(self, path, stop_hook_active=False):
        return {
            "hook_event_name": "Stop",
            "transcript_path": path,
            "stop_hook_active": stop_hook_active,
        }

    def test_01_landed_git_commit_good_report_passes(self):
        rows = [
            # Catches: a landed turn with a good report is blocked.
            GOOD_REPORT,
            # Catches: a colon inside a bold label is read as a bad label.
            "> **Done:** BUILT abc123\n> **Next:** ship it",
        ]
        for text in rows:
            with self.subTest(text=text), tempfile.TemporaryDirectory() as tmp:
                records = [
                    human("do the task"),
                    tool_use_msg("Bash", {"command": "git commit -m x"}),
                    tool_result_msg(),
                    assistant_text(text),
                ]
                path = write_transcript(records, tmp)
                run = run_guard(REPORT_GUARD, self.hook_for(path))
                self.assertEqual(run.returncode, 0)
                self.assertEqual(run.stdout.strip(), "")

    def test_03_landed_code_fence_in_blockquote_blocks(self):
        records = [
            human("do the task"),
            tool_use_msg("Bash", {"command": "git commit -m x"}),
            tool_result_msg(),
            assistant_text("> **Done** BUILT\n> ```\n> code\n> ```"),
        ]
        path = write_transcript(records, self.tmp.name)
        run = run_guard(REPORT_GUARD, self.hook_for(path))
        out = json.loads(run.stdout)
        self.assertEqual(out.get("decision"), "block")

    def test_04_landed_labels_out_of_order_blocks(self):
        rows = [
            # Catches: labels out of order in a landing turn pass as a report.
            "> **Done** BUILT\n> **Next** ship\n> **Deviations** none",
            # Catches: the same order check misses colon labels.
            "> **Done:** BUILT\n> **Next:** ship\n> **Deviations:** none",
            # Catches: the retired label "Decided by the advisor" (questions-go-to-owner) still passes.
            "> **Done** BUILT abc123\n> **Deviations** none\n> **Decided by the advisor** test names\n> **Next** ship",
        ]
        for text in rows:
            with self.subTest(text=text), tempfile.TemporaryDirectory() as tmp:
                records = [
                    human("do the task"),
                    tool_use_msg("Bash", {"command": "git commit -m x"}),
                    tool_result_msg(),
                    assistant_text(text),
                ]
                path = write_transcript(records, tmp)
                run = run_guard(REPORT_GUARD, self.hook_for(path))
                out = json.loads(run.stdout)
                self.assertEqual(out.get("decision"), "block")

    def test_05_landed_unknown_label_first_blocks(self):
        rows = [
            # Catches: an unknown label first in a landing turn passes as a report.
            "> **Summary** something",
            # Catches: the same check misses an unknown colon label.
            "> **Summary:** something",
        ]
        for text in rows:
            with self.subTest(text=text), tempfile.TemporaryDirectory() as tmp:
                records = [
                    human("do the task"),
                    tool_use_msg("Bash", {"command": "git commit -m x"}),
                    tool_result_msg(),
                    assistant_text(text),
                ]
                path = write_transcript(records, tmp)
                run = run_guard(REPORT_GUARD, self.hook_for(path))
                out = json.loads(run.stdout)
                self.assertEqual(out.get("decision"), "block")

    def test_07_nothing_landed_prose_reply_passes(self):
        records = [
            human("look around"),
            tool_use_msg("Bash", {"command": "ls"}),
            tool_result_msg(),
            assistant_text("Here is what I found, no report needed."),
        ]
        path = write_transcript(records, self.tmp.name)
        run = run_guard(REPORT_GUARD, self.hook_for(path))
        self.assertEqual(run.returncode, 0)
        self.assertEqual(run.stdout.strip(), "")

    def test_08_landed_but_stop_hook_active_passes(self):
        records = [
            human("do the task"),
            tool_use_msg("Bash", {"command": "git commit -m x"}),
            tool_result_msg(),
            assistant_text("Done BUILT abc123"),
        ]
        path = write_transcript(records, self.tmp.name)
        run = run_guard(REPORT_GUARD, self.hook_for(path, stop_hook_active=True))
        self.assertEqual(run.returncode, 0)
        self.assertEqual(run.stdout.strip(), "")

    def test_10_garbage_stdin_no_output(self):
        rows = [
            # Catches: unparseable stdin crashes the guard.
            "not json",
            # Catches: valid JSON that is not an object crashes the guard.
            "[1,2,3]",
        ]
        for raw in rows:
            with self.subTest(raw=raw):
                run = run_guard(REPORT_GUARD, None, raw_stdin=raw)
                self.assertEqual(run.returncode, 0)
                self.assertEqual(run.stdout.strip(), "")

    def test_22_git_merge_no_edit_blocks(self):
        records = [
            human("merge the branch"),
            tool_use_msg("Bash", {"command": "git merge --no-edit feature"}),
            tool_result_msg(),
            assistant_text("Merged feature in."),
        ]
        path = write_transcript(records, self.tmp.name)
        run = run_guard(REPORT_GUARD, self.hook_for(path))
        self.assertEqual(run.returncode, 0)
        out = json.loads(run.stdout)
        self.assertEqual(out.get("decision"), "block")

    def test_14_stray_non_object_transcript_line_skipped_still_blocks(self):
        path = os.path.join(self.tmp.name, "transcript.jsonl")
        lines = [
            json.dumps(human("do the task")),
            "5",
            json.dumps(tool_use_msg("Bash", {"command": "git commit -m x"})),
            json.dumps(tool_result_msg()),
            json.dumps(assistant_text("Done BUILT abc123")),
        ]
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        run = run_guard(REPORT_GUARD, self.hook_for(path))
        self.assertEqual(run.returncode, 0)
        out = json.loads(run.stdout)
        self.assertEqual(out.get("decision"), "block")

    def test_52_prose_above_report_after_a_question_passes(self):
        rows = [
            # Catches: prose above a good report after a question blocks it.
            ("why does it only fire sometimes?",
             "The guard fires on a landing turn only.\n\n" + GOOD_REPORT),
            # Catches: prose above a good report with no question blocks it.
            ("do the task", "Here is some prose.\n\n" + GOOD_REPORT),
        ]
        for prompt, text in rows:
            with self.subTest(prompt=prompt), tempfile.TemporaryDirectory() as tmp:
                records = [
                    human(prompt),
                    tool_use_msg("Bash", {"command": "git commit -m x"}),
                    tool_result_msg(),
                    assistant_text(text),
                ]
                path = write_transcript(records, tmp)
                run = run_guard(REPORT_GUARD, self.hook_for(path))
                self.assertEqual(run.returncode, 0)
                self.assertEqual(run.stdout.strip(), "")

    def test_58_quoted_git_commit_in_probe_list_passes(self):
        # A read-only Bash call quoting a probe list, 'git commit -q -m x' 'git push --quiet',
        # landed nothing, so the guard must not demand a report. The words sit inside single
        # quotes, never run as a command.
        rows = [
            # Catches: a quoted probe list is read as a landing command.
            (
                "check the guard against a probe list",
                "grep -n \"'git commit -q -m x' 'git push --quiet'\" hooks/guard.py",
                "Found the probe list in the test fixtures, no report needed.",
            ),
            # Catches: git merge-base is read as a landing command.
            (
                "check ancestry",
                "git merge-base --is-ancestor a b",
                "a is an ancestor of b, no report needed.",
            ),
            # Catches: a quoted git -C commit inside echo is read as a landing command.
            (
                "show the reproduction command",
                "echo 'git -C /path commit'",
                "That command is only printed, no report needed.",
            ),
        ]
        for prompt, command, text in rows:
            with self.subTest(command=command), tempfile.TemporaryDirectory() as tmp:
                records = [
                    human(prompt),
                    tool_use_msg("Bash", {"command": command}),
                    tool_result_msg(),
                    assistant_text(text),
                ]
                path = write_transcript(records, tmp)
                run = run_guard(REPORT_GUARD, self.hook_for(path))
                self.assertEqual(run.returncode, 0)
                self.assertEqual(run.stdout.strip(), "")

    def test_59_heredoc_body_naming_git_merge_passes(self):
        records = [
            human("write a note about merging"),
            tool_use_msg("Bash", {
                "command": "cat <<'EOF' > notes.txt\nremember to git merge later\nEOF",
            }),
            tool_result_msg(),
            assistant_text("Wrote the note, no report needed."),
        ]
        path = write_transcript(records, self.tmp.name)
        run = run_guard(REPORT_GUARD, self.hook_for(path))
        self.assertEqual(run.returncode, 0)
        self.assertEqual(run.stdout.strip(), "")

    def test_60_real_git_commit_blocks(self):
        rows = [
            # Catches: a real git commit with no report is not blocked.
            "Committed.",
            # Catches: a report line with no blockquote is not blocked.
            "Done BUILT abc123",
        ]
        for text in rows:
            with self.subTest(text=text), tempfile.TemporaryDirectory() as tmp:
                records = [
                    human("land the fix"),
                    tool_use_msg("Bash", {"command": "git commit -m x"}),
                    tool_result_msg(),
                    assistant_text(text),
                ]
                path = write_transcript(records, tmp)
                run = run_guard(REPORT_GUARD, self.hook_for(path))
                self.assertEqual(run.returncode, 0)
                out = json.loads(run.stdout)
                self.assertEqual(out.get("decision"), "block")

    def test_61_sudo_git_push_blocks(self):
        records = [
            human("push the branch"),
            tool_use_msg("Bash", {"command": "sudo git push"}),
            tool_result_msg(),
            assistant_text("Pushed."),
        ]
        path = write_transcript(records, self.tmp.name)
        run = run_guard(REPORT_GUARD, self.hook_for(path))
        out = json.loads(run.stdout)
        self.assertEqual(out.get("decision"), "block")

    def test_62_git_commit_in_an_earlier_turn_passes(self):
        # Pin: already correct before this fix. A landing in an earlier turn must not
        # demand a report on a later turn that did nothing itself.
        rows = [
            # Catches: a landing in an earlier turn blocks a later turn that only reads.
            [
                human("land it"),
                tool_use_msg("Bash", {"command": "git commit -m first"}),
                tool_result_msg("tu_1"),
                human("what does the log show now"),
                tool_use_msg("Bash", {"command": "git log -1"}),
                tool_result_msg("tu_2"),
                assistant_text("The last commit is `first`, no report needed."),
            ],
            # Catches: a landing before the last human message blocks the later turn.
            [
                human("start"),
                tool_use_msg("Bash", {"command": "git commit -m first"}),
                tool_result_msg("tu_1"),
                human("do more"),
                tool_use_msg("Bash", {"command": "ls"}),
                tool_result_msg("tu_2"),
                assistant_text("no report here"),
            ],
        ]
        for i, records in enumerate(rows):
            with self.subTest(row=i), tempfile.TemporaryDirectory() as tmp:
                path = write_transcript(records, tmp)
                run = run_guard(REPORT_GUARD, self.hook_for(path))
                self.assertEqual(run.returncode, 0)
                self.assertEqual(run.stdout.strip(), "")

    def test_63_git_dash_c_commit_blocks(self):
        # Regression: `-C <dir>` is a pre-subcommand option that takes a value. A predicate
        # that requires the subcommand to be `git`'s own literal next token misses this and
        # lets a real landing through unreported, a false negative worse than the false
        # positive this fix set out to remove.
        records = [
            human("commit from another checkout"),
            tool_use_msg("Bash", {"command": "git -C /some/path commit -m x"}),
            tool_result_msg(),
            assistant_text("Committed."),
        ]
        path = write_transcript(records, self.tmp.name)
        run = run_guard(REPORT_GUARD, self.hook_for(path))
        out = json.loads(run.stdout)
        self.assertEqual(out.get("decision"), "block")

    def test_64_git_dash_c_push_blocks(self):
        records = [
            human("push from another checkout"),
            tool_use_msg("Bash", {"command": "git -C /some/path push"}),
            tool_result_msg(),
            assistant_text("Pushed."),
        ]
        path = write_transcript(records, self.tmp.name)
        run = run_guard(REPORT_GUARD, self.hook_for(path))
        out = json.loads(run.stdout)
        self.assertEqual(out.get("decision"), "block")

    def test_65_git_dash_dash_git_dir_commit_blocks(self):
        records = [
            human("commit against an explicit git dir"),
            tool_use_msg("Bash", {"command": "git --git-dir=/x/.git commit -m y"}),
            tool_result_msg(),
            assistant_text("Committed."),
        ]
        path = write_transcript(records, self.tmp.name)
        run = run_guard(REPORT_GUARD, self.hook_for(path))
        out = json.loads(run.stdout)
        self.assertEqual(out.get("decision"), "block")

    def test_54_prose_below_report_after_a_question_blocks(self):
        records = [
            human("why does it only fire sometimes?"),
            tool_use_msg("Bash", {"command": "git commit -m x"}),
            tool_result_msg(),
            assistant_text(GOOD_REPORT + "\n\nOne more thought."),
        ]
        path = write_transcript(records, self.tmp.name)
        run = run_guard(REPORT_GUARD, self.hook_for(path))
        out = json.loads(run.stdout)
        self.assertEqual(out.get("decision"), "block")

    def test_67_every_github_landing_tool_with_no_report_blocks(self):
        # Pinned by hand, not read from report_guard.LANDING_TOOLS: an emptied set must fail here.
        # Catches: a GitHub landing tool with no report is not blocked.
        for tool in ("mcp__github__merge_pull_request", "mcp__github__create_pull_request",
                     "mcp__github__push_files", "mcp__github__create_or_update_file"):
            with self.subTest(tool=tool), tempfile.TemporaryDirectory() as tmp:
                records = [
                    human("land it"),
                    tool_use_msg(tool, {"title": "x"}),
                    tool_result_msg(),
                    assistant_text("Landed it."),
                ]
                path = write_transcript(records, tmp)
                run = run_guard(REPORT_GUARD, self.hook_for(path))
                self.assertEqual(run.returncode, 0)
                self.assertEqual(json.loads(run.stdout).get("decision"), "block")
        # Catches: a GitHub landing with a good report is blocked.
        with self.subTest(tool="good report"), tempfile.TemporaryDirectory() as tmp:
            records = [
                human("open a PR"),
                tool_use_msg("mcp__github__create_pull_request", {"title": "x"}),
                tool_result_msg(),
                assistant_text(GOOD_REPORT),
            ]
            path = write_transcript(records, tmp)
            run = run_guard(REPORT_GUARD, self.hook_for(path))
            self.assertEqual(run.returncode, 0)
            self.assertEqual(run.stdout.strip(), "")

    def test_68_first_label_not_done_blocks(self):
        records = [
            human("do the task"),
            tool_use_msg("Bash", {"command": "git commit -m x"}),
            tool_result_msg(),
            assistant_text("> **Deviations** none\n> **Next** ship it"),
        ]
        path = write_transcript(records, self.tmp.name)
        run = run_guard(REPORT_GUARD, self.hook_for(path))
        self.assertEqual(json.loads(run.stdout).get("decision"), "block")

    def test_69_event_other_than_stop_never_blocks(self):
        records = [
            human("do the task"),
            tool_use_msg("Bash", {"command": "git commit -m x"}),
            tool_result_msg(),
            assistant_text("Done BUILT abc123"),
        ]
        path = write_transcript(records, self.tmp.name)
        for event in ("SubagentStop", "PreToolUse", "SessionEnd"):
            hook = self.hook_for(path)
            hook["hook_event_name"] = event
            run = run_guard(REPORT_GUARD, hook)
            self.assertEqual(run.returncode, 0, event)
            self.assertEqual(run.stdout.strip(), "", event)

    def test_70_ignored_input_imports_no_guard_family_module(self):
        idle = write_transcript([human("look"), tool_use_msg("Read", {"file_path": "x"}),
                                 tool_result_msg(), assistant_text("done")], self.tmp.name)
        rows = [
            # Catches: a hook registered on another event imports the shell parser and the linter.
            ("event other than Stop", {"hook_event_name": "PreToolUse", "transcript_path": idle}),
            # Catches: a rewrite turn, which the guard never judges, imports them.
            ("stop_hook_active", {"hook_event_name": "Stop", "transcript_path": idle,
                                  "stop_hook_active": True}),
            # Catches: a Stop with no transcript to read imports them.
            ("no transcript", {"hook_event_name": "Stop"}),
            # Catches: an idle turn with no shell tool use imports a shell parser it never calls.
            ("idle turn", {"hook_event_name": "Stop", "transcript_path": idle}),
        ]
        for label, hook in rows:
            with self.subTest(label):
                out, imported = run_import_probe(REPORT_GUARD, hook)
                self.assertEqual(out.strip(), "", "the input was not ignored")
                self.assertEqual(imported, [], "imported before it had work to do")

    def test_71_commit_then_peer_reply_then_stop_with_no_report_blocks(self):
        # Catches: a peer reply that lands mid-turn is read as the owner's last message, so the
        # commit before it falls outside the turn and the missing report goes unflagged.
        records = [
            human("do the task"),
            tool_use_msg("Bash", {"command": "git commit -m x"}),
            tool_result_msg(),
            peer_msg("Answer: yes, rename it."),
            assistant_text("Renamed it and committed."),
        ]
        path = write_transcript(records, self.tmp.name)
        run = run_guard(REPORT_GUARD, self.hook_for(path))
        self.assertNotEqual(run.stdout.strip(), "", "the guard stayed silent on a landed turn")
        self.assertEqual(json.loads(run.stdout).get("decision"), "block")

    def test_72_commit_then_peer_reply_then_stop_with_good_report_passes(self):
        # Catches: counting the commit once the peer reply is skipped also blocks a good report.
        records = [
            human("do the task"),
            tool_use_msg("Bash", {"command": "git commit -m x"}),
            tool_result_msg(),
            peer_msg("Answer: yes, rename it."),
            assistant_text(GOOD_REPORT),
        ]
        path = write_transcript(records, self.tmp.name)
        run = run_guard(REPORT_GUARD, self.hook_for(path))
        self.assertEqual(run.returncode, 0)
        self.assertEqual(run.stdout.strip(), "")

    def test_73_peer_reply_does_not_move_the_turn_start_in_either_direction(self):
        rows = [
            # Pin: a peer record before the commit never hides the commit.
            ("peer before commit", [human("go"), peer_msg("Answer: ok."),
                                    tool_use_msg("Bash", {"command": "git commit -m x"}),
                                    tool_result_msg(), assistant_text("done")], "block"),
            # Pin: a commit from an earlier turn never counts because a peer
            # reply came after the new human message.
            ("earlier turn commit", [human("land it"), tool_use_msg("Bash", {"command": "git commit -m a"}),
                                     tool_result_msg(), human("what is the log"),
                                     peer_msg("Answer: ok."), tool_use_msg("Bash", {"command": "git log -1"}),
                                     tool_result_msg(), assistant_text("no report needed")], "pass"),
        ]
        for label, records, want in rows:
            with self.subTest(label), tempfile.TemporaryDirectory() as tmp:
                path = write_transcript(records, tmp)
                run = run_guard(REPORT_GUARD, self.hook_for(path))
                self.assertEqual(run.returncode, 0)
                if want == "block":
                    self.assertNotEqual(run.stdout.strip(), "", "the guard stayed silent on a landed turn")
                    self.assertEqual(json.loads(run.stdout).get("decision"), "block")
                else:
                    self.assertEqual(run.stdout.strip(), "")


class DoneFormatAndCiteTests(unittest.TestCase):
    """reports-done-format and speak-cite-id-plus-gloss, both in report_guard.py's Stop hook."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def verdict(self, reply):
        run = landed_run(self.tmp.name, reply)
        self.assertEqual(run.returncode, 0)
        return json.loads(run.stdout) if run.stdout.strip() else None

    def assert_blocked(self, reply, needle):
        out = self.verdict(reply)
        self.assertIsNotNone(out, reply)
        self.assertEqual(out.get("decision"), "block")
        self.assertIn(needle, out["reason"])

    def assert_allowed(self, reply):
        self.assertIsNone(self.verdict(reply), reply)

    # reports-done-format
    def test_df_red_done_without_kind_blocks(self):
        self.assert_blocked("> **Done** fixed it in abc123\n> **Next** none", "BUILT, RECORDED or OTHER")

    def test_df_red_done_without_ref_blocks(self):
        self.assert_blocked("> **Done** BUILT the guard\n> **Next** none", "BUILT, RECORDED or OTHER")

    def test_df_red_one_bullet_lacks_ref_blocks(self):
        rows = [
            # Catches: a RECORDED bullet with no ref passes.
            ("> **Done**\n> - BUILT guard, PR #5\n> - RECORDED the ruling\n> **Next** none",
             "RECORDED the ruling"),
            # Catches: a bullet with no kind word passes.
            ("> **Done**\n> - swept the stale branches\n> **Next** none", "swept the stale"),
            # Catches: a top bullet after sub-bullets is not checked.
            ("> **Done**\n> - BUILT guard, PR #5\n>   - detail\n> - RECORDED ruling\n> **Next** none",
             "RECORDED ruling"),
            # Catches: a lead-in line with a kind word hides a bullet with no ref.
            ("> **Done** BUILT it:\n> - BUILT guard, PR #5\n> **Next** none", "BUILT it"),
        ]
        for reply, needle in rows:
            with self.subTest(reply=reply):
                self.assert_blocked(reply, needle)

    def test_df_allowed_other_needs_no_ref(self):
        self.assert_allowed("> **Done**\n> - BUILT guard, PR #5\n> - OTHER swept the stale branches\n> **Next** none")

    def test_df_allowed_inline_with_pr(self):
        self.assert_allowed("> **Done** BUILT the guard, PR #226\n> **Next** none")

    def test_df_allowed_bullets_with_sha_and_pr_url(self):
        self.assert_allowed(
            "> **Done**\n> - BUILT guard, abc1234\n"
            "> - RECORDED ruling, https://github.com/o/r/pull/12\n> **Next** none")

    def test_df_false_alarm_ref_on_wrapped_line_passes(self):
        self.assert_allowed("> **Done**\n> - BUILT the guard and\n>   its tests, commit abc1234\n> **Next** none")

    def test_df_false_alarm_deviations_text_not_read_as_done(self):
        self.assert_allowed("> **Done** BUILT guard, PR #226\n> **Deviations** none of the kind words here")

    # speak-cite-id-plus-gloss
    def test_cite_red_bare_d_id_blocks(self):
        rows = [
            # Catches: a bare D-id in prose after "Per" passes.
            ("Per D12 this is fine.\n\n> **Done** BUILT guard, PR #226\n> **Next** none", "'D12'"),
            # Catches: a bare D-id inside the report body passes.
            ("> **Done** BUILT guard, PR #226\n> **Next** follow D258 next", "'D258'"),
            # Catches: a gloss-like phrase after a bare D-id hides the id.
            ("Per D12 and more.\n\n> **Done** BUILT guard, PR #226\n> **Next** none", "'D12'"),
        ]
        for reply, needle in rows:
            with self.subTest(reply=reply):
                self.assert_blocked(reply, needle)

    def test_cite_red_bare_decision_number_blocks(self):
        self.assert_blocked("See decision 136.\n\n> **Done** BUILT guard, PR #226\n> **Next** none", "decision 136")

    def test_cite_allowed_id_plus_gloss(self):
        rows = [
            # Catches: false alarm on an id followed by its gloss.
            "Per D12, short titles for records, this holds.\n\n> **Done** BUILT guard, PR #226\n> **Next** none",
            # Catches: false alarm on a gloss in parentheses before the id.
            "Short titles for records (D12) hold.\n\n> **Done** BUILT guard, PR #226\n> **Next** none",
        ]
        for reply in rows:
            with self.subTest(reply=reply):
                self.assert_allowed(reply)

    def test_cite_false_alarm_pr_link_sha_and_version(self):
        self.assert_allowed(
            "Merged https://github.com/o/r/pull/218 and [D12](https://x/y), sha d1234567890abcdef, "
            "version v1.2.3, decision 1.2 notes, and PR #218.\n\n"
            "> **Done** BUILT guard, PR #218\n> **Next** none")

    def test_cite_false_alarm_code_span_and_path(self):
        self.assert_allowed(
            "The heading `## D012` is refused, see decisions/D258-slug.md.\n\n"
            "> **Done** BUILT guard, PR #226\n> **Next** none")

    def test_cite_false_alarm_not_a_report_turn(self):
        records = [human("what is D12?"), assistant_text("D12 is a record.")]
        path = write_transcript(records, self.tmp.name)
        hook = {"hook_event_name": "Stop", "transcript_path": path, "stop_hook_active": False}
        self.assertEqual(run_guard(REPORT_GUARD, hook).stdout.strip(), "")

    # review fixes
    def test_df_red_facade_is_not_a_sha(self):
        self.assert_blocked("> **Done** BUILT facade\n> **Next** none", "BUILT facade")

    def test_df_allowed_sub_bullets_are_details(self):
        self.assert_allowed(
            "> **Done**\n> - BUILT guard, PR #5\n>   - touched the parser\n>   - no ref here\n> **Next** none")

    def test_df_allowed_lead_in_text_with_bullets_is_not_an_item(self):
        self.assert_allowed("> **Done** two items:\n> - BUILT guard, PR #5\n> - OTHER swept, abc1234\n> **Next** none")

    def test_cite_allowed_more_gloss_shapes(self):
        for lead in ("D12 = short titles for records", "D12 -- short titles for records",
                     "D12 says short titles win", "Short titles ruling, D12"):
            self.assert_allowed("Per " + lead + " here.\n\n> **Done** BUILT guard, PR #226\n> **Next** none")

    def test_cite_false_alarm_cell_range_and_vitamin(self):
        self.assert_allowed("Sum A1:D12 and take vitamin D3 daily, or D12:F20.\n\n"
                            "> **Done** BUILT guard, PR #226\n> **Next** none")

    def test_cite_and_done_block_once_with_both_reasons(self):
        out = self.verdict("Per D12.\n\n> **Done** BUILT guard\n> **Next** none")
        self.assertIn("BUILT, RECORDED or OTHER", out["reason"])
        self.assertIn("'D12'", out["reason"])

    def test_df_cite_quiet_on_rewrite(self):
        records = [human("x"), tool_use_msg("Bash", {"command": "git commit -m x"}), tool_result_msg(),
                   assistant_text("Per D12.\n\n> **Done** BUILT guard\n> **Next** none")]
        path = write_transcript(records, self.tmp.name)
        hook = {"hook_event_name": "Stop", "transcript_path": path, "stop_hook_active": True}
        self.assertEqual(run_guard(REPORT_GUARD, hook).stdout.strip(), "")


class PlainFormTests(unittest.TestCase):
    """A bare id, a UTC time and a contradiction with no Input Needed question, in report_guard.py's Stop hook,
    for landed turns only (rules speak-cite-id-plus-gloss, style-time-central-24h, output-bring-decisions-as-question)."""

    DONE = "> **Done** BUILT guard, PR #226\n"
    SAMPLE = (
        "Refusal: a guard refused the rm-var run as frozen-path (guard.log 20:34:33 UTC). "
        "Contradiction: #2015's own rows contradict each other: s02747:941 (env -vC, want ask) against :943 "
        "(env -vC, want deny). The builder reports both and picks neither.")

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=RUN_FOLDER)
        self.addCleanup(self.tmp.cleanup)
        # A repo with no waiting page. The Pick guard reads the page from the hook's cwd, so a question case names
        # this repo, never the checkout the tests run in.
        self.bare = os.path.join(self.tmp.name, "bare")
        os.makedirs(os.path.join(self.bare, ".git"))

    def verdict(self, reply, cwd=None, extra=()):
        run = landed_run(self.tmp.name, reply, cwd=cwd, extra=extra)
        self.assertEqual(run.returncode, 0)
        return json.loads(run.stdout) if run.stdout.strip() else None

    def report(self, deviations, needed="none"):
        return (self.DONE + "> **Deviations** " + deviations + "\n> **Input Needed** " + needed
                + "\n> **Next** none")

    def assert_blocked(self, reply, *needles):
        out = self.verdict(reply)
        self.assertIsNotNone(out, "no block for: " + reply)
        self.assertEqual(out.get("decision"), "block")
        for needle in needles:
            self.assertIn(needle, out["reason"])

    def assert_allowed(self, reply, cwd=None):
        self.assertIsNone(self.verdict(reply, cwd), "a false block for: " + reply)

    def assert_no_block(self, reply, cwd=None, extra=()):
        # A systemMessage note is no block. Only a decision stops the reply.
        out = self.verdict(reply, cwd, extra) or {}
        self.assertNotIn("decision", out, "a block for: %s: %s" % (reply, out.get("reason")))

    def test_pf_red_sample_trips_all_three(self):
        self.assert_blocked(self.report(self.SAMPLE), "'#2015'", "style-time-central-24h",
                            "output-bring-decisions-as-question", "speak-cite-id-plus-gloss")

    def test_pf_red_bare_ids_block(self):
        rows = [
            ("Tracked as #2015 for now.", "'#2015'"),
            ("#2015's own rows disagree.", "'#2015'"),                       # "own rows" is no gloss
            ("See s02747:941 for the refusal.", "'s02747:941'"),
            ("Row s02747:941 (env -vC, want ask) is wrong.", "'s02747:941'"),  # a command is no gloss
            ("The rows contradict each other: s02747:941 differs.", "'s02747:941'"),
        ]
        for prose, needle in rows:
            with self.subTest(prose=prose):
                self.assert_blocked(prose + "\n\n" + self.DONE + "> **Next** none", needle)

    def test_pf_allowed_glossed_ids(self):
        rows = [
            "#2015, check-tail filter, is open.",
            "Row s02747:941, the env -vC refusal, is wrong.",
            "The check-tail filter (#2015) is open.",
            "Merged PR #2015 and pull request #2016.",
            "See tests/guard/s43500-lane-start-pass.py and `#2015` and sha d1234567.",
        ]
        for prose in rows:
            with self.subTest(prose=prose):
                self.assert_allowed(prose + "\n\n" + self.DONE + "> **Next** none")

    def test_pf_allowed_pr_ref_in_done_item(self):
        # reports-done-format makes the writer cite a PR as #N, so a Done item may hold a bare #N.
        self.assert_allowed("> **Done**\n> - BUILT the guard, #226\n> - OTHER swept branches, #227\n> **Next** none")

    def test_pf_red_hash_id_in_deviations_blocks_with_done_present(self):
        # The Done-item exemption must not leak to the Deviations item.
        self.assert_blocked(self.DONE + "> **Deviations** #2015 broke\n> **Next** none", "'#2015'")

    def test_pf_red_utc_time_blocks(self):
        rows = [
            ("The guard refused it at 20:34:33 UTC.", "20:34:33 UTC"),
            ("It ran at 20:34 UTC.", "20:34 UTC"),
            ("It ran at 20:34 GMT.", "20:34 GMT"),
            ("Logged 2026-11-17T20:34:33Z by the hook.", "20:34:33Z"),
            ("It ran at UTC 20:34.", "UTC 20:34"),
        ]
        for prose, needle in rows:
            with self.subTest(prose=prose):
                self.assert_blocked(prose + "\n\n" + self.DONE + "> **Next** none", needle, "style-time-central-24h")

    def test_pf_allowed_central_times_and_offsets(self):
        rows = [
            "It ran at 14:34 CST and again at 15:10 CDT.",
            "Local time: 2026-11-17 09:10 CST (UTC-06:00).",      # an offset is no time
            "The log line `20:34:33 UTC` shows it.",
            "```\n20:34:33 UTC refused\n```",
            "Never show UTC to the owner.",
        ]
        for prose in rows:
            with self.subTest(prose=prose):
                self.assert_allowed(prose + "\n\n" + self.DONE + "> **Next** none")

    def test_pf_red_contradiction_without_question_blocks(self):
        rows = [
            "Contradiction: the two rows disagree.",
            "The builder reports both rows and picks neither.",
            "The builder picked neither row.",
        ]
        for deviations in rows:
            with self.subTest(deviations=deviations):
                self.assert_blocked(self.report(deviations), "output-bring-decisions-as-question")

    def test_pf_allowed_contradiction_with_a_question(self):
        # A contradiction with an Input Needed question passes with no block at all. The run names a repo with no
        # waiting page, so the Pick guard can only note the question, never block it. The pick cites a finished refuter
        # run (rule consult-before-ask), so the consult rule passes it too.
        rows = [
            "Which row stands, the ask or the deny?",
            "Pick one:\n" + "".join("> %s\n" % line for line in CITED_FORM_LINES) +
            "> A: ask (my pick)\n> B: deny\n> Departs from: main keeps both rows as written — the owner "
            "picks which one stands",
        ]
        for needed in rows:
            with self.subTest(needed=needed):
                self.assert_no_block(self.report("Contradiction: the two rows disagree.", needed), self.bare,
                                     extra=refuter_run_records())

    def test_pf_allowed_no_contradiction_words(self):
        self.assert_allowed(self.report("none"))
        # The word outside Deviations is no claim.
        self.assert_allowed("Contradiction: noted in prose above.\n\n" + self.report("none"))

    def test_pf_allowed_contradiction_none_found(self):
        # A Deviations line that says there is no contradiction claims none, so Input Needed owes no question.
        rows = [
            "Contradiction: none found.",
            "No contradiction: rows agree.",
        ]
        for deviations in rows:
            with self.subTest(deviations=deviations):
                self.assert_allowed(self.report(deviations))

    def test_pf_red_bare_id_forms_block(self):
        # PR#N and lane#N are ids with no gloss, and so is a #N with a hyphen after it. "Rows in #N" blocks too:
        # "in" passes only for a built-in ref. "needs review" after the id says nothing about it.
        rows = [
            "PR#2015 is open.",
            "lane#2015 is open.",
            "#2015-check-tail filter is open.",
            "Rows in #2015 disagree.",
            "Blocked on #2015, needs review.",
        ]
        for prose in rows:
            with self.subTest(prose=prose):
                self.assert_blocked(prose + "\n\n" + self.DONE + "> **Next** none", "2015", "speak-cite-id-plus-gloss")

    def test_pf_red_utc_forms_block(self):
        rows = ["Logged 20:34 Z.", "It ran at 20:34 utc."]
        for prose in rows:
            with self.subTest(prose=prose):
                self.assert_blocked(prose + "\n\n" + self.DONE + "> **Next** none", "20:34", "style-time-central-24h")

    def test_pf_red_contradiction_forms_block(self):
        rows = [
            "Contradiction - the two rows disagree.",
            "Contradiction — the two rows disagree.",
            "The builder chose neither row.",
            "Choose neither row.",
        ]
        for deviations in rows:
            with self.subTest(deviations=deviations):
                self.assert_blocked(self.report(deviations), "output-bring-decisions-as-question")

    def test_pf_allowed_pr_ref_lists_and_labels(self):
        # A #N after PR or PRs, or in a list of PR numbers, names a PR. A colon after PR is no break in that.
        rows = [
            "Merged PRs #2015, #2016.",
            "Merged PR #2015 and #2016.",
            "PR: #2015 merged.",
        ]
        for prose in rows:
            with self.subTest(prose=prose):
                self.assert_allowed(prose + "\n\n" + self.DONE + "> **Next** none")

    def test_pf_allowed_resolved_contradiction(self):
        # A contradiction whose choice is already made leaves no owner question to ask.
        self.assert_allowed(self.report("Contradiction: resolved to ask per the rule."))

    def test_pf_allowed_lone_quote_in_code_before_gloss(self):
        # A lone quote inside a code span does not end the span, so the gloss after the span still counts.
        self.assert_allowed("D12 `<75 x's>`, short titles for records is set.\n\n" + self.DONE + "> **Next** none")


class DoneNamesModelsTests(unittest.TestCase):
    """reports-done-names-models, in report_guard.py's Stop hook."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=RUN_FOLDER)
        self.addCleanup(self.tmp.cleanup)

    def stop(self, records, reply, agent_model="sonnet", agents_dir=None):
        """Run the Stop hook over the turn's records, with the reply as its last text. Return its verdict or None.
        `agents_dir` is a fixture agents folder for the guard's file pins; unset, the guard reads the repository's."""
        records = records + [tool_use_msg("Bash", {"command": "git commit -m x"}), tool_result_msg(),
                             assistant_text(reply)]
        path = write_transcript(records, self.tmp.name)
        hook = {"hook_event_name": "Stop", "transcript_path": path, "stop_hook_active": False}
        env = dict(os.environ)
        env.pop("CLAUDE_CODE_SUBAGENT_MODEL", None)  # an unset spawn reads the agent file's pin, not this
        env.pop("REPORT_GUARD_AGENTS_DIR", None)  # the repository's agents folder, unless a case names a fixture one
        if agent_model:
            env["CLAUDE_CODE_SUBAGENT_MODEL"] = agent_model
        if agents_dir:
            env["REPORT_GUARD_AGENTS_DIR"] = agents_dir
        run = run_guard(REPORT_GUARD, hook, env=env)
        self.assertEqual(run.returncode, 0)
        return json.loads(run.stdout) if run.stdout.strip() else None

    def unpinned_agents(self):
        """A fixture agents folder whose builder has no model pin: a spawn with no model and no pin resolves to ''."""
        folder = os.path.join(self.tmp.name, "fixture-agents")
        os.makedirs(folder)
        with open(os.path.join(folder, "builder.md"), "w", encoding="utf-8") as handle:
            handle.write("---\nname: builder\n---\nbody\n")
        return folder

    def verdict(self, reply, spawns, denied=(), running=(), agent_model="sonnet"):
        records = [human("do the task")]
        for spawn in spawns:
            records += [tool_use_msg("Agent", spawn), tool_result_msg()]
        for n, spawn in enumerate(running):  # a background spawn with no completion notice: still running
            records += background_agent_launch(spawn, n)
        for spawn in denied:
            use = tool_use_msg("Agent", spawn)
            use["message"]["content"][0]["id"] = "tu_denied"
            result = tool_result_msg("tu_denied")
            result["message"]["content"][0]["is_error"] = True
            records += [use, result]
        return self.stop(records, reply, agent_model)

    BUILDER = {"subagent_type": "builder", "prompt": "build it"}
    REVIEWER_R2 = {"subagent_type": "reviewer", "model": "sonnet", "prompt": "Round 2 of 3"}

    def test_dm_red_builder_unnamed_blocks(self):
        out = self.verdict("> **Done** BUILT the guard, PR #5\n> **Next** Unstarted: none", [self.BUILDER])
        self.assertEqual(out["decision"], "block")
        self.assertIn("no model named for builder", out["reason"])

    def test_dm_red_one_of_two_roles_unnamed_blocks(self):
        out = self.verdict("> **Done** BUILT the guard, PR #5 (builder sonnet)\n> **Next** Unstarted: none",
                           [self.BUILDER, self.REVIEWER_R2])
        self.assertIn("no model named for reviewer", out["reason"])

    def test_dm_red_builder_named_opus_ran_sonnet_blocks(self):
        # The builder file has no pin, so the spawn reads CLAUDE_CODE_SUBAGENT_MODEL, sonnet.
        out = self.verdict("> **Done** BUILT the guard, PR #5 (builder opus)\n> **Next** Unstarted: none",
                           [self.BUILDER])
        self.assertIn("'builder opus' matches no builder spawn, which ran sonnet", out["reason"])

    def test_dm_red_reviewer_named_other_than_file_pin_blocks(self):
        # No model field: the reviewer runs its agents/reviewer.md pin. Done names the other family, which no spawn ran.
        pin = file_pin("reviewer")
        wrong = other_family(pin)
        out = self.verdict("> **Done** BUILT the guard, PR #5 (reviewer %s)\n> **Next** Unstarted: none" % wrong,
                           [{"subagent_type": "reviewer", "prompt": "Round 1 of 3"}])
        self.assertIsNotNone(out, "a reviewer named %s, which no spawn ran, passed" % wrong)
        self.assertIn("'reviewer %s' matches no reviewer spawn, which ran %s" % (wrong, pin), out["reason"])

    def filled_reviewer_turn(self, served):
        """A reviewer call with no model field, which the spawn hook fills from its row, and its finished launch: the
        launch result names the model that served it (toolUseResult.resolvedModel), not the agent file's pin."""
        launch = background_agent_launch({"subagent_type": "reviewer", "prompt": "Round 2 of 3"}, 0)
        launch[1]["toolUseResult"]["resolvedModel"] = served
        return [human("do the task")] + launch + [background_agent_done(0)]

    def test_dm_red_filled_reviewer_takes_its_resolved_model_passes(self):
        # The launch result says the reviewer ran the other family, so Done naming it is the model that served it. A
        # reader that takes the file pin refuses the name.
        wrong = other_family(file_pin("reviewer"))
        out = self.stop(self.filled_reviewer_turn("claude-%s-5-5" % wrong),
                        "> **Done** BUILT the guard, PR #5 (reviewer %s)\n> **Next** Unstarted: none" % wrong)
        self.assertIsNone(out, "a reviewer that the launch result says ran %s, named %s in Done, was refused: %s"
                          % (wrong, wrong, out and out["reason"]))

    def test_dm_green_filled_reviewer_resolved_other_refuses_file_pin(self):
        # Control for the case above: the same filled reviewer, with the launch result saying the other family. Done
        # naming the file pin is refused, as the served model is the other family.
        pin = file_pin("reviewer")
        wrong = other_family(pin)
        out = self.stop(self.filled_reviewer_turn("claude-%s-5-5" % wrong),
                        "> **Done** BUILT the guard, PR #5 (reviewer %s)\n> **Next** Unstarted: none" % pin)
        self.assertIsNotNone(out, "a reviewer that the launch result says ran %s, named %s, passed" % (wrong, pin))
        self.assertIn("'reviewer %s' matches no reviewer spawn, which ran %s" % (pin, wrong), out["reason"])

    def test_dm_green_names_match_spawns(self):
        self.assertIsNone(self.verdict(
            "> **Done** BUILT the guard, PR #5 (builder sonnet, reviewer sonnet)\n> **Next** Unstarted: none",
            [self.BUILDER, self.REVIEWER_R2]))

    def test_dm_green_owner_override_builder_opus(self):
        # An owner-override run, not the normal path: only the owner's timed Opus hold (his typed `opus builders 2h`,
        # judged by the model ask) lets this round-3 builder run on Opus. The report check reads the spawn that ran, not model policy, so a
        # Done line that names that Opus spawn passes.
        self.assertIsNone(self.verdict(
            "> **Done** BUILT the guard, PR #5 (builder opus)\n> **Next** Unstarted: none",
            [{"subagent_type": "builder", "model": "opus", "prompt": "Round 3 of 3"}]))

    def test_dm_red_denied_opus_builder_does_not_back_opus_name(self):
        out = self.verdict("> **Done** BUILT the guard, PR #5 (builder opus)\n> **Next** Unstarted: none",
                           [self.BUILDER], denied=[{"subagent_type": "builder", "model": "opus"}])
        self.assertIn("'builder opus' matches no builder spawn, which ran sonnet", out["reason"])

    def test_dm_false_alarm_denied_spawn_then_solo_passes(self):
        self.assertIsNone(self.verdict("> **Done** BUILT the guard, PR #5\n> **Next** Unstarted: none", [],
                                       denied=[{"subagent_type": "builder", "model": "opus"}]))

    AGENT_ID = "a%016x" % 0x51a7e0000
    NAMED_FORMS = ("(builder, %s 5.5)", "(builder, claude-%s-5-6)", "(builder " + AGENT_ID + ", %s)",
                   "(builder " + AGENT_ID + " %s)",
                   "(builder `" + AGENT_ID + "`, %s)", "(builder round 1, %s)",
                   "(builder, round 1, %s)", "(builder, " + AGENT_ID + ", %s)")

    def test_dm_false_alarm_other_name_forms_pass(self):
        for done in ("(builder and reviewer sonnet)", "(builder: sonnet, reviewer (sonnet))",
                     "(builder, reviewer sonnet)"):
            self.assertIsNone(self.verdict(
                "> **Done** BUILT the guard, PR #5 " + done + "\n> **Next** Unstarted: none",
                [self.BUILDER, self.REVIEWER_R2]), done)
        # Words between the role and its model: a version, a full id, an agent id, a round.
        for form in self.NAMED_FORMS:
            model = "sonnet" if "claude-" in form else "Sonnet"
            done = "> **Done** BUILT the guard, PR #5 %s\n> **Next** Unstarted: none" % (form % model)
            with self.subTest(form=form):
                self.assertIsNone(self.verdict(done, [self.BUILDER]))
        with self.subTest(form="reviewer round 1, haiku"):
            self.assertIsNone(self.verdict(
                "> **Done** BUILT the guard, PR #5 (reviewer round 1, haiku)\n> **Next** Unstarted: none",
                [{"subagent_type": "reviewer", "model": "haiku", "prompt": "Round 1 of 3"}]))

    def test_dm_red_model_after_those_words_is_read(self):
        # Catches: the longer forms accepted as named, with the model in them never compared with the spawn.
        for form in self.NAMED_FORMS:
            done = "> **Done** BUILT the guard, PR #5 %s\n> **Next** Unstarted: none" % (form % "opus")
            with self.subTest(form=form):
                out = self.verdict(done, [self.BUILDER])
                self.assertIn("'builder opus' matches no builder spawn", out["reason"])

    def test_dm_red_a_comma_before_the_next_role_gives_no_model(self):
        # Catches: "(sonnet builder, opus reviewer)" read as builder = opus, however the next role follows its model.
        for done in ("(sonnet builder, opus reviewer)", "(sonnet builder, opus round 1 reviewer)",
                     "(sonnet builder, opus `reviewer`)", "(sonnet builder, opus (reviewer))",
                     "(sonnet builder, opus: reviewer)"):
            with self.subTest(done=done):
                out = self.verdict("> **Done** BUILT the guard, PR #5 %s\n> **Next** Unstarted: none" % done,
                                   [{"subagent_type": "builder", "model": "opus", "prompt": "build it"},
                                    self.REVIEWER_R2])
                self.assertIsNotNone(out, "the opus after the comma was read as the builder's model")
                self.assertIn("no model named for builder", out["reason"])

    def test_dm_false_alarm_no_agent_passes(self):
        self.assertIsNone(self.verdict("> **Done** BUILT the guard, PR #5\n> **Next** Unstarted: none", []))

    def test_dm_false_alarm_search_only_spawns_pass(self):
        # An Explore search or a Plan spawn builds and reviews nothing, so Done names no model.
        self.assertIsNone(self.verdict(
            "> **Done** BUILT the guard, PR #5\n> **Next** Unstarted: none",
            [{"subagent_type": "Explore", "prompt": "find x"}, {"subagent_type": "Plan", "prompt": "plan"}]))

    REVIEWER = {"subagent_type": "reviewer", "prompt": "Round 1 of 3"}
    TEST_AUTHOR = {"subagent_type": "test-author", "model": "haiku", "prompt": "write the cases"}
    RUNNING_NEXT = "> **Next** reviewer round 1 running; Unstarted: none"

    def check_unset_spawn_takes_file_pin(self, role):
        import report_guard  # noqa: E402  MODEL_FAMILIES, the names a Done item may give (one home)
        pin = file_pin(role)
        self.assertIn(pin, report_guard.MODEL_FAMILIES, "agents/%s.md pins %r, which is no model family" % (role, pin))
        wrong = next(f for f in report_guard.MODEL_FAMILIES if f != pin)
        spawn = {"subagent_type": role, "prompt": "Round 1 of 3"}

        def reply(model):
            return "> **Done** BUILT the cases, PR #5 (%s %s)\n> **Next** Unstarted: none" % (role, model)

        out = self.verdict(reply(pin), [spawn], agent_model=None)
        self.assertIsNone(out, out and out["reason"])
        out = self.verdict(reply(wrong), [spawn], agent_model=None)
        self.assertIsNotNone(out, "a %s spawn with no model field ran %s, yet Done naming %s passed"
                             % (role, pin, wrong))
        self.assertIn("'%s %s' matches no %s spawn, which ran %s" % (role, wrong, role, pin), out["reason"])

    def test_dm_green_unset_spawn_takes_file_pin_for_every_named_role(self):
        # Every role in NAMED_ROLES, read from the constant: an unset spawn runs its agent file's pin, read from
        # each file, never a model word written here.
        import report_guard  # noqa: E402  NAMED_ROLES, the roles the check reads (one home)
        for role in sorted(report_guard.NAMED_ROLES):
            with self.subTest(role=role):
                self.check_unset_spawn_takes_file_pin(role)

    def test_dm_false_alarm_running_reviewer_absent_from_done_passes(self):
        # A reviewer still running is not a finished claim: Done names the test-author and the builder only.
        reply = "> **Done** BUILT the cases, PR #5 (test-author haiku, builder sonnet)\n" + self.RUNNING_NEXT
        out = self.verdict(reply, [self.TEST_AUTHOR, self.BUILDER], running=[self.REVIEWER])
        self.assertIsNone(out, out and out["reason"])

    def test_dm_green_running_reviewer_named_at_pin_passes(self):
        # Control for the case above: the same running fixture, with Done naming the reviewer at its pin.
        pin = file_pin("reviewer")
        reply = ("> **Done** BUILT the cases, PR #5 (test-author haiku, builder sonnet, reviewer %s)\n" % pin
                 + self.RUNNING_NEXT)
        out = self.verdict(reply, [self.TEST_AUTHOR, self.BUILDER], running=[self.REVIEWER])
        self.assertIsNone(out, out and out["reason"])

    def test_dm_red_unnamed_reviewer_in_done_blocks(self):
        out = self.verdict("> **Done** BUILT the guard, PR #5 (builder sonnet, reviewer)\n> **Next** Unstarted: none",
                           [self.BUILDER, self.REVIEWER])
        self.assertIsNotNone(out, "a reviewer that Done names with no model passed")
        self.assertIn("no model named for reviewer", out["reason"])

    def test_dm_green_both_roles_named_match_passes(self):
        self.assertIsNone(self.verdict(
            "> **Done** BUILT the guard, PR #5 (builder sonnet, reviewer haiku)\n> **Next** Unstarted: none",
            [self.BUILDER, {"subagent_type": "reviewer", "model": "haiku", "prompt": "Round 1 of 3"}]))

    TEST_AUTHOR_HAIKU = {"subagent_type": "test-author", "model": "haiku", "prompt": "write the cases"}
    TEST_AUTHOR_DONE = "> **Done** BUILT the cases, PR #5 (test-author haiku)\n> **Next** Unstarted: none"

    def background_builder_turn(self, status):
        """A finished test-author, then a background builder whose completion notice has `status`.
        `status` None leaves the builder with no notice: still running."""
        records = [human("do the task")] + keyed_spawn(self.TEST_AUTHOR_HAIKU, 0)
        records += background_agent_launch(self.BUILDER, 0)
        if status:
            records.append(background_agent_done(0, status))
        return records

    def test_dm_red_completed_background_builder_omitted_blocks(self):
        out = self.stop(self.background_builder_turn("completed"), self.TEST_AUTHOR_DONE)
        self.assertIsNotNone(out, "a completed background builder that Done omits passed")
        self.assertIn("no model named for builder", out["reason"])

    def test_dm_red_failed_background_builder_omitted_blocks(self):
        out = self.stop(self.background_builder_turn("failed"), self.TEST_AUTHOR_DONE)
        self.assertIsNotNone(out, "a failed background builder that Done omits passed")
        self.assertIn("no model named for builder", out["reason"])

    def test_dm_false_alarm_running_background_builder_omitted_passes(self):
        out = self.stop(self.background_builder_turn(None), self.TEST_AUTHOR_DONE)
        self.assertIsNone(out, out and out["reason"])

    def test_dm_red_finished_keyed_spawn_omitted_blocks(self):
        # A finished spawn that carries its tool_use id and a real result is required in Done like any other.
        records = [human("do the task")] + keyed_spawn(self.TEST_AUTHOR_HAIKU, 0) + keyed_spawn(self.BUILDER, 1)
        out = self.stop(records, self.TEST_AUTHOR_DONE)
        self.assertIsNotNone(out, "a finished keyed builder that Done omits passed")
        self.assertIn("no model named for builder", out["reason"])

    def test_dm_red_running_reviewer_named_bare_blocks(self):
        # A Done item that names a role with no model blocks, whether or not that role is still running.
        out = self.verdict("> **Done** BUILT the guard, PR #5 (builder sonnet, reviewer)\n"
                           "> **Next** reviewer round 1 running; Unstarted: none",
                           [self.BUILDER], running=[self.REVIEWER])
        self.assertIsNotNone(out, "a running reviewer named bare in Done passed")
        self.assertIn("no model named for reviewer", out["reason"])

    def test_dm_red_running_reviewer_named_wrong_model_blocks(self):
        # The running reviewer runs its file pin. Done names the other family.
        pin = file_pin("reviewer")
        wrong = other_family(pin)
        out = self.verdict("> **Done** BUILT the guard, PR #5 (builder sonnet, reviewer %s)\n"
                           "> **Next** reviewer round 1 running; Unstarted: none" % wrong,
                           [self.BUILDER], running=[self.REVIEWER])
        self.assertIsNotNone(out, "a running reviewer named with a wrong model passed")
        self.assertIn("'reviewer %s' matches no reviewer spawn, which ran %s" % (wrong, pin), out["reason"])

    REVIEWER_R3 = {"subagent_type": "reviewer", "model": "sonnet", "prompt": "Round 3 of 3"}
    ROUND1_NO_MODEL = {"subagent_type": "reviewer", "prompt": "Round 1 of 3"}  # runs its file pin

    def turn_records(self, earlier=(), window=(), report=None, owner_after_report=False):
        """The turn's records: `earlier` spawns from before the owner's second message, then `window` spawns
        after it. Each spawn carries its tool_use id and a real result, as a finished spawn does. With no
        earlier spawn there is no second message: the window is the whole transcript. `report`, when given,
        is a report the session posted between the two groups, in place of the owner's second message, unless
        `owner_after_report` keeps that message after the report too (a turn that ends with its report)."""
        records = [human("do the task")]
        n = 0
        for spawn in earlier:
            records += keyed_spawn(spawn, n)
            n += 1
        if report is not None:
            records.append(assistant_text(report))
            if owner_after_report:
                records.append(human("the owner's next message"))
        elif earlier:
            records.append(human("the owner's next message"))
        for spawn in window:
            records += keyed_spawn(spawn, n)
            n += 1
        return records

    def test_dm_false_alarm_earlier_round_pin_named_passes(self):
        # The earlier reviewer runs before the owner's second message, on its file pin. The later reviewers run
        # after it, on the other family, and each is named at its own model.
        pin = file_pin("reviewer")
        wrong = other_family(pin)
        later = {"subagent_type": "reviewer", "model": wrong, "prompt": "Round 2 of 3"}
        last = {"subagent_type": "reviewer", "model": wrong, "prompt": "Round 3 of 3"}
        records = self.turn_records(earlier=[self.ROUND1_NO_MODEL], window=[self.BUILDER, later, last])
        reply = ("> **Done** BUILT the guard, PR #5 (builder sonnet, reviewer %s round 1, reviewer %s rounds 2 and 3)\n"
                 "> **Next** Unstarted: none" % (pin, wrong))
        out = self.stop(records, reply)
        self.assertIsNone(out, out and out["reason"])

    def test_dm_red_earlier_round_named_with_unspawned_model_blocks(self):
        # Control: no spawn of any turn ran opus, so naming reviewer opus blocks.
        records = self.turn_records(earlier=[self.ROUND1_NO_MODEL],
                                    window=[self.BUILDER, self.REVIEWER_R2, self.REVIEWER_R3])
        out = self.stop(records, "> **Done** BUILT the guard, PR #5 (builder sonnet, reviewer opus)\n"
                                 "> **Next** Unstarted: none")
        self.assertIsNotNone(out, "Done named reviewer opus, which no spawn ran, and passed")
        self.assertIn("'reviewer opus' matches no reviewer spawn", out["reason"])

    def test_dm_false_alarm_earlier_unnamed_builder_passes(self):
        # Control: the missing-role check stays window-only. An earlier builder Done does not name is no refusal.
        records = self.turn_records(earlier=[self.BUILDER], window=[self.REVIEWER_R2])
        out = self.stop(records, "> **Done** BUILT the guard, PR #5 (reviewer sonnet)\n> **Next** Unstarted: none")
        self.assertIsNone(out, out and out["reason"])

    def test_dm_red_same_window_mismatch_blocks(self):
        # Control: a mismatch inside the window still blocks, with no earlier spawn.
        records = self.turn_records(window=[self.REVIEWER_R2])
        out = self.stop(records, "> **Done** BUILT the guard, PR #5 (reviewer haiku)\n> **Next** Unstarted: none")
        self.assertIsNotNone(out, "Done named reviewer haiku against a window reviewer that ran sonnet, and passed")
        self.assertIn("'reviewer haiku' matches no reviewer spawn, which ran sonnet", out["reason"])

    BUILDER_NO_MODEL = {"subagent_type": "builder", "prompt": "build it"}  # no model field, no file pin
    BUILDER_SONNET = {"subagent_type": "builder", "model": "sonnet", "prompt": "Round 2 of 3"}
    BUILDER_OPUS = {"subagent_type": "builder", "model": "opus", "prompt": "Round 3 of 3"}
    REVIEWER_HAIKU = {"subagent_type": "reviewer", "model": "haiku", "prompt": "Round 2 of 3"}
    REVIEWER_SONNET_EARLY = {"subagent_type": "reviewer", "model": "sonnet", "prompt": "Round 1 of 3"}

    def test_dm_red_earlier_unresolved_spawn_hides_window_mismatch_blocks(self):
        # An earlier builder with no resolvable model is '' in the transcript's map. That must not switch off
        # the builder check for the window's builder, which ran opus.
        # Re-pointed, the coordinator's ruling of 20:38 CST Nov 9 (step builder-model-pin): a builder with no pin is
        # ruled out in the repository, so this case reads an unpinned fixture folder through REPORT_GUARD_AGENTS_DIR.
        folder = self.unpinned_agents()
        self.assertEqual(file_pin("builder", folder), "", "fixture error: the builder fixture pins a model")
        records = self.turn_records(earlier=[self.BUILDER_NO_MODEL], window=[self.BUILDER_OPUS])
        out = self.stop(records, "> **Done** BUILT the guard, PR #5 (builder sonnet)\n> **Next** Unstarted: none",
                        agent_model=None, agents_dir=folder)
        self.assertIsNotNone(out, "Done named builder sonnet against a window builder that ran opus, and passed")
        self.assertIn("'builder sonnet' matches no builder spawn, which ran opus", out["reason"])

    def test_dm_red_earlier_unresolved_spawn_hides_window_wrong_model_blocks(self):
        # The mirror: the window's builder ran sonnet, and Done names opus. The earlier unresolved spawn must
        # not let that wrong name pass.
        # Re-pointed, the coordinator's ruling of 20:38 CST Nov 9 (step builder-model-pin): a builder with no pin is
        # ruled out in the repository, so this case reads an unpinned fixture folder through REPORT_GUARD_AGENTS_DIR.
        folder = self.unpinned_agents()
        self.assertEqual(file_pin("builder", folder), "", "fixture error: the builder fixture pins a model")
        records = self.turn_records(earlier=[self.BUILDER_NO_MODEL], window=[self.BUILDER_SONNET])
        out = self.stop(records, "> **Done** BUILT the guard, PR #5 (builder opus)\n> **Next** Unstarted: none",
                        agent_model=None, agents_dir=folder)
        self.assertIsNotNone(out, "Done named builder opus against a window builder that ran sonnet, and passed")
        self.assertIn("'builder opus' matches no builder spawn, which ran sonnet", out["reason"])

    def test_dm_limit_earlier_spawn_model_passes(self):
        # Accepted limit: a Done model name is judged against every spawn in the transcript, not the turn's
        # window alone. The earlier sonnet reviewer lets "reviewer sonnet" pass, though the window's reviewer ran haiku.
        records = self.turn_records(earlier=[self.REVIEWER_SONNET_EARLY], window=[self.REVIEWER_HAIKU])
        out = self.stop(records, "> **Done** BUILT the guard, PR #5 (reviewer sonnet)\n> **Next** Unstarted: none")
        self.assertIsNone(out, out and out["reason"])

    def test_dm_limit_earlier_builder_spawn_model_passes(self):
        # Accepted limit, as above: the earlier sonnet builder lets "builder sonnet" pass, though the
        # window's builder ran opus.
        records = self.turn_records(earlier=[self.BUILDER_SONNET], window=[self.BUILDER_OPUS])
        out = self.stop(records, "> **Done** BUILT the guard, PR #5 (builder sonnet)\n> **Next** Unstarted: none")
        self.assertIsNone(out, out and out["reason"])

    # The window after the session's previous report: a named model must match a spawn made since that report.
    PRIOR_BUILDER_REPORT = "> **Done** BUILT the guard, PR #4 (builder sonnet)\n> **Next** Unstarted: none"
    PRIOR_TEST_AUTHOR_REPORT = "> **Done** BUILT the cases, PR #4 (test-author sonnet)\n> **Next** Unstarted: none"
    PRIOR_RECORD_WRITER_REPORT = ("> **Done** RECORDED the record, PR #4 (record-writer sonnet)\n"
                                  "> **Next** Unstarted: none")
    TEST_AUTHOR_EARLY_SONNET = {"subagent_type": "test-author", "model": "sonnet", "prompt": "write the cases"}
    RECORD_WRITER_EARLY_SONNET = {"subagent_type": "record-writer", "model": "sonnet", "prompt": "write the record"}
    # No model field: the spawn runs the record-writer agent file's pin, haiku.
    RECORD_WRITER_WINDOW = {"subagent_type": "record-writer", "prompt": "write the record"}
    BUILDER_HAIKU = {"subagent_type": "builder", "model": "haiku", "prompt": "Round 2 of 3"}
    PREFIXED_TEST_AUTHOR = {"subagent_type": "cs-build:test-author", "model": "haiku", "prompt": "write the cases"}

    @staticmethod
    def window_models(records):
        """The spawn models the guard reads from the records after the fixture's last report, else from all of them.
        A window case asserts this scope before its Done line (P7): the subject is only judged within it."""
        import report_guard  # noqa: E402  spawn_models, the one reader of spawns (one home)
        texts = [i for i, rec in enumerate(records)
                 if rec.get("type") == "assistant" and rec["message"]["content"][0].get("type") == "text"]
        start = texts[-1] + 1 if texts else 0
        return {role: sorted(models) for role, models in report_guard.spawn_models(records[start:]).items()}

    def test_dm_red_test_author_sonnet_before_report_blocks(self):
        # An early sonnet test-author sits before the session's report. The window after it ran haiku, so Done's
        # "test-author sonnet" matches no spawn since the report: refused.
        records = self.turn_records(earlier=[self.TEST_AUTHOR_EARLY_SONNET], window=[self.TEST_AUTHOR_HAIKU],
                                    report=self.PRIOR_TEST_AUTHOR_REPORT)
        self.assertEqual(self.window_models(records), {"test-author": ["haiku"]})
        out = self.stop(records, "> **Done** BUILT the cases, PR #5 (test-author sonnet)\n> **Next** Unstarted: none")
        self.assertIsNotNone(out, "Done named test-author sonnet, which no spawn since the report ran, and passed")
        self.assertIn("'test-author sonnet' matches no test-author spawn, which ran haiku", out["reason"])

    def test_dm_green_test_author_haiku_after_report_passes(self):
        # Control for the case above: the same transcript, with Done naming the window's haiku test-author.
        records = self.turn_records(earlier=[self.TEST_AUTHOR_EARLY_SONNET], window=[self.TEST_AUTHOR_HAIKU],
                                    report=self.PRIOR_TEST_AUTHOR_REPORT)
        out = self.stop(records, "> **Done** BUILT the cases, PR #5 (test-author haiku)\n> **Next** Unstarted: none")
        self.assertIsNone(out, out and out["reason"])

    def test_dm_red_record_writer_sonnet_before_report_blocks(self):
        # A record-writer with no model field runs its agent file's pin, haiku.
        records = self.turn_records(earlier=[self.RECORD_WRITER_EARLY_SONNET], window=[self.RECORD_WRITER_WINDOW],
                                    report=self.PRIOR_RECORD_WRITER_REPORT)
        self.assertEqual(self.window_models(records), {"record-writer": ["haiku"]})
        out = self.stop(records, "> **Done** RECORDED the record, PR #5 (record-writer sonnet)\n"
                                 "> **Next** Unstarted: none")
        self.assertIsNotNone(out, "Done named record-writer sonnet, which no spawn since the report ran, and passed")
        self.assertIn("'record-writer sonnet' matches no record-writer spawn, which ran haiku", out["reason"])

    def test_dm_green_record_writer_haiku_after_report_passes(self):
        # Control for the case above: the same transcript, with Done naming the window's haiku record-writer.
        records = self.turn_records(earlier=[self.RECORD_WRITER_EARLY_SONNET], window=[self.RECORD_WRITER_WINDOW],
                                    report=self.PRIOR_RECORD_WRITER_REPORT)
        out = self.stop(records, "> **Done** RECORDED the record, PR #5 (record-writer haiku)\n"
                                 "> **Next** Unstarted: none")
        self.assertIsNone(out, out and out["reason"])

    def test_dm_green_two_window_builders_either_model_passes(self):
        # Control: two builders in the window, on sonnet and opus. Either name matches a spawn since the report.
        records = self.turn_records(window=[self.BUILDER_SONNET, self.BUILDER_OPUS], report=self.PRIOR_BUILDER_REPORT)
        self.assertEqual(self.window_models(records), {"builder": ["opus", "sonnet"]})
        for model in ("sonnet", "opus"):
            with self.subTest(model=model):
                out = self.stop(records,
                                "> **Done** BUILT the guard, PR #5 (builder %s)\n> **Next** Unstarted: none" % model)
                self.assertIsNone(out, out and out["reason"])

    def test_dm_green_unresolved_window_spawn_never_refuses_a_named_model(self):
        # An unresolved window spawn ('') never refuses a named model, since it may have run the named model. Done's
        # "builder sonnet", beside a resolved haiku builder in the window, passes.
        folder = self.unpinned_agents()
        self.assertEqual(file_pin("builder", folder), "", "fixture error: the builder fixture pins a model")
        records = self.turn_records(window=[self.BUILDER_NO_MODEL, self.BUILDER_HAIKU])
        out = self.stop(records, "> **Done** BUILT the guard, PR #5 (builder sonnet)\n> **Next** Unstarted: none",
                        agent_model=None, agents_dir=folder)
        self.assertIsNone(out, out and out["reason"])

    def test_dm_green_unresolved_window_spawn_beside_haiku_names_haiku_passes(self):
        # Control for the case above: the same fixture, with Done naming the resolved haiku builder.
        folder = self.unpinned_agents()
        records = self.turn_records(window=[self.BUILDER_NO_MODEL, self.BUILDER_HAIKU])
        out = self.stop(records, "> **Done** BUILT the guard, PR #5 (builder haiku)\n> **Next** Unstarted: none",
                        agent_model=None, agents_dir=folder)
        self.assertIsNone(out, out and out["reason"])

    def test_dm_red_prefixed_role_names_wrong_model_blocks(self):
        # A subagent_type with a plugin prefix is compared by its last part, so its haiku spawn is the test-author's.
        records = self.turn_records(window=[self.PREFIXED_TEST_AUTHOR])
        out = self.stop(records, "> **Done** BUILT the cases, PR #5 (test-author sonnet)\n> **Next** Unstarted: none")
        self.assertIsNotNone(out, "Done named test-author sonnet against a prefixed haiku spawn, and passed")
        self.assertIn("'test-author sonnet' matches no test-author spawn, which ran haiku", out["reason"])

    def test_dm_green_prefixed_role_names_its_model_passes(self):
        # Control for the case above: the same prefixed spawn, with Done naming its haiku model.
        records = self.turn_records(window=[self.PREFIXED_TEST_AUTHOR])
        out = self.stop(records, "> **Done** BUILT the cases, PR #5 (test-author haiku)\n> **Next** Unstarted: none")
        self.assertIsNone(out, out and out["reason"])

    # The window after a report. Turn 1's builder ran opus and reported; the owner's next message starts turn 2.
    PRIOR_BUILDER_OPUS_REPORT = "> **Done** BUILT the guard, PR #4 (builder opus)\n> **Next** Unstarted: none"
    BOTH_ROLES_DONE = "> **Done** BUILT the guard, PR #5 (builder sonnet, reviewer sonnet)\n> **Next** Unstarted: none"

    def two_turn_records(self, window):
        """Turn 1 ran a builder opus and reported; the owner's next message starts turn 2, whose spawns are `window`."""
        return self.turn_records(earlier=[self.BUILDER_OPUS], window=window,
                                 report=self.PRIOR_BUILDER_OPUS_REPORT, owner_after_report=True)

    def test_dm_red_builder_idle_this_window_named_model_blocks(self):
        # Turn 2's only spawn is a reviewer sonnet, so the window holds no builder. Done names builder sonnet, which no
        # builder spawn in the transcript ran (turn 1's opus is the only one): refused.
        records = self.two_turn_records([self.REVIEWER_R2])
        self.assertEqual(self.window_models(records), {"reviewer": ["sonnet"]})
        out = self.stop(records, self.BOTH_ROLES_DONE)
        self.assertIsNotNone(out, "Done named builder sonnet, which no builder spawn in the transcript ran, and passed")
        self.assertIn("'builder sonnet' matches no builder spawn, which ran opus", out["reason"])

    def test_dm_green_window_reviewer_named_after_report_passes(self):
        # Control for the case above: the same two turns, with Done naming the window's reviewer, sonnet, alone.
        records = self.two_turn_records([self.REVIEWER_R2])
        out = self.stop(records, "> **Done** BUILT the guard, PR #5 (reviewer sonnet)\n> **Next** Unstarted: none")
        self.assertIsNone(out, out and out["reason"])

    def test_dm_green_window_builder_named_both_models_passes(self):
        # Turn 1's builder ran opus; turn 2's ran sonnet. Done names both: each is a model the builder ran in the
        # transcript, and sonnet is the window's, so the Done item is true and passes.
        records = self.two_turn_records([self.BUILDER_SONNET])
        self.assertEqual(self.window_models(records), {"builder": ["sonnet"]})
        out = self.stop(records, "> **Done** BUILT the guard, PR #5 (builder opus, builder sonnet)\n"
                                 "> **Next** Unstarted: none")
        self.assertIsNone(out, out and out["reason"])

    def test_dm_red_window_builder_named_only_earlier_model_blocks(self):
        # Control for the case above: Done names only the opus run, which no window spawn ran. The window holds
        # sonnet alone, so the opus name is refused.
        records = self.two_turn_records([self.BUILDER_SONNET])
        self.assertEqual(self.window_models(records), {"builder": ["sonnet"]})
        out = self.stop(records, "> **Done** BUILT the guard, PR #5 (builder opus)\n> **Next** Unstarted: none")
        self.assertIsNotNone(out, "Done named builder opus, which no window builder ran, and passed")
        self.assertIn("'builder opus' matches no builder spawn, which ran sonnet", out["reason"])

    def test_dm_red_builder_run_before_compaction_blocks(self):
        # A builder ran sonnet, then the session compacted: the boundary and its summary come after it. Done names
        # builder opus, which no builder spawn in the transcript ran: refused. The report carries the compaction's
        # Recovered and Handoff lines, so the only refusal left is the model name.
        records = [human("do the task")] + keyed_spawn(self.BUILDER_SONNET, 0) + [compact_boundary(), compact_summary()]
        self.assertEqual(self.window_models(records), {"builder": ["sonnet"]})
        reply = ("> **Done** BUILT the guard, PR #5 (builder opus)\n> **Deviations**\n> - Recovered: none\n"
                 "> - Handoff gave: none\n> **Next** Unstarted: none")
        out = self.stop(records, reply)
        self.assertIsNotNone(out, "Done named builder opus, which no builder spawn ran, and passed after a compaction")
        self.assertIn("'builder opus' matches no builder spawn, which ran sonnet", out["reason"])

    def test_dm_red_builder_run_without_compaction_blocks(self):
        # Control for the case above: the same builder and Done line, with no compaction between them.
        records = [human("do the task")] + keyed_spawn(self.BUILDER_SONNET, 0)
        out = self.stop(records, "> **Done** BUILT the guard, PR #5 (builder opus)\n> **Next** Unstarted: none")
        self.assertIsNotNone(out, "Done named builder opus, which no builder spawn ran, and passed")
        self.assertIn("'builder opus' matches no builder spawn, which ran sonnet", out["reason"])

    # A lane's peer message can start a turn with no spawn of its own. Turn 1 ran a test-author haiku and reported; the
    # owner's next message comes, then a lane's peer message. The turn holds no spawn, and the window holds none either.
    PEER_BODY = "The lane's test-author ran sonnet and wrote the cases."
    PRIOR_HAIKU_REPORT = "> **Done** BUILT the cases, PR #4 (test-author haiku)\n> **Next** Unstarted: none"

    def peer_turn_records(self, window=()):
        """Turn 1's test-author haiku and its report, then `window` (spawns made after that report, before the owner's
        message), then the owner's next message and a lane's peer message."""
        records = self.turn_records(earlier=[self.TEST_AUTHOR_HAIKU], report=self.PRIOR_HAIKU_REPORT, window=window)
        return records + [human("the owner's next message"), peer_msg(self.PEER_BODY)]

    def test_dm_peer_turn_with_no_spawn_passes_a_relayed_lane_model(self):
        # Red today: the model check reads the whole transcript, where turn 1's haiku test-author ran, so Done's
        # "test-author sonnet" matches no spawn and is refused. The lane ran the sonnet, and no spawn this session made
        # since the report is a test-author, so the check judges no test-author: passes.
        records = self.peer_turn_records()
        self.assertEqual(RG.spawn_models(records[-2:]), {}, "a spawn sits in the owner's turn")
        self.assertEqual(self.window_models(records), {}, "a spawn sits since turn 1's report")
        out = self.stop(records, "> **Done** BUILT the cases, PR #5 (test-author sonnet)\n> **Next** Unstarted: none")
        self.assertIsNone(out, out and out["reason"])

    def test_dm_control_peer_turn_builder_in_window_still_refused(self):
        # Control for the case above: the same turn, with a builder sonnet made after turn 1's report. The builder sits
        # in the window, so Done's "builder opus" matches no spawn of the window's builder, and is refused. The
        # compaction case, test_dm_red_builder_run_before_compaction_blocks, is the other control for this check.
        records = self.peer_turn_records(window=[self.BUILDER_SONNET])
        self.assertEqual(RG.spawn_models(records[-2:]), {}, "a spawn sits in the owner's turn")
        self.assertEqual(self.window_models(records), {"builder": ["sonnet"]}, "the window holds no builder sonnet")
        out = self.stop(records, "> **Done** BUILT the guard, PR #5 (builder opus)\n> **Next** Unstarted: none")
        self.assertIsNotNone(out, "Done named builder opus, which the window's builder did not run, and passed")
        self.assertIn("'builder opus' matches no builder spawn, which ran sonnet", out["reason"])

    # The window after a session's last report is read from the records after that report. A long transcript
    # reads only its tail: a forward scan of the whole transcript reads every record before it.
    GOOD_BUILDER_DONE = "> **Done** BUILT the guard, PR #5 (builder sonnet)\n> **Next** Unstarted: none"

    def long_transcript(self):
        """About three thousand tool records, with an accepted report every five hundred, then one more report, then
        ten tool records. Returns the records and the index of that last report."""
        records = [human("do the task")]
        for n in range(1500):
            records += [tool_use_msg("Bash", {"command": "ls"}), tool_result_msg()]
            if n % 500 == 499:
                records.append(assistant_text(self.PRIOR_BUILDER_REPORT))
        last = len(records)
        records.append(assistant_text(self.PRIOR_BUILDER_REPORT))
        for _ in range(5):
            records += [tool_use_msg("Bash", {"command": "ls"}), tool_result_msg()]
        return records, last

    def test_dm_window_control_is_the_records_after_the_last_report(self):
        # Control for the cost case below: the window is the records after the last report, on this transcript.
        records, last = self.long_transcript()
        self.assertEqual(RG.records_since_report(records, self.GOOD_BUILDER_DONE), records[last + 1:])

    def test_dm_cost_window_reads_no_record_before_the_last_report(self):
        # Red today: records_since_report reads every record of the transcript to find its last report, so it touches
        # index 0. It must touch no index before the last report, which sits at index `last`.
        class Touched(list):
            """A transcript that notes the lowest index a reader touches, by index, slice, iteration or reversal."""
            low = None

            def note(self, index):
                self.low = index if self.low is None else min(self.low, index)

            def __getitem__(self, key):
                if isinstance(key, slice):
                    span = range(*key.indices(len(self)))
                    if len(span):
                        self.note(min(span[0], span[-1]))
                else:
                    self.note(key % len(self))
                return list.__getitem__(self, key)

            def __iter__(self):
                for index, item in enumerate(list.__iter__(self)):
                    self.note(index)
                    yield item

            def __reversed__(self):
                for index in range(len(self) - 1, -1, -1):
                    self.note(index)
                    yield list.__getitem__(self, index)

        records, last = self.long_transcript()
        counted = Touched(records)
        RG.records_since_report(counted, self.GOOD_BUILDER_DONE)
        self.assertGreaterEqual(counted.low, last,
                                "records_since_report read record %s, before the last report at %d" % (counted.low, last))

    # The phrases "fix check" and "fix verifier" name a reviewer: a model after either one is that reviewer's name, so
    # the missing-role check sees it. The window check needs one named reviewer model that a window spawn ran, so Done
    # naming the window's haiku passes; Done naming only a model no window spawn ran, such as an earlier run's haiku,
    # is refused.
    REVIEWER_HAIKU_ROUND1 = {"subagent_type": "reviewer", "model": "haiku", "prompt": "Round 1 of 3"}
    # The marker's bare phrase is the input here. A string in a test file is a fixture, which the glossary lint does not read.
    REVIEWER_FIX_VERIFIER_MARKER = {"subagent_type": "reviewer", "model": "sonnet", "prompt": "fix check"}
    REVIEWER_FIX_VERIFIER = {"subagent_type": "reviewer", "model": "sonnet", "prompt": "fix verifier"}

    def test_dm_green_fix_verifier_marker_sonnet_beside_window_haiku_passes(self):
        # Control: the window's reviewers ran haiku and sonnet, the sonnet one named by the marker phrase. Done names both.
        # The window's haiku matches a named model, so the reply is allowed. The marker form in Done keeps it allowed.
        records = self.turn_records(window=[self.REVIEWER_HAIKU_ROUND1, self.REVIEWER_FIX_VERIFIER_MARKER])
        self.assertEqual(self.window_models(records), {"reviewer": ["haiku", "sonnet"]})
        out = self.stop(records, "> **Done** BUILT the guard, PR #5 (reviewer haiku round 1, fix check sonnet)\n"
                                 "> **Next** Unstarted: none")
        self.assertIsNone(out, out and out["reason"])

    def test_dm_green_fix_verifier_sonnet_beside_window_haiku_passes(self):
        # Control: as above, with the sonnet reviewer named "fix verifier". The same phrase rule applies to it.
        records = self.turn_records(window=[self.REVIEWER_HAIKU_ROUND1, self.REVIEWER_FIX_VERIFIER])
        self.assertEqual(self.window_models(records), {"reviewer": ["haiku", "sonnet"]})
        out = self.stop(records, "> **Done** BUILT the guard, PR #5 (reviewer haiku round 1, fix verifier sonnet)\n"
                                 "> **Next** Unstarted: none")
        self.assertIsNone(out, out and out["reason"])

    def test_dm_false_alarm_fix_verifier_marker_names_window_sonnet_passes(self):
        # A reviewer ran haiku before the last report. The window's reviewer ran sonnet, named by the marker phrase,
        # beside a builder. The phrase names a reviewer, so the window's sonnet is named. The haiku name passes: the
        # haiku run is in the transcript, and the window's sonnet is one named reviewer model that a window spawn ran.
        records = self.turn_records(earlier=[self.REVIEWER_HAIKU_ROUND1],
                                    window=[self.BUILDER_SONNET, self.REVIEWER_FIX_VERIFIER_MARKER],
                                    report=self.PRIOR_BUILDER_REPORT)
        self.assertEqual(self.window_models(records), {"builder": ["sonnet"], "reviewer": ["sonnet"]})
        out = self.stop(records, "> **Done** BUILT the guard, PR #5 (builder sonnet, reviewer haiku, fix check sonnet)\n"
                                 "> **Next** Unstarted: none")
        self.assertIsNone(out, out and out["reason"])

    def test_dm_false_alarm_fix_verifier_names_window_sonnet_passes(self):
        # As above, with the window's sonnet reviewer named "fix verifier". The phrase names a reviewer too, so the same
        # check passes.
        records = self.turn_records(earlier=[self.REVIEWER_HAIKU_ROUND1],
                                    window=[self.BUILDER_SONNET, self.REVIEWER_FIX_VERIFIER],
                                    report=self.PRIOR_BUILDER_REPORT)
        self.assertEqual(self.window_models(records), {"builder": ["sonnet"], "reviewer": ["sonnet"]})
        out = self.stop(records, "> **Done** BUILT the guard, PR #5 (builder sonnet, reviewer haiku, fix verifier sonnet)\n"
                                 "> **Next** Unstarted: none")
        self.assertIsNone(out, out and out["reason"])

    def test_dm_red_fix_verifier_marker_haiku_against_window_sonnet_blocks(self):
        # Control: the window's only reviewer ran sonnet, named by the marker phrase. Done names "fix check haiku", a model
        # no reviewer ran. The refusal names the reviewer, whatever phrase the marker carries.
        records = self.turn_records(window=[self.REVIEWER_FIX_VERIFIER_MARKER])
        self.assertEqual(self.window_models(records), {"reviewer": ["sonnet"]})
        out = self.stop(records, "> **Done** BUILT the guard, PR #5 (fix check haiku)\n> **Next** Unstarted: none")
        self.assertIsNotNone(out, "Done named a fix check on haiku against a window reviewer that ran sonnet, and passed")
        self.assertIn("reviewer", out["reason"])

    def test_dm_green_fix_verifier_marker_sonnet_with_no_reviewer_spawn_passes(self):
        # Control: no reviewer spawn anywhere in the transcript. The window's builder sonnet is the only spawn, so the
        # check runs. Done names the marker form on sonnet, and no reviewer ran to name, so the reply is allowed.
        records = self.turn_records(window=[self.BUILDER_SONNET])
        self.assertEqual(self.window_models(records), {"builder": ["sonnet"]})
        out = self.stop(records, "> **Done** BUILT the guard, PR #5 (builder sonnet, fix check sonnet)\n"
                                 "> **Next** Unstarted: none")
        self.assertIsNone(out, out and out["reason"])

    # A background round-1 reviewer on haiku, launched before the session's last report. Its completion lands in the
    # window after that report, beside the sonnet fix check the session then spawns. Done names the reviewer on haiku.
    LATE_HAIKU_DONE = "> **Done** BUILT the guard, PR #5 (reviewer haiku)\n> **Next** Unstarted: none"

    @staticmethod
    def notice_record(n, shape, summary=None):
        """Background spawn n's completion notice in `shape`: "attachment" is the queued command a turn holds mid-turn;
        "user" is the same notice text as a user record, which starts a turn; "peer" is the same text inside a peer
        note, the way a lane's message carries it."""
        notice = background_agent_done(n, summary=summary)
        if shape == "attachment":
            return notice
        if shape == "peer":
            return peer_msg(notice["attachment"]["prompt"])
        return {"type": "user", "isSidechain": False,
                "message": {"role": "user", "content": [{"type": "text", "text": notice["attachment"]["prompt"]}]}}

    def late_turn(self, shape, notice_first=False, repeat=None):
        """The owner's turn: a background reviewer on haiku is launched, then the session's last report, then the
        reviewer's completion (before the report when `notice_first`), then a sonnet fix check. `repeat`, with
        `notice_first`, is the same notice block again after the report, in that shape: a repeat of a notice that
        landed before the report. Returns the records and the records the scope check reads by identity."""
        launch = background_agent_launch(self.REVIEWER_HAIKU_ROUND1, 0)
        report = assistant_text(self.PRIOR_BUILDER_REPORT)
        first = self.notice_record(0, shape)
        fix = keyed_spawn(self.REVIEWER_FIX_VERIFIER_MARKER, 1)
        again = self.notice_record(0, repeat) if repeat else None
        before = [first, report] if notice_first else [report, first]
        records = [human("do the task")] + launch + before + ([again] if again else []) + fix
        return records, {"launch": launch[0], "first": first, "report": report, "fix": fix[0], "again": again}

    def assert_window(self, records, report, inside, outside):
        """The fixture's own scope, read before the verdict (P7). The window is the records after `report`, the session's
        last report. Each record in `inside` must sit after it, and each in `outside` before it, by identity."""
        at = next(i for i, rec in enumerate(records) if rec is report)
        window = records[at + 1:]
        for rec in inside:
            self.assertTrue(any(rec is w for w in window),
                            "fixture error: a record meant for the window sits before it")
        for rec in outside:
            self.assertFalse(any(rec is w for w in window),
                             "fixture error: a record meant before the report sits in the window")

    def test_dm_green_background_completion_after_report_counts_passes(self):
        # Red on the old code: the window holds the sonnet fix check, but not the haiku reviewer that ran in it. Its
        # completion lands in the window, so its haiku counts there and Done's "reviewer haiku" passes. Both notice
        # shapes are judged, so a fix that reads one shape only fails the other.
        for shape in ("attachment", "user"):
            with self.subTest(shape=shape):
                records, m = self.late_turn(shape)
                self.assert_window(records, m["report"], inside=[m["first"], m["fix"]], outside=[m["launch"]])
                out = self.stop(records, self.LATE_HAIKU_DONE)
                reason = (out or {}).get("reason", "")
                self.assertNotIn(RG.WRONG_NAME_MARK, reason,
                                 "a background reviewer's completion lands in the window, so its haiku counts for it, "
                                 "yet Done's reviewer haiku is refused (%s notice): %r" % (shape, reason))
                self.assertIsNone(out, "Done's reviewer haiku is refused on a %s notice: %r" % (shape, reason))

    def test_dm_green_resumed_agent_second_completion_counts_passes(self):
        # Pin: the agent's first notice is its interim one, whose summary ends with the waiting text, and it lands before
        # the report. The resume's run then completes in the window with a summary of its own: a later notice with
        # different text, which counts. The window holds the resumed haiku run beside the sonnet fix check, so Done's
        # "reviewer haiku" passes. The mutant that stops every window notice from counting refuses it.
        from shared_names import AGENT_WAITING_TEXT  # noqa: E402  the one home of the waiting notice's text (hooks/shared_names.py)
        self.assertTrue(AGENT_WAITING_TEXT, "fixture error: the waiting text is unset")
        launch = background_agent_launch(self.REVIEWER_HAIKU_ROUND1, 0)
        first = background_agent_done(0, summary='Agent "review" ' + AGENT_WAITING_TEXT)
        report = assistant_text(self.PRIOR_BUILDER_REPORT)
        resume = background_agent_resume(launch)
        second = background_agent_done(0, summary='Agent "review" resumed and completed')
        fix = keyed_spawn(self.REVIEWER_FIX_VERIFIER_MARKER, 1)
        records = [human("do the task")] + launch + [first, report] + resume + [second] + fix
        self.assert_window(records, report, inside=[resume[0], second, fix[0]], outside=[launch[0], first])
        out = self.stop(records, self.LATE_HAIKU_DONE)
        reason = (out or {}).get("reason", "")
        self.assertNotIn(RG.WRONG_NAME_MARK, reason,
                         "the resumed reviewer's second completion lands in the window, so its haiku counts for it, "
                         "yet Done's reviewer haiku is refused: %r" % reason)
        self.assertIsNone(out, "Done's reviewer haiku is refused after the resume's completion: %r" % reason)

    def test_dm_red_background_agent_finished_before_report_blocks(self):
        # Pin: a background reviewer whose completion lands before the report is no spawn of the window. Done's "reviewer
        # haiku" stays refused beside the window's sonnet check. This is the case above with its notice moved before the
        # report (P2 control). The mutant that makes the whole transcript the window passes it, so it is red there.
        for shape in ("attachment", "user"):
            with self.subTest(shape=shape):
                records, m = self.late_turn(shape, notice_first=True)
                self.assert_window(records, m["report"], inside=[m["fix"]], outside=[m["launch"], m["first"]])
                out = self.stop(records, self.LATE_HAIKU_DONE)
                self.assertIsNotNone(out, "Done named reviewer haiku, which no window reviewer ran, and passed "
                                          "(%s notice)" % shape)
                self.assertIn("'reviewer haiku' matches no reviewer spawn, which ran sonnet", out["reason"],
                              "the refusal names another cause (%s notice): %r" % (shape, out["reason"]))
        # A repeat of that notice in the window counts for nothing either. The same block arrives again after the report,
        # as a queued command, a user record or a peer note, beside the window's sonnet fix check. Done's "reviewer haiku"
        # is refused as on the old code: the window's models come from its own notices and spawns only.
        for repeat in ("attachment", "user", "peer"):
            with self.subTest(repeat=repeat):
                records, m = self.late_turn("attachment", notice_first=True, repeat=repeat)
                self.assert_window(records, m["report"], inside=[m["again"], m["fix"]],
                                   outside=[m["launch"], m["first"]])
                out = self.stop(records, self.LATE_HAIKU_DONE)
                self.assertIsNotNone(out, "a repeat of a notice that landed before the report counted for the window, "
                                          "so Done's reviewer haiku passed beside the window's sonnet (%s repeat)" % repeat)
                self.assertIn("'reviewer haiku' matches no reviewer spawn, which ran sonnet", out["reason"],
                              "the refusal names another cause (%s repeat): %r" % (repeat, out["reason"]))

    LATE_SONNET_DONE = "> **Done** BUILT the guard, PR #5 (reviewer sonnet)\n> **Next** Unstarted: none"

    def unspawned_late_turn(self, shape):
        """Turn 1 ran a reviewer sonnet, launched a reviewer haiku in the background, then reported. The owner's next
        message starts turn 2, which spawns nothing: the haiku's completion lands there, so the window holds no reviewer
        spawn. Returns the records and the records the scope checks read by identity."""
        early = keyed_spawn(self.REVIEWER_SONNET_EARLY, 1)
        launch = background_agent_launch(self.REVIEWER_HAIKU_ROUND1, 0)
        report = assistant_text(self.PRIOR_BUILDER_REPORT)
        owner = human("the owner's next message")
        late = self.notice_record(0, shape)
        records = [human("do the task")] + early + launch + [report, owner, late]
        return records, {"early": early[0], "launch": launch[0], "report": report, "owner": owner, "late": late}

    def test_dm_red_late_completion_does_not_judge_an_unspawned_role(self):
        # Red on the old code: the haiku reviewer's completion lands in a window with no reviewer spawn. The window's
        # map then counts the reviewer as a role that ran haiku, and Done's "reviewer sonnet", which the turn's earlier
        # reviewer ran, is refused. A late completion may only widen a role the window spawned, so the old code's
        # window, which holds no reviewer, judges none and passes the name. Both notice shapes are judged.
        for shape in ("attachment", "user"):
            with self.subTest(shape=shape):
                records, m = self.unspawned_late_turn(shape)
                self.assert_window(records, m["report"], inside=[m["owner"], m["late"]],
                                   outside=[m["early"], m["launch"]])
                at_owner = next(i for i, rec in enumerate(records) if rec is m["owner"])
                self.assertEqual(RG.spawn_models(records[at_owner + 1:]), {}, "fixture error: the turn holds a spawn")
                self.assertEqual(self.window_models(records), {}, "fixture error: the window holds a reviewer spawn")
                out = self.stop(records, self.LATE_SONNET_DONE)
                self.assertIsNone(out, "a late haiku completion made the window judge the reviewer role, so Done's "
                                       "reviewer sonnet was refused (%s notice): %r" % (shape, (out or {}).get("reason")))


# The turns an Unstarted row is judged in: a builder turn, then the turns that spawned no builder. Each turn is
# (label, spawns, the Done line that names only what it spawned). The Unstarted line is owed only after a builder, but
# a reply that holds the line is judged in every turn.
BUILDER_SPAWN = {"subagent_type": "builder", "prompt": "build it"}
REVIEWER_SPAWN = {"subagent_type": "reviewer", "model": "sonnet", "prompt": "Round 2 of 3"}
TEST_AUTHOR_SPAWN = {"subagent_type": "test-author", "model": "sonnet", "prompt": "write the cases"}
OTHER_DONE = "> **Done** OTHER read the code, no commit\n"
# Each turn row is (label, spawns, Done line, run_stop options). The options say whether the turn landed (a git or gh
# write) and whether it read files first.
BUILDER_TURN = ("a builder", [BUILDER_SPAWN], "> **Done** BUILT the guard, PR #5 (builder sonnet)\n", {})
NO_BUILDER_TURNS = (
    ("a reviewer", [REVIEWER_SPAWN], "> **Done** BUILT the guard, PR #5 (reviewer sonnet)\n", {}),
    ("a test-author", [TEST_AUTHOR_SPAWN], "> **Done** BUILT the cases, PR #5 (test-author sonnet)\n", {}),
    ("no spawn", [], "> **Done** BUILT the guard, PR #5\n", {}),
)
ALL_TURNS = (BUILDER_TURN,) + NO_BUILDER_TURNS
# Turns that land nothing. The owner check judges them; the shared-file and missing-line checks judge landed turns only.
UNLANDED_TURNS = (
    ("no spawn, no write", [], OTHER_DONE, {"landed": False}),
    ("after a builder spawn", [BUILDER_SPAWN], OTHER_DONE, {"landed": False}),
    ("after reads only", [], OTHER_DONE, {"landed": False, "reads": True}),
)
OWNER_TURNS = ALL_TURNS + UNLANDED_TURNS


class UnstartedItemsTests(unittest.TestCase):
    """reports-name-unstarted-items, in report_guard.py's Stop hook."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=RUN_FOLDER)  # test-temp-standard: this run's folder
        self.addCleanup(self.tmp.cleanup)

    def verdict(self, reply, spawns, config=None, **turn):
        return self.run_stop(reply, spawns, config, **turn)[0]

    def run_stop(self, reply, spawns, config=None, session_id=None, landed=True, reads=False):
        """(the Stop's decision or None, the Stop's stderr). `config` is this Stop's CLAUDE_CONFIG_DIR, so its guard.log
        is read from the case's own folder. `session_id`, when given, is the hook's own session id. `landed=False`
        leaves out the git commit; `reads=True` adds a Read and a Bash ls before the reply."""
        records = [human("do the task")]
        for spawn in spawns:
            records += [tool_use_msg("Agent", spawn), tool_result_msg()]
        if reads:
            records += [tool_use_msg("Read", {"file_path": "/x"}), tool_result_msg(),
                        tool_use_msg("Bash", {"command": "ls"}), tool_result_msg()]
        if landed:
            records += [tool_use_msg("Bash", {"command": "git commit -m x"}), tool_result_msg()]
        records += [assistant_text(reply)]
        path = write_transcript(records, self.tmp.name)
        hook = {"hook_event_name": "Stop", "transcript_path": path, "stop_hook_active": False}
        if session_id is not None:
            hook["session_id"] = session_id
        env = dict(os.environ, CLAUDE_CODE_SUBAGENT_MODEL="sonnet")
        if config is not None:
            env["CLAUDE_CONFIG_DIR"] = config
        run = run_guard(REPORT_GUARD, hook, env=env)
        self.assertEqual(run.returncode, 0, run.stderr)
        return (json.loads(run.stdout) if run.stdout.strip() else None), run.stderr

    BUILDER = {"subagent_type": "builder", "prompt": "build it"}
    DONE = "> **Done** BUILT the guard, PR #5 (builder sonnet)\n"
    # The owner was asked: an Input Needed item that is not none (decision guard-remedy-not-to-owner, "Owner check").
    ASKED = "> **Input Needed** Lint-stub batch slot, for your pick.\n"

    def test_un_red_builder_turn_without_line_blocks(self):
        rows = [
            # Catches: a builder turn whose Next names no unstarted items passes.
            self.DONE + "> **Next** merge the batch",
            # Catches: the word alone, with no colon, is read as the line.
            self.DONE + "> **Next** Unstarted items wait on the batch",
            # Catches: the line outside the report blockquote counts.
            "Unstarted: none\n\n" + self.DONE + "> **Next** merge the batch",
        ]
        for reply in rows:
            with self.subTest(reply=reply):
                out = self.verdict(reply, [self.BUILDER])
                self.assertEqual(out["decision"], "block")
                self.assertIn("Unstarted guard", out["reason"])

    def test_un_red_prefixed_builder_turn_without_line_blocks(self):
        # A plugin-prefixed builder spawn is a builder spawn, so its turn needs the Unstarted line. Control: the plain
        # builder in test_un_red_builder_turn_without_line_blocks, with the same reply.
        prefixed = {"subagent_type": "cs-build:builder", "model": "sonnet", "prompt": "build it"}
        out = self.verdict(self.DONE + "> **Next** merge the batch", [prefixed])
        self.assertIsNotNone(out, "a cs-build:builder turn with no Unstarted line passed")
        self.assertEqual(out["decision"], "block")
        self.assertIn("Unstarted guard", out["reason"])

    def test_un_green_line_forms_pass(self):
        rows = [
            self.DONE + "> **Next** Unstarted: none",
            self.DONE + "> **Next**\n> - merge the batch\n> - Unstarted: c41, the lint lane, waits on the brake",
            self.DONE + "> **Next** merge the batch\n> Unstarted: none",
            self.DONE + "> **Next:** Unstarted: none",
            self.DONE + "> **Next** merge the batch; Unstarted: none",
            self.DONE + "> **Next** unstarted: none",
        ]
        for reply in rows:
            with self.subTest(reply=reply):
                self.assertIsNone(self.verdict(reply, [self.BUILDER]))

    def test_un_false_alarm_no_builder_passes(self):
        rows = [
            # Control: a solo turn, or one that spawned only a reviewer or a test-author, with no Unstarted line passes.
            ([], "> **Done** BUILT the guard, PR #5\n> **Next** none"),
            ([REVIEWER_SPAWN], "> **Done** BUILT the guard, PR #5 (reviewer sonnet)\n> **Next** none"),
            ([TEST_AUTHOR_SPAWN], "> **Done** BUILT the cases, PR #5 (test-author sonnet)\n> **Next** none"),
            # Control: only the Unstarted line is judged. A Next that waits on a PR, with no such line, passes.
            ([REVIEWER_SPAWN], "> **Done** BUILT the guard, PR #5 (reviewer sonnet)\n> **Next** merge once PR #4698 merges"),
        ]
        for spawns, reply in rows:
            with self.subTest(reply=reply):
                self.assertIsNone(self.verdict(reply, spawns))

    def assert_refused_for_shared_file(self, rows, turns=(BUILDER_TURN,)):
        """Each (reply, cause) row must block on the Unstarted guard's shared-file reason, in each turn row of
        (label, spawns, done, options). A row's own Done line is the builder's, and each turn swaps in its own."""
        for reply, cause in rows:
            for label, spawns, done, opts in turns:
                turn = reply.replace(self.DONE, done, 1)
                with self.subTest(cause=cause, turn=label):
                    out = self.verdict(turn, spawns, **opts)
                    self.assertIsNotNone(out, "%s in %s: the turn passed" % (cause, label))
                    self.assertEqual(out["decision"], "block", "%s in %s: %r" % (cause, label, out))
                    self.assertIn("Unstarted guard", out["reason"], "%s in %s: %r" % (cause, label, out))
                    self.assertIn("shared file", out["reason"].lower(), "%s in %s: %r" % (cause, label, out))

    def assert_refused_for_owner(self, rows, turns=(BUILDER_TURN,)):
        """Each (reply, cause) row must block on the owner check's reason (UNSTARTED_OWNER_REASON), in each turn row of
        (label, spawns, done, options). A row's own Done line is the builder's, and each turn swaps in its own."""
        for reply, cause in rows:
            for label, spawns, done, opts in turns:
                turn = reply.replace(self.DONE, done, 1)
                with self.subTest(cause=cause, turn=label):
                    out = self.verdict(turn, spawns, **opts)
                    self.assertIsNotNone(out, "%s in %s: the turn passed" % (cause, label))
                    self.assertEqual(out["decision"], "block", "%s in %s: %r" % (cause, label, out))
                    self.assertIn(RG.UNSTARTED_OWNER_REASON, out["reason"], "%s in %s: %r" % (cause, label, out))

    def test_un_red_wait_on_merge_without_shared_file_blocks(self):
        self.assert_refused_for_shared_file([
            # Catches: an item that waits on a PR, and names no file, passes the turn. A reviewer, a test-author or no
            # spawn passed it too, since the rule returned before it read the line.
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge",
             "a wait on a PR names no file"),
            # Catches: three items parked behind one PR with no code need pass a turn that spawned only a reviewer.
            (self.DONE + "> **Next** Unstarted: the naming changes, the removed check steps and the queue note all wait "
             "for PR #4698, because they edit the same files",
             "three items wait on a PR and name no file"),
            # Catches: the list form passes the same wait when it names no file.
            (self.DONE + "> **Next**\n> - merge the batch\n> - Unstarted: lint-stub, waits on another lane's merge",
             "a list item waits on a merge and names no file"),
            # Catches: the word "file" alone names no file, so the turn passes.
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679, which touches the report file",
             "the word file names no file"),
            # Catches: a wait with no parenthesis around the PR after it reaches that PR, so a paren-free wait is refused.
            (self.DONE + "> **Next** Unstarted: lint-stub undo after stop saving and PR #3679 held for weekly usage",
             "a wait with no parenthesis reaches the PR after it"),
            # Catches: a "waits" verb reaches a PR inside the parenthesis after it, so the wait is refused.
            (self.DONE + "> **Next** Unstarted: lint-stub, flaky-test waits (a debt in PR #3679)",
             "a wait verb reaches the PR in a parenthesis after it"),
        ], turns=ALL_TURNS)

    def test_un_red_shared_file_only_wait_blocks(self):
        self.assert_refused_for_shared_file([
            # Catches: a wait on a PR that names a file with a slash passes the turn. Naming the shared file is not a
            # checkable wait: only a code need or a measured conflict on that file is.
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge, both touch lint/report_guard.py",
             "a shared file named by a path with a slash"),
            # Catches: a bare file name with an extension is a shared file too, so a slash-only match fails here.
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge, both touch CLAUDE.md",
             "a bare file name with an extension"),
            # Catches: a Makefile named as the shared file has no extension, and the wait still passes the turn.
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge, both touch the Makefile",
             "a Makefile named as the shared file"),
            # Catches: an extension of seven letters is a shared file too, and the wait still passes the turn.
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge, both touch project.pbxproj",
             "project.pbxproj named as the shared file"),
            # Catches: the list form passes the same shared-file wait when the item is a bullet.
            (self.DONE + "> **Next**\n> - merge the batch\n> - Unstarted: lint-stub waits on PR #3679, both touch "
             "lint/report_guard.py",
             "a list item waits on a PR and names only a shared file"),
        ], turns=ALL_TURNS)

    def test_un_green_none_brake_owner_and_unbriefed_waits_pass(self):
        rows = [
            # Catches: "none" names no waiting item, so it needs no file and must pass.
            self.DONE + "> **Next** Unstarted: none",
            # Catches: a wait on the load brake names no merge or PR, so it needs no file.
            self.DONE + "> **Next** Unstarted: lint-stub, waits on the load brake",
            # Catches: a wait on the owner names no merge or PR, so it needs no file. The owner is asked in Input Needed.
            self.DONE + self.ASKED + "> **Next** Unstarted: lint-stub, waits on the owner's ruling",
            # Catches: a lane not yet briefed names no merge or PR, so it needs no file.
            self.DONE + "> **Next** Unstarted: lint-stub, not briefed yet",
            # Catches: a test only the owner can run names no merge or PR, so it needs no file. He is asked in Input Needed.
            self.DONE + self.ASKED + "> **Next** Unstarted: lint-stub, waits on a test only the owner can run",
        ]
        for reply in rows:
            for label, spawns, done, opts in ALL_TURNS:
                with self.subTest(reply=reply, turn=label):
                    self.assertIsNone(self.verdict(reply.replace(self.DONE, done, 1), spawns, **opts))

    def test_un_red_grant_does_not_exempt_a_wait_on_a_pr(self):
        self.assert_refused_for_shared_file([
            # Catches: the owner exemption reads any "owner" word, so a PR wait with an owner review after it passes.
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge, owner reviews after",
             "an owner word after a PR wait exempts it"),
        ])

    def test_un_red_wait_without_merge_word_or_on_wrapped_line_blocks(self):
        self.assert_refused_for_shared_file([
            # Catches: a PR number with no PR or merge word reads as no wait, so the turn passes.
            (self.DONE + "> **Next** Unstarted: lint-stub waits on #3679, the lint batch",
             "a bare PR number is not read as a wait"),
            # Catches: a wait on another lane's landing reads as no wait, so the turn passes.
            (self.DONE + "> **Next** Unstarted: lint-stub waits for lane ci-wait-no-ci-repo to land",
             "a wait for another lane to land is not read as a wait"),
            # Catches: only the first line of an item is read, so a wait on a wrapped second line passes.
            (self.DONE + "> **Next** Unstarted: lint-stub, the lint lane,\n> waits on PR #3679 to merge",
             "a wait on a wrapped second line is not read"),
            # Catches: "e.g." reads as a file name, so a wait with only "e.g." after it passes.
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge, e.g. after the review",
             "e.g. is read as a shared file"),
        ])

    def test_un_green_indented_unstarted_none_sub_bullet_passes(self):
        # Catches: an indented "Unstarted: none" sub-bullet is read as no Unstarted line, so the turn is refused.
        reply = self.DONE + "> **Next**\n> - merge the batch\n>   - Unstarted: none"
        out = self.verdict(reply, [self.BUILDER])
        self.assertIsNone(out, "an indented Unstarted: none sub-bullet is refused: %r" % (out,))

    def test_un_green_none_with_merged_passes(self):
        rows = [
            # Catches: "none" names no waiting item, so a "merged" after it must not refuse the line.
            (self.DONE + "> **Next** Unstarted: none, all merged", "Unstarted: none, all merged"),
            # Catches: a "started after PR merged" note after "none" is read as a wait on that PR, so the
            # turn is refused.
            (self.DONE + "> **Input Needed** None.\n> **Next** Unstarted: none - all started after PR #3679 merged",
             "none, all started after PR #3679 merged"),
        ]
        for reply, cause in rows:
            with self.subTest(cause=cause):
                out = self.verdict(reply, [self.BUILDER])
                self.assertIsNone(out, "%s is refused: %r" % (cause, out))

    def test_un_green_measured_conflict_names_its_file_and_passes(self):
        # Catches: a measured conflict on a named file is checkable, so the wait passes, whichever file form is named.
        self.assert_passes_unstarted([
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge; measured conflict in "
             "lint/report_guard.py", "a measured conflict on a path with a slash"),
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge; merge-tree shows a conflict in "
             "CLAUDE.md", "a merge-tree conflict on a bare file name"),
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge; measured conflict in the Makefile",
             "a measured conflict on a Makefile"),
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge; measured conflict in "
             "project.pbxproj", "a measured conflict on a seven-letter extension"),
        ], turns=ALL_TURNS)

    def test_un_red_measured_word_without_a_file_blocks(self):
        self.assert_refused_for_shared_file([
            # Catches: the word measured with no file named passes the turn, so the conflict is not checkable.
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge; measured, no file named",
             "measured with no file named"),
            # Catches: "e.g." after the measured word is read as a file, so the wait passes the turn.
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge; measured conflict, e.g. after "
             "the review", "e.g. after the measured word is read as a file"),
        ])

    def test_un_green_code_need_with_a_named_symbol_passes(self):
        # Catches: a wait that needs the PR's code, and names the symbol it builds on, passes the turn.
        self.assert_passes_unstarted([
            (self.DONE + "> **Next** Unstarted: lint-stub needs PR #3916's code: `has_nested_git`",
             "a need for PR code that names its symbol"),
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3916 to merge; it needs PR #3916's code: "
             "`has_nested_git`", "a wait on the PR that also names the code it needs"),
        ], turns=ALL_TURNS)

    def test_un_red_code_need_without_a_symbol_or_with_only_a_file_blocks(self):
        self.assert_refused_for_shared_file([
            # Catches: a need for PR code that names no symbol passes the turn, so nothing checkable is named.
            (self.DONE + "> **Next** Unstarted: lint-stub needs PR #3916's code",
             "a need for PR code that names no symbol"),
            # Catches: a file named beside a need for PR code, with no symbol, passes the turn.
            (self.DONE + "> **Next** Unstarted: lint-stub needs PR #3916's code, both touch lint/report_guard.py",
             "a need for PR code with only a shared file named"),
        ])

    def test_un_refusal_reason_names_no_pr_or_file(self):
        # Control: the refusal's reason names neither the PR nor the file, so the remedy does not point at the target.
        out = self.verdict(self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge", [self.BUILDER])
        self.assertIsNotNone(out, "the turn passed")
        self.assertEqual(out["decision"], "block", "%r" % (out,))
        self.assertNotRegex(out["reason"], r"#\d|\b[\w-]+\.[A-Za-z]{1,9}\b|/",
                            "the refusal names a PR or a file: %r" % (out["reason"],))

    def assert_passes_unstarted(self, rows, turns=(BUILDER_TURN,)):
        """Each (reply, cause) row must pass the Unstarted guard, with no refusal of any kind, in each turn."""
        for reply, cause in rows:
            for label, spawns, done, opts in turns:
                with self.subTest(cause=cause, turn=label):
                    out = self.verdict(reply.replace(self.DONE, done, 1), spawns, **opts)
                    self.assertIsNone(out, "%s in %s: the turn was refused: %r" % (cause, label, out))

    def assert_no_unstarted_refusal(self, rows, turns=(BUILDER_TURN,)):
        """Each (reply, cause) row must not block on an Unstarted reason, in each turn row of (label, spawns, done,
        options). Another guard's block of the same reply is not judged here."""
        for reply, cause in rows:
            for label, spawns, done, opts in turns:
                turn = reply.replace(self.DONE, done, 1)
                with self.subTest(cause=cause, turn=label):
                    out = self.verdict(turn, spawns, **opts)
                    reason = (out or {}).get("reason", "")
                    for unstarted in (RG.UNSTARTED_OWNER_REASON, RG.UNSTARTED_FILE_REASON):
                        self.assertNotIn(unstarted, reason, "%s in %s: %r" % (cause, label, out))

    def test_un_shared_path_names_the_shared_file(self):
        # Control: the same wait with no file is refused.
        self.assert_refused_for_shared_file([
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge",
             "control: a wait on a PR names no file"),
        ])
        self.assert_passes_unstarted([
            # Catches: an extensionless file in a folder, bin/merge, is not read as the measured conflict's file.
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge; measured conflict in bin/merge",
             "an extensionless file in a folder, bin/merge"),
            # Catches: an extensionless file in a folder, bin/verdict, is not read as the measured conflict's file.
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge; measured conflict in bin/verdict",
             "an extensionless file in a folder, bin/verdict"),
            # Catches: a dotfile, .gitignore, is not read as the measured conflict's file.
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge; measured conflict in .gitignore",
             "a dotfile, .gitignore"),
            # Catches: a folder named with a trailing slash, lint/, is not read as the measured conflict's path.
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge; measured conflict in lint/",
             "a folder with a trailing slash, lint/"),
            # Catches: a folder path with a slash inside, docs/decisions, is not read as the measured conflict's path.
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge; measured conflict in "
             "docs/decisions", "a folder path, docs/decisions"),
        ])

    def test_un_none_forms_name_no_waiting_item(self):
        # Control: a plain none with merged after it passes.
        self.assert_passes_unstarted([
            (self.DONE + "> **Next** Unstarted: none, all merged", "control: a plain none with merged after it"),
        ])
        self.assert_passes_unstarted([
            # Catches: a bold none, **none**, is read as a waiting item, so the turn is refused.
            (self.DONE + "> **Next** Unstarted: **none**, every PR merged", "a bold none, **none**"),
            # Catches: a parenthesised none, (none), is read as a waiting item, so the turn is refused.
            (self.DONE + "> **Next** Unstarted: (none) - all PRs merged", "a parenthesised none, (none)"),
            # Catches: "nothing" says no item waits, but the word is read as a waiting item, so the turn is refused.
            (self.DONE + "> **Next** Unstarted: nothing, all PRs merged", "the word nothing, for no item"),
        ])

    def test_un_bullet_under_unstarted_line_names_the_shared_file(self):
        # Control: the same wait on the Unstarted line is refused.
        self.assert_refused_for_shared_file([
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge",
             "control: the wait on the Unstarted line names no file"),
        ])
        self.assert_refused_for_shared_file([
            # Catches: a bullet under a bare Unstarted line is not read, so a wait in it passes the turn.
            (self.DONE + "> **Next**\n> Unstarted:\n> - lint-stub waits on PR #3679 to merge",
             "a bullet under a bare Unstarted line names no file"),
            # Catches: a bullet under an Unstarted line with no item on it is not read, so the wait passes.
            (self.DONE + "> **Next** Unstarted:\n> - lint-stub waits on PR #3679 to merge",
             "a bullet under an Unstarted line with no item on it names no file"),
        ])

    def test_un_landing_wait_without_shared_file_blocks(self):
        # Control: a wait for another lane to land is refused.
        self.assert_refused_for_shared_file([
            (self.DONE + "> **Next** Unstarted: lint-stub waits for lane ci-wait-no-ci-repo to land",
             "control: a wait for a lane to land names no file"),
        ])
        self.assert_refused_for_shared_file([
            # Catches: a wait on another lane's landing, named with "landing", passes the turn.
            (self.DONE + "> **Next** Unstarted: lint-stub waits on lane X landing",
             "a wait on lane X landing names no file"),
            # Catches: a wait on the landing of a lane, named with the noun, passes the turn.
            (self.DONE + "> **Next** Unstarted: lint-stub waits on the landing of lane X",
             "a wait on the landing of lane X names no file"),
            # Catches: a wait after the batch lands, named with "lands", passes the turn.
            (self.DONE + "> **Next** Unstarted: lint-stub waits after the batch lands",
             "a wait after the batch lands names no file"),
            # Catches: a wait once a lane has landed, named with "landed", passes the turn.
            (self.DONE + "> **Next** Unstarted: lint-stub waits once lane X has landed",
             "a wait once lane X has landed names no file"),
            # Catches: "part 2" is another lane's part, not the lane's own, so a wait until it lands names no file.
            (self.DONE + "> **Next** Unstarted: lint-stub waits until part 2 lands",
             "a wait until part 2 of another lane lands"),
        ])

    def test_un_red_backticked_file_name_is_not_a_symbol(self):
        # Catches: a backticked file name with a source suffix is read as the code need's symbol, so the wait passes.
        self.assert_refused_for_shared_file([
            (self.DONE + "> **Next** Unstarted: lint-stub needs PR #3916's code: `sweep.py`",
             "a Python file name as the symbol"),
            (self.DONE + "> **Next** Unstarted: lint-stub needs PR #3916's code: `run.sh`",
             "a shell file name as the symbol"),
            (self.DONE + "> **Next** Unstarted: lint-stub needs PR #3916's code: `ci.yml`",
             "a YAML file name as the symbol"),
        ])

    def test_un_red_backticked_path_with_a_slash_stays_refused(self):
        # Control: a backticked path with a slash is a file, so the need names no symbol and is refused today.
        self.assert_refused_for_shared_file([
            # Catches: a source file named by a path with a slash is read as a symbol, so the wait passes the turn.
            (self.DONE + "> **Next** Unstarted: lint-stub needs PR #3916's code: `lint/sweep.py`",
             "control: a path with a slash"),
            (self.DONE + "> **Next** Unstarted: lint-stub needs PR #3916's code: `bin/merge`",
             "control: an extensionless path with a slash"),
            # Catches: a command path with a source suffix is read as a symbol, so the wait passes the turn.
            (self.DONE + "> **Next** Unstarted: lint-stub needs PR #3916's code: `bin/hook-cap-test.py`",
             "a command path with a source suffix"),
            # Catches: a command path with no source suffix is read as a symbol, so the wait passes the turn.
            (self.DONE + "> **Next** Unstarted: lint-stub needs PR #3916's code: `bin/hook-cap-test`",
             "a command path with no source suffix"),
        ])

    def test_un_green_backticked_symbols_pass(self):
        # Control: symbols with an underscore, a dot or parentheses pass, and so does a four-letter word, as a symbol.
        self.assert_passes_unstarted([
            (self.DONE + "> **Next** Unstarted: lint-stub needs PR #3916's code: `reap_nested_clone`",
             "control: a symbol with an underscore"),
            (self.DONE + "> **Next** Unstarted: lint-stub needs PR #3916's code: `Host.merge`",
             "control: a dotted symbol"),
            (self.DONE + "> **Next** Unstarted: lint-stub needs PR #3916's code: `reap()`",
             "control: a call with parentheses"),
            (self.DONE + "> **Next** Unstarted: lint-stub needs PR #3916's code: `reap`",
             "a four-letter word that is no stop word is a symbol"),
        ])

    def test_un_red_backticked_common_word_is_not_a_symbol(self):
        # Catches: a backticked common word is read as the code need's symbol, so the wait passes.
        self.assert_refused_for_shared_file([
            (self.DONE + "> **Next** Unstarted: lint-stub needs PR #3916's code: `the`",
             "a short stop word"),
            (self.DONE + "> **Next** Unstarted: lint-stub needs PR #3916's code: `code`",
             "a four-letter stop word"),
            (self.DONE + "> **Next** Unstarted: lint-stub needs PR #3916's code: `it`",
             "a pronoun"),
        ])

    def test_un_green_plural_measured_conflicts_pass(self):
        # Control: the singular measured conflict passes today, and the plural names the same file.
        self.assert_passes_unstarted([
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge; measured conflict in "
             "lint/report_guard.py", "control: the singular measured conflict"),
            # Catches: the plural "measured conflicts in" is not read as a measured conflict, so the wait is refused.
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge; measured conflicts in "
             "lint/report_guard.py", "the plural measured conflicts"),
        ])

    def test_un_red_none_first_does_not_clear_the_items_after_it(self):
        # Control: a bare none passes.
        self.assert_passes_unstarted([
            (self.DONE + "> **Next** Unstarted: none", "control: a bare none"),
        ])
        self.assert_refused_for_shared_file([
            # Catches: a line that opens with "none" clears every item after it, so a wait that names no file passes.
            (self.DONE + "> **Next** Unstarted: none; lint-stub waits on PR #3679 to merge",
             "none first, then a wait that names no file"),
        ])

    def test_un_green_pr_named_for_context_with_no_wait_passes(self):
        self.assert_passes_unstarted([
            # Control: a lane not yet briefed names no PR, and passes today.
            (self.DONE + "> **Next** Unstarted: lint-stub, not briefed yet", "control: a lane not yet briefed"),
            # Catches: a PR named for context, with no wait, is read as a wait, so the turn is refused.
            (self.DONE + "> **Next** Unstarted: not briefed yet; PR 3916 merged",
             "a PR named for context after a not-briefed item"),
            (self.DONE + "> **Next** Unstarted: not briefed yet (PR 3916 merged at 10:35)",
             "a PR and its merge time, named for context"),
        ])

    def test_un_red_measured_conflict_in_a_non_file_is_refused(self):
        # Control: the same wait with a measured conflict in lint/report_guard.py passes
        # (test_un_green_measured_conflict_names_its_file_and_passes).
        self.assert_refused_for_shared_file([
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge; measured conflict in CI/CD",
             "CI/CD is not a file"),
        ])

    def test_un_red_item_is_judged_alone_beside_another_items_code_need(self):
        # Control: "it needs" continues the wait before it, and passes (test_un_green_code_need_with_a_named_symbol_passes).
        self.assert_refused_for_shared_file([
            # Catches: a wait with no reason passes when an item after the ";" names a code need.
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge; bin-x needs PR #3916's code: "
             "`reap_nested_clone`", "a wait with no reason beside another item's code need"),
            # Catches: another lane's need for the same PR's code clears a wait on that PR, so the turn passes.
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3916 to merge; bin-x needs PR #3916's code: "
             "`reap_nested_clone`", "a wait on PR 3916 beside another lane's need for PR 3916's code"),
        ])

    def test_un_red_file_only_wait_beside_a_code_need_is_refused(self):
        self.assert_refused_for_shared_file([
            # Catches: a wait that names only a shared file passes when an item after the ";" names a code need.
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge, both touch lint/report_guard.py; "
             "bin-x needs PR #3916's code: `reap_nested_clone`",
             "a file-only wait beside another item's code need"),
        ])

    def test_un_red_file_only_wait_beside_another_items_measured_phrase_is_refused(self):
        self.assert_refused_for_shared_file([
            # Catches: a file-only wait passes when an item after the ";" carries a measured conflict.
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge, both touch lint/report_guard.py; "
             "bin-x waits on PR #3680 to merge; measured conflict in lint/sweep.py",
             "a file-only wait beside another item's measured conflict"),
        ])

    def test_un_red_bullet_is_judged_alone(self):
        self.assert_refused_for_shared_file([
            # Catches: the bullets under a bare Unstarted line form one item, so a need in a later bullet clears the wait.
            (self.DONE + "> **Next**\n> Unstarted:\n> - lint-stub waits on PR #3679 to merge\n"
             "> - bin-x needs PR #3916's code: `reap_nested_clone`",
             "a wait bullet beside a code need bullet"),
        ])

    def test_un_green_each_item_with_its_own_reason_passes(self):
        self.assert_passes_unstarted([
            (self.DONE + "> **Next** Unstarted: lint-stub needs PR #3916's code: `reap_nested_clone`; "
             "bin-x waits for the load brake", "a code need, then a wait on the load brake"),
            (self.DONE + "> **Next**\n> Unstarted:\n> - lint-stub needs PR #3916's code: `reap_nested_clone`\n"
             "> - bin-x waits for the load brake", "the same two items as bullets"),
        ])

    def test_un_green_brake_owner_and_qag_waits_pass(self):
        self.assert_passes_unstarted([
            (self.DONE + "> **Next** Unstarted: lint-stub waits for the load brake", "a wait on the load brake"),
            (self.DONE + self.ASKED + "> **Next** Unstarted: lint-stub waits on your ruling on QAG",
             "a wait on the owner's ruling on QAG, with the owner asked"),
        ])

    def test_un_green_sub_bullet_code_need_belongs_to_its_wait_item(self):
        # Catches: a sub-bullet is judged as its own item, so the wait above it is refused. The item runs to its sub-bullets.
        self.assert_passes_unstarted([
            (self.DONE + "> **Next**\n> - Unstarted: lint-stub waits on PR #3916\n"
             ">   - needs PR #3916's code: `Sweep.reap_refs`",
             "a sub-bullet that names the code need of a wait on PR #3916"),
        ])

    def test_un_green_sub_bullet_measured_conflict_belongs_to_its_wait_item(self):
        # Catches: a sub-bullet that names a measured conflict is judged alone, so the wait above it is refused.
        self.assert_passes_unstarted([
            (self.DONE + "> **Next**\n> - Unstarted: lint-stub waits on PR #3916\n"
             ">   - measured conflict in lint/x.py",
             "a sub-bullet that names a measured conflict in a file"),
        ])

    def test_un_red_comma_joined_clauses_are_not_one_unit(self):
        self.assert_refused_for_shared_file([
            # Catches: a comma joins a code need to a file-only wait, so the code need clears the wait beside it.
            (self.DONE + "> **Next** Unstarted: lint-stub (needs PR #3916's code: `reap_refs`), bin-x (waits on PR #3680; "
             "both edit lint/x.py)",
             "a file-only wait joined by a comma to another item's code need"),
            # Catches: a comma joins a wait on a PR to a code need, so the code need clears the wait beside it.
            (self.DONE + "> **Next** Unstarted: lint-stub needs PR #3916's code: `reap_refs`, bin-x waits on PR #3680 "
             "to merge",
             "a PR wait joined by a comma to another item's code need"),
        ])

    def test_un_red_also_clause_after_a_code_need_is_a_new_item(self):
        self.assert_refused_for_shared_file([
            # Catches: a clause led by "also" continues the code need before it, so the wait after it passes.
            (self.DONE + "> **Next** Unstarted: lint-stub needs PR #3916's code: `reap_refs`; also bin-x waits on PR #3680",
             "a wait led by also after a code need"),
        ])

    def test_un_red_that_or_this_clause_after_a_code_need_is_a_new_item(self):
        self.assert_refused_for_shared_file([
            # Catches: a clause led by "that" continues the code need before it, so the wait after it passes.
            (self.DONE + "> **Next** Unstarted: lint-stub needs PR #3916's code: `reap_refs`; that bin-x waits on PR #3680 "
             "to merge",
             "a wait led by that after a code need"),
            # Catches: a clause led by "this" continues the code need before it, so the wait after it passes.
            (self.DONE + "> **Next** Unstarted: lint-stub needs PR #3916's code: `reap_refs`; this bin-x waits on PR #3680 "
             "to merge",
             "a wait led by this after a code need"),
        ])

    def test_un_red_none_then_comma_does_not_clear_the_wait_after_it(self):
        self.assert_refused_for_shared_file([
            # Catches: "none" before a comma clears the clause after it, so a wait on a PR passes the turn.
            (self.DONE + "> **Next** Unstarted: none, lint-stub waits on PR #3679 to merge",
             "none followed by a comma, then a wait on a PR"),
        ])

    def test_un_green_i_measured_conflict_after_a_wait_passes(self):
        # Catches: "I measured a conflict in a file" after a PR wait is not read as the measured conflict, so it is refused.
        self.assert_passes_unstarted([
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge; I measured a conflict in lint/x.py",
             "a measured conflict in lint/x.py, after a wait on a PR"),
        ])

    def test_un_green_merge_tree_conflict_after_a_wait_passes(self):
        # Catches: "git merge-tree shows a conflict in a file" after a PR wait is not read as a conflict, so it is refused.
        self.assert_passes_unstarted([
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge; git merge-tree shows a conflict in "
             "lint/x.py",
             "a git merge-tree conflict in lint/x.py, after a wait on a PR"),
        ])

    def test_un_green_controls_for_the_wait_rules_pass(self):
        # Controls: these pass on the branch head and must still pass after the fix.
        self.assert_passes_unstarted([
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3916 to merge; it needs PR #3916's code: "
             "`Sweep.reap_refs`",
             "a wait on a PR, then the code it needs by name"),
            (self.DONE + "> **Next** Unstarted: docs lane, not briefed yet; PR #3916 merged",
             "a lane not briefed yet, then a PR named for context"),
            (self.DONE + "> **Next** Unstarted: lint-stub needs PR #3916's code: `reap_refs`, which the sweep calls",
             "a comma inside one item's reason"),
            (self.DONE + "> **Next** Unstarted: none", "a bare none"),
        ])

    def test_un_control_top_level_sibling_bullet_is_its_own_item(self):
        # Control: a sibling bullet at the same indent is its own item, so its code need does not clear the wait above it.
        self.assert_refused_for_shared_file([
            (self.DONE + "> **Next**\n> - Unstarted: lint-stub waits on PR #3916\n"
             "> - bin-x needs PR #3916's code: `Sweep.reap_refs`",
             "a sibling bullet's code need does not clear the wait above it"),
        ])

    # Four right Unstarted lines that the wait check refuses. One line per case, one assert each.

    def test_un_green_debt_checkin_cancel_on_merge_line_passes(self):
        # Catches: "merge" in the lane name, beside "starts when", makes the line a PR wait with no checkable part.
        line = ("checkin-cancel-on-merge: measured conflict in hooks/stall_watch.py with the stall-watch branch, "
                "starts when that builder pushes; draft-against-draft line, pace reader from PR spans: not briefed yet")
        out = self.verdict(self.DONE + "> **Next** Unstarted: " + line, [self.BUILDER])
        self.assertIsNone(out, "the checkin-cancel-on-merge line is refused: %r" % (out,))

    def test_un_green_debt_merge_tool_refactor_line_passes(self):
        # Catches: "merge" in the lane name, beside "needs", makes an owner wait on a file a PR wait.
        line = "merge-tool-refactor: needs the owner's pick (see bin/merge)"
        out = self.verdict(self.DONE + self.ASKED + "> **Next** Unstarted: " + line, [self.BUILDER])
        self.assertIsNone(out, "the merge-tool-refactor line is refused: %r" % (out,))

    def test_un_green_debt_pr_reader_line_passes(self):
        # Catches: "pr" in the lane name, beside "starts when", makes a brief wait a PR wait with no checkable part.
        line = "pr-reader (edits bin/pr.py): starts when the brief is ready"
        out = self.verdict(self.DONE + "> **Next** Unstarted: " + line, [self.BUILDER])
        self.assertIsNone(out, "the pr-reader line is refused: %r" % (out,))

    def test_un_green_debt_none_then_pr_awaits_review_line_passes(self):
        # Catches: a line that opens with "none" and then names a PR awaiting review, with no lane name, is refused.
        line = "none; all lanes started, PR #3916 awaits review"
        out = self.verdict(self.DONE + "> **Next** Unstarted: " + line, [self.BUILDER])
        self.assertIsNone(out, "the none-then-PR-awaits-review line is refused: %r" % (out,))

    def test_un_red_pr_wait_with_no_waiting_word_blocks(self):
        # Catches: a PR wait with no waiting word passes the turn, since the check reads a PR word only beside one.
        self.assert_refused_for_shared_file([
            (self.DONE + "> **Next** Unstarted: lane-x: dependent on PR #3916",
             "dependent on PR #3916, with no waiting word"),
            (self.DONE + "> **Next** Unstarted: lint-stub starts at PR #3916's merge",
             "starts at PR #3916's merge, with no waiting word"),
        ])

    def test_un_red_pr_wait_joined_to_a_code_need_blocks(self):
        # Catches: a code need for another PR, joined to a wait on this PR, clears the wait and the turn passes. A code
        # need covers only a wait on its own PR, so each row waits on #3679 and needs #3916's code.
        self.assert_refused_for_shared_file([
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge, and needs PR #3916's code: "
             "`reap_refs`", "and joins a code need to a PR wait"),
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge, it needs PR #3916's code: "
             "`reap_refs`", "a pronoun clause joins a code need to a PR wait"),
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge; the sweep reap stub needs "
             "PR #3916's code: `reap_refs`", "a lane name of more than three words joins a code need to a PR wait"),
        ])

    def test_un_green_conflicts_measured_in_a_file_passes(self):
        # Catches: "conflicts measured in" a file, the word order the measured-conflict phrase lacks, is refused.
        line = "lint-stub waits on PR #3679 to merge; conflicts measured in lint/report_guard.py"
        out = self.verdict(self.DONE + "> **Next** Unstarted: " + line, [self.BUILDER])
        self.assertIsNone(out, "conflicts measured in a file is refused: %r" % (out,))

    def test_un_red_backticked_template_and_build_names_are_not_symbols(self):
        # Catches: a backticked name ending .tmpl, .cmd, .vue or .mod is read as the code need's symbol, so the wait passes.
        self.assert_refused_for_shared_file([
            (self.DONE + "> **Next** Unstarted: lint-stub needs PR #3916's code: `page.tmpl`",
             "a template file name as the symbol"),
            (self.DONE + "> **Next** Unstarted: lint-stub needs PR #3916's code: `run.cmd`",
             "a command file name as the symbol"),
            (self.DONE + "> **Next** Unstarted: lint-stub needs PR #3916's code: `page.vue`",
             "a Vue file name as the symbol"),
            (self.DONE + "> **Next** Unstarted: lint-stub needs PR #3916's code: `model.mod`",
             "a mod file name as the symbol"),
        ])

    def test_un_control_wait_naming_only_a_shared_file_stays_refused(self):
        # Control: a wait that names only a shared file is not checkable, so it stays refused.
        self.assert_refused_for_shared_file([
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #12 to merge, both touch lint/report_guard.py",
             "control: a wait that names only a shared file"),
        ])

    def test_un_control_code_need_with_a_symbol_stays_green(self):
        # Control: a code need that names its symbol is checkable, so it stays green.
        out = self.verdict(self.DONE + "> **Next** Unstarted: lint-stub needs PR #12's code: `symbol`", [self.BUILDER])
        self.assertIsNone(out, "control: a code need with a symbol is refused: %r" % (out,))

    def test_un_control_measured_conflict_in_a_file_stays_green(self):
        # Control: a measured conflict in a named file is checkable, so it stays green.
        out = self.verdict(self.DONE + "> **Next** Unstarted: lint-stub waits on PR #12 to merge; "
                           "measured conflict in lint/report_guard.py", [self.BUILDER])
        self.assertIsNone(out, "control: a measured conflict in a file is refused: %r" % (out,))

    def test_un_red_pr_wait_worded_must_first_or_before_blocks(self):
        # Catches: a wait on a PR worded "must merge first", "must land first" or "must land before it starts" names
        # no file or symbol, and the turn passes. A "before" after a negation is a waiting word too.
        self.assert_refused_for_shared_file([
            (self.DONE + "> **Next** Unstarted: lint-stub, PR #3916 must merge first", "PR #3916 must merge first"),
            (self.DONE + "> **Next** Unstarted: lint-stub, (PR #3916 must land first)", "(PR #3916 must land first)"),
            (self.DONE + "> **Next** Unstarted: lint-stub, PR #3916 must land before it starts",
             "PR #3916 must land before it starts"),
            # Catches: "not before" waits on the PR after it, and names no file, so the turn passes.
            (self.DONE + "> **Next** Unstarted: lint-stub, red not before PR #809 merges",
             "a negated before waits on the PR after it"),
            # Catches: "not exist before" waits on a named lane's merge, and names no file, so the turn passes. A bare
            # "before merge" is the lane's own merge, so it is no wait on another lane.
            (self.DONE + "> **Next** Unstarted: lint-stub must not exist before the stamp lane merges",
             "a negated before waits on the stamp lane's merge"),
        ])

    def test_un_red_pr_wait_worded_blocks_or_blocker_or_batch_first_blocks(self):
        # Catches: a wait on a PR worded "blocks it" or "is the blocker", or on the batch worded "merges first", names
        # no file or symbol, and the turn passes.
        self.assert_refused_for_shared_file([
            (self.DONE + "> **Next** Unstarted: lint-stub, PR #3916 blocks it", "PR #3916 blocks it"),
            (self.DONE + "> **Next** Unstarted: lint-stub, PR #3916 is the blocker", "PR #3916 is the blocker"),
            (self.DONE + "> **Next** Unstarted: lint-stub, the batch merges first", "the batch merges first"),
        ])

    def test_un_control_pr_waits_worded_on_or_blocked_by_stay_refused(self):
        # Control: a wait on a PR, worded "waits on", "waiting on" or "blocked by", names no file, so it stays refused.
        self.assert_refused_for_shared_file([
            (self.DONE + "> **Next** Unstarted: lint-stub, waits on PR #3916 to merge",
             "control: waits on PR #3916 to merge"),
            (self.DONE + "> **Next** Unstarted: lint-stub, blocked by PR #3916", "control: blocked by PR #3916"),
            # Catches: "waiting on" is a waiting word, so a PR it names after a sentence end is refused.
            (self.DONE + "> **Next** Unstarted: lint-stub held for that grant line. Recovered: waiting on PR #3916's merge",
             "waiting on PR #3916's merge, after a sentence end"),
        ])

    def test_un_control_pr_context_owner_brake_and_file_waits_stay_green(self):
        # Control: a PR named for context, a wait on the owner or the load brake, or a wait that names a file, stays
        # green.
        self.assert_passes_unstarted([
            (self.DONE + "> **Next** Unstarted: lint-stub, not briefed yet", "control: not briefed yet"),
            (self.DONE + self.ASKED + "> **Next** Unstarted: lint-stub, waits for the owner's answer",
             "control: waits for the owner's answer, with the owner asked"),
            (self.DONE + "> **Next** Unstarted: lint-stub, waits on the load brake; PR #3916 merged",
             "control: a brake wait with PR #3916 merged for context"),
            (self.DONE + "> **Next** Unstarted: lint-stub, PR #3916 awaits review", "control: PR #3916 awaits review"),
            (self.DONE + "> **Next** Unstarted: lint-stub, builds on the delete rule in docs/decisions/x.md, "
             "which PR 3916 rewrites", "control: a named file, with PR 3916 for context"),
        ])

    def test_un_false_alarm_wait_on_merge_tool_or_owner_ruling_passes(self):
        # Catches: "merge" in a wait on the merge tool's ruling, or on a decision about the merge rule, reads as
        # a merge wait with no file, so the turn is refused. Each wait on the owner has him asked in Input Needed.
        self.assert_passes_unstarted([
            (self.DONE + "> **Next** Unstarted: lint-stub, waits for the merge tool's ruling",
             "a wait on the merge tool's ruling"),
            (self.DONE + self.ASKED + "> **Next** Unstarted: lint-stub, waits on the owner's ruling about the merge rule",
             "a wait on the owner's ruling about the merge rule"),
            # Catches: a wait on the owner's yes or sign-off, with a merge after it, is a wait on that answer, so the turn
            # passes.
            (self.DONE + self.ASKED + "> **Next** Unstarted: lint-stub waits on your yes until the merge used a full run",
             "a wait until the merge, on your yes"),
            (self.DONE + self.ASKED + "> **Next** Unstarted: lint-stub waits on your sign-off until the merge used a full run",
             "a wait until the merge, on your sign-off"),
        ])
        # Catches: a bare wait on the owner's grant, with no Input Needed, is refused. It names no merge, but it does not
        # show that he was asked, so the owner check refuses it.
        self.assert_refused_for_owner([
            (self.DONE + "> **Next** Unstarted: lint-stub waits on your word",
             "a bare wait on your word, with no Input Needed"),
        ])

    def test_un_false_alarm_code_need_named_by_symbol_without_code_word_passes(self):
        # Catches: a need for a PR's helper, named by its symbol with no "code:" before it, is refused, though the item
        # names the symbol it builds on.
        self.assert_passes_unstarted([
            (self.DONE + "> **Next** Unstarted: lint-stub needs PR #3916's helper `reap_refs`",
             "a need for PR #3916's helper named by its symbol"),
        ])

    def test_un_false_alarm_owner_answer_on_a_pr_scope_passes(self):
        # Catches: a wait for the owner's answer on a PR's scope reads as a wait on the PR, so the turn is refused.
        self.assert_passes_unstarted([
            (self.DONE + self.ASKED + "> **Next** Unstarted: lint-stub waits for the owner's answer on PR #3916's scope",
             "a wait for the owner's answer on a PR's scope, with the owner asked"),
        ])

    def test_un_remedy_names_the_code_need_and_conflict_forms_and_no_real_pr_or_file(self):
        # Catches: the refusal names neither form the writer may use, so the writer cannot tell what to add, or it names
        # a real PR or file.
        out = self.verdict(self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge", [self.BUILDER])
        self.assertIsNotNone(out, "the turn passed")
        self.assertEqual(out["decision"], "block", "%r" % (out,))
        self.assertIn("needs PR #N's code: `symbol`", out["reason"],
                      "the refusal does not name the code need form: %r" % (out["reason"],))
        self.assertIn("measured conflict in <file>", out["reason"],
                      "the refusal does not name the measured conflict form: %r" % (out["reason"],))
        self.assertNotRegex(out["reason"], r"#\d|\b[\w-]+\.[A-Za-z]{1,9}\b|/",
                            "the refusal names a real PR or file: %r" % (out["reason"],))

    def test_un_red_passive_and_other_verb_pr_waits_block(self):
        # Catches: a PR wait worded in the passive, or with a verb other than "merge", names no file, and the turn passes.
        self.assert_refused_for_shared_file([
            (self.DONE + "> **Next** Unstarted: PR #3916 must be merged first", "must be merged first"),
            (self.DONE + "> **Next** Unstarted: PR #3916 should be merged before it", "should be merged before it"),
            (self.DONE + "> **Next** Unstarted: PR #3916 has to go first", "has to go first"),
            (self.DONE + "> **Next** Unstarted: PR #3916 goes in first", "goes in first"),
            (self.DONE + "> **Next** Unstarted: PR #3916 is queued ahead", "is queued ahead"),
            (self.DONE + "> **Next** Unstarted: PR #3916's merge must come first", "the merge must come first"),
        ])

    def test_un_red_pr_wait_with_no_pr_number_blocks(self):
        # Catches: a wait on a PR named by its lane or role, with no number, names no file, and the turn passes.
        self.assert_refused_for_shared_file([
            (self.DONE + "> **Next** Unstarted: " + line, line) for line in (
                "queued behind the stamp PR",
                "blocked by the stamp PR",
                "waits on the sweep PR",
                "waits for the stamp lane's PR",
                "queued behind the PR",
            )
        ])

    def test_un_red_grant_words_do_not_exempt_a_pr_wait_block(self):
        # Catches: an owner word in a wait on a PR's merge is read as an owner wait, so the turn passes.
        self.assert_refused_for_shared_file([
            (self.DONE + "> **Next** Unstarted: waits until the owner merges #3916",
             "waits until the owner merges #3916"),
            (self.DONE + "> **Next** Unstarted: waits for the owner to merge PR #3916",
             "waits for the owner to merge PR #3916"),
            (self.DONE + "> **Next** Unstarted: waits for the grant lane PR #3916",
             "waits for the grant lane PR #3916"),
            (self.DONE + "> **Next** Unstarted: waits until owner-page PR #3916 merges",
             "waits until owner-page PR #3916 merges"),
        ])

    def test_un_green_pr_word_and_owner_controls_pass(self):
        # Control: a `pr-reader` tool name with no wait word, a "none" after the PR word, and an owner's answer or
        # ruling with no PR, name no waiting item, so they stay green.
        self.assert_passes_unstarted([
            (self.DONE + "> **Next** Unstarted: the `pr-reader` check runs on the report; ready now",
             "control: pr-reader as a tool name with no wait word"),
            # Catches: an owner named in brackets, with no wait word, is read as a wait on him, so the turn is refused.
            (self.DONE + "> **Input Needed** None.\n> **Next** Unstarted: simulator freeze (owner, 20:48 CST Dec 6)",
             "control: an owner named in brackets, with no wait word"),
            (self.DONE + "> **Next** Unstarted: PRs merged today: none", "control: none after the PR word"),
            (self.DONE + self.ASKED + "> **Next** Unstarted: waits on the owner's answer to QAO",
             "control: waits on the owner's answer to QAO, with the owner asked"),
            (self.DONE + self.ASKED + "> **Next** Unstarted: waits on the owner's ruling",
             "control: waits on the owner's ruling, with the owner asked"),
        ])

    def test_un_green_pr_forecast_brake_and_symbol_need_pass(self):
        # Catches: a PR named for a forecast, a PR that blocks nothing, a brake wait with a merged PR in brackets, or a
        # symbol need with the symbol before "from PR", is read as an unchecked PR wait, so the turn is refused.
        self.assert_passes_unstarted([
            (self.DONE + "> **Next** Unstarted: PR #3916 will merge today; next is the record",
             "a PR that will merge today is a forecast, not a wait"),
            (self.DONE + "> **Next** Unstarted: PR #3916 blocks nothing here; not briefed yet",
             "a PR that blocks nothing here is no wait"),
            (self.DONE + "> **Next** Unstarted: waits on the load brake (PR #3916 merged at 13:02)",
             "a brake wait with a merged PR in brackets"),
            (self.DONE + "> **Next** Unstarted: needs `merge_head` from PR #3916",
             "a symbol need with the symbol before from PR #3916"),
        ])

    def test_un_red_owner_wait_with_no_asked_owner_blocks(self):
        # Red without the owner check, or without it on the turns that land nothing: there those rows pass. A wait on
        # him is refused when no Input Needed item asks him, when Input Needed says none, or when the only cite is a
        # bare clock time, on every turn that reports.
        self.assert_refused_for_owner([
            # Catches: a wait on his word with no Input Needed passes the turn.
            (self.DONE + "> **Next** Unstarted: lint-stub waits on your word", "a wait on his word, no Input Needed"),
            (self.DONE + "> **Next** Unstarted: lint-stub waits on the owner's grant",
             "a wait on the owner's grant, no Input Needed"),
            # Catches: a none in Input Needed asks nothing, so the wait on his word passes the turn.
            (self.DONE + "> **Input Needed** None.\n> **Next** Unstarted: lint-stub waits on your word",
             "a wait on his word, Input Needed None."),
            (self.DONE + "> **Input Needed** Nothing from you now.\n> **Next** Unstarted: lint-stub waits on your word",
             "a wait on his word, Input Needed Nothing from you now."),
            # Catches: a bare clock time beside no asking word is no ask, so the wait passes the turn.
            (self.DONE + "> **Next** Unstarted: lint-stub waits on your word (07:02)",
             "a wait on his word, a bare 07:02 as the only cite"),
            # Catches: a wait on his pick, decision, device step or ruling passes the turn when Input Needed is None.
            (self.DONE + "> **Input Needed** None.\n> **Next** Unstarted: is held by your pick",
             "is held by your pick"),
            (self.DONE + "> **Input Needed** None.\n> **Next** Unstarted: is blocked by the owner's decision",
             "is blocked by the owner's decision"),
            (self.DONE + "> **Input Needed** None.\n> **Next** Unstarted: waits because your pick is needed",
             "waits because your pick is needed"),
            (self.DONE + "> **Input Needed** None.\n> **Next** Unstarted: waits as the owner decides",
             "waits as the owner decides"),
            (self.DONE + "> **Input Needed** None.\n> **Next** Unstarted: waits until you set the device up",
             "waits until you set the device up"),
            (self.DONE + "> **Input Needed** None.\n> **Next** Unstarted: until you order the device test",
             "until you order the device test"),
            (self.DONE + "> **Input Needed** None.\n> **Next** Unstarted: waits until he runs the device test",
             "waits until he runs the device test"),
            (self.DONE + "> **Input Needed** None.\n> **Next** Unstarted: waits on his ruling",
             "waits on his ruling"),
            (self.DONE + "> **Input Needed** None.\n> **Next** Unstarted: waits for the batch to finish and your pick",
             "waits for the batch to finish and your pick"),
            # Catches: "No input needed." and "Not needed from you." in Input Needed ask nothing, so the wait passes.
            (self.DONE + "> **Input Needed** No input needed.\n> **Next** Unstarted: lint-stub waits on your word",
             "Input Needed reads No input needed."),
            (self.DONE + "> **Input Needed** Not needed from you.\n> **Next** Unstarted: lint-stub waits on your word",
             "Input Needed reads Not needed from you."),
            # Catches: a wait on his pick passes the turn that landed nothing, when no Input Needed asks him.
            (self.DONE + "> **Next** Unstarted: lint-stub waits on your pick", "a wait on his pick, no Input Needed"),
            # Catches: "your brake-cap answer" reads as the brake he gave, so the wait passes the turn.
            (self.DONE + "> **Next** Unstarted: the brake builder, which waits on your brake-cap answer",
             "a given noun inside an answer noun"),
            # Catches: a go-ahead or a sign-off after a given noun ("usage", "brake") is still his to give, so a wait on it
            # with no Input Needed passes the turn.
            (self.DONE + "> **Next** Unstarted: lint-stub waits on your usage go-ahead",
             "a wait on your usage go-ahead, no Input Needed"),
            (self.DONE + "> **Next** Unstarted: lint-stub waits on your brake sign-off",
             "a wait on your brake sign-off, no Input Needed"),
            # Catches: a negator two words before the wait ("is not started and waits") negates it, so the wait passes.
            (self.DONE + "> **Next** Unstarted: lint-stub is not started and waits on your pick",
             "a negator two words before the wait"),
        ], turns=OWNER_TURNS)

    def test_un_green_owner_wait_with_him_asked_or_already_given_passes(self):
        # Red by named mutant, one per group (the commit's Red-run lines): an Input Needed item, a none that still holds the
        # ask, a cite on the item's own line, and words he already gave each fail when their check is gone.
        asked = self.DONE + "> **Input Needed** "
        waits = "> **Next** Unstarted: lint-stub waits on your word"
        self.assert_passes_unstarted([
            # Catches: an Input Needed item that is not none shows he was asked.
            (asked + "Lint-stub batch slot, for your pick.\n" + waits, "an Input Needed item"),
            # Catches: a none that holds the ask, by a need for a ruling, a Say line, a question mark, or a send to the
            # coordinator, shows he was asked.
            (asked + "None; the lint-stub slot needs a ruling.\n" + waits, "none, and a need for a ruling"),
            (asked + 'None. Say "go" to start it.\n' + waits, "none, and a Say line"),
            (asked + "None; sent to the coordinator.\n" + waits, "none, and the ask sent to the coordinator"),
            # Catches: a cite on the wait's own line shows where he was asked, in each form.
            (self.DONE + "> **Next** Unstarted: lint-stub waits on your ruling (page:12)", "a page item"),
            (self.DONE + "> **Next** Unstarted: lint-stub waits on your answer to item 12", "an item number"),
            (self.DONE + "> **Next** Unstarted: lint-stub waits on your answer to question 3", "a question number"),
            (self.DONE + "> **Next** Unstarted: lint-stub waits on your pick 2", "a pick number"),
            (self.DONE + "> **Next** Unstarted: lint-stub waits on your ruling on Q4", "Q4"),
            (self.DONE + "> **Next** Unstarted: lint-stub waits on your ruling, card #4", "a card number"),
            (self.DONE + "> **Next** Unstarted: lint-stub waits on your ruling, fb-3a9c", "an fb id"),
            (self.DONE + "> **Next** Unstarted: lint-stub waits on your ruling, ask-7f2", "an ask id"),
            (self.DONE + "> **Next** Unstarted: lint-stub waits on your ruling, asked at 14:05 CST",
             "a time beside an asking word"),
            (self.DONE + "> **Next** Unstarted: lint-stub waits on your ruling, sent Dec 12",
             "a date beside an asking word"),
            # Catches: words he already gave are no wait for an ask, so each row passes with no Input Needed.
            (self.DONE + "> **Next** Unstarted: lint-stub held by your ruling", "held by your ruling"),
            # Catches: a clock time after the owner's answer marks that answer as given, so the wait on it passes.
            (self.DONE + "> **Input Needed** None.\n"
             "> **Next** Unstarted: lint-stub waits on the owner's 14:28 CST answer",
             "the owner's answer at a clock time"),
            (self.DONE + "> **Next** Unstarted: lint-stub waits on the owner's pause", "the owner's pause"),
            (self.DONE + "> **Next** Unstarted: lint-stub waits, because you said so", "because you said"),
            # Catches: "your brake", a given noun by itself, refused as a wait on him.
            (self.DONE + "> **Next** Unstarted: lint-stub waits on your brake", "a given noun, your brake"),
            # Catches: a negated need, or a negator with no wait after it, refused as a wait on him.
            (self.DONE + "> **Next** Unstarted: lint-stub does not need your pick", "a negated need"),
            (self.DONE + "> **Next** Unstarted: no lane waits on your pick", "a negator with no wait"),
            # Catches: a Say line outside Input Needed not counted as an ask, so the wait on his pick is refused.
            (self.DONE + "> **Next** Unstarted: lint-stub waits on your pick\n> Say \"start it\" when you want it.",
             "a Say line outside Input Needed"),
            # Catches: a Send line outside Input Needed asks him as a Say line does, so the wait on his pick passes.
            (self.DONE + "> **Next** Unstarted: lint-stub waits on your pick\n> Send \"start it\" when you want it.",
             "a Send line outside Input Needed"),
            # Catches: a hand-off to him later ("go to you as a look pick") counted as a wait on him now.
            (self.DONE + "> **Next** Unstarted: lint-stub needs mockups before it can go to you as a look pick",
             "a hand-off to him later"),
        ], turns=OWNER_TURNS)
        # Catches: a "(no box: work runs)" note beside a pick is an ask, not a none, so it shows he was asked. The Pick
        # check judges the pick's own form (a Departs from line, a send to the page writer), so this reads only the
        # Unstarted reason.
        self.assert_no_unstarted_refusal([
            (asked + "(no box: work runs) Pick A or B?\n" + waits,
             "an Input Needed item that holds a pick, with no box"),
        ], turns=OWNER_TURNS)
        # Catches: a one-line reply with no report shape is refused by the owner check on a turn that landed nothing.
        self.assert_passes_unstarted([
            ("> Unstarted: lint-stub waits on your pick", "a one-line reply with no report shape"),
        ], turns=UNLANDED_TURNS)

    def test_un_control_waits_on_others_and_a_pr_with_an_owner_wait_keep_their_reasons(self):
        # Controls: green with or without the owner check. A wait on triage's, the reviewer's or the coordinator's answer
        # is no wait on the owner. Where a PR wait and an owner wait share an item, the PR reason refuses it, asked or not.
        self.assert_passes_unstarted([
            (self.DONE + "> **Next** Unstarted: lint-stub waits on triage's answer", "triage's answer"),
            (self.DONE + "> **Next** Unstarted: lint-stub waits on the reviewer's answer", "the reviewer's answer"),
            (self.DONE + "> **Next** Unstarted: lint-stub waits on the coordinator's answer", "the coordinator's answer"),
            # Catches: a wait on another party's step or answer is no wait on the owner, even where he is the one it
            # reaches. Each row names no ask of him, and Input Needed is None.
            (self.DONE + "> **Input Needed** None.\n"
             "> **Next** Unstarted: lane waits for the H3 batch to reach your phone",
             "the batch reaches the owner's phone"),
            (self.DONE + "> **Input Needed** None.\n> **Next** Unstarted: waits for the triage answer",
             "waits for the triage answer"),
            (self.DONE + "> **Input Needed** None.\n> **Next** Unstarted: until the reviewer answers",
             "until the reviewer answers"),
            (self.DONE + "> **Input Needed** None.\n> **Next** Unstarted: until the runner picks up the job",
             "until the runner picks up the job"),
        ], turns=ALL_TURNS)
        self.assert_refused_for_shared_file([
            (self.DONE + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge and on your ruling",
             "a PR wait and an owner wait, no Input Needed"),
            (self.DONE + self.ASKED + "> **Next** Unstarted: lint-stub waits on PR #3679 to merge and on your ruling",
             "a PR wait and an owner wait, with the owner asked"),
        ], turns=ALL_TURNS)

    def test_a_future_verb_next_line_writes_no_keep_going_line(self):
        # The reply judge is the only keep-going check (decision keep-going-check-one-concept): the report guard
        # holds no word list and writes no line for a Next line that promises work.
        config = tempfile.mkdtemp(dir=self.tmp.name)
        reply = self.DONE + "> **Next**\n> - will start the merge pass next turn\n> - Unstarted: none"
        out, _ = self.run_stop(reply, [self.BUILDER], config)
        self.assertIsNone(out, "the turn was refused: %r" % (out,))
        self.assertEqual([row for row in gl_lines(config) or [] if "keep-going" in row], [])


# The closing tag of a report refusal: the guard.log rule id of each check that refused, in reason order, each once. It
# stands last, or just before CORRECTION_TAIL. Its first word must be no order word of RG.session_wording ("check" is one).
CLOSING_TAG_RE = re.compile(r" \(refused by: ([a-z0-9-]+(?:, [a-z0-9-]+)*)\)\Z")


def closing_tag_ids(reason):
    """The ids of the closing tag of refusal text `reason`, or [] when it ends with no tag."""
    body = reason[:-len(CORRECTION_TAIL)].rstrip() if reason.endswith(CORRECTION_TAIL) else reason
    tag = CLOSING_TAG_RE.search(body)
    return tag.group(1).split(", ") if tag else []


class NoResendTests(unittest.TestCase):
    """A report guard never makes a session send its whole report twice (roadmap c101)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    BUILDER = {"subagent_type": "builder", "prompt": "build it"}

    def verdict(self, reply, spawns=(), stop_hook_active=False):
        records = [human("do the task")]
        for spawn in spawns:
            records += [tool_use_msg("Agent", spawn), tool_result_msg()]
        records += [tool_use_msg("Bash", {"command": "git commit -m x"}), tool_result_msg(),
                    assistant_text(reply)]
        path = write_transcript(records, self.tmp.name)
        hook = {"hook_event_name": "Stop", "transcript_path": path,
                "stop_hook_active": stop_hook_active}
        env = dict(os.environ, CLAUDE_CODE_SUBAGENT_MODEL="sonnet")
        run = run_guard(REPORT_GUARD, hook, env=env)
        self.assertEqual(run.returncode, 0)
        return json.loads(run.stdout) if run.stdout.strip() else None

    def test_nr_each_refusal_carries_the_correction_tail(self):
        rows = [
            # Catches: the label-word refusal lacks the correction tail.
            ("label words", "> **Done** fixed it in abc123\n> **Next** none", (), ["report-shape"]),
            # Catches: the model-name refusal lacks the correction tail.
            ("model names", "> **Done** BUILT the guard, PR #5\n> **Next** Unstarted: none",
             (self.BUILDER,), ["model-name"]),
            # Catches: the Unstarted refusal lacks the correction tail.
            ("Unstarted line", "> **Done** BUILT the guard, PR #5 (builder sonnet)\n> **Next** merge",
             (self.BUILDER,), ["unstarted"]),
            # Catches: the cite-gloss refusal lacks the correction tail.
            ("cite gloss", "Per D12.\n\n> **Done** BUILT guard, PR #5\n> **Next** none", (),
             ["speak-cite-id-plus-gloss"]),
            # Catches: a joined refusal lacks the correction tail.
            ("label words and cite gloss", "Per D12.\n\n> **Done** fixed it\n> **Next** none", (),
             ["report-shape", "speak-cite-id-plus-gloss"]),
        ]
        self.assertTrue(CORRECTION_TAIL, "report_guard holds no shared CORRECTION_TAIL constant")
        for name, reply, spawns, ids in rows:
            with self.subTest(refusal=name):
                out = self.verdict(reply, spawns)
                self.assertEqual(out["decision"], "block")
                reason = out["reason"].lower()
                self.assertIn("decision guard-remedy-not-to-owner", reason)
                self.assertNotIn("send the report now", reason)
                self.assertIn(CORRECTION_TAIL, out["reason"], "the refusal lacks the shared correction tail")
                self.assertEqual(closing_tag_ids(out["reason"]), ids, "the closing tag does not name the checks")

    def test_nr_missing_report_block_keeps_the_reply(self):
        out = self.verdict("All done.")
        self.assertIn("does not end with the report", out["reason"])
        self.assertTrue(CORRECTION_TAIL, "report_guard holds no shared CORRECTION_TAIL constant")
        self.assertNotIn(CORRECTION_TAIL, out["reason"], "a missing-report block carries the correction tail")

    def test_nr_missing_report_with_bare_cite_never_forbids_the_report(self):
        # Catches: the block asks for the report and also carries the correction tail, which bars a resend.
        out = self.verdict("Per D12.\n\nAll done.")
        self.assertIn("'D12'", out["reason"])
        self.assertIn("does not end with the report", out["reason"])
        self.assertTrue(CORRECTION_TAIL, "report_guard holds no shared CORRECTION_TAIL constant")
        self.assertNotIn(CORRECTION_TAIL, out["reason"], "a missing-report block carries the correction tail")

    def test_nr_correction_only_follow_up_passes(self):
        # The follow-up holds only the corrected lines, with no report. It runs as a rewrite.
        for reply in ("Correction: the first Done line is OTHER, and the builder ran sonnet.",
                      "> **Done** OTHER fixed it in abc123 (builder sonnet)"):
            with self.subTest(reply=reply):
                self.assertIsNone(self.verdict(reply, (self.BUILDER,), stop_hook_active=True))


class RewriteAfterMissingReportTests(unittest.TestCase):
    """The rewrite after a missing-report block is checked once for model names, the Unstarted line and the plain-form faults."""

    BUILDER = {"subagent_type": "builder", "prompt": "build it"}
    GOOD = "> **Done** BUILT the guard, PR #5 (builder sonnet)\n> **Next** Unstarted: none"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.sid = "rw-%d" % id(self)

    def run_hook(self, records, active):
        path = write_transcript(records, self.tmp.name)
        hook = {"hook_event_name": "Stop", "transcript_path": path, "stop_hook_active": active,
                "session_id": self.sid}
        run = run_guard(REPORT_GUARD, hook, env=dict(os.environ, CLAUDE_CODE_SUBAGENT_MODEL="sonnet"))
        self.assertEqual(run.returncode, 0)
        return json.loads(run.stdout) if run.stdout.strip() else None

    def stop(self, reply, active, spawns=None):
        """One Stop of a turn that spawned `spawns` (default: one builder), then the reply."""
        spawns = [self.BUILDER] if spawns is None else spawns
        records = [human("do the task")]
        for spawn in spawns:
            records += [tool_use_msg("Agent", spawn), tool_result_msg()]
        records += [tool_use_msg("Bash", {"command": "git commit -m x"}), tool_result_msg(), assistant_text(reply)]
        return self.run_hook(records, active)

    def missing_report_block(self, spawns=None):
        out = self.stop("All done.", False, spawns)
        self.assertIn("does not end with the report", out["reason"])

    def test_rw_red_rewrite_without_unstarted_blocks(self):
        self.missing_report_block()
        out = self.stop("> **Done** BUILT the guard, PR #5 (builder sonnet)\n> **Next** merge", True)
        self.assertEqual(out["decision"], "block")
        self.assertIn("Unstarted guard", out["reason"])
        self.assertIn("decision guard-remedy-not-to-owner", out["reason"])
        self.assertEqual(closing_tag_ids(out["reason"]), ["unstarted"], "the closing tag does not name the check")

    def turn_records(self, replies):
        """One turn's transcript: a builder spawn, a commit, then each reply in order, all in one file."""
        records = [human("do the task"), tool_use_msg("Agent", self.BUILDER), tool_result_msg(),
                   tool_use_msg("Bash", {"command": "git commit -m x"}), tool_result_msg()]
        return records + [assistant_text(reply) for reply in replies]

    def test_rw_red_corrected_owner_wait_is_judged_against_the_refused_reply(self):
        # Catches: a corrected reply's owner wait is judged on the Input Needed of the reply it corrects. A refused
        # reply that asked him lets the wait pass; one that held no ask still blocks it. The two replies share one
        # transcript, so the rewrite reads the refused reply as an earlier one.
        done = "> **Done** BUILT the guard, PR #5 (builder sonnet)\n"
        wait = "> **Next** Unstarted: lint-stub waits as the owner decides"
        rewrite = done + "> **Input Needed** None.\n" + wait
        for refused, passes, cause in (
                (done + "> **Input Needed** Lint-stub batch slot, for your pick.\nAll done.", True,
                 "the refused reply asked him"),
                (done + "> **Input Needed** None.\nAll done.", False, "the refused reply held no ask")):
            with self.subTest(cause=cause):
                first = self.run_hook(self.turn_records([refused]), False)
                self.assertIn("does not end with the report", (first or {}).get("reason", ""))
                out = self.run_hook(self.turn_records([refused, rewrite]), True)
                if passes:
                    self.assertIsNone(out, cause)
                else:
                    self.assertIsNotNone(out, cause)
                    self.assertEqual(out["decision"], "block")
                    self.assertIn(RG.UNSTARTED_OWNER_REASON, out["reason"])
                    self.assertIn('The item: "lint-stub waits as the owner decides"', out["reason"])

    def test_rw_red_rewrite_pr_wait_blocks_whatever_the_turn_spawned(self):
        # Catches: the correction returned at once in a turn with no builder, so a rewrite that parked an item behind
        # another PR passed. Each turn is its own missing-report block, then its own rewrite.
        for label, spawns, done, _opts in NO_BUILDER_TURNS:
            with self.subTest(turn=label):
                self.missing_report_block(spawns)
                out = self.stop(done + "> **Next** Unstarted: the naming changes, the removed check steps and the queue "
                                "note all wait for PR #4698, because they edit the same files", True, spawns)
                self.assertIsNotNone(out, "the rewrite passed")
                self.assertEqual(out["decision"], "block")
                self.assertIn("Unstarted guard", out["reason"])
                self.assertIn("shared file", out["reason"].lower())

    def test_rw_green_no_builder_rewrite_without_a_pr_wait_passes(self):
        # Control: the correction judges the Unstarted line only. In a turn with no builder, a rewrite with no such line,
        # or with a checkable wait, passes.
        rewrites = [
            "> **Next** merge the batch once PR #4698 merges",
            "> **Next** Unstarted: none",
            "> **Next** Unstarted: lint-stub needs PR #3916's code: `has_nested_git`",
            "> **Next** Unstarted: lint-stub waits on PR #3679 to merge; measured conflict in lint/report_guard.py",
        ]
        for label, spawns, done, _opts in NO_BUILDER_TURNS:
            for next_line in rewrites:
                with self.subTest(turn=label, rewrite=next_line):
                    self.missing_report_block(spawns)
                    self.assertIsNone(self.stop(done + next_line, True, spawns))

    def test_rw_red_rewrite_with_wrong_model_blocks(self):
        for reply in ("> **Done** BUILT the guard, PR #5 (builder opus)\n> **Next** Unstarted: none",
                      "> **Done** BUILT the guard, PR #5\n> **Next** Unstarted: none"):
            with self.subTest(reply=reply):
                self.missing_report_block()
                out = self.stop(reply, True)
                self.assertEqual(out["decision"], "block")
                self.assertIn("Model-name guard", out["reason"])

    def test_rw_second_rewrite_stays_quiet(self):
        self.missing_report_block()
        bad = "> **Done** BUILT the guard, PR #5 (builder sonnet)\n> **Next** merge"
        self.assertEqual(self.stop(bad, True)["decision"], "block")
        self.assertIsNone(self.stop(bad, True))

    def test_rw_correct_rewrite_passes(self):
        self.missing_report_block()
        self.assertIsNone(self.stop(self.GOOD, True))
        self.assertIsNone(self.stop(self.GOOD, True))

    def test_rw_red_rewrite_runs_the_plain_form_checks(self):
        # The rewrite is the report the owner reads, so the plain-form checks apply to it as they do to a first report.
        contradiction = ("> **Done** BUILT the guard, PR #5 (builder sonnet)\n"
                         "> **Deviations** Contradiction: the two rows disagree.\n"
                         "> **Input Needed** none\n> **Next** Unstarted: none")
        rows = [
            ("Tracked as #2015 for now.\n\n" + self.GOOD, "2015", "speak-cite-id-plus-gloss"),
            ("Logged 20:34 Z.\n\n" + self.GOOD, "20:34", "style-time-central-24h"),
            (contradiction, "Contradiction", "output-bring-decisions-as-question"),
        ]
        for reply, needle, rule in rows:
            with self.subTest(reply=reply):
                self.missing_report_block()
                out = self.stop(reply, True)
                self.assertIsNotNone(out, "the rewrite passed with no block: " + reply)
                self.assertEqual(out["decision"], "block")
                self.assertIn(needle, out["reason"])
                self.assertIn(rule, out["reason"])

    def earlier_round_records(self, reply):
        """A turn whose reviewer ran before the owner's second message, on its file pin, and whose second reviewer
        ran after it, on the other family. `reply` is the turn's last text."""
        round1 = {"subagent_type": "reviewer", "prompt": "Round 1 of 3"}  # no model field: its file pin
        round2 = {"subagent_type": "reviewer", "model": other_family(file_pin("reviewer")), "prompt": "Round 2 of 3"}
        records = [human("do the task")] + keyed_spawn(round1, 0) + [human("the owner's next message")]
        records += keyed_spawn(round2, 1)
        records += [tool_use_msg("Bash", {"command": "git commit -m x"}), tool_result_msg(), assistant_text(reply)]
        return records

    def test_rw_earlier_round_pin_named_passes(self):
        # The rewrite is judged against every spawn in the transcript, as the stop path is: Done names the earlier
        # reviewer at its pin, which ran before the window, and the later one at the other family, which ran in it.
        pin = file_pin("reviewer")
        block = self.run_hook(self.earlier_round_records("All done."), False)
        self.assertIn("does not end with the report", block["reason"])
        reply = ("> **Done** BUILT the guard, PR #5 (reviewer %s round 1, reviewer %s round 2)\n"
                 "> **Next** Unstarted: none" % (pin, other_family(pin)))
        out = self.run_hook(self.earlier_round_records(reply), True)
        self.assertIsNone(out, out and out["reason"])

    def test_rw_red_rewrite_keeps_an_unsourced_answered_line_is_refused_again(self):
        # With the report marker set, the rewrite is judged again, so a line that says
        # "answered" with no source is refused again. Without the marker the same line stays quiet
        # (test_an_green_stop_hook_active_stays_quiet). A sourced line in the same rewrite passes.
        self.missing_report_block()
        reply = "Answered: no permission rule can lift it.\n\n" + self.GOOD
        out = self.stop(reply, True)
        self.assertIsNotNone(out, reply)
        self.assertEqual(out.get("decision"), "block")
        self.assertIn("Answered: no permission rule can lift it.", out["reason"])
        self.missing_report_block()
        self.assertIsNone(self.stop("Item 143 answered in chat at 17:25 CST.\n\n" + self.GOOD, True))

    def test_rw_no_prior_missing_report_block_stays_quiet(self):
        bad = "> **Done** BUILT the guard, PR #5\n> **Next** merge"
        self.assertIsNone(self.stop(bad, True))

    def test_rw_correction_block_leaves_no_marker(self):
        # A correction block (report present) must not arm a check on the next rewrite.
        bad = "> **Done** BUILT the guard, PR #5\n> **Next** merge"
        self.assertEqual(self.stop(bad, False)["decision"], "block")
        self.assertIsNone(self.stop(bad, True))

    def test_rw_stale_marker_is_cleared_by_a_later_turn(self):
        # The rewrite never ran, so the marker is stale. A new turn's Stop must clear it.
        self.missing_report_block()
        self.assertIsNone(self.stop(self.GOOD, False))
        bad = "> **Done** BUILT the guard, PR #5\n> **Next** merge"
        self.assertIsNone(self.stop(bad, True))

    def test_rw_feedback_record_counted_as_human_keeps_spawns(self):
        # Assumed shape of the hook's feedback record: a plain user text record after the block.
        self.missing_report_block()
        records = [human("do the task"), tool_use_msg("Agent", self.BUILDER), tool_result_msg(),
                   tool_use_msg("Bash", {"command": "git commit -m x"}), tool_result_msg(),
                   assistant_text("All done."), human("Stop hook feedback: send the report"),
                   assistant_text("> **Done** BUILT the guard, PR #5\n> **Next** merge")]
        out = self.run_hook(records, True)
        self.assertIn("Unstarted guard", out["reason"])

    # reports-done-names-models: a report the Stop hook refused is followed by the harness's summary and the hook's
    # feedback record. That feedback is no window cut, so the correction is judged against the spawns before the refusal.
    TEST_AUTHOR = {"subagent_type": "test-author", "model": "haiku", "prompt": "write the cases"}
    REFUSED_SONNET = "> **Done** BUILT the cases, PR #4 (test-author sonnet)\n> **Next** Unstarted: none"
    SONNET_NAMED = "> **Done** BUILT the cases, PR #5 (test-author sonnet)\n> **Next** Unstarted: none"
    HAIKU_NAMED = "> **Done** BUILT the cases, PR #5 (test-author haiku)\n> **Next** Unstarted: none"
    WRONG_NAME = "'test-author sonnet' matches no test-author spawn, which ran haiku"

    @staticmethod
    def feedback_record():
        """The Stop hook's feedback record, as hooks/test_stall_watch_stop.py's meta_wake writes it: a user record with
        isMeta true whose text starts "Stop hook feedback:". No module constant holds that text, so the literal is here."""
        return {"type": "user", "isSidechain": False, "isMeta": True,
                "message": {"role": "user", "content": "Stop hook feedback: send the report now."}}

    @staticmethod
    def summary_record():
        """The stop_hook_summary the harness writes after a refused Stop, just before the feedback record."""
        return {"type": "system", "subtype": "stop_hook_summary", "hookErrors": ["Stop hook: send the report now."],
                "hasOutput": True, "level": "suggestion"}

    def refused_turn(self, reports, spawn=None, between=(), before=()):
        """The turn's records: the `before` records after the human message, then a spawn (test-author haiku by default),
        then each of `reports` (a report the Stop hook refused), each followed by the summary, the `between` records the
        harness may write, and the feedback record. The caller appends the correction."""
        records = [human("do the task"), *before, tool_use_msg("Agent", spawn or self.TEST_AUTHOR), tool_result_msg(),
                   tool_use_msg("Bash", {"command": "git commit -m x"}), tool_result_msg()]
        for report in reports:
            records += [assistant_text(report), self.summary_record(), *between, self.feedback_record()]
        return records

    @staticmethod
    def models_of(records):
        """spawn_models' map of role to sorted models, read from `records`."""
        import report_guard  # noqa: E402  spawn_models, the one reader of spawns (one home)
        return {role: sorted(models) for role, models in report_guard.spawn_models(records).items()}

    @classmethod
    def window_of(cls, records, reply):
        """The spawns the rewrite's window holds for `reply`, the last record of `records`."""
        import report_guard  # noqa: E402  records_since_report, the window's one home
        return cls.models_of(report_guard.records_since_report(records, reply))

    def test_rw_after_refusal_feedback_is_no_window_cut_blocks(self):
        # The refused report names test-author sonnet. Its feedback record is no window cut, so the correction sees
        # the haiku spawn that came before the refused report, and naming sonnet is refused.
        self.missing_report_block()
        records = self.refused_turn([self.REFUSED_SONNET]) + [assistant_text(self.SONNET_NAMED)]
        self.assertEqual(self.window_of(records, self.SONNET_NAMED), {"test-author": ["haiku"]},
                         "the feedback record after a refused report cut the window, so its haiku spawn is out of it")
        out = self.run_hook(records, True)
        self.assertIsNotNone(out, "the correction named test-author sonnet, which no spawn in its window ran, and passed")
        self.assertIn(self.WRONG_NAME, out["reason"])

    def test_rw_after_refusal_feedback_names_window_haiku_passes(self):
        # Control for the case above: the same refusal, with the correction naming the window's haiku test-author.
        self.missing_report_block()
        records = self.refused_turn([self.REFUSED_SONNET]) + [assistant_text(self.HAIKU_NAMED)]
        self.assertEqual(self.models_of(records), {"test-author": ["haiku"]}, "the turn holds no haiku test-author spawn")
        out = self.run_hook(records, True)
        self.assertIsNone(out, out and out["reason"])

    def owner_cut_records(self, correction):
        """The turn's test-author haiku spawn and its report, then the owner's next message, then `correction`. The
        message cuts the window, so no spawn lies in it; the haiku spawn sits in the transcript before the cut."""
        return [human("do the task"), tool_use_msg("Agent", self.TEST_AUTHOR), tool_result_msg(),
                tool_use_msg("Bash", {"command": "git commit -m x"}), tool_result_msg(),
                assistant_text(self.HAIKU_NAMED), human("the owner's next message"), assistant_text(correction)]

    def test_rw_after_refusal_owner_message_still_cuts_passes(self):
        # Control: an owner message after a report cuts the window. The correction names haiku, which the transcript
        # ran, so it passes. The twin below names sonnet, which the transcript never ran, and is refused.
        self.missing_report_block()
        records = self.owner_cut_records(self.HAIKU_NAMED)
        self.assertEqual(self.models_of(records), {"test-author": ["haiku"]}, "the turn holds no haiku test-author spawn")
        self.assertEqual(self.window_of(records, self.HAIKU_NAMED), {}, "a spawn sits after the owner's message")
        out = self.run_hook(records, True)
        self.assertIsNone(out, out and out["reason"])

    def test_rw_after_refusal_owner_message_never_run_model_is_refused(self):
        # Red twin of the case above: the same cut, with the correction naming sonnet. No test-author spawn in the
        # transcript ran sonnet, so the model-name check refuses it although the window is empty.
        self.missing_report_block()
        records = self.owner_cut_records(self.SONNET_NAMED)
        self.assertEqual(self.window_of(records, self.SONNET_NAMED), {}, "a spawn sits after the owner's message")
        out = self.run_hook(records, True)
        self.assertIsNotNone(out, "the correction named test-author sonnet, which no test-author spawn in the transcript "
                                  "ran, and passed")
        self.assertIn(self.WRONG_NAME, out["reason"])

    def test_rw_after_refusal_records_between_summary_and_feedback_still_refused(self):
        # The data-flow, attachment and queue records the harness writes sit between the refused report's summary and
        # its feedback. None is a system or isMeta record, so the refused report reads as unrefused, and the feedback
        # cuts the window after it. Control: test_rw_after_refusal_feedback_is_no_window_cut_blocks, the same refusal
        # with no record in between, is refused.
        self.missing_report_block()
        between = [data_flow_records(), environment_attachment(), queue_operation()]
        records = self.refused_turn([self.REFUSED_SONNET], between=between) + [assistant_text(self.SONNET_NAMED)]
        self.assertEqual(self.window_of(records, self.SONNET_NAMED), {"test-author": ["haiku"]},
                         "a record between the refused report's summary and its feedback cut the window, so its "
                         "haiku spawn is out of it")
        out = self.run_hook(records, True)
        self.assertIsNotNone(out, "the correction named test-author sonnet, which no spawn in its window ran, and passed")
        self.assertIn(self.WRONG_NAME, out["reason"])

    # An accepted report with an earlier sonnet test-author before it. It makes the sonnet name a spawn of the transcript
    # but not of the correction's window, which starts after this report.
    ACCEPTED_SONNET = "> **Done** BUILT the cases, PR #3 (test-author sonnet)\n> **Next** Unstarted: none"
    EARLY_SONNET = {"subagent_type": "test-author", "model": "sonnet", "prompt": "write the cases"}
    BEFORE_ACCEPTED = [*keyed_spawn(EARLY_SONNET, 0), assistant_text(ACCEPTED_SONNET)]

    @staticmethod
    def meta_record():
        """A string-content isMeta user record, as the harness may write one between a refused report's summary and its
        feedback. It is no owner message and no feedback, so it must not end the refusal of the report before it."""
        return {"type": "user", "isSidechain": False, "isMeta": True,
                "message": {"role": "user", "content": "Caveat: the harness wrote this record."}}

    def test_rw_after_refusal_meta_record_before_feedback_still_refused(self):
        # Red today: the isMeta record reads as an incoming message, so the refused report reads as unrefused and cuts
        # the window, which then holds no haiku spawn. The sonnet correction passes. Control: the twin below, the same
        # refusal with no record between the summary and the feedback.
        self.missing_report_block()
        records = self.refused_turn([self.REFUSED_SONNET], before=self.BEFORE_ACCEPTED,
                                    between=[self.meta_record()]) + [assistant_text(self.SONNET_NAMED)]
        self.assertEqual(self.window_of(records, self.SONNET_NAMED), {"test-author": ["haiku"]},
                         "a string-content isMeta record between the refused report's summary and its feedback cut the "
                         "window, so its haiku spawn is out of it")
        out = self.run_hook(records, True)
        self.assertIsNotNone(out, "the correction named test-author sonnet, which no spawn in its window ran, and passed")
        self.assertIn(self.WRONG_NAME, out["reason"])

    def test_rw_after_refusal_twin_without_meta_record_still_refused(self):
        # Control for the case above: the same fixture with no record between the summary and the feedback.
        self.missing_report_block()
        records = self.refused_turn([self.REFUSED_SONNET], before=self.BEFORE_ACCEPTED) + [assistant_text(self.SONNET_NAMED)]
        self.assertEqual(self.window_of(records, self.SONNET_NAMED), {"test-author": ["haiku"]},
                         "the refused report cut no window, so its haiku spawn is in the correction's window")
        out = self.run_hook(records, True)
        self.assertIsNotNone(out, "the correction named test-author sonnet, which no spawn in its window ran, and passed")
        self.assertIn(self.WRONG_NAME, out["reason"])

    def test_rw_after_refusal_twice_wrong_name_blocks(self):
        # Two refused reports, each followed by its feedback record: neither is a window cut, so the window still holds
        # the haiku spawn, and the correction naming sonnet is refused.
        self.missing_report_block()
        records = self.refused_turn([self.REFUSED_SONNET, self.REFUSED_SONNET]) + [assistant_text(self.SONNET_NAMED)]
        self.assertEqual(self.window_of(records, self.SONNET_NAMED), {"test-author": ["haiku"]},
                         "a feedback record after a refused report cut the window, so its haiku spawn is out of it")
        out = self.run_hook(records, True)
        self.assertIsNotNone(out, "the correction named test-author sonnet after two refusals, which ran no sonnet, and passed")
        self.assertIn(self.WRONG_NAME, out["reason"])

    # reports-done-names-models, record-writer. A report refused for a wrong model name leaves no missing-report marker,
    # so the correction's Stop is a rewrite that must still judge its model names against the refused report's window.
    # Both Stops run through main() on one session and one transcript, as the harness sends them. No marker is planted.
    RW_SPAWN = {"subagent_type": "record-writer", "model": "haiku", "prompt": "write the record"}
    RW_SONNET = "> **Done** BUILT the record, PR #7 (record-writer sonnet)\n> **Next** Unstarted: none"
    RW_HAIKU = "> **Done** BUILT the record, PR #7 (record-writer haiku)\n> **Next** Unstarted: none"
    RW_WRONG = "'record-writer sonnet' matches no record-writer spawn, which ran haiku"
    RW_WINDOW = {"record-writer": ["haiku"]}

    def refuse_sonnet(self):
        """Stop 1, not a rewrite: the turn's record-writer haiku spawn, then the report naming record-writer sonnet. That
        Stop refuses for the wrong name, and the rewrite that follows reads the same session."""
        out = self.run_hook(self.refused_turn([], spawn=self.RW_SPAWN) + [assistant_text(self.RW_SONNET)], False)
        self.assertIsNotNone(out, "the report naming record-writer sonnet, which the turn never ran, was not refused")
        self.assertEqual(out["decision"], "block")
        self.assertIn(self.RW_WRONG, out["reason"])

    def correction_records(self, correction):
        """The transcript at Stop 2: the refused report, its summary and the feedback record, then the correction."""
        return self.refused_turn([self.RW_SONNET], spawn=self.RW_SPAWN) + [assistant_text(correction)]

    def test_rw_record_writer_sonnet_report_refused_control(self):
        # Control: the first Stop refuses the wrong name, so the rewrite below has a refusal behind it.
        self.refuse_sonnet()

    def test_rw_record_writer_feedback_keeps_the_refused_window(self):
        # Control: the refused report and its feedback record cut no window, so the correction is
        # judged against the same spawns as the refused report.
        refused = self.refused_turn([], spawn=self.RW_SPAWN) + [assistant_text(self.RW_SONNET)]
        self.assertEqual(self.window_of(refused, self.RW_SONNET), self.RW_WINDOW)
        self.assertEqual(self.window_of(self.correction_records(self.RW_HAIKU), self.RW_HAIKU), self.RW_WINDOW,
                         "the feedback record after a refused report cut the window the correction is judged against")

    def test_rw_record_writer_wrong_name_after_refusal_blocks(self):
        # The refusal writes the report marker, so the rewrite is judged. Without the marker, the correction naming
        # sonnet would pass.
        self.refuse_sonnet()
        records = self.correction_records(self.RW_SONNET)
        self.assertEqual(self.window_of(records, self.RW_SONNET), self.RW_WINDOW,
                         "the correction's window is not the refused report's window, so its spawn is judged against nothing")
        out = self.run_hook(records, True)
        self.assertIsNotNone(out, "the correction named record-writer sonnet, which no record-writer spawn in its window ran, "
                                  "and passed: the refusal left no marker, so the rewrite was quiet")
        self.assertEqual(out["decision"], "block")
        self.assertIn(self.RW_WRONG, out["reason"])

    def test_rw_record_writer_haiku_correction_after_refusal_passes(self):
        # Control: the correction names the window's haiku record-writer, so the rewrite passes.
        self.refuse_sonnet()
        out = self.run_hook(self.correction_records(self.RW_HAIKU), True)
        self.assertIsNone(out, out and out["reason"])

    def test_rw_record_writer_no_role_correction_after_refusal_passes(self):
        # Control: the correction's Done line names no role at all, so no model name is judged.
        self.refuse_sonnet()
        reply = "> **Done** BUILT the record, PR #7\n> **Next** Unstarted: none"
        out = self.run_hook(self.correction_records(reply), True)
        self.assertIsNone(out, out and out["reason"])

    def test_rw_real_owner_message_cuts_the_window_plain_passes(self):
        # Control: a real owner message cuts the window and anchors the turn. The turn after it has
        # no commit, so it is unlanded and its Done line is not judged for landing format, and the haiku spawn before the
        # message is out of the window, so the sonnet name passes.
        reply = "> **Done** the record, PR #7 (record-writer sonnet)\n> **Next** Unstarted: none"
        records = [human("do the task"), tool_use_msg("Agent", self.RW_SPAWN), tool_result_msg(),
                   tool_use_msg("Bash", {"command": "git commit -m x"}), tool_result_msg(),
                   assistant_text(self.RW_HAIKU), human("the owner's next message"), assistant_text(reply)]
        self.assertEqual(self.window_of(records, reply), {}, "a spawn sits after the owner's message")
        out = self.run_hook(records, False)
        self.assertIsNone(out, out and out["reason"])


REPORT_NO_LINE ="> **Done** BUILT abc123\n> **Deviations** none\n> **Next** ship it"


def report_lines(*deviations):
    """A report whose Deviations bullets are the given lines, for the compaction-carry cases."""
    bullets = "".join("\n> - %s" % line for line in deviations)
    return "> **Done** BUILT abc123\n> **Deviations**%s\n> **Next** ship it" % bullets


REPORT_BOTH_NONE = report_lines("Recovered: none", "Handoff gave: none")
REPORT_BOTH_SOURCED = report_lines("Recovered: ruling X from PR 978 (git); fact Y (page)", "Handoff gave: none")


class CompactionCarryTests(unittest.TestCase):
    """After a compaction, each report holds a `Recovered:` line and a `Handoff gave:` line (report_guard.py, Stop)."""

    def setUp(self):
        self.folder = tempfile.mkdtemp(dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.sid = "cc-" + uuid.uuid4().hex

    def stop(self, records, active=False):
        path = write_transcript(records, self.folder)
        hook = {"hook_event_name": "Stop", "transcript_path": path, "stop_hook_active": active,
                "session_id": self.sid}
        run = run_guard(REPORT_GUARD, hook, env=dict(os.environ, CLAUDE_CODE_SUBAGENT_MODEL="sonnet"))
        self.assertEqual(run.returncode, 0, run.stderr[-300:])
        return json.loads(run.stdout) if run.stdout.strip() else None

    @staticmethod
    def compacted_turn(reply):
        """A turn that compacts mid-turn, then commits and replies. The summary record sits after the
        boundary and before the commit, so the commit lands after the last human message."""
        return [human("do the task"), compact_boundary(), compact_summary(),
                tool_use_msg("Bash", {"command": "git commit -m x"}), tool_result_msg(),
                assistant_text(reply)]

    def assertBlocksForRecovered(self, out):
        self.assertIsNotNone(out, "no block: the first report after a compaction has no Recovered line")
        self.assertEqual(out["decision"], "block")
        self.assertIn("Recovered guard", out["reason"])

    def assertBlocksNaming(self, out, *names):
        """A block whose reason starts "Recovered guard:" and names each of `names`."""
        self.assertIsNotNone(out, "no block; the reason should name %r" % (names,))
        self.assertEqual(out["decision"], "block")
        self.assertTrue(out["reason"].startswith("Recovered guard:"), out["reason"][:200])
        for name in names:
            self.assertIn(name, out["reason"])

    def assertOnlyMissing(self, out, name):
        """A block whose reason says the line `name` has not landed, and names no other carry line."""
        self.assertBlocksNaming(out)
        self.assertIn("no %s line has landed since" % name, out["reason"],
                      "the refusal does not say %r is missing" % name)
        for other in ("Recovered", "Handoff gave"):
            if other != name:
                self.assertNotIn("%s line" % other, out["reason"], "the refusal names %r, which is not missing" % other)

    def test_cc_red_landed_turn_after_compaction_without_line_blocks(self):
        # Catches: a landed turn after a compaction passes with no Recovered line.
        self.assertBlocksForRecovered(self.stop(self.compacted_turn(REPORT_NO_LINE)))

    def test_cc_red_recovered_line_in_the_wrong_place_blocks(self):
        rows = [
            # Catches: a line above the report blockquote counts, when only the blockquote may hold it.
            "Recovered: none\n\n" + REPORT_NO_LINE,
            # Catches: a word that ends in "recovered:" is read as the line.
            "> **Done** BUILT abc123\n> **Deviations** Unrecovered: P3 ruling\n> **Next** ship it",
            # Catches: a Done-item line above the report blockquote counts, when only the blockquote may hold it.
            "- OTHER: Recovered: x (git)\n\n" + REPORT_NO_LINE,
        ]
        for reply in rows:
            with self.subTest(reply=reply):
                self.assertBlocksForRecovered(self.stop(self.compacted_turn(reply)))

    def test_cc_green_recovered_line_forms_pass(self):
        rows = [
            # Catches: the bullet line under Deviations is refused.
            REPORT_BOTH_NONE,
            # Catches: the line written inline after the Deviations label is refused.
            "> **Done** BUILT abc123\n> **Deviations** Recovered: none\n> Handoff gave: none\n> **Next** ship it",
            # Catches: an upper-case label is refused (the label is any case).
            "> **Done** BUILT abc123\n> **Deviations** RECOVERED: none\n> Handoff gave: none\n> **Next** ship it",
            # Catches: the line after a semicolon in Next is refused.
            "> **Done** BUILT abc123\n> **Deviations** Handoff gave: none\n> **Next** ship it; Recovered: none",
            # Catches: a ruling with a source named in the line is refused.
            report_lines("Recovered: P3 ruling from PR #978 (git)", "Handoff gave: none"),
            # Catches: a bold bullet line is refused. Bold passes, as it does at line start.
            "> **Done** BUILT abc123\n> **Deviations**\n> - **Recovered:** none\n> - Handoff gave: none\n> **Next** ship it",
        ]
        for reply in rows:
            with self.subTest(reply=reply):
                self.assertIsNone(self.stop(self.compacted_turn(reply)), reply)

    def test_cc_green_earlier_report_with_both_lines_satisfies_the_demand(self):
        # Catches: lines given earlier since the boundary still demand them again, in a report or in prose.
        for earlier in (REPORT_BOTH_NONE, "Recovered: none\nHandoff gave: none"):
            with self.subTest(earlier=earlier):
                records = [human("do the task"), compact_boundary(), compact_summary(),
                           assistant_text(earlier),
                           human("next task"),
                           tool_use_msg("Bash", {"command": "git commit -m x"}), tool_result_msg(),
                           assistant_text(REPORT_NO_LINE)]
                self.assertIsNone(self.stop(records))

    def test_cc_red_earlier_report_without_the_line_does_not_satisfy(self):
        # Catches: an earlier report with no Recovered line since the boundary satisfies the demand.
        records = [human("do the task"), compact_boundary(), compact_summary(),
                   assistant_text(REPORT_NO_LINE),
                   human("next task"),
                   tool_use_msg("Bash", {"command": "git commit -m x"}), tool_result_msg(),
                   assistant_text(REPORT_NO_LINE)]
        self.assertBlocksForRecovered(self.stop(records))

    def test_cc_red_same_turn_earlier_report_without_line_does_not_satisfy(self):
        # Catches: a report given earlier in the same turn, with no line, satisfies the final report's demand.
        records = [human("do the task"), compact_boundary(), compact_summary(),
                   assistant_text(REPORT_NO_LINE),
                   tool_use_msg("Bash", {"command": "ls"}), tool_result_msg(),
                   tool_use_msg("Bash", {"command": "git commit -m x"}), tool_result_msg(),
                   assistant_text(REPORT_NO_LINE)]
        self.assertBlocksForRecovered(self.stop(records))

    def test_cc_green_bold_recovered_line_keeps_the_report_shape(self):
        # Catches: "**Recovered:**" read as an unknown report label fails the shape and sends the
        # missing-report block. Like "Departs from", it is not a report label.
        reply = "> **Done** BUILT abc123\n> **Deviations** none\n> **Recovered:** none\n> Handoff gave: none\n> **Next** ship it"
        self.assertIsNone(self.stop(self.compacted_turn(reply)))

    def test_cc_green_rewrite_without_report_shape_has_no_demand(self):
        # Catches: the rewrite after a missing-report block demands the line on a reply that is no report.
        first = self.stop(self.compacted_turn("All done."))
        self.assertIsNotNone(first, "no missing-report block on the first Stop")
        self.assertIn("does not end with the report", first["reason"])
        self.assertIsNone(self.stop(self.compacted_turn("Correction: the Done line needs a PR ref."), active=True))

    def test_cc_green_correction_line_satisfies_a_later_report(self):
        # Catches: a correction line posted after a block is not read as a Recovered line, so a later report
        # demands it again.
        records = [human("do the task"), compact_boundary(), compact_summary(),
                   tool_use_msg("Bash", {"command": "git commit -m x"}), tool_result_msg(),
                   assistant_text("All done."),
                   assistant_text("Recovered: none\nHandoff gave: none"),
                   human("next task"),
                   tool_use_msg("Bash", {"command": "git commit -m y"}), tool_result_msg(),
                   assistant_text(REPORT_NO_LINE)]
        self.assertIsNone(self.stop(records))

    def test_cc_red_two_text_blocks_report_in_the_second_blocks(self):
        # Catches: a final message split into two text blocks is read from the first block only.
        final = {"type": "assistant", "isSidechain": False,
                 "message": {"role": "assistant", "content": [
                     {"type": "text", "text": "Committed the guard."},
                     {"type": "text", "text": REPORT_NO_LINE}]}}
        records = [human("do the task"), compact_boundary(), compact_summary(),
                   tool_use_msg("Bash", {"command": "git commit -m x"}), tool_result_msg(), final]
        self.assertBlocksForRecovered(self.stop(records))

    def test_cc_red_boundary_in_an_earlier_turn_demands_the_line_on_the_next_report(self):
        # Catches: a boundary from an earlier turn, with no report since, is ignored.
        records = [human("do the task"), compact_boundary(), compact_summary(),
                   assistant_text("Working on it."),
                   human("next task"),
                   tool_use_msg("Bash", {"command": "git commit -m x"}), tool_result_msg(),
                   assistant_text(REPORT_NO_LINE)]
        self.assertBlocksForRecovered(self.stop(records))

    def test_cc_green_no_boundary_no_demand(self):
        # Catches: the line is demanded on a turn that never compacted.
        records = [human("do the task"), tool_use_msg("Bash", {"command": "git commit -m x"}),
                   tool_result_msg(), assistant_text(REPORT_NO_LINE)]
        self.assertIsNone(self.stop(records))

    def test_cc_red_mid_turn_compaction_landed_without_line_blocks(self):
        rows = [
            # Catches: a check that needs the summary record after the boundary misses a boundary with none.
            [human("do the task"), tool_use_msg("Bash", {"command": "ls"}), tool_result_msg(),
             compact_boundary(), tool_use_msg("Bash", {"command": "git commit -m x"}), tool_result_msg(),
             assistant_text(REPORT_NO_LINE)],
            # Catches: a scan that starts at the last human message misses a boundary that sits before the
            # summary record, which reads as a human message.
            self.compacted_turn(REPORT_NO_LINE),
        ]
        for records in rows:
            with self.subTest(records=len(records)):
                self.assertBlocksForRecovered(self.stop(records))

    def test_cc_red_newest_boundary_governs(self):
        # Catches: the oldest boundary is used, so its satisfied first report hides the newer boundary.
        records = [human("do the task"), compact_boundary(), compact_summary(),
                   tool_use_msg("Bash", {"command": "git commit -m x"}), tool_result_msg(),
                   assistant_text(REPORT_BOTH_NONE),
                   human("next task"), compact_boundary(), compact_summary(),
                   tool_use_msg("Bash", {"command": "git commit -m y"}), tool_result_msg(),
                   assistant_text(REPORT_NO_LINE)]
        self.assertBlocksForRecovered(self.stop(records))

    def test_cc_red_unlanded_report_after_compaction_blocks(self):
        # Catches: an unlanded turn whose reply has the report shape passes with no Recovered line.
        records = [human("what is the status?"), compact_boundary(), compact_summary(),
                   assistant_text(REPORT_NO_LINE)]
        self.assertBlocksForRecovered(self.stop(records))

    def test_cc_green_unlanded_prose_after_compaction_passes(self):
        # Catches: the line is demanded on a reply with no report shape.
        records = [human("what is the status?"), compact_boundary(), compact_summary(),
                   assistant_text("Here is what I found.")]
        self.assertIsNone(self.stop(records))

    def test_cc_red_rewrite_after_missing_report_block_names_the_line(self):
        first = self.stop(self.compacted_turn("All done."))
        self.assertIsNotNone(first, "no missing-report block on the first Stop")
        self.assertIn("does not end with the report", first["reason"])
        # The rewrite reads the marker the missing-report block left, and checks the Recovered line once.
        self.assertBlocksForRecovered(self.stop(self.compacted_turn(REPORT_NO_LINE), active=True))

    def test_cc_correction_block_leaves_no_marker(self):
        # Catches: a Recovered correction leaves a marker, so its rewrite is checked again and loops.
        self.assertBlocksForRecovered(self.stop(self.compacted_turn(REPORT_NO_LINE)))
        self.assertIsNone(self.stop(self.compacted_turn(REPORT_NO_LINE), active=True))

    def test_cc_red_handoff_gave_missing_blocks(self):
        # Catches: a Recovered line with no Handoff gave line passes.
        out = self.stop(self.compacted_turn(report_lines("Recovered: none")))
        self.assertBlocksNaming(out, "Handoff gave")
        self.assertOnlyMissing(out, "Handoff gave")

    def test_cc_red_recovered_missing_with_handoff_present_blocks(self):
        # Catches: a Handoff gave line with no Recovered line passes.
        out = self.stop(self.compacted_turn(report_lines("Handoff gave: none")))
        self.assertBlocksNaming(out)
        self.assertOnlyMissing(out, "Recovered")

    def test_cc_red_handoff_line_outside_the_blockquote_blocks(self):
        # Catches: a Handoff gave line above the report blockquote counts for the current reply, plain or as a Done item.
        for above in ("Handoff gave: none", "- OTHER: Handoff gave: none"):
            with self.subTest(above=above):
                reply = above + "\n\n" + report_lines("Recovered: none")
                self.assertBlocksNaming(self.stop(self.compacted_turn(reply)), "Handoff gave")

    def test_cc_green_both_lines_with_sources_pass(self):
        rows = [
            # Catches: a sourced Recovered line with a Handoff gave line is refused.
            REPORT_BOTH_SOURCED,
            # Catches: the source words are read without regard to case.
            report_lines("Recovered: fact Z (GIT); fact W (Digest)", "Handoff gave: none"),
            # Catches: a Handoff gave item is judged for a source. Only the Recovered items need one.
            report_lines("Recovered: none", "Handoff gave: ruling Q from PR 12"),
        ]
        for reply in rows:
            with self.subTest(reply=reply):
                self.assertIsNone(self.stop(self.compacted_turn(reply)), reply)

    def test_cc_red_recovered_item_without_a_source_blocks(self):
        # Catches: a Recovered item that names no git, page or digest source passes.
        rows = [
            (report_lines("Recovered: ruling X", "Handoff gave: none"), "ruling X"),
            (report_lines("Recovered: rule A (git); fact B", "Handoff gave: none"), "fact B"),
            (report_lines("Recovered: a (git); b", "Handoff gave: none"), None),
        ]
        for reply, name in rows:
            with self.subTest(reply=reply):
                self.assertBlocksNaming(self.stop(self.compacted_turn(reply)), *([name] if name else []))

    def test_cc_red_source_word_must_match_a_whole_word(self):
        # Catches: "git" inside "gitlab", or "page" inside "pages", counts as a source.
        for item in ("fact Z (gitlab)", "fact Z (pages)"):
            with self.subTest(item=item):
                reply = report_lines("Recovered: " + item, "Handoff gave: none")
                self.assertBlocksNaming(self.stop(self.compacted_turn(reply)), item)

    def test_cc_green_bold_handoff_line_keeps_the_report_shape(self):
        # Catches: "**Handoff gave:**" read as an unknown report label fails the shape.
        reply = "> **Done** BUILT abc123\n> **Deviations** Recovered: none\n> **Handoff gave:** none\n> **Next** ship it"
        self.assertIsNone(self.stop(self.compacted_turn(reply)))

    def test_cc_green_no_boundary_no_demand_for_either_line(self):
        # Catches: either line, or its sources, demanded on a turn that never compacted.
        records = [human("do the task"), tool_use_msg("Bash", {"command": "git commit -m x"}),
                   tool_result_msg(), assistant_text(report_lines("Recovered: ruling X"))]
        self.assertIsNone(self.stop(records))

    def test_cc_green_earlier_recovered_line_and_current_handoff_line_pass(self):
        # Catches: a Handoff gave line in the current report is refused when an earlier report holds the Recovered line.
        records = [human("do the task"), compact_boundary(), compact_summary(),
                   assistant_text(report_lines("Recovered: none")),
                   human("next task"),
                   tool_use_msg("Bash", {"command": "git commit -m x"}), tool_result_msg(),
                   assistant_text(report_lines("Handoff gave: none"))]
        self.assertIsNone(self.stop(records))

    def test_cc_green_earlier_satisfying_line_is_not_judged_again(self):
        # Catches: an earlier report that already satisfied the demand is judged again for its sources.
        records = [human("do the task"), compact_boundary(), compact_summary(),
                   assistant_text(report_lines("Recovered: ruling X", "Handoff gave: none")),
                   human("next task"),
                   tool_use_msg("Bash", {"command": "git commit -m x"}), tool_result_msg(),
                   assistant_text(REPORT_NO_LINE)]
        self.assertIsNone(self.stop(records))

    def test_cc_red_rewrite_with_recovered_but_no_handoff_blocks(self):
        # Catches: the rewrite after a missing-report block checks the Recovered line but not the Handoff gave line.
        first = self.stop(self.compacted_turn("All done."))
        self.assertIsNotNone(first, "no missing-report block on the first Stop")
        self.assertIn("does not end with the report", first["reason"])
        self.assertBlocksNaming(self.stop(self.compacted_turn(report_lines("Recovered: none")), active=True),
                                "Handoff gave")

    def test_cc_green_none_forms_pass_the_source_check(self):
        # Catches: a none with a trailing mark, a backtick, or a word after it is read as a sourceless item.
        rows = [
            "Recovered: none needed",
            "Recovered: none - summary complete",
            "Recovered: none (the summary held all)",
            "Recovered: none;",
            "Recovered: _none_",
            "Recovered: nothing was lost",
            "`Recovered: none`",
            "Recovered: X (page); nothing else.",
        ]
        for line in rows:
            with self.subTest(line=line):
                self.assertIsNone(self.stop(self.compacted_turn(report_lines(line, "Handoff gave: none"))), line)

    def test_cc_green_semicolon_inside_parentheses_does_not_split(self):
        # Catches: a ";" inside parentheses splits one sourced item into an unsourced item.
        reply = report_lines("Recovered: X from page (commit abc; merged 3 days ago)", "Handoff gave: none")
        self.assertIsNone(self.stop(self.compacted_turn(reply)))

    def test_cc_green_recovered_line_starts_after_a_mark_or_a_separator(self):
        # Catches: a line after a report label, a quote mark, or ". " is not read as a Recovered line.
        rows = [
            "> **Done** BUILT abc123\n> **Deviations:** Recovered: none\n> Handoff gave: none\n> **Next** ship it",
            '> **Done** BUILT abc123\n> **Deviations**\n> "Recovered: none"\n> Handoff gave: none\n> **Next** ship it',
            "> **Done** BUILT abc123\n> **Deviations** Handoff gave: none\n> **Next** ship it. Recovered: none",
        ]
        for reply in rows:
            with self.subTest(reply=reply):
                self.assertIsNone(self.stop(self.compacted_turn(reply)), reply)

    def test_cc_green_mid_sentence_recovered_after_demand_met_passes(self):
        # Catches: a mid-sentence or backticked "recovered:" is read as a Recovered line, and its item is
        # judged for a source, after the demand is already met.
        earlier = report_lines("Recovered: none", "Handoff gave: none")
        later = [
            "> **Done** BUILT the `Recovered:` guard, PR #5\n> **Deviations** none\n> **Next** ship it",
            "> **Done** BUILT abc123\n> **Deviations** none\n> **Next** the janitor recovered: 3 files",
        ]
        for reply in later:
            with self.subTest(reply=reply):
                records = [human("do the task"), compact_boundary(), compact_summary(),
                           assistant_text(earlier),
                           human("next task"),
                           tool_use_msg("Bash", {"command": "git commit -m x"}), tool_result_msg(),
                           assistant_text(reply)]
                self.assertIsNone(self.stop(records), reply)

    def test_cc_red_mid_sentence_recovered_does_not_satisfy_the_pending_demand(self):
        # Catches: a mid-sentence or backticked "recovered:" satisfies the demand for the Recovered line.
        rows = [
            "> **Done** BUILT abc123\n> **Deviations** the janitor recovered: 3 files from git\n"
            "> Handoff gave: none\n> **Next** ship it",
            "> **Done** BUILT the `Recovered:` guard, PR #5\n> **Deviations** none\n"
            "> Handoff gave: none\n> **Next** ship it",
        ]
        for reply in rows:
            with self.subTest(reply=reply):
                out = self.stop(self.compacted_turn(reply))
                self.assertBlocksNaming(out)
                self.assertIn("Recovered line", out["reason"])

    def test_cc_green_unsourced_recovered_line_after_demand_met_passes(self):
        # Catches: the source check judges a Recovered item after an earlier report already met the demand.
        records = [human("do the task"), compact_boundary(), compact_summary(),
                   assistant_text(report_lines("Recovered: ruling X from PR 978 (git)", "Handoff gave: none")),
                   human("next task"),
                   tool_use_msg("Bash", {"command": "git commit -m x"}), tool_result_msg(),
                   assistant_text(report_lines("Recovered: ruling X", "Handoff gave: none"))]
        self.assertIsNone(self.stop(records))

    def test_cc_green_bare_recovered_line_with_a_sourced_bullet_passes(self):
        # Catches: a bare "Recovered:" with its items below is read as having no items.
        reply = ("> **Done** BUILT abc123\n> **Deviations**\n> Handoff gave: none\n"
                 "> Recovered:\n> - ruling X (git)\n> **Next** ship it")
        self.assertIsNone(self.stop(self.compacted_turn(reply)))

    def test_cc_red_bare_recovered_line_with_an_unsourced_bullet_blocks(self):
        # Catches: a bullet under a bare "Recovered:" passes with no source.
        reply = ("> **Done** BUILT abc123\n> **Deviations**\n> Handoff gave: none\n"
                 "> Recovered:\n> - ruling X\n> **Next** ship it")
        self.assertBlocksNaming(self.stop(self.compacted_turn(reply)), "ruling X")

    def test_cc_red_bare_recovered_line_with_nothing_below_blocks(self):
        # Catches: a bare "Recovered:" with nothing below it passes as a present line.
        reply = "> **Done** BUILT abc123\n> **Deviations**\n> Handoff gave: none\n> Recovered:\n> **Next** ship it"
        out = self.stop(self.compacted_turn(reply))
        self.assertBlocksNaming(out)
        self.assertIn("Recovered line", out["reason"])

    def test_cc_red_both_lines_missing_join_with_and(self):
        # Catches: the refusal joins the two missing lines with "or", which reads as either one being enough.
        out = self.stop(self.compacted_turn(REPORT_NO_LINE))
        self.assertBlocksNaming(out, "no Recovered line and no Handoff gave line has landed since")

    def test_cc_green_other_done_item_lines_count(self):
        # Catches: a Done item tagged OTHER, "- OTHER: Recovered:" or "- OTHER: Handoff gave:", is not read as its line.
        reply = "> **Done** BUILT abc123\n> - OTHER: Recovered: x (git)\n> - OTHER: Handoff gave: x\n> **Next** ship it"
        out = self.stop(self.compacted_turn(reply))
        self.assertIsNone(out, "a Done item tagged OTHER does not count: %r" % (out,))

    def test_cc_green_built_and_recorded_done_item_lines_count(self):
        # Catches: a Done item tagged BUILT or RECORDED, "- BUILT: Recovered:" or "- RECORDED: Handoff gave:", is not read as its line.
        reply = ("> **Done** BUILT abc123\n> - BUILT: Recovered: x from PR #978 (git)\n"
                 "> - RECORDED: Handoff gave: x from PR #978\n> **Next** ship it")
        out = self.stop(self.compacted_turn(reply))
        self.assertIsNone(out, "a Done item tagged BUILT or RECORDED does not count: %r" % (out,))

    def test_cc_red_tags_outside_the_done_kinds_do_not_count(self):
        # Catches: a bullet tagged NOTE or DONE, which is no Done kind, is read as its carry line.
        rows = [
            (report_lines("Recovered: x (git)", "NOTE: Handoff gave: x"), "Handoff gave"),
            (report_lines("DONE: Recovered: x (git)", "Handoff gave: x"), "Recovered"),
        ]
        for reply, name in rows:
            with self.subTest(reply=reply):
                self.assertOnlyMissing(self.stop(self.compacted_turn(reply)), name)

    def test_cc_red_fenced_carry_lines_above_the_report_do_not_count(self):
        # Catches: "Recovered:" and "Handoff gave:" inside a code fence above the report count as carry lines.
        reply = "```\nRecovered: x (git)\nHandoff gave: x\n```\n\n" + REPORT_NO_LINE
        self.assertBlocksForRecovered(self.stop(self.compacted_turn(reply)))

    def test_cc_red_mid_item_recovered_text_is_not_a_carry_line(self):
        # Catches: a backticked or mid-sentence "recovered:" after a Done-item tag is read as the Recovered line.
        for item in ("- OTHER: built the `Recovered:` check", "- OTHER: the janitor recovered: 3 files from git"):
            with self.subTest(item=item):
                reply = "> **Done** BUILT abc123\n> **Deviations**\n> %s\n> Handoff gave: none\n> **Next** ship it" % item
                self.assertOnlyMissing(self.stop(self.compacted_turn(reply)), "Recovered")

    def test_cc_red_other_tag_with_no_bullet_is_not_a_carry_line(self):
        # Catches: an OTHER tag at line start, with no bullet, is read as a Done item's Handoff gave line.
        reply = "> **Done** BUILT abc123\n> **Deviations**\n> Recovered: x (git)\n> OTHER: Handoff gave: x\n> **Next** ship it"
        self.assertOnlyMissing(self.stop(self.compacted_turn(reply)), "Handoff gave")


class CompactionCarryCostTests(unittest.TestCase):
    """The compaction-carry check reads the transcript it already opens: no process, and no file
    except the marker a missing-report block already writes."""

    def setUp(self):
        self.folder = tempfile.mkdtemp(dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.sid = "cc-" + uuid.uuid4().hex
        self.home = os.path.join(self.folder, "home")
        self.config = os.path.join(self.home, ".claude")
        os.makedirs(self.config)

    def files(self):
        found = set()
        for root, _dirs, names in os.walk(self.folder):
            found.update(os.path.join(root, name) for name in names)
        return found

    def run_hook(self, records):
        write_transcript(records, self.folder)
        hook = {"hook_event_name": "Stop", "transcript_path": os.path.join(self.folder, "transcript.jsonl"),
                "stop_hook_active": False, "session_id": self.sid}
        env = dict(os.environ, HOME=self.home, CLAUDE_CONFIG_DIR=self.config,
                   CLAUDE_CODE_SUBAGENT_MODEL="sonnet")
        before = self.files()
        run = run_guard(REPORT_GUARD, hook, env=env, refuse_process=True)
        self.assertEqual(run.returncode, 0, run.stderr[-300:])
        self.assertNotIn("tried to start a process", run.stderr)
        out = json.loads(run.stdout) if run.stdout.strip() else None
        return out, sorted(self.files() - before)

    def test_cc_cost_recovered_block_starts_no_process_and_writes_no_file(self):
        records = [human("do the task"), compact_boundary(), compact_summary(),
                   tool_use_msg("Bash", {"command": "git commit -m x"}), tool_result_msg(),
                   assistant_text(REPORT_NO_LINE)]
        out, new = self.run_hook(records)
        # The block shows the check ran, so the cost below is the check's own.
        self.assertIsNotNone(out, "no block: the check did not run on the compacted turn")
        self.assertIn("Recovered guard", out["reason"])
        self.assertEqual([os.path.basename(path) for path in new], ["guard.log"],
                         "a block appends its guard.log line and writes no other file: %r" % new)

    def test_cc_cost_missing_report_writes_only_the_marker(self):
        records = [human("do the task"), compact_boundary(), compact_summary(),
                   tool_use_msg("Bash", {"command": "git commit -m x"}), tool_result_msg(),
                   assistant_text("All done.")]
        out, new = self.run_hook(records)
        self.assertIsNotNone(out, "no missing-report block")
        self.assertIn("does not end with the report", out["reason"])
        self.assertEqual(sorted(os.path.basename(path) for path in new), sorted(["guard.log", self.sid + ".report-block"]),
                         "a missing report writes the marker and its guard.log line: %r" % new)

    def test_cc_cost_both_lines_pass_starts_no_process_and_writes_no_file(self):
        records = [human("do the task"), compact_boundary(), compact_summary(),
                   tool_use_msg("Bash", {"command": "git commit -m x"}), tool_result_msg(),
                   assistant_text(REPORT_BOTH_SOURCED)]
        out, new = self.run_hook(records)
        self.assertIsNone(out, "a block on a report that carries both lines: %r" % out)
        self.assertEqual(new, [], "the check wrote files: %r" % new)


# The form lines a pick carries (rule question-form): Goal, then Problem with a stake, then Based on. One home: the
# pick fixtures of this file and of test_report_guard_remedy.py take these lines, and no other copy.
PICK_FORM_LINES = ["Goal: the stamp check runs in the lint job",
                   "Problem (risk): the pick needs your word",
                   "Based on (assumed): the report guard reads the Input Needed item"]
# A pick asked through the box, with two or more options, needs a finished refuter run that it cites (rule consult-before-ask).
# CITED_BASED is the Based on line that cites tcj's finished run; refuter_run_records() is that run's records for a turn.
PICK_BASED = PICK_FORM_LINES[2]
CITED_BASED = "Based on (assumed): refuter run (Refuter: %s) read the pick" % tcj.CB_RUN
CITED_FORM_LINES = [line.replace(PICK_BASED, CITED_BASED) for line in PICK_FORM_LINES]  # the form lines, the Based on line cited


def refuter_run_records():
    """The finished refuter run that CITED_BASED names: its records, for the turn's transcript. Its brief holds the pick's
    Problem sentence, so it read the pick (question_form.read_by)."""
    return tcj.cb_refuter_run("cb-pick", tcj.CB_RUN, tcj.CB_REPORT, PICK_FORM_LINES[1] + "\nfold the guard, or add a second hook. Also: ask, or deny.")

# Once the page holds the question, a session that is not the writer cites the item by the id it sent (see
# "Chat first" in the waiting-page skill). A reply with options holds the cite and its `a) <label>` lines; the form
# check refuses no other line. A reply with no options holds the cite alone. Only the writer knows the item number, so
# the block never names `on the page, item N`.
# The two forms, as the refusal words them. The options form pairs the cite with its option lines; the one-line form is the
# cite alone. A bare "Page item:" would match either form, so each form names its own shape.
OPTIONS_FORM = "with options, `Page item: <id>` and one `a) <label>` line per option"
ONE_LINE_FORM = "with no options, `Page item: <id>` alone"
NOT_NUMBERED = "on the page, item"  # the item number only the writer knows; a non-writer's block never names it
NOT_SENT = "was not sent to the page writer"  # the no-send reason; a counted send keeps it out of the block
OLD_CLAIM = "already on the waiting page"  # the block says what was checked, never that the page holds the question
SENT_WORDS = re.compile(r"\bsend\b|\bsent\b|\bwent out\b|\bwrite\b")


def chat_form_lines(labels):
    """The chat form of a question with `labels` as its options: question_source.render's `chat` text, as lines."""
    return QS.render({"id": "q1", "title": "Fold or hook", "options": [{"label": x} for x in labels]})["chat"].split("\n")


def assert_on_the_page(test, out, form):
    """A counted send or an items write put the question on the page, so the reply must take `form`. Scope first: the
    send counted, so the no-send reason is absent. Then the subject: the block names the form, and its reason says what
    was checked, a send or an items write, not that the page already holds the question. Why: any send to the writer
    counts, and only the writer assigns the item number, so the reason must not claim more than the check saw."""
    test.assertIsNotNone(out, "the question passed; expected a block")
    test.assertEqual(out.get("decision"), "block", out)
    reason = out.get("reason", "")
    test.assertNotIn(NOT_SENT, reason, "the Pick guard refused it, so its send did not count: %r" % reason)
    test.assertIn(form, reason, "the block does not name the form the reply takes: %r" % reason)
    test.assertRegex(reason, SENT_WORDS, "the block does not say what was checked: %r" % reason)
    test.assertNotIn(OLD_CLAIM, reason, "the block says the page holds the question, not what was sent: %r" % reason)
    test.assertNotIn(NOT_NUMBERED, reason, "the block names an item number, which only the page writer knows: %r" % reason)
    test.assertNotIn("consult-before-ask", reason, "the consult rule judged a turn that relayed the pick: %r" % reason)


class PickGuardTests(unittest.TestCase):
    """decisions-reach-a-clickable-pick: an Input Needed pick needs the question box or a linked waiting-page item."""

    PAGE = "https://claude.ai/artifact/waitpage1"
    OTHER = "https://claude.ai/artifact/otherrepo9"
    GMAIL = "https://claude.ai/artifact/gmailpage2"  # the waiting page's link in another account, a second link of one page
    # The line a pick carries in its Input Needed item (rule question-departs): what is on main, and what changes.
    DEPARTS_LINE = "Departs from: lint/report_guard.py pick check — it also needs a Departs from line"
    PICK_BARE = ("> **Done** OTHER read the code\n"
                 "> **Input Needed** Two ways:\n" + "".join("> %s\n" % line for line in PICK_FORM_LINES) +
                 "> A (my pick): fold the guard\n> B: add a second hook\n"
                 "> **Next** wait")
    PICK = PICK_BARE.replace("> **Next** wait", "> " + DEPARTS_LINE + "\n> **Next** wait")
    # The page link sits inside the report, on the Next line: a landed turn's report ends the reply.
    PICK_LINKED = PICK.replace("> **Next** wait", "> **Next** wait " + PAGE)
    PICK_BARE_LINKED = PICK_BARE.replace("> **Next** wait", "> **Next** wait " + PAGE)
    FORM_LINES = ["Goal: the stamp check runs in the lint job",
                  "Problem (risk): the pick needs your word",
                  "Based on (read): the report guard reads the Input Needed item (hooks/guard.py:120)"]

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = os.path.join(self.tmp.name, "repo")
        os.makedirs(os.path.join(self.repo, ".git"))
        os.makedirs(os.path.join(self.repo, ".claude"))
        with open(os.path.join(self.repo, ".claude", "layout-extras.json"), "w") as f:
            json.dump({"kinds": {}, "waiting-page": self.PAGE}, f)

    def verdict(self, reply, calls=(), landed=False, repo=None, block=(), extra=(), boundary=False):
        records = [human("decide")]
        if landed:
            records.append(tool_use_msg("Bash", {"command": "git commit -m x"}))
        for name, inp, side in calls:
            rec = tool_use_msg(name, inp)
            rec["isSidechain"] = side
            records.append(rec)
        records += list(extra)
        if boundary:
            records.append(compact_boundary())
        records.append(assistant_text(reply))
        path = write_transcript(records, self.tmp.name)
        hook = {"hook_event_name": "Stop", "transcript_path": path, "stop_hook_active": False,
                "cwd": repo or self.repo}
        run = run_guard(REPORT_GUARD, hook, block=block)
        self.assertEqual(run.returncode, 0)
        self.last_stderr = run.stderr  # the UNKNOWN lines a check that could not run prints
        return json.loads(run.stdout) if run.stdout.strip() else None

    def page_set(self, url=None, collection="items", action="set"):
        return ("ArtifactData", {"action": action, "collection": collection, "url": url or self.PAGE,
                                 "doc_id": "q1"}, False)

    def test_pk_red_pick_with_no_control_blocks(self):
        # Catches: the Oct 27 incident, a pick as report text only, on an unlanded and a landed turn.
        # Catches: the refusal offering the question box in a repo with a waiting page. The writer is the route.
        for landed in (False, True):
            with self.subTest(landed=landed):
                out = self.verdict(self.PICK, landed=landed)
                self.assertEqual(out["decision"], "block")
                self.assertIn("Pick guard", out["reason"])
                self.assertIn("writer", out["reason"])
                self.assertNotRegex(out["reason"], r"\bbox\b")

    def test_pk_red_option_forms_block(self):
        rows = [
            "> **Input Needed** A or B: fold it or add a hook?",
            "> **Input Needed** Two ways:\n> 1. fold the guard\n> 2. add a hook",
            "> **Input Needed** Two ways: 1. stack them (my pick). 2. one per file.",
            "> **Input Needed** Is it A or B? A (my pick) keeps the hook.",
            "> **Input Needed**\n> A) fold it\n> B) add a hook",
            "> **Input Needed** Two ways: A (my pick) fold it. B add a hook.",
            # Pick context inside numbered items still counts, as does a pick line under them.
            "> **Input Needed**\n> 1. Fold it (recommended)\n> 2. Add a hook",
            "> **Input Needed**\n> 1. Fold it (coordinator's pick)\n> 2. Add a hook",
            "> **Input Needed**\n> 1. Choose the guard to fold\n> 2. Add a hook",
            "> **Input Needed**\n> 1. Cap: A or B\n> 2. Runner: A or B",
            "> **Input Needed**\n> 1. fold the guard\n> 2. add a hook\n> Pick one.",
        ]
        for row in rows:
            with self.subTest(row=row):
                out = self.verdict("> **Done** OTHER read it\n" + row)
                self.assertEqual(out["decision"], "block")
                self.assertIn("Pick guard", out["reason"])

        # "option" or "way" in the question that closes the last item is pick context. Each row has no other.
        closing = [
            "> **Input Needed** 1. fold it 2. add a hook. Which option do you want?",
            "> **Input Needed**\n> 1. Fold the guard\n> 2. Add a hook. Which way?",
            "> **Input Needed**\n> 1. Fold it\n> 2. Add a hook\n>    Which option?",
            "> **Input Needed** 1. fold it 2. add a hook, which option?",
            "> **Input Needed**\n> 1. Fold it\n> 2. Add a hook - which way?",
            "> **Input Needed**\n> 1. Fold it\n> 2. Add a hook: which option do you want?",
        ]
        for row in closing:
            with self.subTest(row=row):
                out = self.verdict("> **Done** OTHER read it\n" + row)
                # A "?" alone trips the Pick guard. Only a text read as a pick gets the pick's form checks.
                self.assertIn("the Input Needed pick has a problem", (out or {}).get("reason", ""), "not read as a pick")

    def test_pk_red_page_write_to_another_repo_blocks(self):
        self.assert_pick_blocked(self.PICK + "\n\n" + self.OTHER, calls=[self.page_set(self.OTHER)])

    def test_pk_green_page_write_without_link_reaches_the_page(self):
        # The writer's items write is the send. The page then holds the question, so the reply takes the options form.
        assert_on_the_page(self, self.verdict(self.PICK, [self.page_set()]), OPTIONS_FORM)

    def two_link_repo(self):
        """A repo whose waiting page entry holds two account links, one page: the current link and the gmail link."""
        repo = os.path.join(self.tmp.name, "two-links")
        os.makedirs(os.path.join(repo, ".git"))
        os.makedirs(os.path.join(repo, ".claude"))
        entry = {"id": "queue", "role": "waiting-page", "export": "waiting",
                 "links": [{"account": "current", "url": self.PAGE}, {"account": "gmail", "url": self.GMAIL}]}
        with open(os.path.join(repo, ".claude", "layout-extras.json"), "w") as f:
            json.dump({"kinds": {}, "artifacts": [entry]}, f)
        return repo

    def test_pk_green_page_write_to_the_gmail_link_reaches_the_page(self):
        # Catches: an items write to the waiting page's link in another account refused as a write to another page,
        # because the pick check compares the write to the first link only. Any link of the waiting page is the page.
        repo = self.two_link_repo()
        out = self.verdict(self.PICK, [self.page_set(self.GMAIL)], repo=repo)
        assert_on_the_page(self, out, OPTIONS_FORM)

    def test_pk_green_page_write_to_the_current_link_reaches_the_page_in_a_two_link_repo(self):
        # Control: the first link still counts when the entry holds a second link.
        repo = self.two_link_repo()
        assert_on_the_page(self, self.verdict(self.PICK, [self.page_set()], repo=repo), OPTIONS_FORM)

    def test_pk_red_page_write_to_a_link_the_page_does_not_hold_blocks_in_a_two_link_repo(self):
        # Catches: any artifact link passing as the waiting page once the entry holds two links.
        repo = self.two_link_repo()
        self.assert_pick_blocked(self.PICK, calls=[self.page_set(self.OTHER)], repo=repo)

    def test_pk_red_page_write_on_another_host_blocks(self):
        # Catches: a URL on another host passing as the waiting page, because the write is matched on its artifact id alone.
        self.assert_pick_blocked(self.PICK, calls=[self.page_set("https://evil.example/artifact/waitpage1")],
                                 why="an items write to a URL on another host, naming the waiting page's id, was accepted")

    def test_pk_red_page_write_with_an_extra_path_segment_blocks(self):
        # Catches: a claude.ai URL with a segment before the id passing as the waiting page, because only the last segment is compared.
        self.assert_pick_blocked(self.PICK, calls=[self.page_set("https://claude.ai/artifact/OTHER/waitpage1")],
                                 why="an items write to a claude.ai URL with an extra path segment was accepted as the waiting page")

    def test_pk_green_page_write_to_the_code_form_of_the_page_reaches_the_page(self):
        # Control: the /code/ form of the page's own link is the same page.
        out = self.verdict(self.PICK, [self.page_set("https://claude.ai/code/artifact/waitpage1")])
        assert_on_the_page(self, out, OPTIONS_FORM)

    def test_pk_green_page_write_with_a_trailing_slash_reaches_the_page(self):
        # Control: a trailing slash on the page's own link is the same page.
        out = self.verdict(self.PICK, [self.page_set("https://claude.ai/artifact/waitpage1/")])
        assert_on_the_page(self, out, OPTIONS_FORM)

    def test_pk_red_agent_calls_do_not_count(self):
        # An agent's box and write do not count. With no link in the reply, the pick still blocks
        # (decisions-reach-a-clickable-pick).
        calls = [("AskUserQuestion", {}, True), ("ArtifactData", self.page_set()[1], True)]
        self.assert_pick_blocked(self.PICK, calls=calls)

    def test_pk_red_pick_with_no_link_blocks_whatever_the_calls(self):
        # Catches: another collection or a get passing as the send. An items update passes (the green test below).
        for call in (self.page_set(collection="notes"), self.page_set(action="get")):
            with self.subTest(call=call):
                self.assert_pick_blocked(self.PICK, calls=[call])

    def test_pk_red_page_link_alone_blocks_whatever_the_calls(self):
        # A page link alone is not a send. A link only shows the page; nothing reaches the writer, so the question still blocks.
        reply = self.PICK + "\n" + self.PAGE
        for calls in ([], [self.page_set(collection="notes")], [self.page_set(action="get")]):
            with self.subTest(calls=calls):
                self.assert_pick_blocked(reply, calls=calls)

    def no_page_repo(self):
        """A repo with no waiting page. The question box counts there, and nowhere else."""
        bare = os.path.join(self.tmp.name, "bare")
        if not os.path.isdir(bare):
            os.makedirs(os.path.join(bare, ".git"))
        return bare

    def test_pk_green_unknown_page_box_and_write_pass(self):
        # With no waiting page, the box or the writer's items write still passes (spec v2, "No page").
        # The write passes the consult rule only with a refuter run behind the pick: with no page, a write relays nothing.
        bare = self.no_page_repo()
        cited, extra = self.cited_box(self.PICK)
        self.assertIsNone(self.verdict(cited + "\n" + self.PAGE, [self.page_set()], extra=refuter_run_records(), repo=bare))
        self.assertIsNone(self.verdict(cited, extra=extra, repo=bare))

    def consult_reason(self, out):
        return (out or {}).get("reason", "")

    def test_cb_red_no_page_items_write_does_not_exempt_the_pick(self):
        # Catches: in a repo with no page, any items write exempting the Input Needed pick from the consult rule
        # (waiting_page reads "unknown", and consult_problem took that as a relay). Old report: None.
        out = self.verdict(self.PICK + "\n" + self.PAGE, [self.page_set()], repo=self.no_page_repo())
        self.assertIn("consult-before-ask", self.consult_reason(out), "a no-page items write exempted the pick: %r" % out)

    def test_cb_green_write_to_the_page_exempts_the_pick(self):
        # Control: the page repo's own items write relays the pick, so the consult rule does not judge it.
        out = self.verdict(self.PICK + "\n" + self.PAGE, [self.page_set()])
        self.assertNotIn("consult-before-ask", self.consult_reason(out), out)

    def test_cb_pin_items_write_to_another_artifact_in_a_page_repo(self):
        # Pins main's reading: a write to an artifact that is not the repo's page is no relay, so the consult rule judges.
        out = self.verdict(self.PICK, [self.page_set(url=self.OTHER)])
        self.assertIn("consult-before-ask", self.consult_reason(out), out)

    def test_cb_green_unknown_root_keeps_the_items_exemption(self):
        # Cannot tell which repo's page the write targets, so the exemption stays. A cwd outside any repo has no root.
        outside = tempfile.mkdtemp(dir=self.tmp.name)
        self.assertIsNone(RG.repo_root(outside), "the fixture folder sits inside a repo, so the root is known")
        out = self.verdict(self.PICK + "\n" + self.PAGE, [self.page_set()], repo=outside)
        self.assertNotIn("consult-before-ask", self.consult_reason(out), out)

    def cited_box(self, pick):
        """The pick, its Based on line citing a finished refuter run, and the turn's records: that run, then the box. A pick
        asked through the box needs that evidence, or the consult rule refuses it."""
        cited = pick.replace(PICK_BASED, CITED_BASED)
        return cited, refuter_run_records() + [tool_use_msg("AskUserQuestion", {})]

    def owner_pick(self, reason):
        """The pick, its Problem line declaring Owner-only: reason."""
        return self.PICK.replace("Problem (risk): the pick needs your word",
                                 "Problem (risk): the pick needs your word (Owner-only: %s)" % reason)

    def test_cb_red_box_pick_with_no_refuter_or_consultant_blocks(self):
        # Catches: a two-option pick asked through the box in a repo with no waiting page, with no refuter run and no consultant
        # send read first. The box route passes the Pick guard on main, so the consult rule is the only judge. Old report: None.
        # Catches also: any send in the turn exempting the box. A send to a session that is neither the page writer nor the
        # parent is no consult, so the pick with that send still blocks.
        unrelated = ("SendMessage", {"to": "session_other9", "message": "pick"}, False)
        for label, calls in (("no send", [("AskUserQuestion", {}, False)]),
                             ("an unrelated send", [("AskUserQuestion", {}, False), unrelated])):
            with self.subTest(turn=label):
                out = self.verdict(self.PICK, calls, repo=self.no_page_repo())
                self.assertIsNotNone(out, "a pick with %s and no refuter evidence passed" % label)
                self.assertEqual(out.get("decision"), "block", out)
                self.assertIn("consult-before-ask", out.get("reason", ""), out)

    def test_cb_red_reply_only_pick_with_no_page_blocks_on_consult(self):
        # Catches: a two-option pick written only in the reply, in a repo with no waiting page, with no refuter run and no
        # consultant send, passing because the consult rule judged only a turn with a box. The reply is an ask with no box
        # too; the box route is the row above. Without the consult check, the Pick guard's note alone passes it.
        out = self.verdict(self.PICK, repo=self.no_page_repo())
        self.assertIsNotNone(out, "an unbacked reply-only pick in a repo with no waiting page passed")
        self.assertEqual(out.get("decision"), "block", out)
        self.assertIn("consult-before-ask", out.get("reason", ""), out)

    def test_cb_green_owner_only_meaning_pick_passes(self):
        # Control: a pick whose Problem line declares Owner-only: meaning. The owner alone holds that answer, so no refuter is due.
        self.assertIsNone(self.verdict(self.owner_pick("meaning"), [("AskUserQuestion", {}, False)], repo=self.no_page_repo()))

    def test_cb_red_owner_only_grant_pick_blocks(self):
        # Catches: "grant" read as a reason. It is not in the fixed list, so the pick with that declaration blocks on the consult rule.
        out = self.verdict(self.owner_pick("grant"), [("AskUserQuestion", {}, False)], repo=self.no_page_repo())
        self.assertIsNotNone(out, "a pick declaring Owner-only: grant passed")
        self.assertEqual(out.get("decision"), "block", out)
        self.assertIn("consult-before-ask", out.get("reason", ""), out)

    def numbered_pick(self, delim=".", bullet="", quoted=True):
        """A two-option pick whose options are `1<delim> fold the guard` and `2<delim> add a second hook`, each after
        `bullet`, with the form lines and Departs from line of PICK. The report is quoted or plain."""
        options = ["%s1%s fold the guard" % (bullet, delim), "%s2%s add a second hook" % (bullet, delim)]
        lines = (["**Done** OTHER read the code", "**Input Needed** Two ways:"] + PICK_FORM_LINES + options +
                 [self.DEPARTS_LINE, "**Next** wait"])
        mark = "> " if quoted else ""
        return "\n".join(mark + line for line in lines)

    def assert_not_blocked(self, out, why):
        """A pass for the rule under test: the Stop check gives no block. A no-page note is a systemMessage, never a block."""
        self.assertNotEqual((out or {}).get("decision"), "block", "%s: %r" % (why, out))

    def test_cb_red_numbered_pick_with_no_consult_blocks(self):
        # Catches: a two-option pick whose options are numbered (`1. fold`, `2) add`), each unbulleted, in a repo with no waiting
        # page, with no refuter run and no consultant send, passing. consult_problem reads each question after reply_questions
        # has stripped the numbers, so the question holds no option and no pick. The lettered form of this pick is refused by
        # test_cb_red_reply_only_pick_with_no_page_blocks_on_consult.
        bare = self.no_page_repo()
        for delim in (".", ")"):
            for quoted in (True, False):
                with self.subTest(delim=delim, quoted=quoted):
                    out = self.verdict(self.numbered_pick(delim, "", quoted), repo=bare)
                    self.assertIsNotNone(out, "an unbulleted numbered pick with no consult passed")
                    self.assertEqual(out.get("decision"), "block", out)
                    self.assertIn("consult-before-ask", out.get("reason", ""), out)

    def test_cb_green_numbered_bulleted_pick_with_no_consult_is_refused(self):
        # Control: the same pick with each option under a list bullet (`- 1. fold`) is refused today. _LIST_MARK strips one
        # mark only, so the number stays in the text that consult_problem reads. This pins the form the red row above misses.
        bare = self.no_page_repo()
        for delim in (".", ")"):
            for quoted in (True, False):
                with self.subTest(delim=delim, quoted=quoted):
                    out = self.verdict(self.numbered_pick(delim, "- ", quoted), repo=bare)
                    self.assertEqual((out or {}).get("decision"), "block", out)
                    self.assertIn("consult-before-ask", out.get("reason", ""), out)

    def test_cb_red_numbered_second_question_with_no_consult_is_named(self):
        # Catches: one item with two numbered questions, the first backed by its Refuter cite and the second not, passing.
        # The second question is the unbacked one, so the refusal names it and not the first.
        first = ["1. fold the guard", "2. add a second hook"]
        second = ["1. run it in the lint job", "2. run it in CI"]
        lines = (["**Done** OTHER read the code", "**Input Needed** Two questions:"] + ["Goal: fold the guard",
                  "Problem (risk): the pick needs your word", CITED_BASED] + first +
                 ["Goal: run the stamp check in the lint job", "Problem (risk): the pick needs your word", PICK_BASED] + second +
                 [self.DEPARTS_LINE, "**Next** wait"])
        out = self.verdict("\n".join("> " + line for line in lines), extra=refuter_run_records(), repo=self.no_page_repo())
        self.assertIsNotNone(out, "a numbered second question with no consult passed")
        self.assertEqual(out.get("decision"), "block", out)
        self.assertIn("consult-before-ask", out.get("reason", ""), out)
        self.assertIn("run the stamp check in the lint job", out.get("reason", ""), out)
        self.assertNotIn("fold the guard", out.get("reason", ""), out)

    def test_cb_red_numbered_pick_brief_with_one_label_is_refused(self):
        # Catches: a finished refuter run whose brief names one option of a numbered pick backing the pick. The brief must
        # hold both labels, so the pick is refused. Passing today, because the labels of a numbered pick are never read.
        run = tcj.cb_refuter_run("cb-pick", tcj.CB_RUN, tcj.CB_REPORT, "Refute this: fold the guard, and stop there.")
        out = self.verdict(self.numbered_pick(), extra=run, repo=self.no_page_repo())
        self.assertIsNotNone(out, "a numbered pick whose refuter brief holds one label passed")
        self.assertEqual(out.get("decision"), "block", out)
        self.assertIn("consult-before-ask", out.get("reason", ""), out)

    def test_cb_green_numbered_pick_brief_with_both_labels_passes(self):
        # Control: a finished refuter run whose brief holds both option labels backs the numbered pick.
        run = tcj.cb_refuter_run("cb-pick", tcj.CB_RUN, tcj.CB_REPORT,
                                  PICK_FORM_LINES[1] + "\nRefute this pick: fold the guard, or add a second hook.")
        self.assert_not_blocked(self.verdict(self.numbered_pick(), extra=run, repo=self.no_page_repo()),
                                "a numbered pick whose refuter brief holds both labels was blocked")

    def test_cb_green_numbered_pick_cited_to_a_finished_refuter_passes(self):
        # Control: the numbered pick whose Based on line cites the finished refuter run, with that run in the turn.
        cited = self.numbered_pick().replace(PICK_BASED, CITED_BASED)
        self.assert_not_blocked(self.verdict(cited, extra=refuter_run_records(), repo=self.no_page_repo()),
                                "a numbered pick citing its finished refuter run was blocked")

    def test_cb_green_numbered_pick_sent_to_the_parent_passes(self):
        # Control: a turn that relays the numbered pick to its parent is not judged, as a lettered pick is not.
        sent = [("SendMessage", {"to": "parent", "message": "pick"}, False)]
        self.assert_not_blocked(self.verdict(self.numbered_pick(), sent, repo=self.no_page_repo()),
                                "a numbered pick sent to the parent was blocked")

    def test_cb_green_numbered_pick_owner_only_test_passes(self):
        # Control: a numbered pick whose Problem line declares Owner-only: test. The owner alone runs that test, so no refuter is due.
        pick = self.numbered_pick().replace("Problem (risk): the pick needs your word",
                                            "Problem (risk): the pick needs your word (Owner-only: test)")
        self.assert_not_blocked(self.verdict(pick, repo=self.no_page_repo()), "a numbered pick declaring Owner-only: test was blocked")

    def test_cb_green_one_numbered_step_offers_no_pick(self):
        # Numbered owner steps offer no pick, so the Pick, form and consult checks all pass them. One step: the word "pick"
        # makes it a candidate for the offer check, which it must still fail. Two steps: "option" or "way" inside a
        # numbered item names a thing on a screen, not a choice.
        rows = {"one step": ["One step is left, the pick is yours:", "1. Run the stamp check in the lint job"],
                "steps that name Options": ["Do these on your phone.", "1. Open Settings", "2. Click Options"],
                "steps that name a way": ["Do these on your phone.", "1. Open Settings", "2. Sign in the usual way"],
                "steps that start with Option": ["Do these on your phone.", "1. Option one, fold it",
                                                 "2. Option two, add a hook"],
                # "option" or "way" outside a question that closes the last item is no pick context.
                "a later sentence names a tab": ["Do these on your phone.", "1. Open Settings",
                                                 "2. Click Save. Then check the Options tab."],
                "a later sentence names a pane": ["Do these on your phone.", "1. Open Settings",
                                                  "2. Click Save. The Options pane closes."],
                "an abbreviation before Options": ["Do these on your phone.", "1. Open Settings",
                                                   "2. Click the gear, e.g. Options"],
                "a way in a later item": ["Do these on your phone.", "1. Open Settings", "2. Click Options.",
                                          "3. Done. That way it syncs."]}

        def reply(body):
            return "\n".join(["> **Done** OTHER read the code", "> **Input Needed** " + body[0]] +
                             ["> " + line for line in body[1:]] + ["> **Next** wait"])

        for name, body in rows.items():
            with self.subTest(name):
                self.assertIsNone(self.verdict(reply(body)))
        with self.subTest("a question that does not close"):
            # The "?" may still be refused as an unsent question, so only the pick reading is judged.
            out = self.verdict(reply(["Do these on your phone.", "1. Open Settings",
                                      "2. Is the toggle on? Click Options"]))
            self.assertNotIn("the Input Needed pick", (out or {}).get("reason", ""), "read as a pick")

    def test_cb_green_numbered_evidence_under_a_backed_lettered_pick_passes(self):
        # Control: a lettered pick backed by its Refuter cite, with numbered evidence lines under it. The numbers are evidence,
        # not options, so the lettered pick is the only pick and the cite backs it.
        lines = (["**Done** OTHER read the code", "**Input Needed** Two ways:"] + CITED_FORM_LINES +
                 ["A (my pick): fold the guard", "B: add a second hook", "Evidence:",
                  "1. lint/report_guard.py:2491 reads the question", "2. hooks/question_form.py:4014 strips the numbers",
                  self.DEPARTS_LINE, "**Next** wait"])
        self.assert_not_blocked(self.verdict("\n".join("> " + line for line in lines), extra=refuter_run_records(),
                                             repo=self.no_page_repo()),
                                "a lettered pick backed by its cite, with numbered evidence under it, was blocked")

    def test_pk_green_update_and_batch_writes_reach_the_page(self):
        batch = ("ArtifactData", {"action": "batch", "url": self.PAGE, "writes": [
            {"op": "set", "collection": "items", "doc_id": "q1", "data": {}}]}, False)
        other = ("ArtifactData", {"action": "batch", "url": self.PAGE, "writes": [
            {"op": "set", "collection": "notes", "doc_id": "q1", "data": {}}]}, False)
        reply = self.PICK + "\n" + self.PAGE
        # The page link is a line longer than the options form, so the reply is judged on the form too.
        assert_on_the_page(self, self.verdict(reply, [self.page_set(action="update")]), OPTIONS_FORM)
        assert_on_the_page(self, self.verdict(reply, [batch]), OPTIONS_FORM)
        self.assertIsNotNone(self.verdict(reply, [other]))
        self.assertIsNotNone(self.verdict(self.PICK, [other]))

    def test_pk_green_controls_reach_the_page(self):
        # The box passes only in a repo with no waiting page; in a page repo the writer's write is the route.
        cited, extra = self.cited_box(self.PICK)
        self.assertIsNone(self.verdict(cited, extra=extra, repo=self.no_page_repo()))
        assert_on_the_page(self, self.verdict(self.PICK + "\n\nSee " + self.PAGE, [self.page_set()]), OPTIONS_FORM)

    def assert_pick_blocked(self, reply, repo=None, calls=(), why="the pick passed"):
        # A non-block reply, such as the "not sent" note alone, fails here as an assert, never as a KeyError.
        out = self.verdict(reply, calls, repo=repo)
        self.assertIsNotNone(out, why)
        self.assertEqual(out.get("decision"), "block", why)
        self.assertIn("Pick guard", out.get("reason", ""), why)

    def test_pk_red_reply_links_page_with_no_write_blocks(self):
        # A link to the page with no write does not reach the writer, so a pick with only that link still blocks.
        self.assert_pick_blocked(self.PICK + "\n\nSee " + self.PAGE)

    def test_pk_red_five_minute_promise_blocks(self):
        # A promise to send after 5 minutes passes nothing. The question must reach the page writer in its
        # own turn, so a wait does not count as a send.
        for phrase in ("5 min", "5 minutes", "5-minute", "five minutes"):
            with self.subTest(phrase=phrase):
                reply = ("> **Done** OTHER read the code\n"
                         "> **Input Needed** Two ways. Ask in chat; after %s unanswered it goes to the "
                         "waiting page.\n> A (my pick): fold the guard\n> B: add a second hook\n> "
                         + self.DEPARTS_LINE + "\n> **Next** wait") % phrase
                self.assert_pick_blocked(reply)

    def test_pk_red_wait_needs_both_words_blocks(self):
        # Catches: a 5-minute wait with no page word, and a page word with no 5-minute wait.
        only_wait = ("> **Done** OTHER read the code\n"
                     "> **Input Needed** Two ways. After 5 minutes unanswered I send it on.\n"
                     "> A (my pick): fold the guard\n> B: add a second hook\n> **Next** wait")
        only_page = ("> **Done** OTHER read the code\n"
                     "> **Input Needed** Two ways. I put it on the waiting page.\n"
                     "> A (my pick): fold the guard\n> B: add a second hook\n> **Next** wait")
        for reply in (only_wait, only_page):
            with self.subTest(reply=reply):
                self.assert_pick_blocked(reply)

    def test_pk_red_wait_outside_input_needed_blocks(self):
        # Catches: the 5-minute wait and the page named in Done or Next, not in the Input Needed item.
        in_done = ("> **Done** OTHER read the code; after 5 minutes unanswered it goes to the waiting page.\n"
                   "> **Input Needed** Two ways:\n> A (my pick): fold the guard\n> B: add a second hook\n"
                   "> **Next** wait")
        in_next = ("> **Done** OTHER read the code\n"
                   "> **Input Needed** Two ways:\n> A (my pick): fold the guard\n> B: add a second hook\n"
                   "> **Next** after 5 minutes unanswered, the waiting page.")
        for reply in (in_done, in_next):
            with self.subTest(reply=reply):
                self.assert_pick_blocked(reply)

    def test_pk_green_wait_without_a_waiting_page_is_not_blocked(self):
        # Catches: a repo with no waiting page (no extras file, or one with no waiting-page key) blocked on
        # the wait. Such a pick is not blocked; the hook says it was not sent (spec v2, "No page").
        # The pick cites a finished refuter run (rule consult-before-ask), so only the wait is in question.
        reply = ("> **Done** OTHER read the code\n"
                 "> **Input Needed** Two ways. After 5 minutes unanswered it goes to the waiting page.\n"
                 + "".join("> %s\n" % line for line in CITED_FORM_LINES)
                 + "> A (my pick): fold the guard\n> B: add a second hook\n> " + self.DEPARTS_LINE + "\n"
                 "> **Next** wait")
        bare = os.path.join(self.tmp.name, "bare")
        os.makedirs(os.path.join(bare, ".git"))
        nokey = os.path.join(self.tmp.name, "nokey")
        os.makedirs(os.path.join(nokey, ".git"))
        os.makedirs(os.path.join(nokey, ".claude"))
        with open(os.path.join(nokey, ".claude", "layout-extras.json"), "w") as f:
            json.dump({"kinds": {}}, f)
        for repo in (bare, nokey):
            with self.subTest(repo=repo):
                out = self.verdict(reply, extra=refuter_run_records(), repo=repo)
                self.assertIsNotNone(out, "the unsent pick was not reported")
                self.assertNotEqual(out.get("decision"), "block", out)
                self.assertIn("no waiting page", out.get("systemMessage", ""))

    def test_pk_red_other_minute_counts_block(self):
        # Catches: the five-minute wait read inside a longer number, such as 15, 25 or 35, or a
        # spelled-out twenty-five or fifty-five.
        for n in ("15 minutes", "25 minutes", "35 minutes", "twenty-five minutes",
                  "twenty five minutes", "fifty-five minutes"):
            with self.subTest(n=n):
                self.assert_pick_blocked(
                    "> **Done** OTHER read the code\n"
                    "> **Input Needed** Two ways. After %s unanswered it goes to the waiting page.\n"
                    "> A (my pick): fold the guard\n> B: add a second hook\n> **Next** wait" % n)

    def test_pk_red_another_repos_link_in_reply_blocks(self):
        # Catches: another repo's waiting page link, with no write, read as this repo's page.
        self.assert_pick_blocked(self.PICK + "\n\nSee " + self.OTHER)

    def test_pk_green_no_false_alarm(self):
        rows = [
            # Catches: a quoted earlier answer read as a pick.
            "> **Done** OTHER read it\n> **Input Needed** You picked A on Oct 26; I went with it.\n> **Next** wait",
            "> **Done** OTHER read it\n> **Input Needed** A decision is open. B was the old plan.",
            # Catches: options outside Input Needed read as a pick.
            "> **Done** OTHER two ways: A (my pick) or B\n> **Next**\n> 1. one\n> 2. two",
            # Catches: "X or Y" in a plain ask read as a pick. No question mark, so no question either (spec v2.1).
            "> **Done** OTHER read it\n> **Input Needed** Does Q or A mode apply.",
            "> **Done** OTHER read it\n> **Input Needed** Rename I or U in the code.",
            "> **Done** OTHER read it\n> **Input Needed** Is X or Y the field.",
            "> **Done** OTHER read it\n> **Input Needed** Is A or B the field.",
            # Catches: numbered separate asks read as options.
            "> **Done** OTHER read it\n> **Input Needed**\n> 1. Approve the cap raise.\n> 2. Confirm the date.",
            # No Input Needed label.
            "> **Done** OTHER read it\n> **Next** wait",
            "plain prose with A or B in it",
        ]
        for row in rows:
            with self.subTest(row=row):
                self.assertIsNone(self.verdict(row))


    # question-departs: a pick in Input Needed says how it departs from main, on the landed and the unlanded turn.
    # The line is judged by question_form, the one home of the rule, whatever the calls and the link.

    def test_dp_red_pick_with_no_departs_line_blocks(self):
        # Catches: a pick with a box or a link and no Departs from line, which the form never judges.
        for landed in (False, True):
            for calls, reply in (([("AskUserQuestion", {}, False)], self.PICK_BARE),
                                 ([], self.PICK_BARE_LINKED)):
                with self.subTest(landed=landed, control=calls or "link"):
                    out = self.verdict(reply, calls, landed=landed)
                    self.assertIsNotNone(out, "the pick passed with no Departs from line")
                    self.assertEqual(out["decision"], "block")
                    self.assertRegex(out["reason"], r"(?i)departs from")

    def test_dp_red_bad_line_blocks(self):
        # Catches: an empty line, a side left empty, no separator, and a line that restates main.
        rows = ("> Departs from:",
                "> Departs from: lint/report_guard.py pick check —",
                "> Departs from: — the check reads the box",
                "> Departs from: lint/report_guard.py pick check",
                "> Departs from: agent-model-cap — Opus above the row stays the existing ask")
        for line in rows:
            for landed in (False, True):
                with self.subTest(line=line, landed=landed):
                    reply = self.PICK_BARE.replace("> **Next** wait", line + "\n> **Next** wait")
                    out = self.verdict(reply, [("AskUserQuestion", {}, False)], landed=landed)
                    self.assertIsNotNone(out, "the pick passed with a line that is not a departure")
                    self.assertEqual(out["decision"], "block")
                    self.assertRegex(out["reason"], r"(?i)departs from")

    def test_dp_red_line_outside_input_needed_blocks(self):
        # Catches: a Departs from line in Done or Next, not in the Input Needed item the pick sits in.
        in_done = self.PICK_BARE.replace("> **Input Needed**", "> " + self.DEPARTS_LINE + "\n> **Input Needed**")
        in_next = self.PICK_BARE + "\n> " + self.DEPARTS_LINE
        for reply in (in_done, in_next):
            with self.subTest(reply=reply):
                out = self.verdict(reply, [("AskUserQuestion", {}, False)])
                self.assertIsNotNone(out, "the pick passed with its line outside Input Needed")
                self.assertEqual(out["decision"], "block")

    def test_dp_green_valid_line_passes(self):
        # Catches: a valid line refused, on either turn, with the box or the link, and with a hyphen separator.
        hyphen = self.PICK_BARE.replace("> **Next** wait",
                                        "> Departs from: lint/report_guard.py pick check - it also needs a line\n"
                                        "> **Next** wait")
        # The Departs from check is judged on its own; the box is the route only where no page exists. The box's pick cites
        # a finished refuter run, so the consult rule passes it (cited_box). A page write puts the question on the page,
        # so its reply takes the options form, and the valid line is not the refusal.
        bare = self.no_page_repo()
        cited, extra = self.cited_box(self.PICK)
        hyphen_cited, hyphen_extra = self.cited_box(hyphen)
        for landed in (False, True):
            with self.subTest(landed=landed):
                self.assertIsNone(self.verdict(cited, extra=extra, landed=landed, repo=bare))
                out = self.verdict(self.PICK_LINKED, [self.page_set()], landed=landed)
                assert_on_the_page(self, out, OPTIONS_FORM)
                self.assertNotIn("Departs-from guard", out["reason"], "a valid Departs from line was refused: %r" % out)
        self.assertIsNone(self.verdict(hyphen_cited, extra=hyphen_extra, repo=bare))

    def test_dp_green_no_pick_needs_no_line(self):
        # Catches: an Input Needed item with no pick refused for its missing line (out of scope).
        bare = self.no_page_repo()
        rows = ("> **Done** OTHER read it\n> **Input Needed** Should the guard also cover Codex? I wait.\n> **Next** wait",
                "> **Done** OTHER read it\n> **Input Needed** You picked A on Oct 26; I went with it.\n> **Next** wait")
        for row in rows:
            for landed in (False, True):
                with self.subTest(row=row, landed=landed):
                    # The "?" row is a question under spec v2.1. With no waiting page, the box passes it.
                    self.assertIsNone(self.verdict(row, [("AskUserQuestion", {}, False)], landed=landed, repo=bare))

    def test_dp_one_predicate_for_the_report_and_the_chat_box(self):
        # Catches: a report copy of the rule that judges a line the chat box does not. Both read question_form.
        # The line is judged in a repo with no waiting page, where the box is the route, so the Departs from
        # check is what refuses it.
        import question_form  # the one home of the rule (hooks/ is on sys.path)
        bare = self.no_page_repo()
        bad = ["> Departs from:", "> Departs from: agent-model-cap — Opus above the row stays the existing ask"]
        for line in bad:
            with self.subTest(line=line):
                reply, extra = self.cited_box(self.PICK_BARE.replace("> **Next** wait", line + "\n> **Next** wait"))
                out = self.verdict(reply, extra=extra, repo=bare)
                box = {"questions": [{"question": "\n".join(self.FORM_LINES + [line[2:]]), "header": "Ship",
                                      "multiSelect": False,
                                      "options": [{"label": "Keep it", "description": "Gain: a. Lose: b."},
                                                  {"label": "Drop it", "description": "Gain: c. Lose: d."}]}]}
                self.assertEqual(question_form.chat_hit(box)[0], "question-departs")
                self.assertIsNotNone(out, "the report passed a line the chat box refuses")
                self.assertRegex(out["reason"], r"(?i)departs from")
        good = "> " + self.DEPARTS_LINE
        reply, extra = self.cited_box(self.PICK_BARE.replace("> **Next** wait", good + "\n> **Next** wait"))
        self.assertIsNone(self.verdict(reply, extra=extra, repo=bare))

    def test_dp_no_copy_the_report_imports_question_form(self):
        # A presence check only: the verdict cases above pin the behaviour. The report reads the form's
        # predicate by import, so one edit to question_form moves both routes.
        with open(REPORT_GUARD, encoding="utf-8") as f:
            source = f.read()
        self.assertRegex(source, r"(?m)^\s*(?:import question_form|from question_form import)")

    def test_dp_import_failure_keeps_the_pick_refusal(self):
        # Catches: question_form cannot import, so the Departs from check raises. On the unlanded turn the
        # pick refusal and that check share one try, so the error drops the pick refusal too. The Departs
        # from check fails open: no Departs-from reason prints, and the pick refusal still does.
        for label, reply in (("valid line", self.PICK), ("no line", self.PICK_BARE)):
            for landed in (False, True):
                with self.subTest(line=label, landed=landed):
                    out = self.verdict(reply, landed=landed, block=("question_form",))
                    self.assertIsNotNone(out, "the pick passed with question_form unable to import")
                    self.assertEqual(out["decision"], "block")
                    self.assertIn("Pick guard", out["reason"])
                    self.assertNotIn("Departs-from guard", out["reason"])
                    # Both form checks raise on this turn, and each prints its own UNKNOWN line (never a block, never clear).
                    for guard in ("question-form guard", "based-on guard"):
                        with self.subTest(guard=guard):
                            self.assertIn("%s: UNKNOWN, the check did not run" % guard, self.last_stderr)

    def test_dp_green_line_forms_in_input_needed_pass(self):
        # Catches: a Departs from line written as a bullet or a bold label refused as missing. A bold label
        # reads as a new report label, which ends the Input Needed item at that line.
        text = "lint/report_guard.py pick check — it also needs a Departs from line"
        bare = self.no_page_repo()  # the box is the route here: the question has no waiting page to reach
        for line in ("> - Departs from: " + text, "> **Departs from:** " + text, "> * Departs from: " + text):
            for landed in (False, True):
                with self.subTest(line=line, landed=landed):
                    reply, extra = self.cited_box(self.PICK_BARE.replace("> **Next** wait", line + "\n> **Next** wait"))
                    self.assertIsNone(self.verdict(reply, extra=extra, landed=landed, repo=bare))


    # The form cases (rule question-form): the Stop hook reads the Input Needed item of a report, quoted, bulleted or
    # plain, on the unlanded and the landed turn. The page write and the Departs from line keep the other checks quiet.
    OPTIONS = ["A (my pick): fold the guard", "B: add a second hook", DEPARTS_LINE]

    def item_report(self, lines, quote="> "):
        """A report whose Input Needed item holds `lines`: the first line follows the label, the rest stand as lines.
        `quote` is "> " for a blockquote and "" for a plain report."""
        out = [quote + "**Done** OTHER read the code", quote + "**Input Needed** " + lines[0]]
        out += [quote + line for line in lines[1:]]
        return "\n".join(out + [quote + "**Next** wait"])

    def test_fm_red_form_line_missing_or_out_of_order_blocks(self):
        # Catches: a pick whose Goal, Problem or Based on line is missing, or out of order, reaching the owner.
        goal, problem, based = PICK_FORM_LINES
        misses = (("no Goal line", [problem, based]), ("no Problem line", [goal, based]),
                  ("no Based on line", [goal, problem]), ("lines out of order", [goal, based, problem]))
        for quote in ("> ", ""):
            for landed in (False, True):
                for miss, form in misses:
                    with self.subTest(quote=quote, landed=landed, miss=miss):
                        out = self.verdict(self.item_report(["Two ways:"] + form + self.OPTIONS, quote),
                                           [self.page_set()], landed=landed)
                        self.assertIsNotNone(out, "the pick passed with %s" % miss)
                        self.assertEqual(out["decision"], "block")
                        self.assertIn("Question-form guard", out["reason"])
                        self.assertIn(miss, out["reason"])

    def test_fm_red_bulleted_form_line_is_read(self):
        # Catches: a bulleted Goal and Problem read as missing, so the refusal names "no Goal line" for a form that has one.
        goal, problem, _ = PICK_FORM_LINES
        for landed in (False, True):
            with self.subTest(landed=landed):
                out = self.verdict(self.item_report(["Two ways:", "- " + goal, "- " + problem] + self.OPTIONS),
                                   [self.page_set()], landed=landed)
                self.assertIsNotNone(out, "a pick with bulleted Goal and Problem lines passed with no Based on line")
                self.assertIn("no Based on line", out["reason"])
                self.assertNotIn("no Goal line", out["reason"])

    def test_fm_red_lower_case_keys_offer_a_pick(self):
        # Catches: two lower-case option keys read as no pick, so the form check never reaches the item.
        lines = ["Keep the caps?", "a) about 2x", "b) under 80%", self.OPTIONS[2]]
        for landed in (False, True):
            with self.subTest(landed=landed):
                out = self.verdict(self.item_report(lines), [self.page_set()], landed=landed)
                self.assertIsNotNone(out, "lower-case option keys passed as no pick")
                self.assertIn("Question-form guard", out["reason"])

    def test_fm_green_complete_form_passes(self):
        # Catches: a complete form, quoted, bulleted or plain, refused by the form check. A control: it passes with or without the check.
        for quote, bullet in (("> ", ""), ("> ", "- "), ("", "")):
            for landed in (False, True):
                if landed and not quote:
                    continue  # a landed turn's report must be a blockquote (the report-shape guard)
                with self.subTest(quote=quote, bullet=bullet, landed=landed):
                    # After a counted send the form is the chat form: the cite, the `a)` lines, then the Departs-from line.
                    chat = chat_form_lines(["fold the guard", "add a second hook"])
                    lines = ["Two ways:"] + [bullet + line for line in PICK_FORM_LINES] + chat + [self.DEPARTS_LINE]
                    out = self.verdict(self.item_report(lines, quote), [self.page_set()], landed=landed)
                    self.assertIsNone(out, "a complete form was refused: %r" % (out,))

    def test_fm_unknown_when_question_form_cannot_import(self):
        # Catches: digit-prefixed option keys (1a, 1b), which only question_form reads, read as no pick with no word when
        # question_form cannot import. The reader reads False and prints one UNKNOWN line, so the item is named as unchecked.
        RG._hooks_on_path()
        section = "Keep the caps?\n1a) about 2x\n1b) under 80%"
        self.assertFalse(RG.section_offers_a_pick(section), "scope: the keys reach the import, not the lettered-pick read")
        err = io.StringIO()
        with mock.patch.dict(sys.modules, {"question_form": None}), contextlib.redirect_stderr(err):
            offered = RG.reply_offers_a_pick(section)
        self.assertFalse(offered, "lower-case keys offered a pick with question_form unable to import")
        self.assertIn("question-form guard: UNKNOWN, the check did not run", err.getvalue())

    def test_fm_reply_input_needed_reads_the_blockquote_when_reply_judge_cannot_import(self):
        # Catches: an Input Needed item lost when reply_judge cannot import. The blockquote reader's answer stands.
        RG._hooks_on_path()
        text = self.item_report(["Two ways:"] + PICK_FORM_LINES + self.OPTIONS)
        expected = RG.input_needed_section(text)
        self.assertIn("Goal:", expected, "scope: the blockquote reader reads the Input Needed item")
        with mock.patch.dict(sys.modules, {"reply_judge": None}):
            got = RG.reply_input_needed(text)
        self.assertEqual(got, expected, "reply_input_needed did not return the blockquote reader's answer")

    def test_fm_reply_input_needed_without_the_words_never_loads_reply_judge(self):
        # Catches: a reply with no "input needed" words loading reply_judge on every Stop. The stub counts each
        # attribute the import reads. A control: a reply with the words does read it, once.
        import types
        RG._hooks_on_path()
        reads = []

        class CountingJudge(types.ModuleType):
            def __getattr__(self, name):
                if name.startswith("__"):
                    raise AttributeError(name)
                reads.append(name)
                return lambda text: []
        plain = "Done: the lint job passed.\n\nNext: wait for the next run."
        with mock.patch.dict(sys.modules, {"reply_judge": CountingJudge("reply_judge")}):
            got = RG.reply_input_needed(plain)
        self.assertEqual(got, "", "a reply with no Input Needed words gave an item")
        self.assertEqual(reads, [], "reply_judge was loaded for a reply with no Input Needed words")
        with mock.patch.dict(sys.modules, {"reply_judge": CountingJudge("reply_judge")}):
            RG.reply_input_needed(self.item_report(["Two ways:"] + PICK_FORM_LINES + self.OPTIONS))
        self.assertEqual(reads, ["input_needed_item"], "a reply with the words did not reach reply_judge")

    def test_fm_green_one_key_is_no_pick(self):
        # Catches: one option key, or letters that are no option set, offering a pick to the form check. The key rules sit in
        # hooks/test_question_form.py (offers_options), since a list item with a colon is a pick by section_offers_a_pick.
        # A colon or dash key counts only when both a and b are there, so `Q:` and `A:` lines are no pick.
        for name, lines in (("a question that names two keys", ["Does a) or b) hold?"]),
                            ("bracketed letters in prose", ["The flags are (a) red (b) green."]),
                            ("Q and A lines with a colon", ["Notes.", "Q: is the cap 2x", "A: yes, since Monday"]),
                            ("Q and A lines with a dash", ["Notes.", "Q - is the cap 2x", "A - yes, since Monday"])):
            with self.subTest(name):
                self.assertEqual(RG.form_problem(self.item_report(lines)), "", "%s was taken for a pick" % name)
        self.assertIn("Question-form guard", RG.form_problem(self.item_report(["Keep the caps.", "a: about 2x", "b: under 80%"])),
                      "`a:` and `b:` lines were not taken for a pick")
        out = self.verdict(self.item_report(["Keep the caps?", "a) about 2x"]), [self.page_set()])
        self.assertNotIn("Question-form guard", (out or {}).get("reason", ""), "one option key was taken for a pick")

    def test_fm_green_no_pick_is_not_judged(self):
        # Catches: the form check run on an item that offers no pick. A control: it passes with or without the check.
        out = self.verdict(self.item_report(["Is the cap 2x?"]), [self.page_set()])
        self.assertNotIn("Question-form guard", (out or {}).get("reason", ""))

    def test_bs_red_named_nothing_blocks(self):
        # Catches: a Based on (measured) line that names no source, quoted or plain, on either turn.
        goal, problem, _ = PICK_FORM_LINES
        lines = ["Two ways:", goal, problem, "Based on (measured): the lint job passed"] + self.OPTIONS
        for quote in ("> ", ""):
            for landed in (False, True):
                with self.subTest(quote=quote, landed=landed):
                    out = self.verdict(self.item_report(lines, quote), [self.page_set()], landed=landed)
                    self.assertIsNotNone(out, "a premise that names no source passed")
                    self.assertIn("Based-on guard", out["reason"])
                    self.assertIn("names no source", out["reason"])

    def test_bs_red_unread_source_blocks(self):
        # Catches: a Based on (read) source that no read of this session holds: no read, a sidechain read, a failed
        # read, a writing shell, and a read from before the compaction boundary.
        goal, problem, _ = PICK_FORM_LINES
        lines = ["Two ways:", goal, problem,
                 "Based on (read): the report guard reads the Input Needed item (hooks/guard.py:120)"] + self.OPTIONS
        failed = [tool_use_msg("Read", {"file_path": "hooks/guard.py"}, id_="tu_fail"),
                  tool_result_msg(tool_use_id="tu_fail", is_error=True)]
        cases = (("no read", {"calls": [self.page_set()]}),
                 ("sidechain read", {"calls": [self.page_set(), ("Read", {"file_path": "hooks/guard.py"}, True)]}),
                 ("failed read", {"calls": [self.page_set()], "extra": failed}),
                 ("writing shell", {"calls": [self.page_set(), ("Bash", {"command": "sed -i s/a/b/ hooks/guard.py"}, False)]}),
                 ("read before compaction", {"calls": [self.page_set(), ("Read", {"file_path": "hooks/guard.py"}, False)],
                                             "boundary": True}))
        for name, kwargs in cases:
            with self.subTest(case=name):
                out = self.verdict(self.item_report(lines), **kwargs)
                self.assertIsNotNone(out, "a source this session did not read passed: %s" % name)
                self.assertIn("names a source this session has not read", out["reason"])

    def test_bs_green_read_source_passes(self):
        # Catches: a source that a read of this session holds refused, by a Read or a Bash read, by a run id, or by a PR
        # number in a read's number field. A control: it passes with or without the check.
        goal, problem, _ = PICK_FORM_LINES
        read_lines = ["Two ways:", goal, problem,
                      "Based on (read): the report guard reads the Input Needed item (hooks/guard.py:120)"] + self.OPTIONS
        run_lines = ["Two ways:", goal, problem, "Based on (measured): the lint job passed (run 123456)"] + self.OPTIONS
        pr_lines = ["Two ways:", goal, problem, "Based on (read): PR 4744 is open (hooks/guard.py:120)"] + self.OPTIONS
        rows = ((read_lines, [self.page_set(), ("Read", {"file_path": "hooks/guard.py"}, False)]),
                (read_lines, [self.page_set(), ("Bash", {"command": "cat hooks/guard.py"}, False)]),
                (run_lines, [self.page_set(), ("Bash", {"command": "gh run view 123456"}, False)]),
                # A number field of a read's input backs the PR number it names: read_call_texts keeps it as text.
                (pr_lines, [self.page_set(), ("mcp__github__pull_request_read",
                                              {"owner": "swlshiv", "repo": "claude-settings", "pullNumber": 4744},
                                              False)]))
        for lines, calls in rows:
            with self.subTest(calls=calls[1][0]):
                out = self.verdict(self.item_report(lines), calls)
                self.assertNotIn("Based-on guard", (out or {}).get("reason", ""), "a read source was refused")

    def test_bs_green_unchecked_kinds_pass(self):
        # Catches: an assumed, notes or ruling premise with no source refused. The source check reads only read and measured. A control: it passes with or without the check.
        goal, problem, _ = PICK_FORM_LINES
        for kind in ("assumed", "notes", "ruling"):
            with self.subTest(kind=kind):
                lines = ["Two ways:", goal, problem, "Based on (%s): the lint job passed" % kind] + self.OPTIONS
                out = self.verdict(self.item_report(lines), [self.page_set()])
                self.assertNotIn("Based-on guard", (out or {}).get("reason", ""), "a %s premise was refused" % kind)

    def test_bs_red_applies_with_no_pick(self):
        # Catches: a measured premise with no source passed because the item offers no pick.
        out = self.verdict(self.item_report(["Is the cap 2x?", "Based on (measured): the lint job passed"]),
                           [self.page_set()])
        self.assertIsNotNone(out, "a premise that names no source passed on an item with no pick")
        self.assertIn("Based-on guard", out["reason"])

    def test_bs_unreadable_transcript_reads_unknown(self):
        # Catches: a named source refused when the transcript cannot be read, a line with no source passed, or an
        # unreadable transcript passed with no UNKNOWN line. In-process: the Stop hook refuses an unreadable transcript
        # before this check runs.
        RG._hooks_on_path()
        import swlshiv_precompaction
        goal, problem, _ = PICK_FORM_LINES
        named = self.item_report(["Two ways:", goal, problem,
                                  "Based on (read): the report guard reads the Input Needed item (hooks/guard.py:120)"]
                                 + self.OPTIONS)
        bare = self.item_report(["Two ways:", goal, problem, "Based on (measured): the lint job passed"] + self.OPTIONS)
        original = swlshiv_precompaction.read_call_texts

        def unreadable(records, skip=None):
            raise OSError("the transcript cannot be read")
        swlshiv_precompaction.read_call_texts = unreadable
        err = io.StringIO()
        try:
            with contextlib.redirect_stderr(err):
                self.assertEqual(RG.based_source_problem([], named), "",
                                 "a named source was refused with reads unknown")
                self.assertIn("names no source", RG.based_source_problem([], bare))
        finally:
            swlshiv_precompaction.read_call_texts = original
        self.assertIn("based-on guard: UNKNOWN, the check did not run", err.getvalue(),
                      "reads that could not be read printed no UNKNOWN line")


import itertools
_CALL_IDS = itertools.count(1)


class SameTurnWriter:
    """The same-turn send a question needs: an ArtifactData get of the page's meta, whose result names the
    writer, then a send to that writer id. A TestCase mixes it in and sets PAGE to the waiting page its repo
    names."""

    WRITER = "session_writer1"

    DELIVERED = '{"status":"delivered"}'  # a cloud send_message result whose send reached its session
    NOT_DELIVERED = '{"status":"queued"}'  # a result that reads as not delivered
    # A cloud send result that failed because the target session is gone. The guard reads the code session_inactive.
    INACTIVE = "Cannot send events to inactive session %s (session_inactive)"

    def call(self, name, input_, result=None, side=False, is_error=False, tool_use_result=None):
        """The records one tool call leaves: the call, and its result when one is given. is_error sets the
        result's is_error flag (a failed cloud send); tool_use_result is the record's toolUseResult (a failed
        local SendMessage says success false there, with no is_error)."""
        use_id = "toolu_%d" % next(_CALL_IDS)
        recs = [{"type": "assistant", "isSidechain": side, "message": {"role": "assistant", "content": [
            {"type": "tool_use", "id": use_id, "name": name, "input": input_}]}}]
        if result is not None:
            block = {"type": "tool_result", "tool_use_id": use_id, "content": result}
            if is_error:
                block["is_error"] = True
            rec = {"type": "user", "isSidechain": side, "message": {"role": "user", "content": [block]}}
            if tool_use_result is not None:
                rec["toolUseResult"] = tool_use_result
            recs.append(rec)
        return recs

    def send(self, session_id=None, to=None, result=None, is_error=False, tool_use_result=None, message="pick"):
        """A send: send_message names its target by session_id, SendMessage by to. `result` is the send's tool
        result text, None when the transcript holds none. is_error and tool_use_result go to call as given. `message`
        is the send's text; the check reads the target only, so the default stands for any question."""
        out = {"result": result, "is_error": is_error, "tool_use_result": tool_use_result}
        if to is None:
            return self.call("mcp__claude-code-remote__send_message",
                             {"session_id": session_id, "message": message}, **out)
        return self.call("SendMessage", {"to": to, "message": message}, **out)

    def writer_read(self, writer, collection="meta", doc_id="page"):
        """An ArtifactData get whose result carries the writer id."""
        return self.call("ArtifactData", {"action": "get", "collection": collection, "doc_id": doc_id,
                                          "url": self.PAGE},
                         result=json.dumps({"writer": writer, "url": self.PAGE}))



class QuestionReachesPageTests(SameTurnWriter, unittest.TestCase):
    """Every question for the owner reaches the page writer in the turn it is asked. A question is an
    offered pick, or an Input Needed sentence ending in "?" outside quotes. The Stop check reads the turn
    alone: no clock, no state file.
    Owner-facing turn: the question box (main session), a send to the writer id, or an ArtifactData set,
    update or batch under collection items. Lane turn: a send to @parent or the parent id, or to the writer
    id. A promise, a page link, a box or an items write passes nothing in a lane."""

    PAGE = "https://claude.ai/artifact/waitpage2"
    OLDER_WRITER = "session_writer0"
    PARENT = "session_parent1"
    LANE_ENV = "cse_lane1"  # override.remote_session_id() reads this as LANE_ID
    LANE_ID = "session_lane1"
    DEPARTS = "Departs from: lint/report_guard.py pick check — it also needs a Departs from line"
    PICK = (["Two ways:"] + PICK_FORM_LINES + ["A (my pick): fold the guard", "B: add a second hook", DEPARTS])
    # The chat form a counted send to the writer requires: the Goal, Problem and Based on lines form_problem demands of
    # a pick, the cite and the option lines, then the Departs-from line the pick also needs.
    CHAT_PICK = PICK_FORM_LINES + chat_form_lines(["fold the guard", "add a second hook"]) + [DEPARTS]
    PROMISE = (["Ask in chat; after 5 minutes unanswered it goes to the waiting page."] + PICK_FORM_LINES +
               ["A (my pick): fold the guard", "B: add a second hook", DEPARTS])
    LINKED = PICK + [PAGE]
    CITED = [line.replace(PICK_BASED, CITED_BASED) for line in PICK]  # PICK, its Based on line citing a finished refuter run
    CITED_PROMISE = [line.replace(PICK_BASED, CITED_BASED) for line in PROMISE]  # PROMISE, cited the same way
    QUESTION = ["Close q_max #969 as replaced by #1010?"]
    NO_KEY = object()  # make_repo's writer default: the extras file holds no "page-writer" key

    def setUp(self):
        self.run_dir = tempfile.mkdtemp(dir=_ISOLATION["dir"])
        self.addCleanup(shutil.rmtree, self.run_dir, ignore_errors=True)
        self.cfg = os.path.join(self.run_dir, "cfg")
        self.home = os.path.join(self.run_dir, "home")
        os.makedirs(self.cfg)
        os.makedirs(self.home)
        self.repo = self.make_repo("repo")

    def make_repo(self, name, page=True, writer=NO_KEY):
        """A repo whose extras file names the waiting page (when page is true). `writer` sets its
        "page-writer" key to that JSON value (None, "" or a non-string included); NO_KEY leaves it out."""
        repo = os.path.join(self.run_dir, name)
        os.makedirs(os.path.join(repo, ".git"))
        if page:
            os.makedirs(os.path.join(repo, ".claude"))
            keys = {"kinds": {}, "waiting-page": self.PAGE}
            if writer is not self.NO_KEY:
                keys["page-writer"] = writer
            with open(os.path.join(repo, ".claude", "layout-extras.json"), "w") as f:
                json.dump(keys, f)
        return repo

    def extras_key(self, repo):
        """The "page-writer" value on disk in `repo`, or NO_KEY when the file holds no such key."""
        with open(os.path.join(repo, ".claude", "layout-extras.json")) as f:
            keys = json.load(f)
        return keys["page-writer"] if "page-writer" in keys else self.NO_KEY

    def reply(self, body):
        """A report whose Input Needed item holds the lines of `body`. Its Done line names a commit, so a
        landed turn passes the report's shape."""
        lines = ["> **Done** BUILT abc123", "> **Input Needed** " + body[0]]
        lines += ["> " + line for line in body[1:]]
        return "\n".join(lines + ["> **Next** wait"])

    def items_write(self, action="set", collection="items"):
        return self.call("ArtifactData", {"action": action, "collection": collection, "url": self.PAGE,
                                          "doc_id": "q1", "data": {}})

    def items_batch(self):
        return self.call("ArtifactData", {"action": "batch", "url": self.PAGE, "writes": [
            {"op": "set", "collection": "items", "doc_id": "q1", "data": {}}]})

    def box(self, side=False):
        return self.call("AskUserQuestion", {}, side=side)

    def lane_record(self, tags=None, parent=PARENT):
        """This session's own get_session result: the parent's address. `tags` None leaves the field out, as a
        measured cloud record does. No tag makes a lane; the checkout's branch does (lane_repo)."""
        ccr = {"id": self.LANE_ID, "parent_session_id": parent}
        if tags is not None:
            ccr["tags"] = list(tags)
        return self.call("mcp__claude-code-remote__get_session", {"session_id": self.LANE_ID},
                         result=json.dumps({"ccr": ccr}))

    def stop(self, records, env_id=None, repo=None, stop_active=False, session_id=None):
        """Run the Stop hook on `records`. env_id is this session's remote id (a lane sets it); None is owner-facing.
        session_id, when given, is the hook's own session id: an override file is named by it."""
        path = write_transcript(records, self.run_dir)
        hook = {"hook_event_name": "Stop", "transcript_path": path, "stop_hook_active": stop_active,
                "cwd": repo or self.repo}
        if session_id:
            hook["session_id"] = session_id
        env = dict(os.environ, CLAUDE_CONFIG_DIR=self.cfg, HOME=self.home)
        env.pop("CLAUDE_CODE_REMOTE_SESSION_ID", None)
        if env_id:
            env["CLAUDE_CODE_REMOTE_SESSION_ID"] = env_id
        run = run_guard(REPORT_GUARD, hook, env=env)
        self.assertEqual(run.returncode, 0, run.stderr)
        return json.loads(run.stdout) if run.stdout.strip() else None

    def lane_repo(self):
        """This case's page repo on a lane branch. self.repo stays on none, so it reads as no lane."""
        repo = os.path.join(self.run_dir, "lane-repo")
        return repo if os.path.exists(repo) else checkout_on(self.make_repo("lane-repo"))

    def lane(self, *records, repo=None):
        """Stop on a lane: its own record first, then `records`. A lane's input is peer messages. `repo`, when
        given, is put on a lane branch."""
        repo = self.lane_repo() if repo is None else checkout_on(repo)
        return self.stop([*self.lane_record(), *records], env_id=self.LANE_ENV, repo=repo)

    def assert_blocked(self, out, *phrases):
        self.assertIsNotNone(out, "the question passed; expected a block")
        self.assertEqual(out.get("decision"), "block", out)
        for phrase in phrases:
            self.assertIn(phrase, out.get("reason", ""), out)

    def written_files(self):
        return [os.path.join(d, name) for top in (self.cfg, self.home)
                for d, _, names in os.walk(top) for name in names]

    # Owner-facing turn.

    def test_qm_red_question_mark_sentence_blocks_with_no_send(self):
        # Catches: an Input Needed sentence ending in "?" read as no question, so it never reaches the page.
        out = self.stop([human("decide"), assistant_text(self.reply(self.QUESTION))])
        self.assert_blocked(out, "Pick guard")

    def test_qm_red_question_mark_rows_block(self):
        # Catches: a plain "X or Y?" ask with no box or send passing as a non-pick (spec v2.1).
        rows = ("Should the guard also cover Codex? I wait.", "Does Q or A mode apply?",
                "Rename I or U in the code?", "Is X or Y the field?", "Is A or B the field?")
        for row in rows:
            with self.subTest(row=row):
                self.assert_blocked(self.stop([human("decide"), assistant_text(self.reply([row]))]), "Pick guard")

    def test_qm_green_question_mark_in_a_quoted_past_question_is_no_question(self):
        # Catches: a "?" inside a quoted past question read as a question asked now (false alarm).
        out = self.stop([human("decide"), assistant_text(self.reply(['You asked "merge it?" and I picked A.']))])
        self.assertIsNone(out)

    def test_qm_green_turn_with_no_question_has_no_output_and_no_file(self):
        # Catches: a turn with no question writing a file, or printing a block.
        out = self.stop([human("status?"), assistant_text(self.reply(["None."]))])
        self.assertIsNone(out)
        self.assertEqual(self.written_files(), [])

    def test_qm_green_box_in_the_turn_passes(self):
        # Catches: a box in the turn refused in a repo with no waiting page, where the box is the route. The box's pick cites
        # a finished refuter run its turn holds, so the consult rule passes it.
        bare = self.make_repo("bare", page=False)
        out = self.stop([human("decide"), *refuter_run_records(), *self.box(), assistant_text(self.reply(self.CITED))], repo=bare)
        self.assertIsNone(out)

    def test_qm_red_sidechain_box_does_not_count(self):
        # Catches: an agent's box read as the owner's question box.
        out = self.stop([human("decide"), *self.box(side=True), assistant_text(self.reply(self.PICK))])
        self.assert_blocked(out, "Pick guard")

    def form_reply(self):
        """The options form: the chat form of the PICK's two options, with the pick's form lines and the Departs-from line."""
        return self.CHAT_PICK

    def test_qm_send_to_the_writer_with_options_takes_the_options_form(self):
        # Catches: a send to the writer id not read as the send, in either field. A box in the same turn still leaves the
        # writer's send the send that reaches the consult rule's relay (the narrowed exemption keeps the writer).
        # Catches also: a reply that repeats its options in prose passing once the page holds the question.
        for label, act in (("session_id", self.send(session_id=self.WRITER)),
                           ("to", self.send(to=self.WRITER)),
                           ("box and to", [*self.box(), *self.send(to=self.WRITER)])):
            with self.subTest(send=label):
                out = self.stop([human("decide"), *self.writer_read(self.WRITER), *act,
                                 assistant_text(self.reply(self.PICK))])
                assert_on_the_page(self, out, OPTIONS_FORM)

    def test_qm_green_chat_form_after_the_send_passes(self):
        # Catches: the chat form refused once a counted send put the question on the page. Scope first: the same reply
        # with no send is blocked, so the pass below is the send's doing, not the reply's shape.
        form = self.reply(self.form_reply())
        self.assert_blocked(self.stop([human("decide"), assistant_text(form)]), "Pick guard")
        out = self.stop([human("decide"), *self.writer_read(self.WRITER), *self.send(session_id=self.WRITER),
                         assistant_text(form)])
        self.assertIsNone(out, "the chat form after a counted send was refused: %r" % out)

    def test_qm_red_lowercase_option_lines_with_no_send_block(self):
        # Catches: the chat form's lowercase `a) <label>` lines not read as options, so a reply with options and no send
        # passes with nothing on the page. The form's keys are letters (option-keys-are-letters).
        # The other lower-case shapes the chat form allows count too: `a.`, `**a**)` and one line `a) x; b) y`.
        rows = {"a) lines": self.form_reply(),
                "a. lines": PICK_FORM_LINES + ["a. fold the guard", "b. add a second hook", self.DEPARTS],
                "bold letter lines": PICK_FORM_LINES + ["**a**) fold the guard", "**b**) add a second hook", self.DEPARTS],
                "one line": PICK_FORM_LINES + ["a) fold the guard; b) add a second hook", self.DEPARTS]}
        for shape, body in rows.items():
            with self.subTest(shape=shape):
                out = self.stop([human("decide"), assistant_text(self.reply(body))])
                self.assert_blocked(out, "Pick guard")

    def test_qm_green_goal_problem_and_based_on_with_the_chat_form_pass_both_form_checks(self):
        # Catches: the chat form refused for the pick lines it carries. form_problem judges the Goal, Problem and Based on
        # lines; on_page_form_problem judges only the cite and the option lines, so a reply with all of them passes both.
        reply = self.reply(self.CHAT_PICK)
        self.assertEqual(RG.form_problem(reply), "", "form_problem refused the pick's own Goal, Problem and Based on lines")
        self.assertEqual(RG.on_page_form_problem(reply), "", "on_page_form_problem refused the chat form with its pick lines")

    def test_qm_red_reply_missing_the_cite_is_refused_by_the_chat_form(self):
        # Catches: the chat form passing with no `Page item:` cite, so a reply after a counted send does not say which item
        # of the page it answers. The body is the options and the Departs-from line only, so the missing cite is the one
        # line the chat form can refuse it for.
        body = [line for line in chat_form_lines(["fold the guard", "add a second hook"]) if not line.startswith("Page item:")]
        reason = RG.on_page_form_problem(self.reply(body + [self.DEPARTS]))
        self.assertTrue(reason, "the chat form with no cite passed: a reply after a counted send must name its item")
        self.assertIn(OPTIONS_FORM, reason, "the refusal does not name the options form: %r" % reason)

    def test_qm_green_unvetted_line_in_the_chat_form_passes_on_the_page_form(self):
        # Catches: an Unvetted line refused by the chat form, so a reply that flags an unchecked claim cannot take the form.
        reply = self.reply(self.CHAT_PICK + ["Unvetted: the lint job was not run on this head."])
        self.assertEqual(RG.on_page_form_problem(reply), "", "on_page_form_problem refused an Unvetted line")

    def test_qm_green_evidence_paragraph_in_the_chat_form_passes_on_the_page_form(self):
        # Catches: prose after the chat form refused, so a reply cannot give its evidence once the question is on the page.
        body = self.CHAT_PICK + ["Evidence: the run passed 61 of 61 cases.", "The guard read each line of the reply."]
        self.assertEqual(RG.on_page_form_problem(self.reply(body)), "", "on_page_form_problem refused an evidence paragraph")

    def test_qm_red_question_sentence_after_the_send_blocks_on_the_pointer(self):
        # Catches: a yes/no question restated in chat after the send passing. With no options the reply is one line.
        out = self.stop([human("decide"), *self.writer_read(self.WRITER), *self.send(session_id=self.WRITER),
                         assistant_text(self.reply(self.QUESTION))])
        assert_on_the_page(self, out, ONE_LINE_FORM)

    def test_qm_green_cite_line_after_the_send_passes(self):
        # Catches: the cite line refused. A session that is not the writer cites the id its send carried, and the guard
        # reads no item number from the reply.
        status = self.send(session_id=self.WRITER, message="Question q1: fold the guard or add a hook?")
        out = self.stop([human("decide"), *self.writer_read(self.WRITER), *status,
                         assistant_text(self.reply(["Page item: q1"]))])
        self.assertIsNone(out, "the cite line was refused: %r" % out)

    def test_qm_green_cite_below_the_options_after_the_send_passes(self):
        # Catches: the form check judging the last cite against every option line at once. A two-question reply with each
        # cite above its own options is then refused, though the cites rule in skills/waiting-page/SKILL.md says each cite
        # owns the option lines after it, up to the next cite. Also catches: an option line after the last cite passing when
        # the cite sits below some options. Then no cite owns the options before it, and the reply is refused.
        # The cite below its options, with no option line after it, is the control: it passes, so the `c)` line alone
        # makes the refusal.
        q1 = ["Page item: q1", "a) fold the guard", "b) add a second hook"]
        q2 = ["Page item: q2", "a) keep the guard", "b) drop the hook"]
        with self.subTest(part="cite_below_passes"):
            body = PICK_FORM_LINES + q1[1:] + ["Page item: q1", self.DEPARTS]
            out = self.stop([human("decide"), *self.writer_read(self.WRITER), *self.send(session_id=self.WRITER),
                             assistant_text(self.reply(body))])
            self.assertIsNone(out, "the cite below its options was refused after a counted send: %r" % out)
        with self.subTest(part="option_after_the_cite_blocks"):
            body = PICK_FORM_LINES + q1[1:] + ["Page item: q1", "c) drop it", self.DEPARTS]
            out = self.stop([human("decide"), *self.writer_read(self.WRITER), *self.send(session_id=self.WRITER),
                             assistant_text(self.reply(body))])
            assert_on_the_page(self, out, OPTIONS_FORM)
        # The form check alone, on_page_form_problem, as the sibling cases read it. The whole hook also reads the option
        # keys (question-keys), which a two-question reply with the same keys trips whatever its cites.
        with self.subTest(part="two_cites_above_pass"):
            reply = self.reply(PICK_FORM_LINES + q1 + q2 + [self.DEPARTS])
            self.assertEqual(RG.on_page_form_problem(reply), "",
                             "the two-question reply with each cite above its own options was refused")
        with self.subTest(part="two_cites_below_pass"):
            reply = self.reply(PICK_FORM_LINES + q1[1:] + ["Page item: q1"] + q2[1:] + ["Page item: q2", self.DEPARTS])
            self.assertEqual(RG.on_page_form_problem(reply), "",
                             "the two-question reply with each cite below its own options was refused")
        # Catches: a repeated list letter under one cite passing. The second `a)` block has no cite of its own, so its letters
        # repeat under the one cite and the reply is refused. The control is the same two blocks, the second under its own cite.
        with self.subTest(part="repeated_letter_under_one_cite_is_refused"):
            reply = self.reply(PICK_FORM_LINES + q1 + ["a) keep the guard", self.DEPARTS])
            reason = RG.on_page_form_problem(reply)
            self.assertIn(OPTIONS_FORM, reason, "a repeated list letter under one cite passed the form check: %r" % reason)
        with self.subTest(part="same_blocks_each_under_its_cite_passes"):
            reply = self.reply(PICK_FORM_LINES + q1 + ["Page item: q2", "a) keep the guard", self.DEPARTS])
            self.assertEqual(RG.on_page_form_problem(reply), "",
                             "the same two blocks, each under its own cite, were refused")
        # Catches: the same-letter rule refusing a pick line after the options. `A — my pick: x` reads as a second `a)`, so a
        # reply with one cite and a pick line was refused, a false alarm.
        with self.subTest(part="pick_line_after_the_options_passes"):
            reply = self.reply(PICK_FORM_LINES + q1 + ["A — my pick: fold the guard", self.DEPARTS])
            self.assertEqual(RG.on_page_form_problem(reply), "",
                             "the pick line after the options was refused: an `A —` line is a pick, not a second `a)`")

    def test_qm_green_shapes_the_question_form_readers_accept_pass_after_the_send(self):
        # Catches: the form check refusing a shape that hooks/question_form.py reads as a cite, an option or a
        # Departs-from line. Each reply is one shape the readers accept, after a counted send. The plain shape is the
        # control.
        options = ["a) fold the guard", "b) add a second hook"]
        shapes = {
            "plain": ["Page item: q1"] + options + [self.DEPARTS],
            "bold_cite": ["**Page item:** q1"] + options + [self.DEPARTS],
            "cite_no_colon": ["Page item q1"] + options + [self.DEPARTS],
            "option_no_space": ["Page item: q1", "a)fold the guard", "b)add a second hook", self.DEPARTS],
            "option_bullet": ["Page item: q1", "- a) fold the guard", "- b) add a second hook", self.DEPARTS],
            "option_word": ["Page item: q1", "Option A: fold the guard", "Option B: add a second hook", self.DEPARTS],
            "departs_bullet": ["Page item: q1"] + options + ["- " + self.DEPARTS],
        }
        for name, body in shapes.items():
            body = PICK_FORM_LINES + body  # the pick's form lines, which form_problem judges
            with self.subTest(shape=name):
                out = self.stop([human("decide"), *self.writer_read(self.WRITER), *self.send(session_id=self.WRITER),
                                 assistant_text(self.reply(body))])
                self.assertIsNone(out, "the form check refused the %s shape after a counted send: %r" % (name, out))

    def test_qm_red_form_check_reads_the_question_form_readers_by_name(self):
        # Catches: on_page_form_problem reading patterns of its own instead of the readers in hooks/question_form.py.
        # The form check must name PAGE_ITEM_CITE and CHAT_OPTION_LINE, the one home of each shape it judges. The Departs-from
        # line is judged by form_problem, not here.
        fn = next(node for node in ast.parse(open(RG.__file__, encoding="utf-8").read()).body
                  if isinstance(node, ast.FunctionDef) and node.name == "on_page_form_problem")
        used = {node.id for node in ast.walk(fn) if isinstance(node, ast.Name)}
        used |= {node.attr for node in ast.walk(fn) if isinstance(node, ast.Attribute)}
        readers = {"PAGE_ITEM_CITE", "CHAT_OPTION_LINE"}
        self.assertTrue(readers <= used, "on_page_form_problem does not read %s from question_form: it reads its own "
                        "patterns" % sorted(readers - used))

    def test_qm_red_report_guard_keeps_no_copy_of_the_reader_patterns(self):
        # Catches: a module-level pattern in report_guard that spells the cite or the Departs-from line again. Such a copy
        # drifts from hooks/question_form.py, so the form check must keep none.
        copies = []
        for node in ast.parse(open(RG.__file__, encoding="utf-8").read()).body:
            if not isinstance(node, ast.Assign) or not isinstance(node.value, ast.Call) or not node.value.args:
                continue
            text = node.value.args[0]
            if isinstance(text, ast.Constant) and isinstance(text.value, str) and \
                    any(word in text.value for word in ("Page item", "Departs from:")):
                copies += [target.id for target in node.targets if isinstance(target, ast.Name)]
        self.assertEqual(copies, [], "report_guard spells a reader pattern itself, in %s" % copies)

    def test_qm_red_status_send_counts_and_the_block_says_what_was_sent(self):
        # Catches: the block saying the question is already on the waiting page when the only send to the writer was a
        # status. Any send to the writer counts, so the block names what was checked: a send went out.
        status = self.send(session_id=self.WRITER, message="Status: the batch is merged. Nothing is asked.")
        out = self.stop([human("decide"), *self.writer_read(self.WRITER), *status,
                         assistant_text(self.reply(self.PICK))])
        assert_on_the_page(self, out, OPTIONS_FORM)

    def test_qm_red_send_to_another_session_blocks(self):
        # Catches: a send to a session that is not the writer passing as the question's send.
        out = self.stop([human("decide"), *self.writer_read(self.WRITER),
                         *self.send(session_id="session_other9"), assistant_text(self.reply(self.PICK))])
        self.assert_blocked(out, "Pick guard", self.WRITER)

    def test_qm_red_unknown_writer_blocks_and_names_the_page_read(self):
        # Catches: a send to an id that no meta/page read named passing; the block says how to find the writer.
        out = self.stop([human("decide"), *self.send(session_id=self.WRITER), assistant_text(self.reply(self.PICK))])
        self.assert_blocked(out, "Pick guard", "the page writer is not known to this session", self.PAGE)

    def test_qm_red_writer_from_another_item_does_not_count(self):
        # Catches: a writer id read from a get of another item taken as the page writer.
        out = self.stop([human("decide"), *self.writer_read(self.WRITER, collection="items", doc_id="q1"),
                         *self.send(session_id=self.WRITER), assistant_text(self.reply(self.PICK))])
        self.assert_blocked(out, "Pick guard", "the page writer is not known to this session")

    def test_qm_green_newest_writer_read_names_the_writer(self):
        # Catches: the oldest meta/page read taken as the writer when a newer one names another id.
        reads = [*self.writer_read(self.OLDER_WRITER), *self.writer_read(self.WRITER)]
        assert_on_the_page(self, self.stop([human("decide"), *reads, *self.send(session_id=self.WRITER),
                                            assistant_text(self.reply(self.PICK))]), OPTIONS_FORM)
        out = self.stop([human("decide"), *reads, *self.send(session_id=self.OLDER_WRITER),
                         assistant_text(self.reply(self.PICK))])
        self.assert_blocked(out, "Pick guard", self.WRITER)

    def test_qm_green_items_write_in_the_turn_reaches_the_page(self):
        # Catches: the writer's own items write (set, update, batch) not read as the send. A box in the same turn does not
        # stop the page's own items write from passing the consult rule (the page-item exemption of consult_problem).
        for label, turn in (("set", [*self.items_write("set")]), ("update", [*self.items_write("update")]),
                            ("batch", [*self.items_batch()]), ("box and set", [*self.box(), *self.items_write("set")])):
            with self.subTest(write=label):
                out = self.stop([human("decide"), *turn, assistant_text(self.reply(self.PICK))])
                assert_on_the_page(self, out, OPTIONS_FORM)
        # The hosted page: a store_write.py run that printed an item's line is the items write.
        def store(command, content, is_error=False):
            return self.call("Bash", {"command": command}, result=content, is_error=is_error)

        item = SP.output(SP.line("items/q1", 1))
        with self.subTest(write="store write"):
            out = self.stop([human("decide"), *store(SP.COMMAND, item), assistant_text(self.reply(self.PICK))])
            assert_on_the_page(self, out, OPTIONS_FORM)
        not_sends = [("errored run", SP.COMMAND, item, True),
                     ("meta write", SP.COMMAND, SP.output(SP.line("meta/page", None, "update")), False),
                     ("item delete", SP.COMMAND, SP.output(SP.line("items/q1", 1, "delete")), False)]
        not_sends += [(label, command, item, False) for label, command in SP.NOT_RUNS]
        for label, command, content, is_error in not_sends:
            with self.subTest(not_a_send=label):
                out = self.stop([human("decide"), *store(command, content, is_error),
                                 assistant_text(self.reply(self.PICK))])
                self.assert_blocked(out, "Pick guard")

    def test_qm_green_page_form_after_an_items_write_needs_no_refuter(self):
        # Catches: the consult rule blocking the page form once the items write put the question on the page. The turn
        # holds no refuter run and no consultant send. The send's twin is test_qm_green_chat_form_after_the_send_passes.
        # A store_write.py run that printed an item's line is such a write too.
        stored = self.call("Bash", {"command": SP.COMMAND}, result=SP.output(SP.line("items/q1", 1)))
        for label, write in (("ArtifactData", self.items_write("set")), ("store write", stored)):
            with self.subTest(write=label):
                out = self.stop([human("decide"), *write, assistant_text(self.reply(self.form_reply()))])
                self.assertIsNone(out, "the page form after an items write was refused: %r" % out)

    def test_qm_red_items_read_or_other_collection_does_not_count(self):
        # Catches: a read, or a write to another collection, passing as the send.
        for label, write in (("get", self.items_write("get")), ("notes", self.items_write("set", "notes"))):
            with self.subTest(write=label):
                out = self.stop([human("decide"), *write, assistant_text(self.reply(self.PICK))])
                self.assert_blocked(out, "Pick guard")

    def test_qm_red_act_in_an_earlier_turn_does_not_count(self):
        # Catches: a send, a box or an items write from an earlier turn passing for this turn's question.
        earlier = (("send", [*self.writer_read(self.WRITER), *self.send(session_id=self.WRITER)]),
                   ("box", self.box()),
                   ("items", self.items_write("set")))
        for label, act in earlier:
            with self.subTest(act=label):
                out = self.stop([human("first"), *act, assistant_text("Sent earlier."), human("decide"),
                                 assistant_text(self.reply(self.PICK))])
                self.assert_blocked(out, "Pick guard")

    def test_qm_red_send_before_a_peer_message_does_not_count(self):
        # Catches: a send before the last incoming message (a peer's) read as this turn's send.
        out = self.stop([human("decide"), *self.writer_read(self.WRITER), *self.send(session_id=self.WRITER),
                         peer_msg("status?"), assistant_text(self.reply(self.PICK))])
        self.assert_blocked(out, "Pick guard")

    def test_qm_green_ack_from_the_writer_after_a_send_keeps_the_turn(self):
        # Catches: the writer's ack of this turn's send starting a new turn, which hides the send and blocks
        # a question that send already covers. The ack is a peer message from the session the send went to. The two-option
        # pick is the consult rule's read of the same turn: the send relays the pick, so the ack must not hide that send.
        ack = peer_msg("got it", from_session=self.WRITER)
        replies = (("question", ["Close q_max #969?"]), ("two-option pick", self.PICK))
        forms = {"question": ONE_LINE_FORM, "two-option pick": OPTIONS_FORM}
        for label, send in (("session_id", self.send(session_id=self.WRITER)), ("to", self.send(to=self.WRITER))):
            for shape, body in replies:
                with self.subTest(field=label, reply=shape):
                    out = self.stop([human("decide"), *self.writer_read(self.WRITER), *send, ack,
                                     assistant_text(self.reply(body))])
                    assert_on_the_page(self, out, forms[shape])

    def test_qm_red_peer_from_the_writer_with_no_send_starts_a_turn(self):
        # Catches: an ack taken by its sender alone. With no send in the turn the peer message is new work,
        # so the reply that follows it has no send and blocks.
        out = self.stop([human("decide"), *self.writer_read(self.WRITER),
                         peer_msg("status?", from_session=self.WRITER),
                         assistant_text(self.reply(["Close q_max #969?"]))])
        self.assert_blocked(out, "Pick guard")

    def test_qm_red_promise_words_or_page_link_alone_block(self):
        # Catches: the 5-minute promise, or a page link, passing a question with no send (both clauses retired).
        for body in (self.PROMISE, self.LINKED):
            with self.subTest(body=body[0]):
                out = self.stop([human("decide"), assistant_text(self.reply(body))])
                self.assert_blocked(out, "Pick guard")

    def test_qm_green_no_page_is_not_blocked_and_says_so(self):
        # Catches: a repo with no waiting page (or no repo) blocked, or the pick left unreported.
        # Each pick cites a finished refuter run (rule consult-before-ask), so only the no-page route is in question.
        bare = self.make_repo("bare", page=False)
        loose = os.path.join(self.run_dir, "loose")
        os.makedirs(loose)
        for label, body, repo in (("pick", self.CITED, bare), ("promise", self.CITED_PROMISE, bare),
                                  ("no repo", self.CITED, loose)):
            with self.subTest(case=label):
                out = self.stop([human("decide"), *refuter_run_records(), assistant_text(self.reply(body))], repo=repo)
                self.assertIsNotNone(out, "the unsent pick was not reported")
                self.assertNotEqual(out.get("decision"), "block", out)
                self.assertIn("pick not sent", out.get("systemMessage", ""))
                self.assertIn("no waiting page", out.get("systemMessage", ""))

    def test_qm_green_stop_hook_active_never_blocks(self):
        # Catches: a rewrite blocked again for a question the first Stop already judged.
        for body in (self.PICK, self.QUESTION):
            with self.subTest(body=body[0]):
                out = self.stop([human("decide"), assistant_text(self.reply(body))], stop_active=True)
                self.assertIsNone(out)

    def test_qm_landed_turn_follows_the_same_rule(self):
        commit = self.call("Bash", {"command": "git commit -m x"})
        self.assert_blocked(self.stop([human("decide"), *commit, assistant_text(self.reply(self.PICK))]),
                            "Pick guard")
        assert_on_the_page(self, self.stop([human("decide"), *commit, *self.writer_read(self.WRITER),
                                            *self.send(session_id=self.WRITER), assistant_text(self.reply(self.PICK))]),
                           OPTIONS_FORM)

    def test_qm_green_own_record_without_a_lane_tag_is_owner_facing(self):
        # Catches: a session record with no lane tag and no parent read as a lane. A lane refuses the box, so a
        # pass in a repo with no waiting page shows the record reads as owner-facing.
        bare = self.make_repo("bare", page=False)
        out = self.stop([human("decide"), *self.lane_record(tags=("coordinator",), parent=None), *refuter_run_records(),
                         *self.box(), assistant_text(self.reply(self.CITED))], env_id=self.LANE_ENV, repo=bare)
        self.assertIsNone(out)

    def test_qm_red_peer_only_session_with_no_lane_record_gets_the_owner_rule(self):
        # Catches: the early return when no human record exists, which skips the pick check.
        out = self.stop([peer_msg("status?"), assistant_text(self.reply(self.PICK))])
        self.assert_blocked(out, "Pick guard")

    def test_qm_red_question_mark_before_markup_blocks(self):
        # Catches: a "?" followed by bold, a closing bracket, a dash or a closing curly quote read as no question.
        for body in ("**Merge #5 now?**", "(merge it now?)", "Merge it now?—", "Merge it now?”"):
            with self.subTest(body=body):
                out = self.stop([human("decide"), assistant_text(self.reply([body]))])
                self.assert_blocked(out, "Pick guard")

    def test_qm_green_url_query_alone_is_no_question(self):
        # Catches: a "?" inside a URL read as a question. A "?" counts only before whitespace or the end.
        out = self.stop([human("decide"), assistant_text(self.reply(["https://x.y/a?b=1"]))])
        self.assertIsNone(out)

    def test_qm_red_lone_quote_does_not_hide_a_question(self):
        # Catches: a lone double quote paired with a later one, which hides the "?" that falls between them.
        out = self.stop([human("decide"), assistant_text(self.reply(['Set 5" rack, merge it? Pick "main".']))])
        self.assert_blocked(out, "Pick guard")

    def test_qm_green_single_quoted_past_question_is_no_question(self):
        # Catches: a "?" inside a single-quoted past question read as a question asked now (false alarm).
        out = self.stop([human("decide"), assistant_text(self.reply(["You asked 'merge it?' and I picked A"]))])
        self.assertIsNone(out)

    def test_qm_red_question_mark_before_a_word_or_link_markup_blocks(self):
        # Catches: a "?" followed by a dash and a word, or by the closing bracket of link markup,
        # read as no question.
        for body in ("Merge it now?—yes", "[Merge #5?](https://x.y/5)"):
            with self.subTest(body=body):
                out = self.stop([human("decide"), assistant_text(self.reply([body]))])
                self.assert_blocked(out, "Pick guard")

    def test_qm_red_lone_single_quote_does_not_hide_a_question(self):
        # Catches: a lone apostrophe paired with a later single quote, which hides the "?" that falls between them.
        out = self.stop([human("decide"), assistant_text(self.reply(["Don't merge it? Pick 'main'."]))])
        self.assert_blocked(out, "Pick guard")

    def test_qm_red_owner_session_with_no_record_sends_to_parent_blocks(self):
        # Catches: an owner-facing session (no own record, so no lane evidence) whose question goes to @parent
        # passing as if @parent were a route. An owner-facing session has no parent, so the question still blocks.
        for label, send in (("@parent", self.send(session_id="@parent")), ("to parent", self.send(to="parent"))):
            with self.subTest(form=label):
                out = self.stop([human("decide"), *send, assistant_text(self.reply(self.PICK))])
                self.assert_blocked(out, "Pick guard")

    # Relayed question: a peer's "?" sentence that the reply's Input Needed item quotes, word for word with the
    # spacing collapsed and the case folded. It owes the same send to the page writer as a question the reply asks itself.
    RELAYED = "Should we merge it?"
    RELAY_MAIL = "Windows lane status: green. " + RELAYED + " Reply by 5pm."
    QUOTED_ASK = 'The Windows lane asks "%s"' % RELAYED

    def test_rq_red_quoted_peer_question_blocks_with_no_send(self):
        # Catches: a "?" sentence quoted in Input Needed read as no question, so a peer's question that the reply relays
        # never reaches the page writer. A nested blockquote of the same sentence, and a differently cased and spaced quote, owe the send too.
        for label, body in (("quoted", [self.QUOTED_ASK]),
                            ("nested blockquote", ["The Windows lane asks:", "> " + self.RELAYED]),
                            ("case and spacing", ['The Windows lane asks "should  we MERGE it?"'])):
            with self.subTest(form=label):
                out = self.stop([human("decide"), peer_msg(self.RELAY_MAIL), assistant_text(self.reply(body))])
                self.assert_blocked(out, "Pick guard")

    def test_rq_green_quoted_peer_question_with_a_delivered_send_passes(self):
        # Catches: the green control of the block above. A delivered send to the page writer after the peer mail passes it.
        # The reply after the send takes the chat form, with the quoted question first.
        out = self.stop([human("decide"), peer_msg(self.RELAY_MAIL), *self.writer_read(self.WRITER),
                         *self.send(session_id=self.WRITER, result=self.DELIVERED),
                         assistant_text(self.reply([self.QUOTED_ASK] + self.CHAT_PICK))])
        self.assertIsNone(out)

    def test_rq_green_quoted_owner_question_is_no_relay(self):
        # Catches: a "?" sentence the owner typed, quoted back in Input Needed, read as a peer's relayed question.
        out = self.stop([human(self.RELAYED), assistant_text(self.reply([self.QUOTED_ASK]))])
        self.assertIsNone(out)

    def test_rq_green_quoted_question_in_no_peer_mail_is_no_relay(self):
        # Catches: a quoted "?" sentence matched to a peer mail that holds some other question, not the quoted one.
        out = self.stop([human("decide"), peer_msg("Is the Linux lane green?"),
                         assistant_text(self.reply([self.QUOTED_ASK]))])
        self.assertIsNone(out)

    def test_rq_red_lane_quoted_peer_question_blocks_with_no_parent_send(self):
        # Catches: a lane's relayed question passing with no send to its parent. A lane's chat never reaches the owner.
        out = self.lane(peer_msg(self.RELAY_MAIL), assistant_text(self.reply([self.QUOTED_ASK])))
        self.assert_blocked(out, "Lane pick guard", "its parent")

    def test_rq_green_lane_quoted_peer_question_passes_with_a_parent_send(self):
        # Catches: a lane's send to its parent not read as the send for a relayed question, in either parent form.
        forms = (("@parent", self.send(session_id="@parent")), ("parent id", self.send(session_id=self.PARENT)))
        for label, send in forms:
            with self.subTest(form=label):
                out = self.lane(peer_msg(self.RELAY_MAIL), *send, assistant_text(self.reply([self.QUOTED_ASK])))
                self.assertIsNone(out)

    def test_rq_green_peer_question_not_quoted_in_input_needed_is_no_relay(self):
        # Catches: a peer's "?" sentence that the reply's Input Needed does not quote read as a question owed a send.
        out = self.stop([human("decide"), peer_msg(self.RELAY_MAIL),
                         assistant_text(self.reply(["The Windows lane is green; nothing is needed from you."]))])
        self.assertIsNone(out)

    def test_rq_red_marked_up_quote_of_a_peer_question_blocks_with_no_send(self):
        # Catches: a quote wrapped in bold markup never matched its peer sentence, so a relayed question passed with no send.
        out = self.stop([human("decide"), peer_msg(self.RELAY_MAIL),
                         assistant_text(self.reply(['The lane asks "**Should we merge it?**"']))])
        self.assert_blocked(out, "Pick guard")

    def test_rq_red_labelled_quote_of_a_peer_question_blocks_with_no_send(self):
        # Catches: a quote with a label before the peer's sentence ("Q: ...") failed to match it, so the relay passed with no send.
        out = self.stop([human("decide"), peer_msg(self.RELAY_MAIL),
                         assistant_text(self.reply(['"Q: Should we merge it?"']))])
        self.assert_blocked(out, "Pick guard")

    def test_rq_green_short_quote_inside_a_longer_peer_question_passes(self):
        # Catches: a one-word quote ("ok?") matched inside a longer peer question by substring, which blocked a reply that relays nothing.
        out = self.stop([human("decide"), peer_msg("Lane 3 is ok? Yes."),
                         assistant_text(self.reply(['Reply "ok?" to approve']))])
        self.assertIsNone(out)

    def test_rq_green_short_quote_inside_a_peer_word_passes(self):
        # Catches: a quote ("Ready?") that is the end of a peer word ("Already?") matched by substring, which blocked a reply that relays nothing.
        out = self.stop([human("decide"), peer_msg("Already? yes"),
                         assistant_text(self.reply(['The lane asks "Ready?"']))])
        self.assertIsNone(out)

    def test_rq_red_quote_of_a_peer_question_the_mail_also_quotes_blocks_with_no_send(self):
        # Catches: a peer question that the mail itself quotes read as no relay, so the reply's quote of it passed with no send.
        mail = 'Windows lane status: green. The lane asks "Should we merge it?" Reply by 5pm.'
        out = self.stop([human("decide"), peer_msg(mail),
                         assistant_text(self.reply(['The Windows lane asks "Should we merge it?"']))])
        self.assert_blocked(out, "Pick guard")

    def test_rq_red_curly_quoted_peer_question_blocks_with_no_send(self):
        # Catches: a curly-quoted question failed to match its peer sentence, in the reply's quote or in the mail, so the relay passed with no send.
        mail_curly = "Windows lane status: green. The lane asks “Should we merge it?” Reply by 5pm."
        for label, mail, body in (("curly in Input Needed", self.RELAY_MAIL,
                                   ["The Windows lane asks “Should we merge it?”"]),
                                  ("curly in the mail", mail_curly, ['The Windows lane asks "Should we merge it?"'])):
            with self.subTest(form=label):
                out = self.stop([human("decide"), peer_msg(mail), assistant_text(self.reply(body))])
                self.assert_blocked(out, "Pick guard")

    def test_rq_red_peer_question_in_parentheses_blocks_with_no_send(self):
        # Catches: a bracket before a peer's question kept it from matching its quote, so the relay passed with no send.
        mail = "Windows lane status: green. (Should we merge it?) Reply by 5pm."
        out = self.stop([human("decide"), peer_msg(mail),
                         assistant_text(self.reply(['The Windows lane asks "Should we merge it?"']))])
        self.assert_blocked(out, "Pick guard")

    def test_rq_green_version_question_about_another_version_is_no_relay(self):
        # Catches: a quote split at the dot of "v2.0" matched a peer question about v3.0 by its tail "0 ready to ship today?".
        out = self.stop([human("decide"), peer_msg("Is v3.0 ready to ship today?"),
                         assistant_text(self.reply(['The lane asks "Is v2.0 ready to ship today?"']))])
        self.assertIsNone(out)

    def test_rq_green_non_boundary_suffix_of_a_peer_question_is_no_relay(self):
        # Catches: a quote that is only the tail of a peer word ("should" inside "Whoshould") matched as a suffix.
        out = self.stop([human("decide"), peer_msg("Whoshould we merge it now?"),
                         assistant_text(self.reply(['The lane asks "should we merge it now?"']))])
        self.assertIsNone(out)

    # Owner-facing turn with no meta/page read: the layout's "page-writer" key is the writer.

    def test_qm_layout_writer_green_send_to_the_key_id_reaches_the_page(self):
        # Catches: a send to the layout key's writer refused when the transcript holds no meta/page read, so a
        # cloud session that never reads meta/page is blocked for a question it sent to the real writer. The send
        # carries a delivered result, so only the key's writer id decides.
        bare = self.make_repo("bare_key")
        keyed = self.make_repo("keyed_key", writer=self.WRITER)
        self.assertEqual(self.extras_key(keyed), self.WRITER, "scope: the keyed repo's extras file lacks the writer key")
        for label, send in (("session_id", self.send(session_id=self.WRITER, result=self.DELIVERED)),
                            ("to", self.send(to=self.WRITER, result=self.DELIVERED))):
            with self.subTest(field=label):
                records = [human("decide"), *send, assistant_text(self.reply(self.PICK))]
                self.assert_blocked(self.stop(records, repo=bare), "Pick guard", "the page writer is not known to this session")
                assert_on_the_page(self, self.stop(records, repo=keyed), OPTIONS_FORM)

    def test_qm_layout_writer_green_ack_from_the_key_writer_keeps_the_turn(self):
        # Catches: the layout writer's ack after a send starting a new turn, which hides the send and blocks the question.
        bare = self.make_repo("bare_key")
        keyed = self.make_repo("keyed_key", writer=self.WRITER)
        self.assertEqual(self.extras_key(keyed), self.WRITER, "scope: the keyed repo's extras file lacks the writer key")
        ack = peer_msg("got it", from_session=self.WRITER)
        for label, send in (("session_id", self.send(session_id=self.WRITER, result=self.DELIVERED)),
                            ("to", self.send(to=self.WRITER, result=self.DELIVERED))):
            with self.subTest(field=label):
                records = [human("decide"), *send, ack, assistant_text(self.reply(["Close q_max #969?"]))]
                self.assert_blocked(self.stop(records, repo=bare), "Pick guard", "the page writer is not known to this session")
                assert_on_the_page(self, self.stop(records, repo=keyed), ONE_LINE_FORM)

    def test_qm_layout_writer_red_send_to_another_id_blocks(self):
        # Catches: a send to a session that is not the layout key's writer passing because the key is set.
        keyed = self.make_repo("keyed_key", writer=self.WRITER)
        self.assertEqual(self.extras_key(keyed), self.WRITER, "scope: the keyed repo's extras file lacks the writer key")
        sends = (("session_id", self.send(session_id="session_other9")), ("to", self.send(to="session_other9")),
                 ("no id", self.call("mcp__claude-code-remote__send_message", {"message": "pick"})))
        for label, send in sends:
            with self.subTest(form=label):
                out = self.stop([human("decide"), *send, assistant_text(self.reply(self.PICK))], repo=keyed)
                self.assert_blocked(out, "Pick guard")

    def test_qm_layout_writer_red_no_send_this_turn_blocks(self):
        # Catches: the layout key alone passing a question, or an earlier turn's send to the key id counting as this turn's.
        keyed = self.make_repo("keyed_key", writer=self.WRITER)
        self.assertEqual(self.extras_key(keyed), self.WRITER, "scope: the keyed repo's extras file lacks the writer key")
        earlier = (("no send", []),
                   ("send in an earlier turn", [human("first"), *self.send(session_id=self.WRITER),
                                                assistant_text("Sent earlier.")]))
        for label, before in earlier:
            with self.subTest(case=label):
                out = self.stop([*before, human("decide"), assistant_text(self.reply(self.PICK))], repo=keyed)
                self.assert_blocked(out, "Pick guard")

    def test_qm_layout_writer_red_no_usable_key_still_says_not_known(self):
        # Catches: a missing, null, empty or non-string key read as a writer id, so a send to any id passes, and the
        # string "null" (any case) read as one too. A question with no send under such a key is blocked as unknown.
        for index, (label, value) in enumerate((("no key", self.NO_KEY), ("null", None), ("empty", ""), ("number", 5),
                                                ("list", [self.WRITER]), ("null text", "null"), ("NULL text", "NULL"))):
            with self.subTest(key=label):
                repo = self.make_repo("key_%d" % index, writer=value)  # an index: names differing in case collide on macOS
                self.assertEqual(self.extras_key(repo), value, "scope: the repo's extras file does not hold the key as set")
                sent = [human("decide"), *self.send(session_id=self.WRITER), assistant_text(self.reply(self.PICK))]
                unsent = [human("decide"), assistant_text(self.reply(self.PICK))]
                for sends, records in (("send", sent), ("no send", unsent)):
                    with self.subTest(sends=sends):
                        out = self.stop(records, repo=repo)
                        self.assert_blocked(out, "Pick guard", "the page writer is not known to this session")

    def test_qm_layout_writer_green_na_key_passes_with_no_send(self):
        # Catches: the page writer set to N/A read as a writer, so a question with no send is refused as "the page
        # writer is session N/A", a session that does not exist. N/A names no writer, so the question owes no send to
        # one: no block. The note that says so is pinned by the case beside it. The absent and null keys stay pinned above.
        for index, value in enumerate(("none", "None", "N/A", "n/a")):
            with self.subTest(key=value):
                repo = self.make_repo("na_key_%d" % index, writer=value)
                self.assertEqual(self.extras_key(repo), value, "scope: the repo's extras file does not hold the key as set")
                out = self.stop([human("decide"), *refuter_run_records(), assistant_text(self.reply(self.CITED))], repo=repo)
                self.assertNotEqual((out or {}).get("decision"), "block",
                                    "a question with no send was blocked under the N/A page writer key %r: %s" % (value, out))

    def test_qm_red_none_key_no_writer_note_says_no_page_writer(self):
        # Catches: a none page-writer key returning no note at all, so a pick in the reply leaves no trace. With no page
        # writer the check asks for no send and no item, and prints one note that says so.
        repo = self.make_repo("na_note", writer="none")
        self.assertEqual(self.extras_key(repo), "none", "scope: the repo's extras file does not hold the key as set")
        out = self.stop([human("decide"), *refuter_run_records(), assistant_text(self.reply(self.CITED))], repo=repo)
        self.assertIsNotNone(out, "no note printed: a question under the none page-writer key left no trace")
        self.assertNotEqual(out.get("decision"), "block", out)
        note = out.get("systemMessage", "")
        self.assertIn("not sent", note, "the note does not say the question was not sent: %s" % note)
        self.assertIn("no page writer", note, "the note does not name the repo's lack of a page writer: %s" % note)

    def test_qm_green_real_writer_key_with_no_send_still_blocks(self):
        # Catches: the none-key return widened to every key, so a question under a named page writer passes with no send.
        repo = self.make_repo("keyed_block", writer=self.WRITER)
        self.assertEqual(self.extras_key(repo), self.WRITER, "scope: the repo's extras file does not hold the key as set")
        out = self.stop([human("decide"), assistant_text(self.reply(self.PICK))], repo=repo)
        self.assert_blocked(out, "Pick guard", "the page writer is session " + self.WRITER)

    def test_qm_green_lane_with_none_key_is_told_to_send_to_its_parent(self):
        # Catches: the none-key return placed ahead of the lane check, so a lane under N/A passes its question with no
        # send to its parent.
        repo = self.make_repo("lane_na", writer="none")
        self.assertEqual(self.extras_key(repo), "none", "scope: the repo's extras file does not hold the key as set")
        out = self.lane(peer_msg("pick?"), assistant_text(self.reply(self.PICK)), repo=repo)
        self.assert_blocked(out, "Lane pick guard", "its parent")

    def test_qm_layout_writer_transcript_read_wins_over_the_key(self):
        # Catches: the layout key taking the place of a meta/page read that names another writer.
        keyed = self.make_repo("keyed_key", writer=self.OLDER_WRITER)
        self.assertEqual(self.extras_key(keyed), self.OLDER_WRITER, "scope: the keyed repo's extras file lacks the writer key")
        reads = self.writer_read(self.WRITER)
        out = self.stop([human("decide"), *reads, *self.send(session_id=self.OLDER_WRITER),
                         assistant_text(self.reply(self.PICK))], repo=keyed)
        self.assert_blocked(out, "Pick guard", self.WRITER)
        assert_on_the_page(self, self.stop([human("decide"), *reads, *self.send(session_id=self.WRITER),
                                            assistant_text(self.reply(self.PICK))], repo=keyed), OPTIONS_FORM)

    def test_qm_layout_writer_red_meta_read_naming_no_writer_blocks(self):
        # Catches: a meta/page read that names no writer read as no read, so the layout key stands in for it and a
        # same-turn send to the key id passes. Any meta/page get in the transcript keeps the layout key out.
        keyed = self.make_repo("keyed_key", writer=self.WRITER)
        self.assertEqual(self.extras_key(keyed), self.WRITER, "scope: the keyed repo's extras file lacks the writer key")
        page_json = json.dumps({"url": self.PAGE, "title": "Waiting page"})
        reads = (("collection", self.call("ArtifactData", {"action": "get", "collection": "meta", "doc_id": "page",
                                                           "url": self.PAGE}, result=page_json)),
                 ("path", self.call("ArtifactData", {"action": "get", "path": "meta/page", "url": self.PAGE},
                                    result=page_json)))
        for label, read in reads:
            for field, send in (("session_id", self.send(session_id=self.WRITER)), ("to", self.send(to=self.WRITER))):
                with self.subTest(read=label, field=field):
                    out = self.stop([human("decide"), *read, *send, assistant_text(self.reply(self.PICK))], repo=keyed)
                    self.assert_blocked(out, "Pick guard", "the page writer is not known to this session")

    def test_qm_layout_writer_lane_send_to_the_key_id_is_refused(self):
        # Catches: a lane reading the layout key, so a send to the key's writer passes where a lane's own chat never reaches the owner.
        keyed = self.make_repo("keyed_key", writer=self.WRITER)
        self.assertEqual(self.extras_key(keyed), self.WRITER, "scope: the keyed repo's extras file lacks the writer key")
        out = self.lane(peer_msg("pick?"), *self.send(session_id=self.WRITER), assistant_text(self.reply(self.PICK)),
                        repo=keyed)
        self.assert_blocked(out, "Lane pick guard")

    def test_qm_layout_writer_red_key_send_errored_by_is_error_blocks(self):
        # Catches: a send to the layout key's writer whose result has is_error counted as the send, so the question
        # reached no one and the guard passed. The result text reads delivered, so only the error flag decides.
        keyed = self.make_repo("keyed_key", writer=self.WRITER)
        self.assertEqual(self.extras_key(keyed), self.WRITER, "scope: the keyed repo's extras file lacks the writer key")
        for label, send in (("session_id", self.send(session_id=self.WRITER, result=self.DELIVERED, is_error=True)),
                            ("to", self.send(to=self.WRITER, result=self.DELIVERED, is_error=True))):
            with self.subTest(field=label):
                out = self.stop([human("decide"), *send, assistant_text(self.reply(self.PICK))], repo=keyed)
                self.assert_blocked(out, "Pick guard", "the page writer is session " + self.WRITER)

    def test_qm_layout_writer_red_key_send_errored_by_success_false_blocks(self):
        # Catches: a send to the layout key's writer whose record says toolUseResult success false (a failed local
        # SendMessage, with no is_error flag) counted as the send. The result text reads delivered, so only the
        # success flag decides.
        keyed = self.make_repo("keyed_key", writer=self.WRITER)
        self.assertEqual(self.extras_key(keyed), self.WRITER, "scope: the keyed repo's extras file lacks the writer key")
        failed = {"success": False, "message": "fixture: the send did not reach its session"}
        for label, send in (("session_id", self.send(session_id=self.WRITER, result=self.DELIVERED,
                                                     tool_use_result=failed)),
                            ("to", self.send(to=self.WRITER, result=self.DELIVERED, tool_use_result=failed))):
            with self.subTest(field=label):
                out = self.stop([human("decide"), *send, assistant_text(self.reply(self.PICK))], repo=keyed)
                self.assert_blocked(out, "Pick guard", "the page writer is session " + self.WRITER)

    def test_qm_layout_writer_red_key_send_without_a_result_blocks(self):
        # Catches: a send to the layout key's writer with no result record in the transcript counted as delivered.
        keyed = self.make_repo("keyed_key", writer=self.WRITER)
        self.assertEqual(self.extras_key(keyed), self.WRITER, "scope: the keyed repo's extras file lacks the writer key")
        for label, send in (("session_id", self.send(session_id=self.WRITER)), ("to", self.send(to=self.WRITER))):
            with self.subTest(field=label):
                out = self.stop([human("decide"), *send, assistant_text(self.reply(self.PICK))], repo=keyed)
                self.assert_blocked(out, "Pick guard", "the page writer is session " + self.WRITER)

    def test_qm_layout_writer_red_key_send_not_delivered_blocks(self):
        # Catches: a send to the layout key's writer whose result reads as not delivered counted as the send when no
        # error flag is set. Only the result text decides here.
        keyed = self.make_repo("keyed_key", writer=self.WRITER)
        self.assertEqual(self.extras_key(keyed), self.WRITER, "scope: the keyed repo's extras file lacks the writer key")
        for label, send in (("session_id", self.send(session_id=self.WRITER, result=self.NOT_DELIVERED)),
                            ("to", self.send(to=self.WRITER, result=self.NOT_DELIVERED))):
            with self.subTest(field=label):
                out = self.stop([human("decide"), *send, assistant_text(self.reply(self.PICK))], repo=keyed)
                self.assert_blocked(out, "Pick guard", "the page writer is session " + self.WRITER)

    def test_qm_layout_writer_green_succeeded_send_counts_past_a_later_errored_resend(self):
        # Catches: a failed resend to the layout key's writer later in the turn hiding a delivered send to it. The
        # sends pair by tool_use id, so the delivered one counts, and the writer's ack after them keeps the turn.
        keyed = self.make_repo("keyed_key", writer=self.WRITER)
        self.assertEqual(self.extras_key(keyed), self.WRITER, "scope: the keyed repo's extras file lacks the writer key")
        ack = peer_msg("got it", from_session=self.WRITER)
        for label, target in (("session_id", {"session_id": self.WRITER}), ("to", {"to": self.WRITER})):
            with self.subTest(field=label):
                records = [human("decide"), *self.send(result=self.DELIVERED, **target),
                           *self.send(result=self.DELIVERED, is_error=True, **target), ack,
                           assistant_text(self.reply(["Close q_max #969?"]))]
                assert_on_the_page(self, self.stop(records, repo=keyed), ONE_LINE_FORM)

    def test_qm_layout_writer_green_transcript_path_failed_send_keeps_main_verdict(self):
        # Catches: the failed-send rule leaking into the transcript path. A meta/page read names the writer, so a send
        # to it passes whatever its result, as on main. That verdict must not change.
        keyed = self.make_repo("keyed_key", writer=self.WRITER)
        self.assertEqual(self.extras_key(keyed), self.WRITER, "scope: the keyed repo's extras file lacks the writer key")
        reads = self.writer_read(self.WRITER)
        failed = (("is_error", self.send(session_id=self.WRITER, result=self.DELIVERED, is_error=True)),
                  ("success false", self.send(to=self.WRITER, result=self.DELIVERED,
                                              tool_use_result={"success": False})))
        for label, send in failed:
            with self.subTest(failure=label):
                out = self.stop([human("decide"), *reads, *send, assistant_text(self.reply(self.PICK))], repo=keyed)
                assert_on_the_page(self, out, OPTIONS_FORM)

    # A send that failed as session_inactive: the writer's session is gone, so the attempt meets the duty.

    def test_qm_layout_writer_green_failed_send_as_session_inactive_passes(self):
        # Catches: a send to the layout key's writer that failed as session_inactive refused, as if no send reached it.
        # Both the session_id and the to field count.
        bare = self.make_repo("bare_key")
        keyed = self.make_repo("keyed_key", writer=self.WRITER)
        self.assertEqual(self.extras_key(keyed), self.WRITER, "scope: the keyed repo's extras file lacks the writer key")
        for label, send in (("session_id", self.send(session_id=self.WRITER, result=self.INACTIVE % self.WRITER, is_error=True)),
                            ("to", self.send(to=self.WRITER, result=self.INACTIVE % self.WRITER, is_error=True))):
            with self.subTest(field=label):
                records = [human("decide"), *send, assistant_text(self.reply(self.PICK))]
                self.assert_blocked(self.stop(records, repo=bare), "Pick guard", "the page writer is not known to this session")
                assert_on_the_page(self, self.stop(records, repo=keyed), OPTIONS_FORM)

    def test_qm_layout_writer_red_failed_session_inactive_send_to_another_id_blocks(self):
        # Catches: a session_inactive failure to a session that is not the layout key's writer passing as the writer's send.
        keyed = self.make_repo("keyed_key", writer=self.WRITER)
        self.assertEqual(self.extras_key(keyed), self.WRITER, "scope: the keyed repo's extras file lacks the writer key")
        other = "session_other9"
        for label, send in (("session_id", self.send(session_id=other, result=self.INACTIVE % other, is_error=True)),
                            ("to", self.send(to=other, result=self.INACTIVE % other, is_error=True))):
            with self.subTest(field=label):
                out = self.stop([human("decide"), *send, assistant_text(self.reply(self.PICK))], repo=keyed)
                self.assert_blocked(out, "Pick guard", "the page writer is session " + self.WRITER)

    def test_qm_layout_writer_red_failed_send_with_other_error_text_blocks(self):
        # Catches: a failed send to the layout key's writer counted as delivered for any error text. The near miss
        # names an inactive session but lacks the session_inactive code, so only the exact code counts.
        keyed = self.make_repo("keyed_key", writer=self.WRITER)
        self.assertEqual(self.extras_key(keyed), self.WRITER, "scope: the keyed repo's extras file lacks the writer key")
        texts = ("Rate limit exceeded", "Session not found", "Cannot send events to inactive session " + self.WRITER)
        for text in texts:
            for label, send in (("session_id", self.send(session_id=self.WRITER, result=text, is_error=True)),
                                ("to", self.send(to=self.WRITER, result=text, is_error=True))):
                with self.subTest(text=text, field=label):
                    out = self.stop([human("decide"), *send, assistant_text(self.reply(self.PICK))], repo=keyed)
                    self.assert_blocked(out, "Pick guard", "the page writer is session " + self.WRITER)

    def test_qm_layout_writer_red_session_inactive_text_without_a_failure_flag_blocks(self):
        # Catches: the session_inactive text read alone as a failure, with no is_error and no success false on the record.
        keyed = self.make_repo("keyed_key", writer=self.WRITER)
        self.assertEqual(self.extras_key(keyed), self.WRITER, "scope: the keyed repo's extras file lacks the writer key")
        for label, send in (("session_id", self.send(session_id=self.WRITER, result=self.INACTIVE % self.WRITER)),
                            ("to", self.send(to=self.WRITER, result=self.INACTIVE % self.WRITER))):
            with self.subTest(field=label):
                out = self.stop([human("decide"), *send, assistant_text(self.reply(self.PICK))], repo=keyed)
                self.assert_blocked(out, "Pick guard", "the page writer is session " + self.WRITER)

    def test_qm_layout_writer_green_local_send_failure_as_session_inactive_passes(self):
        # Catches: a local SendMessage failure (success false on its record, no is_error) that reads session_inactive
        # refused, when it reaches the same duty as a failed cloud send.
        keyed = self.make_repo("keyed_key", writer=self.WRITER)
        self.assertEqual(self.extras_key(keyed), self.WRITER, "scope: the keyed repo's extras file lacks the writer key")
        failed = {"success": False, "message": "fixture: the send did not reach its session"}
        for label, send in (("session_id", self.send(session_id=self.WRITER, result=self.INACTIVE % self.WRITER,
                                                     tool_use_result=failed)),
                            ("to", self.send(to=self.WRITER, result=self.INACTIVE % self.WRITER, tool_use_result=failed))):
            with self.subTest(field=label):
                out = self.stop([human("decide"), *send, assistant_text(self.reply(self.PICK))], repo=keyed)
                assert_on_the_page(self, out, OPTIONS_FORM)

    def test_qm_layout_writer_red_no_send_or_an_earlier_inactive_failure_blocks(self):
        # Catches: no send this turn, or a session_inactive failure from an earlier turn, passing for this turn's question.
        keyed = self.make_repo("keyed_key", writer=self.WRITER)
        self.assertEqual(self.extras_key(keyed), self.WRITER, "scope: the keyed repo's extras file lacks the writer key")
        failed = self.send(session_id=self.WRITER, result=self.INACTIVE % self.WRITER, is_error=True)
        earlier = (("no send", []),
                   ("failed send in an earlier turn", [human("first"), *failed, assistant_text("Sent earlier.")]))
        for label, before in earlier:
            with self.subTest(case=label):
                out = self.stop([*before, human("decide"), assistant_text(self.reply(self.PICK))], repo=keyed)
                self.assert_blocked(out, "Pick guard", "the page writer is session " + self.WRITER)

    FRESH_QUESTION_CODE = (
        "import json, sys; sys.path.insert(0, %r); import report_guard; data = json.load(sys.stdin); "
        "print(json.dumps(list(report_guard.question_problem(data['records'], data['records'], data['text'], "
        "data['hook']))))" % HERE)

    def test_qm_question_problem_works_on_a_fresh_import(self):
        # Catches: question_problem reaching for hooks/ modules that only pending_refusals puts on sys.path, so a
        # caller that imports report_guard and asks straight away fails with ImportError.
        records = [human("decide"), assistant_text(self.reply(self.QUESTION))]
        hook = {"hook_event_name": "Stop", "transcript_path": write_transcript(records, self.run_dir),
                "stop_hook_active": False, "cwd": self.repo}
        payload = json.dumps({"records": records, "text": self.reply(self.QUESTION), "hook": hook})
        env = dict(os.environ, CLAUDE_CONFIG_DIR=self.cfg, HOME=self.home)
        env.pop("CLAUDE_CODE_REMOTE_SESSION_ID", None)
        run = subprocess.run([sys.executable, "-c", self.FRESH_QUESTION_CODE], input=payload, capture_output=True,
                             text=True, timeout=15, cwd=self.run_dir, env=env)
        self.assertEqual(run.returncode, 0, "question_problem raised on a fresh import: %s" % run.stderr[-400:])
        refusal, _note = json.loads(run.stdout)
        self.assertIn("Pick guard", refusal)

    # Lane turn.

    def test_ln_green_send_to_parent_in_the_turn_passes(self):
        # Catches: a lane's question sent to its parent in its turn not read as sent, in any of the three forms.
        # The human-first shape pins the send after a human message. A peers-only lane is skipped before it.
        # The box shape pins a lane's box pick sent to the parent: the consult rule reads that send as the relay.
        shapes = (("peers only", [peer_msg("pick?")]), ("human first", [human("decide"), peer_msg("pick?")]),
                  ("box in the turn", [peer_msg("pick?"), *self.box()]))
        forms = (("@parent", self.send(session_id="@parent")), ("parent id", self.send(session_id=self.PARENT)),
                 ("to parent", self.send(to="parent")))
        for shape, incoming in shapes:
            for label, send in forms:
                with self.subTest(shape=shape, form=label):
                    self.assertIsNone(self.lane(*incoming, *send, assistant_text(self.reply(self.PICK))))

    def test_ln_red_promise_or_page_link_alone_blocks(self):
        # Catches: a lane's promise or page link passing; a lane's chat never reaches the owner.
        for body in (self.PROMISE, self.LINKED):
            with self.subTest(body=body[0]):
                out = self.lane(peer_msg("pick?"), assistant_text(self.reply(body)))
                self.assert_blocked(out, "Lane pick guard", "its parent")

    def test_ln_red_off_a_lane_branch_no_tag_or_parent_makes_a_lane(self):
        # Catches: a session read as a lane from its record. Off a lane/ branch an unsent pick is refused with the
        # ordinary text, whatever tag and parent the record carries. A send to the parent the record names still
        # counts, on any branch and by either name: a started session asks its parent (rule questions-go-to-owner).
        def state(name, branch=None, head=None, git=True):
            repo = self.make_repo(name)
            if not git:
                os.rmdir(os.path.join(repo, ".git"))
                return repo
            checkout_on(repo, branch or LANE_BRANCH)
            if head is not None:
                with open(os.path.join(repo, ".git", "HEAD"), "w", encoding="utf-8", newline="\n") as handle:
                    handle.write(head + "\n")
            return repo

        tagged, bare = self.lane_record(tags=("cs-build:lane",)), self.lane_record()
        # With no checkout there is no page, so the consult rule is the judge there.
        for label, repo, judge in (("main", state("on-main", "main"), "Pick guard"),
                                   ("lanes/ near miss", state("near", "lanes/x"), "Pick guard"),
                                   ("detached HEAD", state("detached", head="1" * 40), "Pick guard"),
                                   ("no checkout", state("plain", git=False), "consult-before-ask"),
                                   ("failed branch read", state("broken", head="garbage"), "Pick guard")):
            for kind, record in (("old lane tag", tagged), ("no tags", bare)):
                with self.subTest(checkout=label, record=kind, turn="unsent"):
                    out = self.stop([*record, peer_msg("pick?"), assistant_text(self.reply(self.PICK))],
                                    env_id=self.LANE_ENV, repo=repo)
                    self.assertNotIn("Lane pick guard", (out or {}).get("reason", ""), "read as a lane off a lane branch")
                    self.assert_blocked(out, judge)
                for target in (self.PARENT, "@parent"):
                    with self.subTest(checkout=label, record=kind, turn="sent to " + target):
                        self.assertIsNone(self.stop([*record, peer_msg("pick?"), *self.send(session_id=target),
                                                     assistant_text(self.reply(self.PICK))],
                                                    env_id=self.LANE_ENV, repo=repo), "the send to the parent did not count")

    def test_ln_red_consultant_tag_does_not_unmake_a_lane(self):
        # Catches: the consultant tag still read, so a consultant tag unmakes a lane that its branch makes.
        record = self.lane_record(tags=("cs-build:consultant",))
        out = self.stop([*record, peer_msg("pick?"), assistant_text(self.reply(self.PROMISE))], env_id=self.LANE_ENV,
                        repo=self.lane_repo())
        self.assert_blocked(out, "Lane pick guard", "its parent")

    def test_ln_red_box_or_items_write_blocks(self):
        # Catches: a lane's box or items write read as its send. Neither passes a lane.
        for label, act in (("box", self.box()), ("items", self.items_write("set"))):
            with self.subTest(act=label):
                out = self.lane(peer_msg("pick?"), *act, assistant_text(self.reply(self.PICK)))
                self.assert_blocked(out, "Lane pick guard")

    def test_ln_green_send_to_writer_passes(self):
        # Catches: a lane's send to the writer id not read as its send, in either field and either shape.
        shapes = (("peers only", [peer_msg("pick?")]), ("human first", [human("decide"), peer_msg("pick?")]))
        forms = (("session_id", self.send(session_id=self.WRITER)), ("to", self.send(to=self.WRITER)))
        for shape, incoming in shapes:
            for label, send in forms:
                with self.subTest(shape=shape, field=label):
                    out = self.lane(*self.writer_read(self.WRITER), *incoming, *send,
                                    assistant_text(self.reply(self.PICK)))
                    self.assertIsNone(out)

    def test_ln_red_send_to_another_session_blocks(self):
        # Catches: a lane's send to a session that is neither its parent nor the writer.
        out = self.lane(peer_msg("pick?"), *self.send(session_id="session_other9"),
                        assistant_text(self.reply(self.PICK)))
        self.assert_blocked(out, "Lane pick guard", "its parent")

    def test_ln_red_send_in_an_earlier_turn_blocks(self):
        # Catches: a send before the lane's last incoming message passing as this turn's send.
        out = self.lane(peer_msg("first"), *self.send(session_id="@parent"), peer_msg("second"),
                        assistant_text(self.reply(self.PICK)))
        self.assert_blocked(out, "Lane pick guard")

    def test_ln_green_ack_from_the_parent_after_a_send_keeps_the_turn(self):
        # Catches: the parent's ack of a lane's send starting a new turn, which hides the send and blocks the question.
        # The ack is a peer message from the session the send went to.
        ack = peer_msg("got it", from_session=self.PARENT)
        forms = (("@parent", self.send(session_id="@parent")), ("parent id", self.send(session_id=self.PARENT)),
                 ("to parent", self.send(to="parent")))
        for label, send in forms:
            with self.subTest(form=label):
                self.assertIsNone(self.lane(*send, ack, assistant_text(self.reply(["Close q_max #969?"]))))

    def test_ln_red_peer_from_the_parent_with_no_send_starts_a_turn(self):
        # Catches: an ack taken by its sender alone. With no send in the turn the peer message is new work,
        # and the reply that follows it blocks.
        self.assert_blocked(self.lane(peer_msg("pick?", from_session=self.PARENT),
                                      assistant_text(self.reply(["Close q_max #969?"]))), "Lane pick guard")

    def test_ln_landed_turn_follows_the_lane_rule(self):
        commit = self.call("Bash", {"command": "git commit -m x"})
        self.assert_blocked(self.lane(peer_msg("pick?"), *commit, assistant_text(self.reply(self.PICK))),
                            "Lane pick guard")
        self.assertIsNone(self.lane(peer_msg("pick?"), *commit, *self.send(session_id="@parent"),
                                    assistant_text(self.reply(self.PICK))))

    def test_ln_red_parent_is_read_from_the_newest_record_with_no_tags(self):
        # Catches: the parent kept from an older tagged record after a newer record with no tags names another.
        records = [*self.lane_record(tags=("cs-build:lane",), parent="session_parent0"), *self.lane_record(),
                   peer_msg("pick?")]
        for label, target, passes in (("newest parent", self.PARENT, True), ("older parent", "session_parent0", False)):
            with self.subTest(send=label):
                out = self.stop([*records, *self.send(session_id=target), assistant_text(self.reply(self.PICK))],
                                env_id=self.LANE_ENV, repo=self.lane_repo())
                if passes:
                    self.assertIsNone(out, "a send to the parent the newest record names was refused")
                else:
                    self.assert_blocked(out, "Lane pick guard", "its parent")

    def test_ln_red_lane_with_no_parent_is_judged_as_an_ordinary_session(self):
        # Catches: a lane with no parent told to send to a parent that does not exist. An owner-started cloud lane
        # asks the page writer, as an ordinary session does.
        repo = self.lane_repo()
        for label, record in (("no tags", self.lane_record(parent=None)),
                              ("old lane tag", self.lane_record(tags=("cs-build:lane",), parent=None))):
            with self.subTest(record=label):
                out = self.stop([*record, human("decide"), assistant_text(self.reply(self.PICK))],
                                env_id=self.LANE_ENV, repo=repo)
                self.assertNotIn("Lane pick guard", (out or {}).get("reason", ""), "told to send to a parent it lacks")
                self.assert_blocked(out, "Pick guard")
                self.assertIsNone(self.stop([*record, human("decide"), *self.writer_read(self.WRITER),
                                             *self.send(session_id=self.WRITER),
                                             assistant_text(self.reply(self.CHAT_PICK))],
                                            env_id=self.LANE_ENV, repo=repo), "the send to the page writer was refused")
                self.assert_blocked(self.stop([*record, human("decide"), *self.send(session_id="@parent"),
                                               assistant_text(self.reply(self.PICK))], env_id=self.LANE_ENV, repo=repo),
                                    "Pick guard")
                assert_on_the_page(self, self.stop([*record, human("decide"), *self.writer_read(self.WRITER),
                                                    *self.send(session_id=self.WRITER),
                                                    assistant_text(self.reply(self.PICK))],
                                                   env_id=self.LANE_ENV, repo=repo), OPTIONS_FORM)

    def test_cb_red_pick_sent_to_the_parent_of_a_record_with_no_tags_is_relayed(self):
        # Catches: the consult rule not knowing the parent's id when the record has no tags field. The checkout is on
        # no lane branch: the parent is an address wherever the session stands. The send elsewhere is the control.
        bare = self.make_repo("bare-relay", page=False)
        for label, target, judged in (("another session", "session_other9", True), ("the parent id", self.PARENT, False)):
            with self.subTest(send=label):
                out = self.stop([*self.lane_record(), human("decide"), *self.send(session_id=target),
                                 assistant_text(self.reply(self.PICK))], env_id=self.LANE_ENV, repo=bare)
                check = self.assertIn if judged else self.assertNotIn
                check("consult-before-ask", (out or {}).get("reason", ""), out)

    def test_ln_red_lane_with_no_page_still_blocks(self):
        # Catches: a lane failed open because its repo has no waiting page.
        bare = self.make_repo("bare", page=False)
        self.assert_blocked(self.lane(peer_msg("pick?"), assistant_text(self.reply(self.PICK)), repo=bare),
                            "Lane pick guard")
        turn = [*self.lane_record(), peer_msg("pick?"), *self.box(), assistant_text(self.reply(self.PICK))]
        self.assert_blocked(self.stop(turn, env_id=self.LANE_ENV, repo=bare), "Lane pick guard")
        # The same turn off a lane branch is no lane's: the box is its route in a repo with no page.
        off = self.stop(turn, env_id=self.LANE_ENV, repo=self.make_repo("bare-off", page=False))
        self.assertNotIn("Lane pick guard", (off or {}).get("reason", ""), "read as a lane off a lane branch")
        self.assertNotIn("Pick guard:", (off or {}).get("reason", ""), "the box did not pass off a lane branch")

    def test_ln_red_question_mark_sentence_blocks(self):
        # Catches: a lane's "?" sentence with no send read as no question (spec v2.1).
        self.assert_blocked(self.lane(peer_msg("pick?"), assistant_text(self.reply(self.QUESTION))),
                            "Lane pick guard")

    def test_ln_green_stop_hook_active_never_blocks(self):
        # Catches: a lane's rewrite blocked again for a question the first Stop already judged.
        out = self.stop([*self.lane_record(), peer_msg("pick?"), assistant_text(self.reply(self.PICK))],
                        env_id=self.LANE_ENV, repo=self.lane_repo(), stop_active=True)
        self.assertIsNone(out)


class InactiveToolUseIdsTests(SameTurnWriter, unittest.TestCase):
    """The unit read of which sends failed as session_inactive (lint/_transcript.py inactive_tool_use_ids). Each case
    builds records with the send helper and reads the set. No guard runs."""

    def send_id(self, records):
        return records[0]["message"]["content"][0]["id"]

    def test_failed_send_as_session_inactive_is_in_the_set_for_either_failure_shape(self):
        # Catches: a session_inactive send left out when its failure is an is_error flag or a local success false.
        for label, flag in (("is_error", {"is_error": True}), ("success false", {"tool_use_result": {"success": False}})):
            with self.subTest(failure=label):
                records = self.send(to=self.WRITER, result=self.INACTIVE % self.WRITER, **flag)
                self.assertEqual(TR.inactive_tool_use_ids(records), {self.send_id(records)},
                                 "a failed send that reads session_inactive is not in the set")

    def test_session_inactive_text_without_a_failure_flag_is_not_in_the_set(self):
        # Catches: the session_inactive text read as a failure when the record carries no failure flag.
        records = self.send(to=self.WRITER, result=self.INACTIVE % self.WRITER)
        self.assertEqual(TR.inactive_tool_use_ids(records), set(), "a send with no failure flag is in the set")

    def test_other_failure_text_is_not_in_the_set(self):
        # Catches: any failed send counted as session_inactive, whatever its text.
        records = self.send(to=self.WRITER, result="Rate limit exceeded", is_error=True)
        self.assertEqual(TR.inactive_tool_use_ids(records), set(), "a failure with other text is in the set")

    def test_no_records_give_an_empty_set(self):
        # Catches: a read of an empty transcript that fails, or names a send that never happened.
        self.assertEqual(TR.inactive_tool_use_ids([]), set(), "an empty transcript gave a non-empty set")


class ConfigReportTests(unittest.TestCase):
    """Decision 7: an allowed project config edit is still reported at turn end."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def hook_for(self, path, stop_hook_active=False):
        return {
            "hook_event_name": "Stop",
            "transcript_path": path,
            "cwd": self.tmp.name,
            "stop_hook_active": stop_hook_active,
        }

    def test_16_hook_edit_after_last_human_names_it(self):
        target = os.path.join(self.tmp.name, ".claude", "hooks", "x.py")
        records = [
            human("edit the project hook"),
            tool_use_msg("Edit", {"file_path": target}),
            tool_result_msg(),
            assistant_text("done"),
        ]
        path = write_transcript(records, self.tmp.name)
        run = run_config_report(self.hook_for(path))
        self.assertEqual(run.returncode, 0)
        out = json.loads(run.stdout)
        self.assertIn("systemMessage", out)
        self.assertIn(target.replace("\\", "/"), out["systemMessage"].replace("\\", "/"))
        self.assertIn("Name them in the report.", out["systemMessage"])

    def test_17_ordinary_source_edit_no_output(self):
        target = os.path.join(self.tmp.name, "src", "app.py")
        records = [
            human("edit the app"),
            tool_use_msg("Edit", {"file_path": target}),
            tool_result_msg(),
            assistant_text("done"),
        ]
        path = write_transcript(records, self.tmp.name)
        run = run_config_report(self.hook_for(path))
        self.assertEqual(run.returncode, 0)
        self.assertEqual(run.stdout.strip(), "")

    # THE UNREADABLE SUBJECT REPORT. The guard allows a discarding git call whose subject it
    # could not read, and logs one `noted`/`subject-unread` line. This hook is where a person
    # still sees it. The log holds LOCAL times and the transcript holds UTC times, so each test
    # builds both stamps for real rather than assuming one zone.
    def _turn(self, log_lines, human_offset_seconds=0):
        """Write a transcript whose last human message carries a UTC stamp, plus a guard.log
        holding `log_lines`, and return (transcript path, environment).
        """
        when = datetime.now(timezone.utc) - timedelta(seconds=human_offset_seconds)
        record = human("do the task")
        record["timestamp"] = when.isoformat().replace("+00:00", "Z")
        records = [record, tool_use_msg("Bash", {"command": "ls"}), tool_result_msg(),
                   assistant_text("done")]
        path = write_transcript(records, self.tmp.name)
        config = os.path.join(self.tmp.name, "cfg")
        os.makedirs(config, exist_ok=True)
        with open(os.path.join(config, "guard.log"), "w", encoding="utf-8") as handle:
            handle.write("".join(line + "\n" for line in log_lines))
        env = dict(os.environ)
        env["CLAUDE_CONFIG_DIR"] = config
        return path, env

    @staticmethod
    def _log_line(rule, decision, matched, age_seconds=0):
        stamp = (datetime.now() - timedelta(seconds=age_seconds)).isoformat(timespec="seconds")
        return "\t".join([stamp, "Bash", decision, rule, matched])

    def test_20_unread_subject_this_turn_is_named(self):
        path, env = self._turn([self._log_line("subject-unread", "noted",
                                               "git reset --hard HEAD")])
        run = run_config_report(self.hook_for(path), env=env)
        self.assertEqual(run.returncode, 0)
        out = json.loads(run.stdout)
        self.assertIn("could not read the subject", out["systemMessage"])
        self.assertIn("git reset --hard HEAD", out["systemMessage"])
        self.assertIn("Name them in the report.", out["systemMessage"])

    def test_21_unread_subject_from_an_older_turn_is_not_named(self):
        path, env = self._turn(
            [self._log_line("subject-unread", "noted", "git reset --hard HEAD",
                            age_seconds=600)],
            human_offset_seconds=60,
        )
        run = run_config_report(self.hook_for(path), env=env)
        self.assertEqual(run.returncode, 0)
        self.assertEqual(run.stdout.strip(), "")

    def test_22_a_refusal_line_is_not_an_unread_subject(self):
        path, env = self._turn([self._log_line("shared-tree", "deny",
                                               "git reset --hard HEAD")])
        run = run_config_report(self.hook_for(path), env=env)
        self.assertEqual(run.returncode, 0)
        self.assertEqual(run.stdout.strip(), "")

    def test_19_merge_into_main_after_last_human_names_it_by_pr_number(self):
        # The report guard checks this now: when
        # the reply's own report block does not already name the merge, it fires, by PR
        # number, never by the raw command line.
        rows = [
            # Catches: a merge the report does not name is not named by PR number.
            ("gh pr merge 7 --squash", "> **Done** shipped it", "#7"),
            # Catches: a merge with no report block is not named.
            ("gh pr merge 7 --squash", "done", "#7"),
        ]
        for command, text, number in rows:
            with self.subTest(command=command, text=text):
                records = [
                    human("merge it"),
                    tool_use_msg("Bash", {"command": command}),
                    tool_result_msg(),
                    assistant_text(text),
                ]
                path = write_transcript(records, self.tmp.name)
                run = run_config_report(self.hook_for(path))
                self.assertEqual(run.returncode, 0)
                out = json.loads(run.stdout)
                self.assertIn("Merges into main this turn: " + number + ".", out["systemMessage"])
                self.assertNotIn("--squash", out["systemMessage"])
                self.assertIn("Name them in the report.", out["systemMessage"])

    def test_19a_merge_named_in_the_report_stays_silent(self):
        records = [
            human("merge it"),
            tool_use_msg("Bash", {"command": "gh pr merge 75 --squash"}),
            tool_result_msg(),
            assistant_text("> **Done** BUILT, merged #75\n> **Next** none"),
        ]
        path = write_transcript(records, self.tmp.name)
        run = run_config_report(self.hook_for(path))
        self.assertEqual(run.returncode, 0)
        self.assertEqual(run.stdout.strip(), "")

    def test_19b_merge_omitted_from_the_report_still_fires(self):
        records = [
            human("merge it"),
            tool_use_msg("Bash", {"command": "gh pr merge 75 --squash"}),
            tool_result_msg(),
            assistant_text("> **Done** BUILT the fix\n> **Next** none"),
        ]
        path = write_transcript(records, self.tmp.name)
        run = run_config_report(self.hook_for(path))
        self.assertEqual(run.returncode, 0)
        out = json.loads(run.stdout)
        self.assertIn("Merges into main this turn: #75.", out["systemMessage"])

    def test_19c_chained_gh_pr_view_does_not_ride_along(self):
        records = [
            human("merge it"),
            tool_use_msg("Bash", {
                "command": "gh pr merge 75 --squash ; gh pr view 75 --json state,mergedAt",
            }),
            tool_result_msg(),
            assistant_text("no report yet"),
        ]
        path = write_transcript(records, self.tmp.name)
        run = run_config_report(self.hook_for(path))
        self.assertEqual(run.returncode, 0)
        out = json.loads(run.stdout)
        self.assertIn("Merges into main this turn: #75.", out["systemMessage"])
        self.assertNotIn("gh pr view", out["systemMessage"])
        self.assertNotIn("--json", out["systemMessage"])

    def test_19d_several_merges_in_one_turn_are_all_named(self):
        records = [
            human("merge both"),
            tool_use_msg("Bash", {"command": "gh pr merge 75 --squash"}),
            tool_result_msg(),
            tool_use_msg("Bash", {"command": "gh pr merge 76 --squash"}),
            tool_result_msg(),
            assistant_text("> **Done** merged #75\n> **Next** none"),
        ]
        path = write_transcript(records, self.tmp.name)
        run = run_config_report(self.hook_for(path))
        self.assertEqual(run.returncode, 0)
        out = json.loads(run.stdout)
        # #75 is already named in the report; #76 is not, so only #76 fires.
        self.assertIn("Merges into main this turn: #76.", out["systemMessage"])
        self.assertNotIn("#75", out["systemMessage"])

    def test_19e_unreadable_pr_number_falls_back(self):
        records = [
            human("merge it"),
            tool_use_msg("Bash", {"command": "gh pr merge --auto --squash"}),
            tool_result_msg(),
            assistant_text("no report yet"),
        ]
        path = write_transcript(records, self.tmp.name)
        run = run_config_report(self.hook_for(path))
        self.assertEqual(run.returncode, 0)
        out = json.loads(run.stdout)
        self.assertIn("Merges into main this turn: an unnumbered merge.", out["systemMessage"])

    def test_18_stop_hook_active_no_output(self):
        target = os.path.join(self.tmp.name, ".claude", "hooks", "x.py")
        records = [
            human("edit the project hook"),
            tool_use_msg("Edit", {"file_path": target}),
            tool_result_msg(),
            assistant_text("done"),
        ]
        path = write_transcript(records, self.tmp.name)
        run = run_config_report(self.hook_for(path, stop_hook_active=True))
        self.assertEqual(run.returncode, 0)
        self.assertEqual(run.stdout.strip(), "")


class RemovedBudgetKeysTests(unittest.TestCase):
    """load_config says so when a config still sets a removed budget key, and the key changes no result
    (plain-prose-lint: the lint never counts words)."""

    def load(self, data):
        import contextlib
        import io
        folder = tempfile.mkdtemp(dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, folder, True)
        with open(os.path.join(folder, ".ste.json"), "w", encoding="utf-8") as f:
            json.dump(data, f)
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            cfg = ste_lint.load_config(folder)
        return cfg, err.getvalue()

    def test_removed_budget_keys_print_a_notice_each(self):
        for key in ("max_words", "max_words_procedural", "max_words_descriptive"):
            with self.subTest(key=key):
                _cfg, err = self.load({key: 20})
                self.assertIn(key, err)
                self.assertIn("removed and ignored", err)

    def test_the_notice_does_not_name_max_words_as_the_live_budget(self):
        for key in ("max_words", "max_words_procedural", "max_words_descriptive"):
            with self.subTest(key=key):
                _cfg, err = self.load({key: 20})
                self.assertNotIn("The budget is max_words", err)

    def test_max_words_in_config_changes_no_finding(self):
        text = "This step is not unsafe. " + plain_words(10)
        cfg, _err = self.load({"max_words": 5})
        with_key = sorted(f.code for f in ste_lint.Linter(cfg).check_text("t.md", text))
        without = sorted(f.code for f in ste_lint.Linter(dict(ste_lint.DEFAULT_CONFIG)).check_text("t.md", text))
        self.assertIn("STE013", without, "the control sentence was not linted")
        self.assertEqual(with_key, without)

    def test_a_current_key_prints_no_notice(self):
        cfg, err = self.load({"mode": "descriptive"})
        self.assertEqual(cfg["mode"], "descriptive")
        self.assertEqual(err, "")


class SentenceSplitBoldTests(unittest.TestCase):
    """A sentence end inside bold or italic markers still splits (claude-settings patch)."""

    def lint(self, text):
        config = dict(ste_lint.DEFAULT_CONFIG)
        linter = ste_lint.Linter(config)
        return linter.check_text("t.md", text)

    def test_19_a_sentence_end_inside_bold_still_splits(self):
        parts = ste_lint.split_sentences("**First short sentence.** Second short sentence.", in_list=False)
        self.assertEqual(len(parts), 2, "the sentence end inside bold did not split")
        self.assertEqual(parts[1][1], "Second short sentence.")

    def test_20_a_plain_thirty_one_word_sentence_gives_no_ste001(self):
        # The control sentence shows the text was linted before no STE001 is read from it.
        codes = [f.code for f in self.lint(plain_words(31).rstrip() + " This step is not unsafe.\n")]
        self.assertIn("STE013", codes, "the control sentence was not linted")
        self.assertNotIn("STE001", codes)


class DoubleBacktickMaskTests(unittest.TestCase):
    """A two-backtick code span is one span (MASK_PATTERNS in lint/ste_lint.py).

    The probe is STE013, a double negative, which fires on "not unsafe" in prose and never inside code.
    Each case pairs a control, which shows the text is linted, with the masked case. The tests guard
    that a double-backtick span is masked as code, so its text is not linted and a backtick inside it
    does not hide the prose after it. They also guard that an unclosed double-backtick run is literal
    text: it opens no span, so the prose before a later code span is still linted, and that code span
    is still masked.
    """

    def codes(self, text):
        linter = ste_lint.Linter(dict(ste_lint.DEFAULT_CONFIG))
        return [f.code for f in linter.check_text("t.md", text)]

    def test_backtick_inside_double_backtick_span_does_not_hide_the_next_sentence(self):
        single = "Write the span as `a b` in the note. This step is not unsafe. Then `code` at the end.\n"
        self.assertIn("STE013", self.codes(single), "fixture sentence is not linted")
        double = "Write the span as ``a ` b`` in the note. This step is not unsafe. Then `code` at the end.\n"
        self.assertIn("STE013", self.codes(double),
                      "a backtick inside a double-backtick span hides the sentence after it")

    def test_double_backtick_span_content_is_not_linted(self):
        self.assertIn("STE013", self.codes("Run not unsafe now.\n"), "fixture sentence is not linted")
        self.assertNotIn("STE013", self.codes("Run ``not unsafe`` now.\n"),
                         "text inside a double-backtick span is linted as prose")

    def test_double_backtick_span_without_inner_backtick_is_not_linted(self):
        self.assertIn("STE013", self.codes("Set the flag not unsafe and then stop the pump now.\n"),
                      "fixture sentence is not linted")
        self.assertNotIn("STE013", self.codes("Set the flag ``a b not unsafe`` and then stop the pump now.\n"),
                         "a double-backtick span with no backtick inside is linted as prose")

    def test_unclosed_double_backtick_run_does_not_hide_prose_before_a_code_span(self):
        # The `` run has no closing run of two, so it is literal text and opens no span.
        self.assertIn("STE013", self.codes("Run status and not unsafe, then `file`.\n"),
                      "fixture sentence is not linted")
        self.assertIn("STE013", self.codes("Run ``status and not unsafe, then `file`.\n"),
                      "an unclosed double-backtick run hides the words before a later code span")

    def test_unclosed_double_backtick_run_does_not_lint_a_later_code_span_as_prose(self):
        # The run is literal, so the single-backtick span after it is valid and its words stay masked.
        self.assertIn("STE013", self.codes("Run status then not unsafe now.\n"), "fixture sentence is not linted")
        self.assertNotIn("STE013", self.codes("Run ``status then `not unsafe` now.\n"),
                         "an unclosed double-backtick run makes a later code span read as prose")

    def test_lone_backtick_before_a_double_span_does_not_hide_the_words_before_it(self):
        # The lone backtick is an unclosed run, so it is literal and opens no span. The `` span after
        # it is masked, and the words before it stay prose.
        self.assertIn("STE013", self.codes("Use not unsafe ``x`` now.\n"), "fixture sentence is not linted")
        self.assertIn("STE013", self.codes("Use ` then not unsafe ``x`` now.\n"),
                      "a lone backtick before a double-backtick span hides the words before it")

    def test_two_backtick_run_inside_a_three_backtick_run_does_not_close_the_span(self):
        # The ``` run is not a closing run of two, so the span runs on to the `` after the words and
        # the words stay inside it.
        self.assertIn("STE013", self.codes("Use not unsafe now.\n"), "fixture sentence is not linted")
        self.assertNotIn("STE013", self.codes("Use ``x ``` not unsafe `` now.\n"),
                         "a two-backtick run inside a three-backtick run closes the span early")

    def test_single_backtick_span_content_is_not_linted(self):
        self.assertIn("STE013", self.codes("Run not unsafe now.\n"), "fixture sentence is not linted")
        self.assertNotIn("STE013", self.codes("Run `not unsafe` now.\n"),
                         "text inside a single-backtick span is linted as prose")


class DecisionGlossCollapseTests(unittest.TestCase):
    """The gloss tool writes a citation's title after its id. The masker drops that title for every
    rule and for --stats (lint/ste_lint.py build_gloss_pattern), so a double negative in a title the
    tool wrote fires nothing once collapsed, and the title's words are not counted. A hermetic fixture
    folder stands in for a real `docs/decisions/`, so this needs no other repository.
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=RUN_FOLDER)  # test-temp-standard: this run's folder
        self.decisions_dir = os.path.join(self.tmp.name, "decisions")
        os.makedirs(self.decisions_dir)
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(ste_lint.set_gloss_pattern, None)

    def write_entry(self, filename, id_, title, body="Some prose.\n"):
        with open(os.path.join(self.decisions_dir, filename), "w", encoding="utf-8") as fh:
            fh.write(
                "---\nid: %s\nslug: %s\ntitle: %s\ndate: 2026-01-01\n---\n\n%s"
                % (id_, os.path.splitext(filename)[0], title, body))

    def lint(self, text, use_gloss):
        pattern = ste_lint.build_gloss_pattern(self.decisions_dir) if use_gloss else None
        ste_lint.set_gloss_pattern(pattern)
        linter = ste_lint.Linter(dict(ste_lint.DEFAULT_CONFIG))
        return linter.check_text("t.md", text)

    def stats_words(self, text, use_gloss):
        pattern = ste_lint.build_gloss_pattern(self.decisions_dir) if use_gloss else None
        ste_lint.set_gloss_pattern(pattern)
        return ste_lint.file_stats(text, dict(ste_lint.DEFAULT_CONFIG))["words"]

    def test_gloss_text_the_tool_wrote_is_not_linted_once_collapsed(self):
        self.write_entry("d-001.md", "D-001", "A title that is not unsafe")
        text = "The team agreed today about D-001, A title that is not unsafe, and it stays plain.\n"
        uncollapsed = [f.code for f in self.lint(text, use_gloss=False)]
        self.assertIn("STE013", uncollapsed, "fixture title is not linted without the gloss")
        collapsed = [f.code for f in self.lint(text, use_gloss=True)]
        self.assertNotIn("STE013", collapsed)

    def test_gloss_text_the_tool_wrote_is_not_counted_by_stats_once_collapsed(self):
        self.write_entry("d-001.md", "D-001", "The rule that holds for every site")
        text = "All sites follow D-001, The rule that holds for every site today.\n"
        self.assertEqual(self.stats_words(text, use_gloss=False), 12,
                         "fixture line is not 12 words without the gloss")
        self.assertEqual(self.stats_words(text, use_gloss=True), 5,
                         "gloss text the tool wrote is counted by --stats")

    def test_wrong_gloss_for_a_real_id_is_not_collapsed(self):
        self.write_entry("d-001.md", "D-001", "A title that is not unsafe")
        text = "The team agreed today about D-001, some text that is not unsafe, and it stays plain.\n"
        codes = [f.code for f in self.lint(text, use_gloss=True)]
        self.assertIn("STE013", codes)

    def test_reversed_entry_gloss_suffix_also_collapses(self):
        self.write_entry("d-001.md", "D-001", "A title that is not unsafe")
        self.write_entry("d-002.md", "D-002", "The newer rule is not unsafe", body="reverses: D-001\n")
        text = ("The team agreed that this sentence about D-001, A title that is not unsafe "
                "(reversed by D-002, The newer rule is not unsafe) still stays plain.\n")
        uncollapsed = [f.code for f in self.lint(text, use_gloss=False)]
        self.assertIn("STE013", uncollapsed, "fixture titles are not linted without the gloss")
        codes = [f.code for f in self.lint(text, use_gloss=True)]
        self.assertNotIn("STE013", codes)

    def test_heading_gloss_trigger_word_does_not_force_procedural_mode(self):
        # D-448's real title in q_max, "The operator tiers run themselves", carries
        # `run`, a `PROCEDURAL_HEADINGS` trigger word. The mode shows through STE015, a rule that
        # reads procedural text only. The body holds a
        # condition after its instruction: STE015 fires in procedural mode, never in descriptive.
        self.write_entry("d-001.md", "D-001", "The operator tiers run themselves")
        body = (
            "The server brings Postgres up on the machine own loopback interface, "
            "and restarts it when the health check fails here.\n")
        rows = [
            # Catches: a trigger word in the gloss forces procedural mode on a cited heading.
            "## A loopback server is the first target here (D-001, The operator "
            "tiers run themselves)\n\n" + body,
            # Catches: a cited heading with no gloss forces procedural mode.
            "## A loopback server is the first target, and Neon is the second (D-001)\n\n" + body,
            # Catches: a gloss with no trigger word forces procedural mode.
            "## A loopback server is the first target, and Neon is the second "
            "(D-001, The operator tiers manage themselves)\n\n" + body,
        ]
        for text in rows:
            with self.subTest(heading=text.split("\n")[0]):
                codes = [f.code for f in self.lint(text, use_gloss=True)]
                self.assertNotIn("STE015", codes)

    def test_authored_procedural_heading_still_selects_procedural_mode(self):
        # Check 5: the fix must not blind the heuristic to a real procedural heading.
        self.write_entry("d-001.md", "D-001", "The operator tiers run themselves")
        text = (
            "## Running the probes\n\n"
            "The server brings Postgres up on the machine own loopback interface, "
            "and restarts it when the health check fails here.\n")
        codes = [f.code for f in self.lint(text, use_gloss=True)]
        self.assertIn("STE015", codes)

    def test_heading_with_no_citation_is_unaffected(self):
        # Check 7: a heading naming no id behaves exactly as it did before this fix.
        self.write_entry("d-001.md", "D-001", "The operator tiers run themselves")
        text = (
            "## A loopback server is the first target here today\n\n"
            "The server brings Postgres up on the machine own loopback interface, "
            "and restarts it when the health check fails here.\n")
        with_dir = [f.code for f in self.lint(text, use_gloss=True)]
        without_feature = [f.code for f in self.lint(text, use_gloss=False)]
        self.assertEqual(with_dir, without_feature)

    def test_list_item_opening_with_a_citation_stays_descriptive(self):
        # The list-item path reads its first word through `IMPERATIVE_STARTERS`,
        # through `re.match(r"([A-Za-z]+)", body)`. An id such as "D-001" stops that
        # match at its own hyphen. The gloss's words are never reached. No fix was
        # needed here, and this proves it. The body holds a condition after its
        # instruction: STE015 fires in procedural mode only, so a wrong
        # classification would fail this test.
        self.write_entry("d-001.md", "D-001", "The operator tiers run themselves")
        text = (
            "- D-001, The operator tiers run themselves, so nothing else here "
            "needs a restart when the check fails today.\n")
        codes = [f.code for f in self.lint(text, use_gloss=True)]
        self.assertNotIn("STE015", codes)

    def test_pending_entry_has_no_id_to_collapse(self):
        self.write_entry("d-003.md", "pending", "Not stamped yet")
        pattern = ste_lint.build_gloss_pattern(self.decisions_dir)
        self.assertIsNone(pattern)

    def test_absent_decisions_dir_gives_no_pattern(self):
        pattern = ste_lint.build_gloss_pattern(os.path.join(self.tmp.name, "no-such-dir"))
        self.assertIsNone(pattern)


class PromotedRuleTests(unittest.TestCase):
    """Plain-prose lint (decisions/plain-prose-lint.md): a rule either blocks or does not exist,
    and six advisory codes are the one exception. Two rules block: STE011, STE013.
    Six are advisory: STE003, STE007, STE008, STE009, STE015, STE017 are
    warnings that the linter reports and no guard ever blocks on. Each case here proves a rule
    fires at its severity, the thing a table-row edit alone cannot prove. STE006 and STE018 are
    deleted, so they get their own no-finding cases instead, since a deleted rule has no
    severity left to assert.
    """

    def lint(self, text, mode=None):
        config = dict(ste_lint.DEFAULT_CONFIG)
        if mode:
            config["mode"] = mode
        linter = ste_lint.Linter(config)
        return linter.check_text("t.md", text)

    def assert_blocks(self, text, code, mode=None):
        findings = self.lint(text, mode=mode)
        hit = [f for f in findings if f.code == code]
        self.assertTrue(hit, "%s did not fire on %r" % (code, text))
        self.assertEqual(hit[0].severity, "error")

    def assert_advisory(self, text, code, mode=None):
        findings = self.lint(text, mode=mode)
        hit = [f for f in findings if f.code == code]
        self.assertTrue(hit, "%s did not fire on %r" % (code, text))
        self.assertEqual(hit[0].severity, "warning")

    def test_ste003_nominalization_is_advisory(self):
        self.assert_advisory(
            "The team performs a validation of the payload before it saves the record.\n",
            "STE003")

    def test_ste009_phrasal_verb_is_advisory(self):
        self.assert_advisory(
            "Do not set up the server unless you read the runbook first.\n",
            "STE009")

    def test_ste011_bloat_blocks(self):
        self.assert_blocks(
            "In order to fix the bug, read the log file first.\n",
            "STE011")

    def test_ste013_double_negative_blocks(self):
        self.assert_blocks(
            "The setting is not unavailable after the restart finishes.\n",
            "STE013")

    def test_ste015_condition_order_is_advisory(self):
        self.assert_advisory(
            "Restart the service if the health check fails.\n",
            "STE015", mode="procedural")

    def test_ste017_omitted_that_is_advisory(self):
        self.assert_advisory(
            "The linter ensures the file is valid before it runs.\n",
            "STE017")

    def test_ste007_latin_abbreviation_is_advisory(self):
        self.assert_advisory("Send the report via email.\n", "STE007")

    def test_ste008_contraction_is_advisory(self):
        self.assert_advisory("They'd finished the work.\n", "STE008")

    def test_gendered_pronoun_produces_no_finding(self):
        # STE018 is deleted outright, not merely downgraded. A gendered pronoun must raise
        # nothing at all.
        findings = self.lint("When a user signs in, he sees the dashboard.\n")
        self.assertEqual(findings, [])

    def test_semicolon_produces_no_finding(self):
        # STE006 is prose-only, with no mechanism.
        # A semicolon must raise nothing at all.
        findings = self.lint("This sentence uses a semicolon; and continues here.\n")
        self.assertEqual(findings, [])

    def test_semicolon_joined_pair_over_the_old_budget_gives_no_ste001(self):
        # split_sentences only splits at . ! ?, never at ;. A semicolon-joined 32-word pair is one
        # sentence, and the lint never counts words, so it gives no STE001.
        text = ("w1 w2 w3 w4 w5 w6 w7 w8 w9 w10 w11 w12 w13; "
                "w14 w15 w16 w17 w18 w19 w20 w21 w22 w23 w24 w25 w26 w27 w28 w29 w30 w31 w32. "
                "This step is not unsafe.\n")
        codes = [f.code for f in self.lint(text)]
        self.assertIn("STE013", codes, "the control sentence was not linted")
        self.assertNotIn("STE001", codes)

    def test_ste001_is_no_rule(self):
        self.assertNotIn("STE001", ste_lint.RULES, "STE001 is still a rule")

    def test_the_error_rules_are_exactly_ste011_and_ste013(self):
        errors = sorted(code for code, rule in ste_lint.RULES.items() if rule.severity == "error")
        self.assertEqual(errors, ["STE011", "STE013"])

    def test_errors_are_exactly_the_two_blocking_codes_and_warnings_the_six_advisory_ones(self):
        severities = {code: rule.severity for code, rule in ste_lint.RULES.items()}
        self.assertEqual({c for c, s in severities.items() if s == "error"}, set(ERROR_CODES))
        self.assertEqual({c for c, s in severities.items() if s == "warning"}, set(ADVISORY_CODES))
        self.assertEqual(set(severities), set(ERROR_CODES) | set(ADVISORY_CODES), "a rule has no ruling")


# rewrite-cite-predates-ruling (the rewrite-stamp check in report_guard.py, Stop, landed turns): a reply
# that says decision D was rewritten for a ruling blocks when D's record was last committed before that
# ruling, on any branch or on HEAD. Each case builds its own git repo. Every commit takes its
# date from GIT_COMMITTER_DATE, so the check reads real history. Each case states the result the check
# must give; a case that fails names a gap in the check, not in the fixture.
RULING = "2026-11-01 18:44 CST"
RULING_SENTENCE = "RECORDED: rewrote decision `ci-job-caps` in place, for the owner ruling of %s (PR #1001)" % RULING
D_LAST_COMMIT = "2026-10-28T22:30:00-05:00"  # late in the Central evening, so the UTC day is the next one
NOW = "2026-11-01T14:00:00-06:00"  # LOCAL_TIME_NOW: the hook's clock, on the ruling's own date


def done_reply(done):
    return "> **Done** %s\n> **Next** none" % done


def write_file(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


class DecisionRepo:
    """A git repo whose default branch is `main`. Records sit where the layout puts the decisions kind:
    docs/decisions in a rolled-out repo (its extras file says so), else the legacy decisions/ folder."""

    def __init__(self, folder, rolled_out=True):
        self.path = folder
        self.records = "docs/decisions" if rolled_out else "decisions"
        self._git("init", "-q", "-b", "main")
        self._git("config", "user.email", "t@example.com")
        self._git("config", "user.name", "t")
        if rolled_out:
            write_file(os.path.join(folder, ".claude", "layout-extras.json"),
                       json.dumps({"kinds": {}, "rolled-out": True}))
        self.touch("2026-10-01T10:00:00Z")

    def _git(self, *args, when=None):
        env = dict(os.environ)
        if when:
            env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = when
        subprocess.run(["git", "-C", self.path, *args], check=True, capture_output=True, text=True, env=env)

    def commit(self, when, *records):
        """One commit, dated `when`, that writes one file for each record id in `records`."""
        for rec in records:
            write_file(os.path.join(self.path, self.records, rec + ".md"),
                       "# %s\n\nRevision of %s.\n" % (rec, when))
        self._git("add", "-A")
        self._git("commit", "-q", "-m", "fixture " + when, when=when)

    def touch(self, when):
        """One commit, dated `when`, that moves the tip and touches no record."""
        write_file(os.path.join(self.path, "README.md"), "Revision of %s.\n" % when)
        self._git("add", "-A")
        self._git("commit", "-q", "-m", "fixture " + when, when=when)

    def branch(self, name):
        self._git("branch", name)

    def switch(self, name):
        self._git("switch", "-q", name)

    def remote_commit(self, name, when, *records):
        """One commit, dated `when`, that only the remote-tracking ref origin/<name> holds. HEAD and the
        local branches never reach it."""
        temp = "tmp-" + name
        self._git("switch", "-q", "-c", temp)
        self.commit(when, *records)
        self._git("update-ref", "refs/remotes/origin/" + name, "HEAD")
        self._git("switch", "-q", "main")
        self._git("branch", "-D", temp)


GIT_TRACE_LINE = "trace: built-in: git "


def git_process_count(trace_path):
    """How many git processes wrote to a GIT_TRACE file. Git writes one `built-in: git` line per process."""
    try:
        with open(trace_path, encoding="utf-8", errors="replace") as f:
            return sum(1 for line in f if GIT_TRACE_LINE in line)
    except FileNotFoundError:
        return 0


class RewriteStampTests(unittest.TestCase):
    """rewrite-cite-predates-ruling, in report_guard.py's Stop hook. The case numbers are the brief's."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(dir=_ISOLATION["dir"])
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def repo(self, rolled_out=True):
        return DecisionRepo(tempfile.mkdtemp(dir=self.tmp), rolled_out)

    def red_repo(self):
        """D's last commit is late in the Central evening, before the ruling. A commit after the ruling
        moves the tip, so the tip is never D's last commit."""
        repo = self.repo()
        repo.commit(D_LAST_COMMIT, "ci-job-caps")
        repo.touch("2026-11-02T09:00:00Z")
        return repo

    def run_stop(self, repo, reply, landed=True, human_at=None, env_extra=None):
        first = human("do the task")
        if human_at:
            first["timestamp"] = human_at
        records = [first]
        if landed:
            records += [tool_use_msg("Bash", {"command": "git commit -m x"}), tool_result_msg()]
        records.append(assistant_text(reply))
        path = write_transcript(records, tempfile.mkdtemp(dir=self.tmp))
        hook = {"hook_event_name": "Stop", "transcript_path": path, "stop_hook_active": False,
                "cwd": repo.path}
        env = dict(os.environ, LOCAL_TIME_NOW=NOW)
        env.update(env_extra or {})
        return run_guard(REPORT_GUARD, hook, env=env)

    def assertBlocks(self, run, *parts):
        """The guard blocks, and the block's reason names each of `parts`. Stdout is checked before
        it is parsed, so a missing block fails here and never as a JSON error."""
        self.assertTrue(run.stdout.strip(), "no rewrite-stamp block. stderr: " + run.stderr[-300:])
        out = json.loads(run.stdout)
        self.assertEqual(out.get("decision"), "block", out)
        for part in parts:
            self.assertIn(part, out.get("reason", ""))

    def assertPasses(self, run):
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stdout.strip(), "")

    def test_f119_replay_reconstructed_blocks(self):
        """Case 1. The reply uses the wording the PR body holds. The incident's own chat text is lost, so
        this is a reconstruction. The variants change only the rewrite wording and the text around the stamp."""
        repo = self.red_repo()
        variants = {
            "reconstructed": RULING_SENTENCE,
            "rewritten": "RECORDED: decision `ci-job-caps` rewritten for the owner ruling of 2026-11-01 18:44 CST (PR #1001)",
            "rewrites": "RECORDED: rewrites decision `ci-job-caps` for the owner ruling of 2026-11-01 18:44 CST (PR #1001)",
            "rewrite of": "RECORDED: a rewrite of decision `ci-job-caps`, for the owner ruling of 2026-11-01 18:44 CST (PR #1001)",
            # Catches: a lone quote, a `//` and a `#` in one sentence hide the rewrite or the id.
            "lone quote and URL": "RECORDED: rewrote decision `ci-job-caps` in place, for the owner's ruling of 2026-11-01 18:44 CST (PR #1001, https://github.com/swlshiv/claude-settings/pull/1001#issuecomment-2)",
        }
        for name, done in variants.items():
            with self.subTest(variant=name):
                run = self.run_stop(repo, done_reply(done))
                self.assertBlocks(run, "ci-job-caps", "2026-10-28", "18:44")
                self.assertNotIn("2026-10-29", run.stdout)  # the date is Central, not UTC

    def test_ruling_stamp_zone_is_read_as_central(self):
        """Case 1, zone. D's last commit is 14:00 CST on the ruling's own date, so it predates the 18:44 CST
        ruling. Read as UTC, the ruling falls before D and the check stays quiet."""
        repo = self.repo()
        repo.commit("2026-11-01T14:00:00-06:00", "ci-job-caps")
        repo.touch("2026-11-02T09:00:00Z")
        self.assertBlocks(self.run_stop(repo, done_reply(RULING_SENTENCE)), "ci-job-caps", "2026-11-01", "18:44")

    def test_decisions_folder_comes_from_layout(self):
        """Case 1, folder. The record sits where layout.path() puts the decisions kind: docs/decisions in a
        rolled-out repo, the legacy decisions/ folder in one that has not rolled out."""
        for rolled_out in (True, False):
            with self.subTest(rolled_out=rolled_out):
                repo = self.repo(rolled_out)
                repo.commit(D_LAST_COMMIT, "ci-job-caps")
                repo.touch("2026-11-02T09:00:00Z")
                self.assertBlocks(self.run_stop(repo, done_reply(RULING_SENTENCE)),
                                  "ci-job-caps", "2026-10-28", "18:44")

    def test_under_or_by_R_without_a_stamp_passes(self):
        """Case 3, flipped to green. With no stamp there is no ruling time. R's later commit is no fallback:
        a typo fix on R would make the check cry wolf. R is committed after D, as before."""
        repo = self.repo()
        repo.commit(D_LAST_COMMIT, "ci-job-caps")
        repo.commit("2026-10-30T16:00:00Z", "test-strategy-reset")
        repo.touch("2026-11-02T09:00:00Z")
        variants = {
            "under R": "RECORDED: decision `ci-job-caps` rewritten under test-strategy-reset (PR #1002)",
            "under decision R": "RECORDED: decision `ci-job-caps` rewritten under decision `test-strategy-reset` (PR #1002)",
            "by R": "RECORDED: decision `ci-job-caps` rewritten by test-strategy-reset (PR #1002)",
        }
        for name, done in variants.items():
            with self.subTest(variant=name):
                self.assertPasses(self.run_stop(repo, done_reply(done)))

    def test_r_and_d_in_one_commit_passes(self):
        """Case 3, green. D's last commit is R's own commit, so D does not predate the ruling."""
        repo = self.repo()
        repo.commit("2026-10-30T16:00:00Z", "ci-job-caps", "test-strategy-reset")
        repo.touch("2026-11-02T09:00:00Z")
        self.assertPasses(self.run_stop(repo, done_reply(
            "RECORDED: decision `ci-job-caps` rewritten under test-strategy-reset (PR #1002)")))

    def test_bare_clock_stamp_reads_on_the_turn_date(self):
        """The `HH:MM <zone>` form, read on the turn's local date. The turn's human record and LOCAL_TIME_NOW
        name the same Central day. A clock time later than the turn time reads as the day before. The record
        predates both readings, so the block holds either way."""
        repo = self.red_repo()
        reply = done_reply("RECORDED: rewrote decision `ci-job-caps` in place, for the owner ruling at 18:44 CST (PR #1001)")
        self.assertBlocks(self.run_stop(repo, reply, human_at="2026-11-01T20:00:00Z"),
                          "ci-job-caps", "2026-10-28", "18:44")

    def test_lane_commit_after_ruling_passes(self):
        """Case 2, green. HEAD is a lane whose own commit to D is after the ruling. Main's last commit
        to D predates the ruling, and the lane's commit is the reason the check stays quiet."""
        repo = self.red_repo()
        repo.branch("lane")
        repo.switch("lane")
        repo.commit("2026-11-02T12:00:00Z", "ci-job-caps")
        self.assertPasses(self.run_stop(repo, done_reply(RULING_SENTENCE)))

    def test_record_committed_after_ruling_on_main_passes_when_head_predates_it(self):
        """Case 4, green. The record's last commit on main is after the ruling. HEAD is a lane forked before
        that commit. A block needs the record's last commit, on any branch or on HEAD, to predate the ruling,
        so the check stays quiet on either HEAD."""
        repo = self.repo()
        repo.commit(D_LAST_COMMIT, "ci-job-caps")
        repo.branch("lane")
        repo.commit("2026-11-01T18:50:00-06:00", "ci-job-caps")
        repo.touch("2026-11-02T09:00:00Z")
        for head in ("main", "lane"):
            with self.subTest(head=head):
                repo.switch(head)
                self.assertPasses(self.run_stop(repo, done_reply(RULING_SENTENCE)))

    def test_sentence_without_a_rewrite_word_passes(self):
        """Case 4, green. The same record and ruling, with no rewrite word in the sentence."""
        repo = self.red_repo()
        self.assertPasses(self.run_stop(repo, done_reply(
            "RECORDED: decision `ci-job-caps` recorded for the owner ruling of 2026-11-01 18:44 CST (PR #1001)")))

    def test_unknown_ids_and_no_time_pass(self):
        """Case 4, green. An unknown D, an unknown R, and a rewrite that gives no time at all."""
        repo = self.red_repo()
        replies = {
            "unknown D": "RECORDED: rewrote decision `no-such-decision` in place, for the owner ruling of 2026-11-01 18:44 CST (PR #1001)",
            "unknown R": "RECORDED: decision `ci-job-caps` rewritten under no-such-decision (PR #1002)",
            "no time found": "RECORDED: rewrote decision `ci-job-caps` (PR #1001)",
        }
        for name, done in replies.items():
            with self.subTest(variant=name):
                self.assertPasses(self.run_stop(repo, done_reply(done)))

    def test_git_missing_passes(self):
        """Case 4, green. The red fixture, with no git on PATH. test_f119 runs the same fixture with git
        and blocks."""
        empty = tempfile.mkdtemp(dir=self.tmp)
        self.assertPasses(self.run_stop(self.red_repo(), done_reply(RULING_SENTENCE), env_extra={"PATH": empty}))

    def test_git_failing_passes(self):
        """Case 4, green. Git runs and fails: GIT_DIR names no repository."""
        no_repo = os.path.join(self.tmp, "no-such-git-dir")
        self.assertPasses(self.run_stop(self.red_repo(), done_reply(RULING_SENTENCE), env_extra={"GIT_DIR": no_repo}))

    def test_unlanded_turn_passes(self):
        """Case 5, green. The red fixture and the same reply, on a turn with no git write."""
        self.assertPasses(self.run_stop(self.red_repo(), done_reply(RULING_SENTENCE), landed=False))

    def test_bare_id_without_a_decision_word_blocks(self):
        """Red. The id is named bare, with no word "decision", and its record file exists."""
        run = self.run_stop(self.red_repo(), done_reply(
            "RECORDED: ci-job-caps was rewritten for the owner ruling of 2026-11-01 18:44 CST (PR #1001)"))
        self.assertBlocks(run, "ci-job-caps", "2026-10-28", "18:44")

    def test_only_the_stale_id_of_two_blocks(self):
        """Red. Two ids share one ruling. test-strategy-reset is committed after the ruling, so only
        ci-job-caps is stale, and the block may name only it."""
        repo = self.red_repo()
        repo.commit("2026-11-02T10:00:00-06:00", "test-strategy-reset")
        run = self.run_stop(repo, done_reply(
            "RECORDED: Decisions test-strategy-reset and ci-job-caps were rewritten for the owner ruling "
            "of 2026-11-01 18:44 CST (PR #1001)"))
        self.assertBlocks(run, "ci-job-caps", "2026-10-28", "18:44")
        self.assertNotIn("test-strategy-reset", run.stdout)

    def test_not_rewritten_yet_or_will_be_passes(self):
        """Green. The id is stale, but the sentence says it is not rewritten yet, was not rewritten, or
        will be rewritten. None of these says a rewrite has happened."""
        repo = self.red_repo()
        replies = {
            "is not rewritten yet": "OTHER: Decision ci-job-caps is not rewritten yet for the owner ruling of 2026-11-01 18:44 CST.",
            "was not rewritten": "OTHER: Decision ci-job-caps was not rewritten for the owner ruling of 2026-11-01 18:44 CST.",
            "will be rewritten": "OTHER: Decision ci-job-caps will be rewritten for the owner ruling of 2026-11-01 18:44 CST.",
        }
        for name, done in replies.items():
            with self.subTest(variant=name):
                self.assertPasses(self.run_stop(repo, done_reply(done)))

    def test_stamp_tied_to_the_ruling_wins_over_a_later_merge_stamp(self):
        """Green. The sentence holds two stamps. The one tied to "ruling" is the ruling time. The merge
        stamp is later than the record's commit, so reading it as the ruling time would block."""
        repo = self.repo()
        repo.commit("2026-11-02T08:50:00-06:00", "ci-job-caps")
        repo.touch("2026-11-02T12:00:00-06:00")
        self.assertPasses(self.run_stop(repo, done_reply(
            "RECORDED: decision ci-job-caps was rewritten in PR 1001 (merged 2026-11-02 09:00 CST) "
            "for the owner ruling of 2026-11-01 18:44 CST")))

    def test_reply_with_no_recorded_id_runs_no_git(self):
        """Cost. A rewrite word with no id that has a record runs no git process."""
        repo = self.red_repo()
        replies = {
            "no id": "RECORDED: rewrote a record in place for the owner ruling of 2026-11-01 18:44 CST (PR #1001)",
            "unknown id": "RECORDED: rewrote decision `no-such-decision` for the owner ruling of 2026-11-01 18:44 CST (PR #1001)",
        }
        for name, done in replies.items():
            with self.subTest(variant=name):
                trace = os.path.join(tempfile.mkdtemp(dir=self.tmp), "trace.txt")
                self.run_stop(repo, done_reply(done), env_extra={"GIT_TRACE": trace})
                self.assertEqual(git_process_count(trace), 0)

    def test_matching_reply_runs_at_most_one_git_process_per_cited_id(self):
        """Cost. A reply that cites ids with records runs at most one git process per cited id."""
        repo = self.red_repo()
        repo.commit("2026-11-02T10:00:00-06:00", "test-strategy-reset")
        replies = (
            ("one id", 1, "RECORDED: decision ci-job-caps was rewritten for the owner ruling of 2026-11-01 18:44 CST (PR #1001)"),
            ("two ids", 2, "RECORDED: Decisions test-strategy-reset and ci-job-caps were rewritten for the owner ruling "
                           "of 2026-11-01 18:44 CST (PR #1001)"),
        )
        for name, cited, done in replies:
            with self.subTest(variant=name):
                trace = os.path.join(tempfile.mkdtemp(dir=self.tmp), "trace.txt")
                self.run_stop(repo, done_reply(done), env_extra={"GIT_TRACE": trace})
                self.assertLessEqual(git_process_count(trace), cited)

    def test_trace_counter_sees_each_git_process(self):
        """The counter behind the cost cases. A zero count means the guard ran no git, not that the counter is
        blind: one plain git process must count as one."""
        repo = self.red_repo()
        trace = os.path.join(tempfile.mkdtemp(dir=self.tmp), "trace.txt")
        subprocess.run(["git", "-C", repo.path, "rev-parse", "HEAD"], check=True, capture_output=True,
                       env=dict(os.environ, GIT_TRACE=trace))
        self.assertEqual(git_process_count(trace), 1)

    def test_adjacent_stamp_wins_over_a_later_merge_stamp(self):
        """Green. The stamp next to "ruling" is the ruling time. A later stamp in the same sentence is not,
        and read as the ruling time it would make a fresh record look stale."""
        repo = self.repo()
        repo.commit("2026-11-01T19:00:00-06:00", "ci-job-caps")
        repo.touch("2026-11-02T12:00:00-06:00")
        self.assertPasses(self.run_stop(repo, done_reply(
            "OTHER: Rewrote `ci-job-caps` for the 2026-11-01 18:44 CST ruling, PR #1001 (merged 2026-11-02 08:00 CST).")))

    def test_queued_negated_or_future_rewrite_sentences_pass(self):
        """Green. A queued rewrite, a rewrite not needed, one that should or must happen, one that is needed,
        and one that is pending each say no rewrite has happened. None is blocked."""
        repo = self.red_repo()
        sentences = {
            "queued": "rewrite of `ci-job-caps` for the ruling at 2026-11-01 18:44 CST (lane queued).",
            "not needed": "no rewrite of `ci-job-caps` is needed for the ruling at 2026-11-01 18:44 CST.",
            "should be rewritten": "`ci-job-caps` should be rewritten for the ruling at 2026-11-01 18:44 CST.",
            "must be rewritten": "`ci-job-caps` must be rewritten for the ruling at 2026-11-01 18:44 CST.",
            "needs a rewrite": "needs a rewrite of `ci-job-caps` for the ruling at 2026-11-01 18:44 CST.",
            "pending": "the rewrite of `ci-job-caps` for the ruling at 2026-11-01 18:44 CST is pending.",
        }
        for name, sentence in sentences.items():
            with self.subTest(variant=name):
                self.assertPasses(self.run_stop(repo, "> **Done** OTHER: read the rulings.\n> **Next:** " + sentence))

    def test_only_the_id_next_to_the_rewrite_word_is_checked(self):
        """Green. other-rec is stale, but it follows "per" and is not the id next to the rewrite word, so the
        check reads ci-job-caps alone. ci-job-caps is fresh, so the reply passes."""
        repo = self.repo()
        repo.commit(D_LAST_COMMIT, "other-rec")
        repo.commit("2026-11-01T19:00:00-06:00", "ci-job-caps")
        repo.touch("2026-11-02T12:00:00-06:00")
        self.assertPasses(self.run_stop(repo, done_reply(
            "RECORDED: Rewrote `ci-job-caps` per `other-rec` for the ruling at 2026-11-01 18:44 CST (PR #1001)")))

    def test_clock_time_later_than_the_turn_means_the_day_before(self):
        """Green. The turn is 00:20 CST on the day after the ruling. A clock time later than the turn's clock
        names the day before, so "23:50 CST" is the earlier evening, and the record was rewritten after it."""
        repo = self.repo()
        repo.commit("2026-11-01T23:55:00-06:00", "ci-job-caps")
        repo.touch("2026-11-02T12:00:00-06:00")
        self.assertPasses(self.run_stop(
            repo, done_reply("RECORDED: rewrote decision `ci-job-caps` for the 23:50 CST ruling (PR #1001)"),
            human_at="2026-11-02T06:20:00Z", env_extra={"LOCAL_TIME_NOW": "2026-11-02T00:20:00-06:00"}))

    def test_rewrite_on_a_remote_branch_only_counts(self):
        """Green. The rewrite is on origin/lane-x only, after the ruling. main and HEAD hold only the stale
        commit. A rewrite pushed anywhere counts, so the record is not stale."""
        repo = self.repo()
        repo.commit(D_LAST_COMMIT, "ci-job-caps")
        repo.touch("2026-11-02T09:00:00Z")
        repo.remote_commit("lane-x", "2026-11-01T19:00:00-06:00", "ci-job-caps")
        replies = {
            "bare id": "OTHER: lane rewrote `ci-job-caps` for the 2026-11-01 18:44 CST ruling (PR draft).",
            "decision word": "OTHER: lane rewrote decision `ci-job-caps` for the 2026-11-01 18:44 CST ruling (PR draft).",
        }
        for name, done in replies.items():
            with self.subTest(variant=name):
                self.assertPasses(self.run_stop(repo, done_reply(done)))

    def test_f119_replay_still_blocks_when_no_branch_holds_a_later_commit(self):
        """Block expectation. Every local and remote branch holds only commits that predate the ruling, so the
        F119 replay still blocks. This passes on the current head as well."""
        repo = self.red_repo()
        repo.branch("lane")
        repo.remote_commit("lane-y", "2026-10-27T10:00:00-05:00", "other-rec")
        self.assertBlocks(self.run_stop(repo, done_reply(RULING_SENTENCE)), "ci-job-caps", "2026-10-28", "18:44")

    def test_same_id_in_three_sentences_runs_one_git_process(self):
        """Cost. The same id cited in three sentences of one reply runs one git process."""
        repo = self.red_repo()
        trace = os.path.join(tempfile.mkdtemp(dir=self.tmp), "trace.txt")
        self.run_stop(repo, done_reply(
            "RECORDED: Rewrote `ci-job-caps` for the 2026-11-01 18:44 CST ruling. "
            "Rewrote `ci-job-caps` for the 2026-11-01 18:44 CST ruling again. "
            "The rewrite of `ci-job-caps` for the 2026-11-01 18:44 CST ruling is on main (PR #1001)."),
            env_extra={"GIT_TRACE": trace})
        self.assertEqual(git_process_count(trace), 1)

    def test_ids_with_no_or_queued_before_a_hyphen_do_not_skip_the_sentence(self):
        """Green. "no" and "queued" are skip words in the check. Inside a hyphenated id they are part of the id,
        so the sentence is still checked, and a stale record still blocks."""
        repo = self.repo()
        repo.commit(D_LAST_COMMIT, "no-x", "queued-x")
        repo.touch("2026-11-02T12:00:00-06:00")
        replies = (
            ("no-x", "RECORDED: Rewrote `no-x` for the 2026-11-01 18:44 CST ruling (PR #1001)."),
            ("queued-x", "RECORDED: `queued-x` was rewritten for the ruling at 2026-11-01 18:44 CST (PR #1001)."),
        )
        for name, done in replies:
            with self.subTest(variant=name):
                self.assertBlocks(self.run_stop(repo, done_reply(done)), name, "2026-10-28", "18:44")


# These errors fail CI's STE lint on changed lines (plain-prose-lint). No sentence length is one.
ERROR_CODES = ("STE011", "STE013")
# These six are advisory: reported as warnings, never a failed run.
ADVISORY_CODES = ("STE003", "STE007", "STE008", "STE009", "STE015", "STE017")
# One input per advisory code. Each holds that code's finding and no error finding, and none is
# text a fixer rewrites, so a failing run comes from the severity alone.
ADVISORY_SAMPLES = {
    "STE003": "The team performs a validation of the payload before it saves the record.\n",
    "STE007": "Send the report via email.\n",
    "STE008": "They'd finished the work.\n",
    "STE009": "Do not set up the server unless you read the runbook first.\n",
    "STE015": "<!-- ste: procedural -->\n\nRestart the service if the health check fails.\n",
    "STE017": "The linter ensures the file is valid before it runs.\n",
}


def plain_words(n):
    """A sentence of exactly n words, one per `word`."""
    return " ".join(["word"] * n).capitalize() + ".\n"


# One input per kept error code: (file suffix, text).
KEPT_SAMPLES = {
    "STE011": (".md", "In conclusion, the plan works.\n"),
    "STE013": (".md", "This step is not unsafe.\n"),
}


def run_lint_cli(text, suffix=".md"):
    """ste_lint.py at its defaults on a file holding text: (exit code, parsed JSON). The file's folder
    is made in this run's folder (test-temp-standard)."""
    folder = tempfile.mkdtemp(dir=RUN_FOLDER)
    try:
        path = os.path.join(folder, "t" + suffix)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        run = subprocess.run([sys.executable, os.path.join(HERE, "ste_lint.py"), "--no-color",
                              "--format", "json", path], capture_output=True, text=True, timeout=15)
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    return run.returncode, json.loads(run.stdout)


class OneSentenceLengthTests(unittest.TestCase):
    """No sentence length limit: a sentence of any length gives no STE001, procedural or descriptive.
    The lint never counts words."""

    def lint(self, text, mode):
        config = dict(ste_lint.DEFAULT_CONFIG)
        config["mode"] = mode
        return ste_lint.Linter(config).check_text("t.md", text)

    def test_b01_no_sentence_length_gives_ste001_in_any_mode(self):
        for mode in ("descriptive", "procedural", "auto"):
            for n in (26, 31, 200):
                with self.subTest(mode=mode, words=n):
                    codes = [f.code for f in self.lint(plain_words(n).rstrip() + " This step is not unsafe.\n", mode)]
                    self.assertIn("STE013", codes, "the control sentence was not linted")
                    self.assertNotIn("STE001", codes)

    def test_b03_the_cli_passes_long_sentences_in_a_procedural_file_and_a_descriptive_file(self):
        # The advisory STE008 on the last line shows the file was linted. No STE001 may sit beside it.
        for label, head in (("descriptive", ""), ("procedural", "<!-- ste: procedural -->\n\n")):
            for n in (31, 200):
                with self.subTest(file=label, words=n):
                    rc, data = run_lint_cli(head + plain_words(n).rstrip() + " They'd finished the work.\n")
                    self.assertEqual([f["code"] for f in data["findings"]], ["STE008"])
                    self.assertEqual(rc, 0)

    # building-scanner-respects-strings: text a scanner can misread must not hide the prose after it.
    # Each trap is followed by a sentence the lint must read (STE013) and a control that is clean.
    TRAPS = [
        ("comment openers inside inline code",
         'Run `x = "/* a */"` then `y = "// b"` and `z = "# c"` before you read this. %s'),
        ("a lone double quote and a JSX-style apostrophe",
         'The 5" pipe and <p>Don\'t</p> stay in the line so please read on. %s'),
    ]

    def test_b07_scanner_traps_do_not_hide_the_sentence_after_them(self):
        for label, template in self.TRAPS:
            for sentence, flagged in (("This step is not unsafe.", True), ("This step is safe.", False)):
                with self.subTest(trap=label, sentence=sentence):
                    codes = [f.code for f in self.lint(template % sentence, "descriptive")]
                    self.assertEqual("STE013" in codes, flagged)

    def test_b08_a_fenced_multiline_template_literal_adds_no_finding(self):
        fence = ("```js\nconst s = `line one This step is not unsafe.\n"
                 "line two // keep /* keep */`;\n```\n\n")
        codes = [f.code for f in self.lint(fence + "This step is not unsafe.\n", "descriptive")]
        self.assertEqual(codes, ["STE013"])


class AdvisoryCodesTests(unittest.TestCase):
    """STE003, STE007, STE008, STE009, STE015 and STE017 are reported and never block: not the
    linter's exit code, not CI."""

    def test_a01_each_advisory_code_is_reported_as_a_warning_and_the_cli_exits_zero(self):
        for code, text in ADVISORY_SAMPLES.items():
            with self.subTest(code=code):
                rc, data = run_lint_cli(text)
                hits = [f for f in data["findings"] if f["code"] == code]
                self.assertTrue(hits, "%s is not reported: %r" % (code, data["findings"]))
                self.assertEqual({f["severity"] for f in hits}, {"warning"})
                self.assertEqual(data["summary"]["error"], 0, data["findings"])
                self.assertEqual(rc, 0)


    def test_a03_all_six_in_one_file_still_pass_the_cli(self):
        text = "\n".join(ADVISORY_SAMPLES.values())
        rc, data = run_lint_cli(text)
        self.assertEqual({f["code"] for f in data["findings"]} & set(ERROR_CODES), set())
        self.assertEqual(rc, 0)
        for code in ADVISORY_CODES:
            with self.subTest(code=code):
                self.assertIn(code, {f["code"] for f in data["findings"]})


    def test_a04_the_advisory_samples_are_what_they_say(self):
        # The samples above hold their code and no error code, so the cases are not vacuous.
        for code, text in ADVISORY_SAMPLES.items():
            with self.subTest(code=code):
                codes = [f.code for f in ste_lint.Linter(dict(ste_lint.DEFAULT_CONFIG)).check_text("t.md", text)]
                self.assertIn(code, codes)
                self.assertEqual(set(codes) & set(ERROR_CODES), set())


class KeptErrorCodesTests(unittest.TestCase):
    """STE011 and STE013 are errors."""

    def test_k01_each_kept_code_is_an_error_and_the_cli_exits_one(self):
        for code, (suffix, text) in KEPT_SAMPLES.items():
            with self.subTest(code=code):
                rc, data = run_lint_cli(text, suffix)
                hits = [f for f in data["findings"] if f["code"] == code]
                self.assertTrue(hits, "%s is not reported: %r" % (code, data["findings"]))
                self.assertEqual({f["severity"] for f in hits}, {"error"})
                self.assertEqual(rc, 1)


class RemovedUiCodesTests(unittest.TestCase):
    """No label-length cap (STE020) and no UI-escape check (STE021). The icon-and-label rule and
    design review carry label length. CI's STE lint carries the three kept codes."""

    def check(self, path, text):
        return [f.code for f in ste_lint.Linter(dict(ste_lint.DEFAULT_CONFIG)).check_ui(path, text)]

    def test_the_rules_table_has_neither_code(self):
        for code in ("STE020", "STE021"):
            with self.subTest(code=code):
                self.assertNotIn(code, ste_lint.RULES)

    def test_a_long_button_label_or_aria_label_is_clean(self):
        for text in ("const x = <button>Save the file right now</button>;\n",
                     "const x = <label>Your primary email address here</label>;\n",
                     'const x = <input aria-label="Close this dialog window now" />;\n'):
            with self.subTest(text=text):
                self.assertEqual(self.check("a.tsx", text), [])

    def test_an_escape_comment_with_no_reason_is_clean(self):
        for path, text in (("a.tsx", "const x = (\n  // ste-disable-next-line STE011\n  <p>Hello.</p>\n);\n"),
                           ("a.html", "<!-- ste-disable-next-line: brand name -->\n<p>Hello.</p>\n")):
            with self.subTest(path=path):
                self.assertEqual(self.check(path, text), [])

    def test_the_cli_exits_zero_on_a_long_button_label(self):
        rc, data = run_lint_cli("const x = <button>Save the file right now</button>;\n", ".tsx")
        self.assertEqual((rc, data["findings"]), (0, []))


class SourceProseLintTests(unittest.TestCase):
    """Fixtures for ste_lint.py's source-prose mode: `Linter.check_source` lints only
    the comments and docstrings of a .py or .sh file, never its code. The mode is off
    by default; nothing here touches `check_text` or the Markdown path.

    `check_source` picks its extractor from the `path` extension and never reads the
    disk, so these fixtures pass inline text under a plain file name.
    """

    def check(self, path, text):
        config = dict(ste_lint.DEFAULT_CONFIG)
        linter = ste_lint.Linter(config)
        return linter.check_source(path, text)

    def test_68_contraction_in_python_string_literal_not_reported(self):
        text = "CMD = \"can't fix this\"  # no problem on this line\n"
        findings = self.check("sample.py", text)
        self.assertNotIn("STE008", [f.code for f in findings])

    def test_69_contraction_in_python_comment_reported(self):
        text = "# this comment isn't clean and that trips the rule\n"
        findings = self.check("sample.py", text)
        self.assertIn("STE008", [f.code for f in findings])

    def test_71_long_code_line_not_reported(self):
        text = "x = " + " + ".join(["1"] * 40) + "  # ok\n"
        findings = self.check("sample.py", text)
        self.assertEqual([f.code for f in findings], [])

    def test_72_reported_line_numbers_match_source(self):
        # Catches: a reported line number points at the wrong source line.
        text = ("x = 1\n"
                "# a short first comment line\n"
                "# this comment line says this step is not unsafe\n")
        lines = {f.line for f in self.check("sample.py", text) if f.code == "STE013"}
        self.assertEqual(lines, {3}, "the double negative is not reported on its own source line")

    def test_78_a_sentence_split_across_comment_lines_is_one_sentence(self):
        # Catches: the consecutive-comment join is off, so a double negative split across two
        # comment lines is never read as one sentence and gives no STE013.
        one_line = "x = 1\n# This step is not unsafe.\n"
        self.assertIn(("STE013", 2), [(f.code, f.line) for f in self.check("sample.py", one_line)],
                      "the control comment was not linted")
        split = "x = 1\n# This step is not\n# unsafe.\n"
        self.assertIn(("STE013", 2), [(f.code, f.line) for f in self.check("sample.py", split)],
                      "the double negative split across two comment lines is not one sentence")

    def test_77_a_long_comment_sentence_gives_no_ste001(self):
        text = "\n".join("# " + w for w in ["word"] * 31) + "\n# This step is not unsafe.\n"
        codes = [f.code for f in self.check("sample.py", text)]
        self.assertIn("STE013", codes, "the control comment was not linted")
        self.assertNotIn("STE001", codes)

    def test_73_hash_inside_shell_quotes_is_not_a_comment(self):
        # No unquoted '#' exists on this line. A scanner that finds '#' without
        # tracking quote state would treat "b; c" as a comment body and report the
        # semicolon. The quote-aware scanner must find no comment at all here.
        text = 'VAR="a # b; c"\n'
        findings = self.check("sample.sh", text)
        self.assertEqual(findings, [])

    def test_74_contraction_in_shell_comment_reported(self):
        text = "# this comment isn't clean and that trips the rule\n"
        findings = self.check("sample.sh", text)
        self.assertIn("STE008", [f.code for f in findings])

    def test_75_unknown_extension_falls_back_to_check_text(self):
        text = "This sentence isn't clean and that trips the rule.\n"
        findings = self.check("notes.md", text)
        self.assertIn("STE008", [f.code for f in findings])

    def test_76_docstring_contraction_reported_at_its_own_line(self):
        text = (
            "def f():\n"
            '    """Summary line.\n'
            "\n"
            "    This body line isn't clean and should be reported here.\n"
            '    """\n'
            "    return 1\n"
        )
        findings = self.check("sample.py", text)
        matches = [f for f in findings if f.code == "STE008"]
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0].line, 4)


class ValeBloatPairTests(unittest.TestCase):
    """STE011 pairs copied from the Vale style packs (decisions/fewest-words-mandate.md)."""

    def codes(self, text):
        return [f.code for f in ste_lint.Linter(dict(ste_lint.DEFAULT_CONFIG)).check_text("t.md", text)]

    def test_80_acronym_pair_is_case_sensitive(self):
        rows = [
            # Catches: an upper-case PIN pair is not blocked.
            ("Type the PIN number again.\n", True),
            # Catches: a lower-case pin pair is a false alarm.
            ("Read the pin number on the board.\n", False),
            # Catches: the bloat pair "in addition to" is a false alarm.
            ("It reads the log in addition to the file.\n", False),
        ]
        for text, present in rows:
            with self.subTest(text=text):
                if present:
                    self.assertIn("STE011", self.codes(text))
                else:
                    self.assertNotIn("STE011", self.codes(text))


class UICopyLintTests(unittest.TestCase):
    """Front-end copy: ste_lint reads only the text a user sees in .tsx, .jsx, .html and
    .vue files. A button, label or aria-label has no word cap."""

    def check(self, path, text):
        return ste_lint.Linter(dict(ste_lint.DEFAULT_CONFIG)).check_ui(path, text)

    def codes(self, path, text):
        return [f.code for f in self.check(path, text)]

    def at(self, path, text):
        return [(f.code, f.line) for f in self.check(path, text)]

    def test_87_class_name_with_long_text_passes(self):
        text = ('const x = <div className="in order to make the layout wide and prior to the '
                'grid move it">Hi</div>;\n')
        self.assertEqual(self.codes("a.tsx", text), [])

    def test_88_bloat_in_jsx_text_blocks(self):
        findings = self.check("a.tsx", "const x = (\n  <p>In order to save, press the key.</p>\n);\n")
        hit = [f for f in findings if f.code == "STE011"]
        self.assertTrue(hit)
        self.assertEqual((hit[0].line, hit[0].col), (2, 6))
        for path, text, line in (
                ("a.swift", '// In order to draw.\nText("In order to save, press it.")\n', 2),
                ("a.astro", '---\nconst a = "in order to";\n---\n<p>In order to save, press it.</p>\n', 4),
                ("a.strings", '/* In order to draw. */\n"in order to key" = "Save";\n"k" = "In order to go.";\n', 3),
                ("format.swift", 'Text(String(format: "In order to see %d items\u2026", n))\n', 1),
                ("case.swift", 'switch kind {\ncase .format: "In order to save, press it."\n}\n', 2)):
            with self.subTest(path):
                self.assertEqual(self.at(path, text), [("STE011", line)])
        catalog = ('{"sourceLanguage": "en", "strings": {"greet": {"comment": "Shown prior to sign in.",\n'
                   ' "localizations": {"en": {"stringUnit": {"state": "translated",\n'
                   ' "value": "In order to go."}}}}}}\n')
        with self.subTest("a.xcstrings"):
            self.assertEqual(self.codes("a.xcstrings", catalog), ["STE011"])

    def test_89_bloat_in_js_string_passes(self):
        text = ('// in order to load it\nconst msg = "in order to save";\n'
                "const re = /in order to/;\nconst t = `in order to ${a}`;\n")
        self.assertEqual(self.codes("a.tsx", text), [])
        # Each Swift text holds one thing that is not screen text, then a screen string as the control.
        control = 'Text("In order to go.")\n'
        for name, line in (("line comment", '// say "in order to save"'),
                           ("block comment", '/* say "in order to save" */'),
                           ("print", 'print("In order to save.")'),
                           ("NSLog", 'NSLog("In order to save.")'),
                           ("os_log", 'os_log("In order to save.")'),
                           ("fatalError", 'fatalError("In order to save.")'),
                           ("Logger().error", 'Logger().error("In order to save.")'),
                           ("Log.error", 'Log.error("In order to save.")'),
                           ("Logger with a nested call in its arguments",
                            'Logger(subsystem: "x", category: String(describing: Self.self)).error("In order to save.")'),
                           ("assertionFailure", 'assertionFailure("In order to save.")'),
                           ("translator comment", 'NSLocalizedString("Save", comment: "Shown in order to save")'),
                           ("placeholder", 'Text("In order \\(x) to save.")')):
            with self.subTest(name):
                self.assertEqual(self.at("a.swift", line + "\n" + control), [("STE011", 2)])

    def test_swift_string_forms_are_read_whole(self):
        # The bad phrase on the last line shows that the form before it did not swallow the rest of the file.
        after = 'Text("In order to go.")\n'
        for name, text, lines in (
                ("line comment opener in a string", 'let a = "Open http://x in order to go." // prior to\n', [1, 2]),
                ("block comment opener in a string", 'let a = "Type /* in order to go."\n', [1, 2]),
                ("raw string", 'let a = #"Say "hi" in order to go."#\n', [1, 2]),
                ("multi-line string", 'let a = """\n  Say "hi" now.\n  In order to go.\n  """\n', [3, 5]),
                ("lone quote in a comment", '// a 5" screen, in order to fit\n', [2]),
                ("string inside an interpolation", 'Text("Saved \\(name("in order to go")) now")\n', [1, 2])):
            with self.subTest(name):
                self.assertEqual(self.at("a.swift", text + after), [("STE011", line) for line in lines])
        with self.subTest("comment opener in a regex literal"):
            try:
                found = self.at("a.swift", "let slash = /\\/*/\n" + after)
            except ValueError:
                pass  # the file is reported unread
            else:
                self.assertEqual(found, [("STE011", 2)])

    def test_astro_braces_and_strings_files_read_openers_and_quotes_as_text(self):
        # The control line holds the one finding. Code or a comment read as text, or text read as a comment, changes the list.
        control = "<p>In order to go.</p>\n"
        for name, text, line in (
                ("comment openers in strings in braces", '<a>{"// x" + "/* y"}</a>\n', 2),
                ("closing brace in a string in braces", '<a>{"}" + "in order to"}</a>\n', 2),
                ("lone quote in text in braces", "<a>{ok && <b>Don't stop</b>}</a>\n", 2),
                ("lone quote in a comment in braces", "<a>{x /* don't } in order to */}</a>\n", 2),
                ("multi-line template literal in braces", '<a>{`one }\nin order to\n// two /* ${"}"} `}</a>\n', 4)):
            with self.subTest(name):
                self.assertEqual(self.at("a.astro", text + control), [("STE011", line)])
        control = '"k" = "In order to go.";\n'
        for name, text, lines in (
                ("comment openers in a value", '"a" = "In order to type // or /* here.";\n', [1, 2]),
                ("lone quote in a comment", '// a 5" screen\n/* don\'t */\n', [3]),
                ("multi-line value", '"a" = "One\n// two\n/* three";\n', [4])):
            with self.subTest(name):
                self.assertEqual(self.at("a.strings", text + control), [("STE011", line) for line in lines])

    def test_astro_front_matter_template_literal_holding_a_rule_line_is_code(self):
        text = "---\nconst a = `\n---\nin order to go\n`;\n---\n<p>In order to go.</p>\n"
        self.assertEqual(self.at("a.astro", text), [("STE011", 7)])
        # A regex literal opens no comment and no template literal, so the front matter still closes at its --- line.
        for name, code in (("comment opener in a regex literal", r"const a = /\/*$/;"),
                           ("backtick in a regex literal", "const a = /`/g;")):
            with self.subTest(name):
                try:
                    found = self.at("a.astro", "---\n%s\n---\n<p>In order to go.</p>\n" % code)
                except ValueError as error:  # ste-lint exits 2 on this
                    self.fail("the file is reported unread: %s" % error)
                self.assertEqual(found, [("STE011", 4)])

    def test_astro_markup_inside_braces_reads_comment_openers_as_text(self):
        # `/*` and `//` in the text of markup open no comment. A real comment in code stays skipped.
        for name, braces in (("block opener in markup text", "{a && <code>src/*</code>}"),
                             ("line opener in markup text", "{a && <b>Use // now</b>}"),
                             ("real comment in code", "{/* in order to } */ a}")):
            with self.subTest(name):
                try:
                    found = self.at("a.astro", braces + "\n<p>In order to go.</p>\n")
                except ValueError as error:
                    self.fail("the file is reported unread: %s" % error)
                self.assertEqual(found, [("STE011", 2)])

    def test_90_generic_and_comparison_are_not_jsx(self):
        text = ("function f<T>(a: Array<T>) { return a.length < 3 && b > 1; }\n"
                "const g = <T,>(x: T) => x;\n"
                "const y = <p>In order to go.</p>;\n")
        self.assertEqual(self.codes("a.tsx", text), ["STE011"])

    def test_91_vue_template_is_read(self):
        text = ("<template>\n  <div :title=\"dynamicTitle\">\n"
                "    <p>In order to go, press {{ key }}.</p>\n"
                "    <button>Delete all of the files</button>\n  </div>\n</template>\n"
                "<script setup>\nconst s = \"in order to\";\n</script>\n")
        findings = self.check("a.vue", text)
        self.assertEqual(sorted((f.code, f.line) for f in findings), [("STE011", 3)])

    def test_92_html_file_is_read(self):
        text = ('<html><head><script>var a = "in order to";</script></head><body>\n'
                '<h1 class="prior-to">Welcome</h1>\n'
                '<img src="x.png" alt="A picture taken prior to the launch">\n'
                "<code>in order to</code>\n</body></html>\n")
        findings = self.check("a.html", text)
        self.assertEqual([(f.code, f.line, f.col) for f in findings], [("STE011", 3, 39)])

    def test_93_contraction_is_skipped_for_ui(self):
        self.assertEqual(self.codes("a.tsx", "const x = <p>You can't undo it.</p>;\n"), [])
        # "not un..." and phrasal verbs are normal on a screen. Another double negative still blocks.
        for copy in ("Could not unlock the thread.", "This does not unlock the door.",
                     "This name is not unique.", "Turn on alerts."):
            for path, text in (("a.tsx", "const x = <p>%s</p>;\n" % copy), ("a.swift", 'Text("%s")\n' % copy)):
                with self.subTest(path=path, copy=copy):
                    self.assertEqual(self.codes(path, text), [])
        self.assertEqual(self.codes("a.swift", 'Text("Do not fail to save.")\n'), ["STE013"])
        markdown = ste_lint.Linter(dict(ste_lint.DEFAULT_CONFIG)).check_text("t.md", "This step is not unsafe.\n")
        self.assertIn("STE013", [f.code for f in markdown])

    def test_94_disable_comment_is_honored(self):
        text = ("const x = (\n  // ste-disable-next-line STE011: quoted label\n"
                "  <p>In order to save.</p>\n);\n")
        self.assertEqual(self.codes("a.tsx", text), [])

    def test_95_cli_reads_ui_file_as_ui(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "a.tsx")
            with open(path, "w", encoding="utf-8") as f:
                f.write('const msg = "in order to save";\n')
            run = subprocess.run([sys.executable, os.path.join(HERE, "ste_lint.py"),
                                  "--no-color", path], capture_output=True, text=True, timeout=15)
        self.assertEqual(run.returncode, 0, run.stdout)


class UICopyRoundTwoTests(unittest.TestCase):
    """Front-end copy lint: the adverb pairs, code tags, the Vue template scope and parenthesis copy."""

    def check(self, path, text):
        return [f.code for f in ste_lint.Linter(dict(ste_lint.DEFAULT_CONFIG)).check_ui(path, text)]

    def md(self, text):
        return [f.code for f in ste_lint.Linter(dict(ste_lint.DEFAULT_CONFIG)).check_text("t.md", text)]


    # R1 -------------------------------------------------------------------------


    # R2 -------------------------------------------------------------------------


    # Finding 1 and item 10 -------------------------------------------------------

    def test_109_adverb_and_ui_pairs_are_gone(self):
        for text in ("Completely separate the two cables.\n",
                     "The job did not successfully complete.\n",
                     "The cause is readily apparent from the log.\n",
                     "Put the parts in some cases on the shelf.\n",
                     "In most cases the rack holds two units.\n",
                     "Place an order for the parts.\n",
                     "Take action on the alert.\n"):
            self.assertNotIn("STE011", self.md(text), text)

    # Finding 3 ------------------------------------------------------------------

    def test_110_jsx_code_tags_are_skipped(self):
        text = ("const x = (<div>\n<code>in order to</code>\n<pre>prior to</pre>\n"
                "<kbd>in order to</kbd>\n<samp>prior to</samp>\n<p>Go now.</p>\n</div>);\n")
        self.assertEqual(self.check("a.tsx", text), [])

    # Finding 5 ------------------------------------------------------------------

    def test_112_vue_reads_only_the_template(self):
        text = ('<template><p>Hi</p></template>\n<i18n>\n{"en": {"a": "In order to go prior to it"}}\n'
                "</i18n>\n")
        self.assertEqual(self.check("a.vue", text), [])

    # Finding 8 ------------------------------------------------------------------


    # Finding 9 ------------------------------------------------------------------

    def test_120_paren_copy_is_read(self):
        self.assertEqual(self.check("a.tsx", "const x = <small>(optional) Click on the link in order "
                                             "to go.</small>;\n"), ["STE011", "STE011"])
        self.assertEqual(self.check("a.tsx", "const x = <button>(1) Save it prior to "
                                             "launch</button>;\n"), ["STE011"])

    def test_114_many_generics_lint_in_linear_time(self):
        def build(generics):
            lines = []
            for i in range(generics):
                lines.append("const f%d = <T extends X>(a: T): T => a;" % i)
                lines.extend(["const v%d_%d = %d;" % (i, j, j) for j in range(7)])
            lines.append("const y = <p>In order to go.</p>;")
            return "\n".join(lines) + "\n"

        def check_counted(text):
            # Steps are the line events the trace sees in lint/ste_lint.py while the check runs. No clock is
            # read, so machine load cannot move the count.
            linter_file = ste_lint._jsx_copy.__code__.co_filename
            steps = [0]

            def count_line(frame, event, arg):
                if event == "line":
                    steps[0] += 1
                return count_line

            def trace_call(frame, event, arg):
                return count_line if frame.f_code.co_filename == linter_file else None

            previous = sys.gettrace()
            sys.settrace(trace_call)
            try:
                codes = self.check("a.tsx", text)
            finally:
                sys.settrace(previous)
            return codes, steps[0]

        small, large = build(600), build(2400)
        self.assertGreaterEqual(small.count("\n"), 4800)
        small_codes, small_steps = check_counted(small)
        large_codes, large_steps = check_counted(large)
        self.assertEqual(small_codes, ["STE011"])
        self.assertEqual(large_codes, ["STE011"])
        # Scope first: the trace must have seen at least one step per input line, or the ratio below proves nothing.
        self.assertGreaterEqual(small_steps, small.count("\n"),
                                "the trace counted fewer steps than input lines: it missed lint/ste_lint.py")
        # Four times the lines take about four times the steps. A Python scan to the end of the file for each
        # generic makes the steps grow as the square, which the 8x bound catches. A str.find scan to the end
        # adds one step per generic, so this count does not see it. The bound is for Python-level scans only.
        ratio = large_steps / small_steps
        self.assertLess(ratio, 8, "4x the lines took %.1fx the steps: the check is not linear" % ratio)


class TurnReaderTests(unittest.TestCase):
    """`read_turn` is the tail reader the idle hooks use; the config report reads only this turn."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = os.path.join(self.tmp.name, "repo")
        os.makedirs(self.repo)

    def test_read_turn_matches_the_full_read(self):
        sidechain = dict(human("sub"), isSidechain=True)
        records = [human("q1"), tool_use_msg("Bash", {"command": "ls"}), tool_result_msg(),
                   human("q2"), sidechain, tool_use_msg("Edit", {"file_path": "x"}),
                   tool_result_msg(), assistant_text("done")]
        path = write_transcript(records, self.tmp.name)
        from _transcript import read_transcript, records_after_last_human, read_turn
        full = read_transcript(path)
        last, after = read_turn(path)
        self.assertEqual(after, records_after_last_human(full))
        self.assertEqual(last, records[3])
        self.assertEqual(read_turn(write_transcript([assistant_text("x")], self.tmp.name)), (None, []))

    def test_the_shared_readers_skip_a_peer_record_as_the_last_human(self):
        # Catches: a peer reply (type user, origin.kind peer, isMeta) taken as the owner's last
        # message, so every Stop hook reads a turn that starts after it.
        import _transcript
        records = [human("q1"), tool_use_msg("Bash", {"command": "git commit -m x"}), tool_result_msg(),
                   peer_msg("Answer: ok.", "2026-10-22T18:00:05.000Z"), assistant_text("done")]
        records[0]["timestamp"] = "2026-10-22T18:00:00.000Z"
        path = write_transcript(records, self.tmp.name)
        self.assertFalse(_transcript.is_last_human(records[3]))
        self.assertTrue(_transcript.is_last_human(records[0]))
        self.assertEqual(_transcript.records_after_last_human(records), records[1:])
        self.assertEqual(_transcript.read_turn(path), (records[0], records[1:]))
        self.assertEqual(_transcript.last_human_epoch(path),
                         _transcript.parse_utc_timestamp("2026-10-22T18:00:00.000Z"))

    def test_read_turn_crosses_a_chunk_boundary(self):
        import _transcript
        big = [human("q")] + [assistant_text("y" * 400) for _ in range(40)]
        path = write_transcript(big, self.tmp.name)
        whole = list(_transcript._lines_backwards(path))
        small = list(_transcript._lines_backwards(path, chunk=300))
        self.assertEqual(whole, small)


    def test_config_report_reads_only_this_turn(self):
        target = os.path.join(self.repo, ".claude", "hooks", "x.py")
        records = [human("old turn"), tool_use_msg("Edit", {"file_path": target}), tool_result_msg(),
                   human("new turn"), assistant_text("done")]
        path = write_transcript(records, self.tmp.name)
        run = run_config_report({"hook_event_name": "Stop", "transcript_path": path, "cwd": self.repo})
        self.assertEqual(run.stdout.strip(), "")
        records.append(tool_use_msg("Edit", {"file_path": target}))
        path = write_transcript(records, self.tmp.name)
        run = run_config_report({"hook_event_name": "Stop", "transcript_path": path, "cwd": self.repo})
        self.assertIn("Config files changed", json.loads(run.stdout)["systemMessage"])


# ---------------------------------------------------------------- guard.log readers
#
# Used by the append-race cases at the end of this file.

GL_SESSION = "9f2c4e1a-7b3d-4c8e-9a10-5d6e7f8a9b0c"


def gl_text(cfg):
    """guard.log in cfg as text (universal newlines), or None when there is no file."""
    path = os.path.join(cfg, "guard.log")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def gl_lines(cfg):
    """The lines of guard.log in cfg, or None when there is no file."""
    text = gl_text(cfg)
    if text is None:
        return None
    rows = text.split("\n")
    if rows[-1] == "":
        rows.pop()
    return rows


def judge_split(cfg):
    """(refusal rows, judge-call rows) of guard.log in cfg. A refusal row is a deny line; a judge-call row is the line one
    judge call writes (pick 94b). Each list is [] when there is no file."""
    rows = gl_lines(cfg) or []
    return ([r for r in rows if r.split("\t")[2:3] == ["deny"]],
            [r for r in rows if r.split("\t")[3:4] == ["judge-call"]])


def gl_fields(row):
    """The six tab fields of one guard.log line. Any other count is a failure."""
    fields = row.split("\t")
    if len(fields) != 6:
        raise AssertionError("expected six tab fields, found %d: %r" % (len(fields), row))
    return fields


# ---------------------------------------------------------------- two writers, one guard.log
#
# Guards: two processes appending to one guard.log at the same time keep every line, each exactly
# once. Each writes APPEND_N lines, so 2 x APPEND_N must land. record() takes a lock around each
# write, so a Windows append cannot overwrite another writer's line. Linux does not lose these
# lines, so a green on Linux proves nothing about the Windows path.
# The one-writer case is the control: it must stay green.
APPEND_N = 2000
APPEND_WRITER_RECORD = r'''
import sys
sys.path.insert(0, sys.argv[1])  # the hooks/ folder
import guard_core
tag, n, session = sys.argv[2], int(sys.argv[3]), sys.argv[4]
guard_core.set_log_session(session)
for i in range(n):
    guard_core.record("Bash", "deny", "append-race", "{}-{:05d}".format(tag, i))
'''


class GuardLogAppendRaceTests(unittest.TestCase):
    """Concurrent appends to one guard.log: every line written is kept, once, whole."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cfg = os.path.join(self.tmp.name, "cfg")
        os.makedirs(self.cfg)

    def tearDown(self):
        self.tmp.cleanup()

    def _run_writers(self, source, lib, tags):
        """Start one writer process per tag at the same time. Each writes APPEND_N lines to self.cfg."""
        writer = os.path.join(self.tmp.name, "writer.py")
        with open(writer, "w", encoding="utf-8") as handle:
            handle.write(source)
        env = dict(os.environ, CLAUDE_CONFIG_DIR=self.cfg)
        procs, outs = [], []
        for tag in tags:
            out = open(os.path.join(self.tmp.name, "out-%s.txt" % tag), "w", encoding="utf-8")
            outs.append(out)
            procs.append(subprocess.Popen([sys.executable, writer, lib, tag, str(APPEND_N), GL_SESSION],
                                          env=env, stdout=out, stderr=subprocess.STDOUT))
        codes = []
        for proc in procs:
            try:
                codes.append(proc.wait(timeout=120))
            except subprocess.TimeoutExpired:
                proc.kill()
                codes.append(None)
        for out in outs:
            out.close()
        self.writer_text = ""
        for tag in tags:
            with open(os.path.join(self.tmp.name, "out-%s.txt" % tag), encoding="utf-8") as handle:
                self.writer_text += handle.read()[:300]
        return codes

    def _assert_kept_each_once(self, codes, tags, want):
        """`want` is the matched field of every line that must land, in any order."""
        self.assertEqual(codes, [0] * len(tags), "a writer failed: " + self.writer_text)
        rows = gl_lines(self.cfg) or []
        self.assertEqual(len(rows), len(want), "kept %d of %d written" % (len(rows), len(want)))
        got = sorted(gl_fields(row)[4] for row in rows)  # six fields each, or this names the row
        self.assertEqual(len(set(got)), len(got), "a line was doubled")
        self.assertTrue(got == sorted(want), "missing %d line(s)" % len(set(want) - set(got)))

    def test_two_record_writers_keep_every_line(self):
        # Rows: one writer is the control, so a red elsewhere is the race. Two
        # guard_core.record writers are the one append every guard line goes through.
        rows = [
            # Catches: a lone writer loses or doubles a line (control).
            (APPEND_WRITER_RECORD, HOOKS, ("a",), ""),
            # Catches: two guard_core.record writers lose or double a line.
            (APPEND_WRITER_RECORD, HOOKS, ("a", "b"), ""),
        ]
        for source, lib, tags, suffix in rows:
            with self.subTest(tags=tags, suffix=suffix):
                self.cfg = tempfile.mkdtemp(dir=self.tmp.name)  # a fresh log per row
                codes = self._run_writers(source, lib, tags)
                want = ["%s-%05d%s" % (tag, i, suffix) for tag in tags for i in range(APPEND_N)]
                self._assert_kept_each_once(codes, tags, want)

    def _record_with_lock_error(self, errno_value):
        """Run guard_core.record() in this process while every lock call raises OSError(errno_value).
        Return (guard_core module, seconds record() took, the guard.log lines). No process stalls."""
        spec = importlib.util.spec_from_file_location("guard_core_probe",
                                                      os.path.join(HOOKS, "guard_core.py"))
        core = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(core)
        lock_call = "msvcrt.locking" if os.name == "nt" else "fcntl.flock"
        with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": self.cfg}), \
                mock.patch(lock_call, side_effect=OSError(errno_value, "lock refused")):
            started = time.monotonic()
            core.record("Bash", "deny", "lock-probe", "errno-%d" % errno_value)
            seconds = time.monotonic() - started
        return core, seconds, gl_lines(self.cfg) or []

    def test_lock_error_that_is_not_contention_returns_at_once(self):
        # Guards: a lock error that is not contention (EINVAL, errno 22, here) returns at once and keeps
        # the line. Waiting out LOG_LOCK_WAIT buys nothing when no other writer holds the lock.
        _core, seconds, rows = self._record_with_lock_error(errno.EINVAL)
        self.assertLess(seconds, 0.5, "record() waited %.2f s on errno 22" % seconds)
        self.assertEqual(len(rows), 1, "the line was not kept: %r" % rows)
        self.assertEqual(rows[0].split("\t")[4], "errno-22", rows[0])

    def test_contention_lock_error_waits_then_writes(self):
        # Green pin: a lock held by another writer still gets the full wait, then the line lands.
        contention = errno.EACCES if os.name == "nt" else errno.EAGAIN
        core, seconds, rows = self._record_with_lock_error(contention)
        self.assertGreaterEqual(seconds, core.LOG_LOCK_WAIT * 0.9,
                                "record() did not wait out a contended lock: %.2f s" % seconds)
        self.assertEqual(len(rows), 1, "the line was not kept: %r" % rows)
        self.assertEqual(rows[0].split("\t")[4], "errno-%d" % contention, rows[0])


# ------------------------------------------------------------------ relayed questions and option keys
#
# A Stop whose reply holds Input Needed, or a prose line ending in `?` outside code fences, gets one past-ruling model
# call (spec past-rulings, relayed questions). The model is the stub in hooks/test_call_judge.py, set up in setUpModule:
# CJ_ANSWER is its answer, CJ_MODEL_FAIL makes it fail, and every call is recorded. A model error refuses once with the
# Unvetted: remedy; an absent source allows with the stderr notice; question-keys refuses two questions on one key.
MODEL_ENV = ("PYTHONPATH", "CJ_LOADED_DIR", "CJ_RECORD", "CJ_ANSWER", "CJ_MODEL_FAIL", "CJ_DURATIONS")
RELAY = "> **Input Needed** Should the GitHub apps keep their access to claude-settings?"
PROSE_Q = "Should the GitHub apps keep their access to claude-settings?"
DONE_ONLY = "> **Done** OTHER read the audit\n> **Next** wait"
FENCED_Q = "```\nkeep the apps?\n```\n> **Done** OTHER read the audit\n> **Next** wait"
UNVETTED = "Unvetted: the model review could not run, so the owner reads this question unchecked."
REFUSE_APPS = json.dumps({"ok": False, "reason": "past-ruling: %s, 2026-10-28, already decides this." % tcj.APPS_SLUG})
KEYS_SAME = "> **Input Needed** Two questions.\n> a) keep the apps\n> b) remove the apps\n> a) about 2x\n> b) under 80%"
KEYS_DISTINCT = ("> **Input Needed** Two questions.\n> 1a) keep the apps\n> 1b) remove the apps\n"
                 "> 2a) about 2x\n> 2b) under 80%")
KEYS_NOW = "> **Input Needed** Keep the caps?\n> a) about 2x\n> b) under 80%"
KEYS_EARLIER = "> **Input Needed** Keep the apps?\n> a) keep\n> b) remove"


C153_MARK = "c153-5e7a"
C153_SENTENCE = ("Ruling (owner, Oct 28): keep the apps' access to claude-settings as is, because calling into a repo "
                 "is straightforward; revisit if it gets bloated. Marker " + C153_MARK + ".")


class PastRulingRelay(SameTurnWriter, unittest.TestCase):
    PAGE = tcj.PAGE_URL  # the waiting page tcj.make_repo names, which the writer read cites

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.record = os.path.join(_ISOLATION["stub"], "calls.jsonl")
        self.reset_calls()
        self.decided = tcj.make_repo("relay-decided", decisions={tcj.APPS_SLUG: tcj.APPS_RULING})
        self.bare = tcj.make_repo("relay-bare")
        self.ci = tcj.CI_REPO  # a roadmap ref, so the one git process is the roadmap read

    def reset_calls(self):
        for name in ("calls.jsonl", "git.log"):
            path = os.path.join(_ISOLATION["stub"], name)
            if os.path.exists(path):
                os.remove(path)

    def git_starts(self):
        # The git processes the guard spawned, counted by the stub's Popen (hooks/test_call_judge.py).
        path = os.path.join(_ISOLATION["stub"], "git.log")
        if not os.path.exists(path):
            return 0
        with open(path, encoding="utf-8") as f:
            return len(f.read().split())

    def model_calls(self):
        if not os.path.exists(self.record):
            return []
        with open(self.record, encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]

    def stop(self, repo, reply=None, answer=None, model_fail=False, records=None, to_writer=False, config=None, session=None,
             clock=None):
        if records is None:
            # A question reaches the page writer in its own turn, so `to_writer` adds that send before the reply.
            sent = [*self.writer_read(self.WRITER), *self.send(session_id=self.WRITER)] if to_writer else []
            records = [human("decide"), *sent, assistant_text(reply)]
        path = write_transcript(records, self.tmp.name)
        hook = {"hook_event_name": "Stop", "transcript_path": path, "stop_hook_active": False, "cwd": repo}
        if session is not None:  # the session whose Stop this is: its guard.log line carries the id
            hook["session_id"] = session
        overrides = {"CJ_ANSWER": answer or tcj.ALLOW}
        if model_fail:
            overrides["CJ_MODEL_FAIL"] = "1"
        if clock is not None:  # (start, step): the hook runs under testing/cost_probe.py with a synthetic clock, and its models carry `now`
            folder = tempfile.mkdtemp(dir=self.tmp.name)
            answers = [[None, "model subprocess timed out"]] if model_fail else [[json.loads(overrides["CJ_ANSWER"]), None]]
            self.last_run = cost_probe.run_hook(REPORT_GUARD, json.dumps(hook), folder, answers=answers,
                                                env={"COST_CLOCK": str(clock[0]), "COST_CLOCK_STEP": str(clock[1])})
            self.assertEqual(self.last_run["code"], 0, self.last_run["err"])
            return (json.loads(self.last_run["out"]) if self.last_run["out"].strip() else {}), self.last_run["err"]
        if config is not None:  # a case's own config folder, so its guard.log is read from a temp path
            overrides["CLAUDE_CONFIG_DIR"] = config
        with mock.patch.dict(os.environ, overrides):
            run = run_guard(REPORT_GUARD, hook)
        self.assertEqual(run.returncode, 0, run.stderr)
        out = json.loads(run.stdout) if run.stdout.strip() else {}
        return out, run.stderr

    @staticmethod
    def reason(out):
        return out.get("reason", "") if out.get("decision") == "block" else ""

    def assert_question_on_the_page(self, out, why):
        """The question's send put it on the page, so a reply that restates it takes the one-line form. The block is that
        form alone: the past-ruling check adds no refusal to it, so the verdict this case pins is the judge's silence."""
        assert_on_the_page(self, out, ONE_LINE_FORM)
        self.assertNotIn("Past-ruling", self.reason(out), why)
        self.assertNotIn("Unvetted", self.reason(out), why)

    def test_a_child_whose_hook_names_no_cwd_reads_no_record_of_the_checkout(self):
        # past_rulings reads every record of the repo it stands in, for each child that asks. agent-model-cap.md is read
        # from the guard script's own checkout, whatever the working folder is.
        tmp = tempfile.mkdtemp(dir=RUN_FOLDER)
        path = write_transcript([human("decide"), assistant_text(RELAY)], tmp)
        log, watcher = os.path.join(tmp, "opened.json"), os.path.join(tmp, "watch_opens.py")
        with open(watcher, "w", encoding="utf-8") as f:
            f.write("import atexit, json, os, runpy, sys\n"
                    "opened = []\n"
                    "sys.addaudithook(lambda event, args: opened.append(os.path.abspath(args[0]))\n"
                    "                 if event == 'open' and isinstance(args[0], str) else None)\n"
                    "atexit.register(lambda: json.dump(list(opened), open(%r, 'w', encoding='utf-8')))\n"
                    "sys.path.insert(0, %r)\n"
                    "runpy.run_path(%r, run_name='__main__')\n" % (log, HERE, REPORT_GUARD))
        run = run_guard(watcher, {"hook_event_name": "Stop", "transcript_path": path, "stop_hook_active": False})
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("closed page items", run.stderr, "scope: the child never ran the past-ruling search")
        with open(log, encoding="utf-8") as f:
            opened = {os.path.realpath(p) for p in json.load(f)}
        self.assertIn(os.path.realpath(path), opened, "scope: the watch saw no open of the transcript")
        checkout = os.path.realpath(os.path.join(HERE, ".."))
        roots = tuple(os.path.join(checkout, name, "") for name in ("docs", "roadmap"))
        allowed = os.path.join(checkout, "docs", "decisions", "agent-model-cap.md")
        read = sorted(p for p in opened if p.startswith(roots) and p != allowed)
        self.assertEqual(read[:3], [], "the child opened %d records of the checkout" % len(read))

    # The past-ruling call's time limit (ruling 86e, pick 92b): the row's time left after one hang stop and the time spent. The
    # clock starts at 1000 s and moves 10 s at each child start; the refusal's Stop starts git children before the call, so
    # the call's `now` is the time spent. A call that waits a fixed limit does not fall as that time grows.
    def past_ruling_calls(self, step):
        out, _ = self.stop(self.decided, RELAY, answer=self.judged(self.NO_DATE_REASON), to_writer=True, clock=(1000.0, step))
        self.assertEqual(out.get("decision"), "block", "the clocked past-ruling refusal did not fire: %r" % out)
        return self.last_run["models"]

    def test_past_ruling_call_waits_the_row_less_its_margin_and_the_time_spent(self):
        fast, slow = self.past_ruling_calls(0), self.past_ruling_calls(10)
        self.assertEqual((len(fast), len(slow)), (1, 1), "one past-ruling call per refusal; got %r, %r" % (fast, slow))
        spent_fast, spent_slow = fast[0]["now"] - 1000.0, slow[0]["now"] - 1000.0
        self.assertGreater(spent_slow, spent_fast, "no child start before the call, so the clock never moved: the case is vacuous")
        self.assertEqual(fast[0]["timeout"] - slow[0]["timeout"], spent_slow - spent_fast,
                         "the past-ruling call waits %r s after %r s spent and %r s after %r s spent: a fixed limit, "
                         "not the time left of the 600 s row" % (fast[0]["timeout"], spent_fast, slow[0]["timeout"], spent_slow))
        self.assertEqual(fast[0]["timeout"], cost_probe.judge_room() - spent_fast,
                         "the past-ruling call waits %r s, want the 600 s row less one hang stop %r s less the time spent %r s"
                         % (fast[0]["timeout"], cost_probe.hang_reserve(), spent_fast))

    def test_the_clocked_past_ruling_refusal_still_blocks(self):
        # Control: the clocked hook run refuses as the run_guard path does, so the timing case above reads a real call.
        out, _ = self.stop(self.decided, RELAY, answer=self.judged(self.NO_DATE_REASON), to_writer=True, clock=(1000.0, 0))
        self.assertIn("past-ruling", self.reason(out), "the clocked refusal is not the past-ruling verdict: %r" % out)
        self.assertEqual(len(self.last_run["models"]), 1, "one past-ruling call; got %r" % self.last_run["models"])

    def test_relayed_ruling_refuses_with_the_rule_and_the_ruling(self):
        out, _ = self.stop(self.decided, RELAY, answer=REFUSE_APPS)
        calls = self.model_calls()
        self.assertTrue("past-ruling" in self.reason(out) and tcj.APPS_SLUG in self.reason(out), out)
        self.assertEqual(len(calls), 1)
        self.assertIn(tcj.APPS_RULING, calls[0]["prompt"])

    def test_absent_sources_allow_with_the_unknown_notice(self):
        # The send to the writer keeps the question check quiet, so this case tests only the relay's unknown notice.
        out, err = self.stop(self.bare, RELAY, answer=tcj.ALLOW, to_writer=True)
        self.assert_question_on_the_page(out, "the relay allowed the question, so the judge refused nothing")
        self.assertIn("past-ruling search unknown:", err)
        self.assertEqual(len(self.model_calls()), 1)

    def test_reply_with_neither_input_needed_nor_a_question_makes_no_call(self):
        out, _ = self.stop(self.ci, DONE_ONLY)
        self.assertEqual(self.model_calls(), [])
        self.assertEqual(self.git_starts(), 0)
        self.assertNotIn("past-ruling", self.reason(out))

    def test_prose_question_triggers_the_check(self):
        self.stop(self.decided, PROSE_Q, answer=tcj.ALLOW)
        calls = self.model_calls()
        self.assertEqual(len(calls), 1)
        self.assertIn(tcj.APPS_RULING, calls[0]["prompt"])

    def test_question_inside_a_code_fence_does_not_trigger(self):
        self.stop(self.decided, FENCED_Q)
        self.assertEqual(self.model_calls(), [])

    def test_model_error_refuses_once_and_an_unvetted_line_passes_without_a_call(self):
        # Each turn sends to the writer, so the question check stays quiet and only the relay's model error is tested.
        out, _ = self.stop(self.decided, RELAY, model_fail=True, to_writer=True)
        self.assertIn("Unvetted guard", self.reason(out), out)
        self.assertEqual(len(self.model_calls()), 1)
        self.reset_calls()
        out, _ = self.stop(self.decided, RELAY + "\n> " + UNVETTED, model_fail=True, to_writer=True)
        self.assert_question_on_the_page(out, "an unvetted line let the question through with no judge refusal")
        self.assertIn("Judge call failed: report guard past-ruling check error", out["systemMessage"], out)
        self.assertEqual(len(self.model_calls()), 1)

    def test_question_keys_refuse_two_questions_with_the_same_keys(self):
        out, _ = self.stop(self.decided, KEYS_SAME, answer=tcj.ALLOW)
        self.assertIn("question-keys", self.reason(out), out)

    def test_distinct_keys_do_not_trigger_question_keys(self):
        out, _ = self.stop(self.decided, KEYS_DISTINCT, answer=tcj.ALLOW)
        self.assertNotIn("question-keys", self.reason(out), out)

    def test_question_keys_see_an_earlier_reply_since_the_last_human(self):
        records = [human("decide"), assistant_text(KEYS_EARLIER), assistant_text(KEYS_NOW)]
        out, _ = self.stop(self.decided, records=records)
        self.assertIn("question-keys", self.reason(out), out)

    def test_unshown_id_cite_takes_the_unvetted_path(self):
        # Index shape (spec, Nov 1 18:58 CST): a reason citing an id the index did not show is a model error.
        bogus = json.dumps({"ok": False, "reason": "decisions/no-such-record: already decided."})
        out, _ = self.stop(self.decided, RELAY, answer=bogus)
        self.assertIn("Unvetted guard", self.reason(out), out)

    # The relay's reply is not JSON, so the Unvetted refusal takes its why from code, never from the reply's words
    # (debt judge-dash-order-passes, path 1). The stub's answer is tcj.JUDGE_REPLY, and no model runs.
    def test_unreadable_reply_refusal_says_the_reply_could_not_be_read(self):
        out, _ = self.stop(self.decided, RELAY, answer=tcj.JUDGE_REPLY, to_writer=True)
        self.assertIn(tcj.UNREADABLE_WHY, self.reason(out), out)

    @staticmethod
    def unvetted_sentence(reason):
        """The Unvetted sentence of a refusal, from its check name to the record cite that ends its owner line. The form
        refusal beside it names the Pick guard, whose name holds the order word `pick`, so the check reads this sentence."""
        marker = "(" + RG.REMEDY_CITE + ")."
        start = reason.find("Unvetted guard")
        end = reason.find(marker, start) if start >= 0 else -1
        return reason[start:end + len(marker)] if end >= 0 else ""

    def test_unreadable_reply_refusal_holds_none_of_the_judge_order_words(self):
        out, _ = self.stop(self.decided, RELAY, answer=tcj.JUDGE_REPLY, to_writer=True)
        self.assertIn("Unvetted guard", self.reason(out), out)
        sentence = self.unvetted_sentence(self.reason(out))
        self.assertIn(tcj.UNREADABLE_WHY, sentence, "the Unvetted sentence is not cut from the refusal: %r" % out)
        self.assertEqual(tcj.order_words_in(sentence), [], out)

    def test_unreadable_reply_still_refuses_as_unvetted(self):
        out, _ = self.stop(self.decided, RELAY, answer=tcj.JUDGE_REPLY, to_writer=True)
        self.assertIn("Unvetted guard", self.reason(out), out)
        self.assertEqual(len(self.model_calls()), 1)

    # Four git starts: the roadmap read's ls-tree and cat-file, the ruled store's ls-tree, and the key
    # path's one git for-each-ref for the live lease row. The stub counts starts only, so the argv is not checked here.
    def test_a_relayed_question_costs_four_git_processes_and_one_model_call(self):
        self.stop(self.ci, RELAY, answer=tcj.ALLOW)
        self.assertEqual(len(self.model_calls()), 1)
        self.assertEqual(self.git_starts(), 4)

    def test_a_prose_question_costs_three_git_processes_and_one_model_call(self):
        self.stop(self.ci, PROSE_Q, answer=tcj.ALLOW)
        self.assertEqual(len(self.model_calls()), 1)
        self.assertEqual(self.git_starts(), 3)

    def test_an_unvetted_line_elsewhere_in_the_reply_does_not_skip_the_check(self):
        out, _ = self.stop(self.decided, UNVETTED + "\n" + RELAY, answer=REFUSE_APPS)
        self.assertTrue("past-ruling" in self.reason(out), out)
        self.assertEqual(len(self.model_calls()), 1)

    def test_a_relay_exception_refuses_unvetted_with_a_stderr_line(self):
        # relay_reasons catches an exception and fails open. A hook cwd that is not a path raises inside the relay
        # check, and that must refuse with the Unvetted remedy and a stderr line (owner rulings, Nov 1 19:30 CST).
        path = write_transcript([human("decide"), assistant_text(RELAY)], self.tmp.name)
        hook = {"hook_event_name": "Stop", "transcript_path": path, "stop_hook_active": False, "cwd": 12345}
        with mock.patch.dict(os.environ, {"CJ_ANSWER": tcj.ALLOW}):
            run = run_guard(REPORT_GUARD, hook)
        out = json.loads(run.stdout) if run.stdout.strip() else {}
        self.assertIn("Unvetted guard", self.reason(out), out)
        self.assertIn("past-ruling", run.stderr)

    def test_a_stop_hook_active_rewrite_that_keeps_the_ruled_question_is_refused_again(self):
        path = write_transcript([human("decide"), assistant_text(RELAY)], self.tmp.name)
        hook = {"hook_event_name": "Stop", "transcript_path": path, "stop_hook_active": True, "cwd": self.decided}
        with mock.patch.dict(os.environ, {"CJ_ANSWER": REFUSE_APPS}):
            run = run_guard(REPORT_GUARD, hook)
        out = json.loads(run.stdout) if run.stdout.strip() else {}
        self.assertTrue("past-ruling" in self.reason(out), out)
        self.assertEqual(len(self.model_calls()), 1)

    def test_an_earlier_blockquote_question_does_not_hide_the_input_needed_item(self):
        # The c153 replay: an earlier blockquote line ends in "?", then the real Input Needed item asks the ruled question.
        repo = tcj.make_repo("relay-c153", steps={"c153": C153_SENTENCE})
        reply = "> Did the last audit finish?\n> **Input Needed** Should the GitHub apps keep their access to claude-settings?"
        self.stop(repo, reply, answer=tcj.ALLOW)
        calls = self.model_calls()
        self.assertEqual(len(calls), 1)
        self.assertIn(C153_MARK, calls[0]["prompt"])

    def test_a_question_mark_inside_a_prose_line_triggers_the_check(self):
        self.stop(self.decided, "Ship the fix? Say go and I merge.", answer=tcj.ALLOW)
        self.assertEqual(len(self.model_calls()), 1)

    def test_a_question_in_an_earlier_assistant_text_block_triggers_the_check(self):
        records = [human("decide"), assistant_text("Ship the fix?"), assistant_text(DONE_ONLY)]
        self.stop(self.decided, records=records, answer=tcj.ALLOW)
        self.assertEqual(len(self.model_calls()), 1)

    def test_an_unvetted_line_beside_a_prose_question_passes_when_the_model_fails(self):
        # A prose question with no Input Needed item. The Unvetted line beside the question passes it, whether it sits
        # on its own line, in a blockquote, or on the question line.
        beside = ("Should the GitHub apps keep their access to claude-settings?\n" + UNVETTED,
                  "> Should the GitHub apps keep their access to claude-settings?\n> " + UNVETTED,
                  "Should the GitHub apps keep their access to claude-settings? " + UNVETTED)
        for reply in beside:
            self.reset_calls()
            out, _ = self.stop(self.decided, reply, model_fail=True)
            self.assertEqual(set(out), {"systemMessage", "hookSpecificOutput"}, reply)  # no decision: no block
            self.assertIn("Judge call failed: report guard past-ruling check error", out["systemMessage"], reply)
            told = out["hookSpecificOutput"]
            self.assertEqual(told.get("hookEventName"), "Stop", reply)
            self.assertIn("Judge call failed: report guard past-ruling check error", told.get("additionalContext") or "", reply)

    def test_a_second_stop_after_a_peer_message_makes_no_call_for_an_old_question(self):
        # The question was asked on the first Stop. A plain reply after a peer message must not ask it again.
        first = [human("decide"), assistant_text(PROSE_Q)]
        self.stop(self.ci, records=first, answer=tcj.ALLOW)
        self.assertEqual(len(self.model_calls()), 1)
        self.reset_calls()
        second = first + [peer_msg("status: the lane ended"), assistant_text(DONE_ONLY)]
        self.stop(self.ci, records=second, answer=tcj.ALLOW)
        self.assertEqual(self.model_calls(), [])
        self.assertEqual(self.git_starts(), 0)

    def test_question_keys_keep_their_window_across_a_peer_message(self):
        records = [human("decide"), assistant_text(KEYS_EARLIER), peer_msg("status: the lane ended"),
                   assistant_text(KEYS_NOW)]
        out, _ = self.stop(self.decided, records=records, answer=tcj.ALLOW)
        self.assertIn("question-keys", self.reason(out), out)

    def test_a_question_mark_only_inside_a_code_span_makes_no_call(self):
        self.stop(self.decided, "Use `keep the apps?` as the probe.", answer=tcj.ALLOW)
        self.assertEqual(self.model_calls(), [])

    def test_question_keys_pass_an_earlier_reply_before_the_last_human(self):
        records = [assistant_text(KEYS_EARLIER), human("second"), assistant_text(KEYS_NOW)]
        out, _ = self.stop(self.decided, records=records)
        self.assertNotIn("question-keys", self.reason(out), out)

    # The named ruling and the refusal text, as the owner ruled them on the past-ruling guard. A Based on (ruling) line that names a
    # listed ruling passes by code, whatever the judge answers. A refusal gives the listed id, the ruling's date from its
    # listed line, one sentence of what the ruling decides, and the remedy line. It never says "settles" and never carries
    # an order to the session. The judge's answers are the stub's, so no model runs.
    NAMED_REPLY = ("> **Input Needed** Should the GitHub apps keep their access to claude-settings?\n"
                   "Based on (ruling): github-apps-keep-access says revisit only if the apps get bloated.")
    NO_DATE_REASON = ("decisions/github-apps-keep-access: the ruling keeps the apps' access to claude-settings as is, "
                      "because calling into a repo is straightforward.")
    SETTLES_REASON = ("decisions/github-apps-keep-access settles this: the ruling keeps the apps' access to "
                      "claude-settings as is.")
    ORDER_REASON = NO_DATE_REASON + " Take a pick and drop this question."
    DECIDES = ("the ruling keeps the apps' access to claude-settings as is, because calling into a repo is "
               "straightforward")
    ID_AND_DATE = "decisions/github-apps-keep-access (2026-10-28)"
    TWO_QUESTIONS = "Should the GitHub apps keep their access to claude-settings?\nDo you want the CI cap raised?"

    def judged(self, reason, question=None, labels=None):
        body = {"ok": False, "reason": reason}
        if question is not None:  # the retired number form of the answer (F8): the code no longer reads it
            body["question"] = question
        if labels is not None:  # the labels of the questions the listed ruling covers, as the prompt gave them: Q1, Q2, ...
            body["questions"] = labels
        return json.dumps(body)

    def verdict(self, reply, reason, repo=None, config=None):
        """The past-ruling refusal of `reply` when the stub judge refuses with `reason`. The verdict is asserted first, so a
        text assert reads the verdict itself. The reply goes to the page writer first, which keeps the question check quiet."""
        out, _ = self.stop(repo or self.decided, reply, answer=self.judged(reason), to_writer=True, config=config)
        self.assertEqual(out.get("decision"), "block", "the past-ruling refusal did not fire: %r" % out)
        self.assertIn("past-ruling", self.reason(out), "the refusal is not the past-ruling verdict: %r" % out)
        return self.reason(out)

    def test_named_ruling_line_passes_when_the_judge_refuses(self):
        out, _ = self.stop(self.decided, self.NAMED_REPLY, answer=self.judged(self.NO_DATE_REASON), to_writer=True)
        self.assert_question_on_the_page(out, "a question whose Based on (ruling) line names the listed ruling was refused")

    def test_refusal_gives_the_listed_id_and_the_date_of_its_ruling(self):
        reason = self.verdict(RELAY, self.NO_DATE_REASON)
        self.assertIn(self.ID_AND_DATE, reason, "the refusal lacks the listed id with its ruling date: %r" % reason)

    def test_refusal_says_the_ruling_may_be_stale(self):
        reason = self.verdict(RELAY, self.NO_DATE_REASON)
        self.assertIn("may be stale", reason, "the refusal does not say the ruling may be stale: %r" % reason)

    def test_refusal_holds_the_remedy_line(self):
        reason = self.verdict(RELAY, self.NO_DATE_REASON)
        self.assertIn("Based on (ruling): %s, may be stale:" % self.ID_AND_DATE, reason,
                      "the refusal holds no remedy line: %r" % reason)

    def test_refusal_never_says_settles(self):
        reason = self.verdict(RELAY, self.SETTLES_REASON)
        self.assertIsNone(re.search("settles", reason, re.I), "the refusal says settles: %r" % reason)

    def test_refusal_drops_the_judge_order(self):
        reason = self.verdict(RELAY, self.ORDER_REASON)
        self.assertNotIn("take a pick", reason.lower(), "the judge's order reached the refusal: %r" % reason)
        self.assertNotIn("drop this question", reason.lower(), "the judge's order reached the refusal: %r" % reason)

    def test_refusal_says_what_the_listed_ruling_decides(self):
        reason = self.verdict(RELAY, self.ORDER_REASON)
        self.assertIn(tcj.RULING_CORE, reason,
                      "the sentence of what the listed ruling decides is not its own line's sentence: %r" % reason)

    def test_two_questions_refusal_names_one_of_them(self):
        reason = self.verdict(self.TWO_QUESTIONS, self.NO_DATE_REASON)
        self.assertIn("one of the questions", reason, "the refusal of two questions names neither: %r" % reason)

    # Two questions in one reply. The Stop path reads the Based on (ruling) lines of the whole reply, so a line that names the
    # ruling beside one question must not pass the other. The second question is about the apps too and names Renovate.
    NAMED_BESIDE_UNNAMED = ("Should the GitHub apps keep their access to claude-settings?\n"
                            "Based on (ruling): github-apps-keep-access says revisit only if the apps get bloated.\n"
                            "Should the Renovate app keep its access to claude-settings?")
    BOTH_NAMED = ("> **Input Needed** Should the GitHub apps keep their access to claude-settings?\n"
                  "Based on (ruling): github-apps-keep-access says revisit only if the apps get bloated.\n"
                  "Should the Renovate app keep its access to claude-settings?\n"
                  "Based on (ruling): github-apps-keep-access says revisit only if the apps get bloated.")
    RENOVATE_WORDS = "Should the Renovate app"

    def test_unnamed_question_beside_a_named_one_is_refused(self):
        out, _ = self.stop(self.decided, self.NAMED_BESIDE_UNNAMED, answer=self.judged(self.NO_DATE_REASON), to_writer=True)
        self.assertEqual(out.get("decision"), "block",
                         "the question that names no ruling passed beside a question that names it: %r" % out)

    def test_refusal_names_the_question_beside_a_named_one(self):
        # The judge lists Q2, the question that names no ruling: the naming reads that label.
        out, _ = self.stop(self.decided, self.NAMED_BESIDE_UNNAMED, answer=self.judged(self.NO_DATE_REASON, labels=["Q2"]),
                           to_writer=True)
        reason = self.reason(out)
        low = reason.lower()
        self.assertTrue(self.RENOVATE_WORDS in reason or "second question" in low or "question 2" in low,
                        "the refusal names neither the second question by its first words nor its number: %r" % reason)

    def test_each_question_naming_the_ruling_passes(self):
        # Control: when each question names the ruling, the reply passes though the judge refuses.
        out, _ = self.stop(self.decided, self.BOTH_NAMED, answer=self.judged(self.NO_DATE_REASON), to_writer=True)
        self.assert_question_on_the_page(out, "a reply whose questions each name the ruling was refused")

    def test_undated_ruling_says_time_unknown(self):
        repo = tcj.make_repo("relay-undated", decisions={"github-apps-undated": "Owner: the ruling keeps the apps' access."})
        reason = self.verdict(RELAY, "decisions/github-apps-undated: the ruling keeps the apps' access.", repo=repo)
        self.assertIn("time unknown", reason, "a ruling with no date does not say time unknown: %r" % reason)

    def test_refusal_appends_one_guard_log_line(self):
        config = tempfile.mkdtemp(dir=_ISOLATION["dir"])
        self.verdict(RELAY, self.NO_DATE_REASON, config=config)
        refusals, judged = judge_split(config)
        self.assertEqual((len(refusals), len(judged)), (1, 1),
                         "the refusal writes its deny line and one judge-call line (pick 94b); got %r" % gl_lines(config))
        lines = refusals
        self.assertEqual(lines[0].split("\t")[2:4], ["deny", "past-ruling"],
                         "the guard.log line is not a deny of past-ruling: %r" % lines[0])
        self.assertTrue(lines[0].split("\t")[4].startswith(cost_probe.LINE_DURATIONS),
                        "the past-ruling refusal's matched field opens with the durations (ruling 86e): %r" % lines[0])

    def test_remedy_line_from_the_refusal_passes_the_question_once_added(self):
        reason = self.verdict(RELAY, self.NO_DATE_REASON)
        start = reason.find("Based on (ruling):")
        self.assertGreaterEqual(start, 0, "the refusal holds no Based on (ruling) remedy line: %r" % reason)
        end = reason.find("may be stale:", start)
        self.assertGreater(end, start, "the remedy line has no may be stale part: %r" % reason[start:])
        line = reason[start:end + len("may be stale:")] + " the apps were not revisited since."
        out, _ = self.stop(self.decided, RELAY + "\n" + line, answer=self.judged(self.NO_DATE_REASON), to_writer=True)
        self.assert_question_on_the_page(out, "the question with the remedy line added is still refused")

    def test_unnamed_covered_question_is_refused(self):
        # Control: a covered question that no Based on (ruling) line names is refused, as before.
        self.verdict(RELAY, self.NO_DATE_REASON)

    def test_id_outside_a_based_on_line_is_refused(self):
        # Control: the id in the question's own prose is no Based on (ruling) line, so the question is refused.
        reply = "> **Input Needed** Should the GitHub apps keep their access, as decisions/github-apps-keep-access says?"
        self.verdict(reply, self.NO_DATE_REASON)

    def test_allowed_stop_writes_no_guard_log_line(self):
        # Control: a Stop with nothing to refuse writes no guard.log line.
        config = tempfile.mkdtemp(dir=_ISOLATION["dir"])
        self.stop(self.ci, DONE_ONLY, config=config)
        self.assertFalse(os.path.exists(os.path.join(config, "guard.log")), "a Stop with nothing to refuse wrote guard.log")

    # The Stop path reads the one text window the judge saw, the Based on (ruling) lines of each question, and the listed
    # ruling's own date and sentence. The cases below pin each of those reads.
    # The unit with no question mark asks for a word without offering a pick, so the departs-from guard stays quiet.
    PICK_BESIDE_NAMED = ("> **Input Needed**\n> - Tell me whether the CI cap stays at 2x.\n"
                         "> - Should the GitHub apps keep their access to claude-settings?\n"
                         "Based on (ruling): github-apps-keep-access says revisit only if the apps get bloated.")
    NAMED_ALONE = ("> **Input Needed**\n> - Should the GitHub apps keep their access to claude-settings?\n"
                   "Based on (ruling): github-apps-keep-access says revisit only if the apps get bloated.")
    JUDGED_FIRST = ("> **Input Needed** Should the GitHub apps keep their access to claude-settings?\n"
                    "Based on (ruling): github-apps-keep-access says revisit only if the apps get bloated.\n"
                    "> **Input Needed** Should the Renovate app keep its access to claude-settings?")
    PAD = "Background line about the audit, read by no one. " * 150
    OUT_OF_WINDOW = ("> **Input Needed** Should the Renovate app keep its access to claude-settings?\n" + PAD + "\n"
                     "> **Input Needed** Should the GitHub apps keep their access to claude-settings?\n"
                     "Based on (ruling): github-apps-keep-access says revisit only if the apps get bloated.")
    BULLET_BASED = ("> **Input Needed** Should the GitHub apps keep their access to claude-settings?\n"
                    "- Based on (ruling): github-apps-keep-access says revisit only if the apps get bloated.")
    SESSION = "stopsess01"

    def test_unit_without_a_question_mark_beside_a_named_one_is_refused(self):
        # A question with no question mark is a unit of its own. The neighbour's Based on (ruling) line does not cover it.
        out, _ = self.stop(self.decided, self.PICK_BESIDE_NAMED, answer=self.judged(self.NO_DATE_REASON), to_writer=True)
        self.assertEqual(out.get("decision"), "block",
                         "the pick with no question mark passed beside a question that names the ruling: %r" % out)

    def test_neighbour_alone_passes(self):
        # Control: the question that names the ruling, with no pick beside it, passes.
        out, _ = self.stop(self.decided, self.NAMED_ALONE, answer=self.judged(self.NO_DATE_REASON), to_writer=True)
        self.assert_question_on_the_page(out, "a question that names the listed ruling was refused")

    def test_judged_question_one_naming_the_ruling_does_not_pass_its_unnamed_neighbour(self):
        # F8: the retired number form named question 1, which names the ruling. Question 2 names none, so it is refused.
        # The judge lists Q2, so the refusal names it by its label.
        out, _ = self.stop(self.decided, self.JUDGED_FIRST,
                           answer=self.judged(self.NO_DATE_REASON, question=1, labels=["Q2"]), to_writer=True)
        self.assertEqual(out.get("decision"), "block",
                         "the question that names no ruling passed beside the question that names it: %r" % out)
        self.assertIn(self.RENOVATE_WORDS, self.reason(out), "the refusal does not name the unnamed question: %r" % out)

    def test_question_the_judge_never_saw_is_not_refused(self):
        # A question outside the text window the judge was given is never refused, even when the judge lists Q1.
        out, _ = self.stop(self.decided, self.OUT_OF_WINDOW, answer=self.judged(self.NO_DATE_REASON, labels=["Q1"]),
                           to_writer=True)
        self.assert_question_on_the_page(out, "a question outside the text the judge saw was refused")

    def test_refusal_gives_the_rulings_own_date_not_a_later_one(self):
        # The listed line has a later date after the ruling's own; the refusal shows the ruling's own date.
        repo = tcj.make_repo("relay-two-dates", decisions={tcj.APPS_SLUG: tcj.TWO_DATE_RULING})
        reason = self.verdict(RELAY, self.NO_DATE_REASON, repo=repo)
        self.assertIn(self.ID_AND_DATE, reason, "the refusal does not give the ruling's own date: %r" % reason)

    def test_refusal_drops_a_skip_order_the_phrase_list_lacks(self):
        # An order in words the phrase list lacks never reaches the refusal text.
        reason = self.verdict(RELAY, self.NO_DATE_REASON + " Skip the question and take the default answer.")
        self.assertNotIn("skip the question", reason.lower(), "the judge's order reached the refusal: %r" % reason)
        self.assertNotIn("default answer", reason.lower(), "the judge's order reached the refusal: %r" % reason)

    def test_refusal_drops_a_choose_order_the_phrase_list_lacks(self):
        # A second order in words the phrase list lacks.
        reason = self.verdict(RELAY, self.NO_DATE_REASON + " Choose the first option.")
        self.assertNotIn("choose the first option", reason.lower(), "the judge's order reached the refusal: %r" % reason)

    def test_bulleted_based_on_ruling_line_passes(self):
        # A Based on (ruling) line written as a list item names the ruling, so the question passes.
        out, _ = self.stop(self.decided, self.BULLET_BASED, answer=self.judged(self.NO_DATE_REASON), to_writer=True)
        self.assert_question_on_the_page(out, "a bulleted Based on (ruling) line that names the listed ruling was refused")

    def test_refusal_guard_log_line_carries_the_session_id(self):
        # The Stop line's session column holds the session id, as the before-a-tool line's does (field 6, from 1).
        config = tempfile.mkdtemp(dir=_ISOLATION["dir"])
        self.stop(self.decided, RELAY, answer=self.judged(self.NO_DATE_REASON), to_writer=True, config=config,
                  session=self.SESSION)
        lines = judge_split(config)[0]  # the refusal's line: the judge-call line of the same Stop carries the session too
        fields = lines[0].split("\t") if lines else []
        self.assertEqual(len(fields), 6, "the Stop line has %d fields, not the six of a line with a session: %r" % (len(fields), lines))
        self.assertEqual(fields[5], self.SESSION, "the Stop line's session column is not the session id: %r" % lines[0])

    # The labels, the list and the refusal text on the Stop path. The judge reads each question unit under its label (Q1,
    # Q2, ...), and its list names the labels of the units the ruling covers. The units are the ones the refusal counts: a
    # Done line with a question mark, an option line with a question mark and a question with no question mark each count.
    F9_PROSE = ("> **Done** OTHER did the audit pass?\n\n"
                "Should the GitHub apps keep their access to claude-settings?\n"
                "Based on (ruling): github-apps-keep-access says revisit only if the apps get bloated.\n\n"
                "Should the Renovate app keep its access to claude-settings?")
    F9_ITEMS = ("> **Input Needed**\n> - Keep the caps at 2x? a) yes b) no\n> - Tell me the cap pick\n"
                "> - Should the GitHub apps keep their access to claude-settings?\n"
                "Based on (ruling): github-apps-keep-access says revisit only if the apps get bloated.\n"
                "> - Should the Renovate app keep its access to claude-settings?")
    THIRD_PROSE = "Do you want the CI cap raised?"
    CI_FIRST = "Do you want the CI cap"
    HINT_PHRASE = "on its own line under its question"

    def renovate_label(self, reply):
        """The labels the judge's text gives the Renovate question, read from the prompt of one judged Stop (no list asked)."""
        self.reset_calls()
        self.stop(self.decided, reply, to_writer=True)
        calls = self.model_calls()
        return tcj.question_labels(calls[0]["prompt"] if calls else "", self.RENOVATE_WORDS)

    def refusal_for_listed_label(self, reply, labels):
        """The refusal of `reply` when the stub judge lists `labels`, which must be a block of the past-ruling verdict."""
        out, _ = self.stop(self.decided, reply, answer=self.judged(self.NO_DATE_REASON, labels=labels), to_writer=True)
        self.assertEqual(out.get("decision"), "block", "the listed question was not refused: %r" % out)
        return self.reason(out)

    def test_judge_text_labels_the_renovate_question_and_the_refusal_names_that_label(self):
        # F9: the Done line holds a question mark, so it is a unit of its own. The judge lists the label of the Renovate
        # question, and the refusal names that label and its first words; the Done line is not refused.
        labels = self.renovate_label(self.F9_PROSE)
        self.assertEqual(len(labels), 1, "the judge's text gives the Renovate question no single label Q1, Q2, ...: %r" % labels)
        label = next(iter(labels))
        reason = self.refusal_for_listed_label(self.F9_PROSE, [label])
        self.assertIn(label, reason, "the refusal does not name the listed label %s: %r" % (label, reason))
        self.assertIn(self.RENOVATE_WORDS, reason, "the refusal does not give the Renovate question's first words: %r" % reason)
        self.assertNotIn("did the audit pass", reason, "the Done line, which the judge did not list, was refused: %r" % reason)

    def test_judge_text_labels_an_input_needed_question_past_an_option_line_with_a_mark(self):
        # F9: an option line with a question mark is a unit of its own, and so is a question with no question mark that
        # starts an item. The Renovate question's label is the one the refusal names.
        labels = self.renovate_label(self.F9_ITEMS)
        self.assertEqual(len(labels), 1, "the judge's text gives the Renovate question no single label Q1, Q2, ...: %r" % labels)
        label = next(iter(labels))
        reason = self.refusal_for_listed_label(self.F9_ITEMS, [label])
        self.assertIn(label, reason, "the refusal does not name the listed label %s: %r" % (label, reason))
        self.assertIn(self.RENOVATE_WORDS, reason, "the refusal does not give the Renovate question's first words: %r" % reason)
        self.assertNotIn("Tell me the cap pick", reason, "the unlisted item was refused: %r" % reason)

    def test_unlisted_question_beside_a_listed_unnamed_one_is_never_refused(self):
        # Three units; the judge lists the Renovate question only. The CI question names no ruling and is not listed.
        reply = self.NAMED_BESIDE_UNNAMED + "\n" + self.THIRD_PROSE
        labels = self.renovate_label(reply)
        self.assertEqual(len(labels), 1, "the judge's text gives the Renovate question no single label: %r" % labels)
        reason = self.refusal_for_listed_label(reply, sorted(labels))
        self.assertIn(self.RENOVATE_WORDS, reason, "the refusal does not name the listed Renovate question: %r" % reason)
        self.assertNotIn("one of the questions", reason, "the unlisted CI question was refused too: %r" % reason)
        self.assertNotIn(self.CI_FIRST, reason, "the unlisted CI question was named in the refusal: %r" % reason)

    def test_fallback_without_a_list_or_with_a_bad_label_says_one_of_the_questions(self):
        # No list, or a label that names no question: each question that names no ruling is refused, and the text names none.
        for labels in (None, ["Q9"]):
            reason = self.refusal_for_listed_label(self.NAMED_BESIDE_UNNAMED, labels)
            self.assertIn("one of the questions", reason, "the fallback with the list %r does not say one of the questions: %r"
                          % (labels, reason))
            self.assertNotIn(self.RENOVATE_WORDS, reason, "the fallback with the list %r names the question: %r"
                             % (labels, reason))

    def test_unattached_based_on_ruling_line_gets_the_hint(self):
        # F10: the Based on (ruling) line is in bold, so the code cannot read it as the question's own line. The refusal
        # says where that line must sit.
        reply = ("> **Input Needed** Should the GitHub apps keep their access to claude-settings?\n"
                 "**Based on (ruling):** github-apps-keep-access says revisit only if the apps get bloated.")
        reason = self.verdict(reply, self.NO_DATE_REASON)
        self.assertIn(self.HINT_PHRASE, reason, "the refusal does not say where the Based on (ruling) line sits: %r" % reason)

    def test_question_with_no_based_on_ruling_line_gets_no_hint(self):
        # Control: a question with no Based on (ruling) line gets no hint about where one sits.
        reason = self.verdict("> **Input Needed** Should the GitHub apps keep their access to claude-settings?",
                              self.NO_DATE_REASON)
        self.assertNotIn(self.HINT_PHRASE, reason, "a question with no Based on (ruling) line got the hint: %r" % reason)


class AnsweredNeedsSourceTests(unittest.TestCase):
    """The answered verdict, in report_guard.py's Stop hook. On any turn, each reply line that holds the
    whole word "answered" must cite a source, outside code spans and fences. Incident F188 (decision
    answered-needs-source)."""

    def hook(self, reply, landed=False, stop_hook_active=False):
        records = [human("ask the owner")]
        if landed:
            records += [tool_use_msg("Bash", {"command": "git commit -m x"}), tool_result_msg()]
        records.append(assistant_text(reply))
        path = write_transcript(records, tempfile.mkdtemp(dir=RUN_FOLDER))
        return {"hook_event_name": "Stop", "transcript_path": path, "stop_hook_active": stop_hook_active}

    def verdict(self, reply, **kw):
        run = run_guard(REPORT_GUARD, self.hook(reply, **kw))
        self.assertEqual(run.returncode, 0, run.stderr)
        return json.loads(run.stdout) if run.stdout.strip() else None

    def assert_blocked(self, reply, *needles, **kw):
        out = self.verdict(reply, **kw)
        self.assertIsNotNone(out, reply)
        self.assertEqual(out.get("decision"), "block", reply)
        for needle in needles:
            self.assertIn(needle, out["reason"])
        return out

    def assert_allowed(self, reply, **kw):
        out = self.verdict(reply, **kw)
        self.assertIsNone(out, "%r was blocked: %s" % (reply, out and out.get("reason")))

    # Red: each case below fails until the verdict exists.

    def test_an_red_synthetic_f188_replay_blocks(self):
        # Synthetic replay, not a copy. The real F188 line (docs/plans/owner-feedback-audit.md, decision
        # answered-needs-source) never used the word. This line stands in for a reply that did.
        # Catches: a line that says "Answered" with no source passes.
        self.assert_blocked("Answered: no permission rule can lift it.", "Answered: no permission rule can lift it.")

    def test_an_red_any_case_and_any_position_blocks(self):
        rows = [
            # Catches: an upper-case ANSWERED passes, so the match is case-sensitive.
            "The owner ANSWERED it.",
            # Catches: the word at the end of a line passes.
            "The owner said yes and answered",
            # Catches: a word for a number is read as item <n>.
            "Item one answered in chat.",
            # Catches: a lane number is read as a source.
            "Lane 4 answered.",
        ]
        for line in rows:
            with self.subTest(line=line):
                self.assert_blocked(line, line)

    def test_an_red_each_offending_line_is_listed_in_one_block(self):
        # Catches: only the first offending line is listed, or a cited line is listed with the red ones.
        cited = "Item 143 answered in chat at 17:25 CST."
        reply = "\n".join(["Answered: no permission rule can lift it.", cited, "The owner answered it."])
        out = self.assert_blocked(reply, "Answered: no permission rule can lift it.", "The owner answered it.")
        self.assertNotIn(cited, out["reason"])

    def test_an_red_lone_quote_opens_no_quoted_phrase(self):
        # Catches: a lone double quote counts as a quoted owner phrase, so a line with no pair passes.
        self.assert_blocked('Answered 9" after the call.', 'Answered 9" after the call.')

    def test_an_red_quotes_do_not_pair_across_lines(self):
        # Catches: a quote on one line pairs with a quote on the next line, so the first line passes.
        first = 'Answered, the owner wrote "no.'
        self.assert_blocked(first + '\nHe then said "yes" later.', first)

    def test_an_red_session_answering_its_questions_passes(self):
        # Catches: a session that answered another session's questions reads as an owner's answer, so the line is blocked.
        self.assert_allowed("I sent triage 9 my comments on its draft goal and answered its four questions:")

    def test_an_red_proposed_end_condition_passes(self):
        # Catches: "answered" in a should-clause, a condition a goal proposes and nobody has met, is read as a claim.
        self.assert_allowed("- The goal should end once the 20 open comment threads are answered or closed, "
                            "without reading the other 55.")

    def test_an_red_guard_name_and_negated_claim_pass(self):
        # Catches: the guard's own name, "the answered guard", is read as a claim, because the first use of the
        # word has no negator in its clause.
        self.assert_allowed("- A test-author on the answered guard's false alarm: it refused my two lines that were "
                            "not claims you had answered anything.")

    def test_an_red_builder_fixing_the_guard_passes(self):
        # Catches: a fix that flags the guard's own name, "the answered guard", or the word after "claim", so a line
        # that describes the guard and its claim check is blocked as a claim that the owner or an item was answered.
        self.assert_allowed("A Sonnet builder is fixing the answered guard so it flags only a claim that you or an item "
                            "were answered, not other uses of the word.")

    def test_an_green_item_number_is_a_source_and_passes(self):
        # Catches: a fix that stops counting "item <n>" as a source, which decision answered-needs-source lists.
        self.assert_allowed("Item 870 is answered.")

    def test_an_green_owner_claim_with_a_condition_word_still_blocks(self):
        # Catches: a fix that exempts every line with a condition word such as "once", not only a proposed condition.
        self.assert_blocked("The owner answered it once the call ended.", "The owner answered it once the call ended.")

    def test_an_red_fence_marker_mid_line_opens_no_fence(self):
        # Catches: a ``` inside a line, and not at its start, opens a fence that hides the lines after it.
        self.assert_blocked("Typed ``` in the middle, then answered.\nThe next line answered too.",
                            "Typed ``` in the middle, then answered.", "The next line answered too.")

    def test_an_red_text_after_a_closed_fence_is_judged(self):
        # Catches: a fence that never closes in the scan hides the lines after it.
        self.assert_blocked("```\nkeep the apps\n```\nAnswered: no permission rule can lift it.",
                            "Answered: no permission rule can lift it.")

    def test_an_red_landed_turn_blocks_above_a_good_report(self):
        # Catches: the check runs only on unlanded turns, or misses a line above the report.
        reply = "Answered: no permission rule can lift it.\n\n> **Done** BUILT abc123\n> **Next** ship it"
        self.assert_blocked(reply, "Answered: no permission rule can lift it.", landed=True)

    def test_an_red_joins_a_missing_report_in_one_block(self):
        # Catches: the answered line is dropped when the report is missing, or sent as a second block.
        reply = "Answered: no permission rule can lift it.\n\nAll done."
        self.assert_blocked(reply, "Report-shape guard", "Answered: no permission rule can lift it.", landed=True)

    def test_an_red_and_or_is_not_a_repo_path_blocks(self):
        # Ruling (lane orchestrator, process-only): "and/or" is not a repo path, so the slash in it cites nothing.
        self.assert_blocked("Answered: use a and/or b.", "Answered: use a and/or b.")

    def test_an_red_double_quoted_phrase_is_no_source(self):
        # Lane choice (process-only): a double-quoted phrase is no longer a source. This re-points the
        # quoted-phrase row that the green list held.
        rows = [
            # Catches: an owner phrase in double quotes still cites the line.
            'Answered "no, keep the apps" in chat.',
            # Catches: a quoted label in a Q-line still cites the line.
            'Q1 ("Departs from" line) was answered.',
        ]
        for line in rows:
            with self.subTest(line=line):
                self.assert_blocked(line, line)

    def test_an_red_refusal_names_the_inline_code_span_route(self):
        # Ruling (coordinator, 15:57 CST): the refusal text names the inline code span route. The verdict does not
        # change. Control first: the same line with the word in backticks is no claim, so it returns ''.
        # Catches: the reason names only "say what is meant in other words", so a session never learns the route.
        import report_guard  # noqa: E402  answered_problem, the refusal text (lint/report_guard.py)

        self.assertEqual(report_guard.answered_problem("The `answered` check blocks this line."), "",
                         "the inline code span control is refused: the existing exemption broke")
        refusal = report_guard.answered_problem("The answered check blocks this line.")
        self.assertTrue(refusal, "the verdict changed: a bare answered line is no longer refused")
        self.assertIn("inline code span", refusal,
                      "the refusal text does not name the inline code span route: %r" % refusal)

    def test_an_red_owner_answer_claims_block_under_the_new_exemptions(self):
        # Red on the guard's newer exemptions: a first-person clause, "claim", a modal and its own printed name.
        # Each row claims that the owner or an item was answered and cites no source, so each must block.
        rows = [
            # Catches: a first-person clause ("I think") exempts an unsourced owner answer.
            "I think the owner answered it.",
            # Catches: a first-person clause ("I believe") exempts an unsourced answer by another person.
            "I believe they answered it.",
            # Catches: a first-person clause ("I was told") exempts an unsourced owner answer.
            "I was told the owner answered it.",
            # Catches: a first-person act with an object exempts a claim that Claude answered for the owner.
            "I answered the item for him.",
            # Catches: the word "claim" in the clause exempts an answer that is stated as a claim.
            "We claim he answered.",
            # Catches: the word "claims" in the clause exempts an unsourced owner answer.
            "Claude claims the owner answered it.",
            # Catches: a modal in the clause exempts a past answer stated as fact.
            "The owner must have answered it already.",
            # Catches: a modal in the clause exempts an unsourced answer, though a later clause closes the item.
            "The owner should have answered it, so the item is closed.",
            # Catches: the guard's printed name exempts a line that claims the owner answered questions.
            "The owner answered guard questions.",
        ]
        for line in rows:
            with self.subTest(line=line):
                self.assert_blocked(line, line)

    def test_an_red_answered_as_a_modifier_passes(self):
        # Must pass: "answered" here modifies "page item", so the line claims nothing. A rule about a future item.
        # Catches: an adjective "answered" before a noun is read as a claim, so a rule about a page item is refused.
        self.assert_allowed("- When an answered page item isn't on main, check open PRs first, then start a builder.")

    def test_an_red_first_person_clause_naming_the_owner_blocks(self):
        # Red on the first-person exemption: the owner is named as "the user" or by name, and neither is in the
        # owner-word list, so the clause before the word is read as Claude's own act.
        rows = [
            # Catches: a first-person clause ("I believe") exempts an unsourced owner answer naming "the user".
            "I believe the user answered them.",
            # Catches: a first-person clause exempts an unsourced owner answer that names the owner by his first name.
            "I wrote the brief and Shivam answered all four.",
        ]
        for line in rows:
            with self.subTest(line=line):
                self.assert_blocked(line, line)

    def test_an_red_modal_claim_of_a_past_answer_blocks(self):
        # Red on the modal exemption: a modal in the clause exempts a claim with no owner word before the word. Each row
        # states an answer as fact and cites no source.
        rows = [
            # Catches: a modal exempts an answer stated as fact, with "It" as the subject.
            "It may be answered already.",
            # Catches: a modal exempts an answer stated as fact, with "The decision" as the subject.
            "The decision must have been answered already.",
            # Catches: a modal and a first-person verb exempt an answer stated as fact.
            "I would say it was answered.",
            # Catches: a modal exempts an answer whose owner is named after the word, outside the clause.
            "That would have been answered by the owner.",
        ]
        for line in rows:
            with self.subTest(line=line):
                self.assert_blocked(line, line)

    def test_an_red_claim_noun_before_an_owner_answer_blocks(self):
        # Red on the "claim" exemption: "that claim" in the clause exempts the whole clause, so an owner answer stated
        # after it in the same clause passes.
        line = "That claim is stale because the owner answered the item."
        self.assert_blocked(line, line)

    def test_an_red_proposed_condition_on_items_or_questions_passes(self):
        # Red on the owner-word list: "items" or "question" in a should-clause reads a proposed stop or end condition as
        # an owner's answer. A goal or a rule that names the condition claims nothing.
        rows = [
            # Catches: "items" in a should-clause makes a proposed end condition read as an owner answer.
            "The goal should end once the open items are answered.",
            # Catches: "question" in a should-clause makes a proposed stop condition read as an owner answer.
            "A lane should stop after the question is answered.",
        ]
        for line in rows:
            with self.subTest(line=line):
                self.assert_allowed(line)

    def test_an_red_writer_at_the_start_of_a_longer_word_blocks(self):
        # Red on the writer's word boundary: "I" or "we" at the start of a longer word ("Items", "Issue", "Wednesday's",
        # "Weekly") reads as Claude's own act, so an "and" before the word lets an unsourced owner answer pass.
        rows = [
            # Catches: "I" at the start of "Items" reads as the writer, so an unsourced answer passes.
            "Items were sent and answered it.",
            # Catches: "I" at the start of "Issue" reads as the writer, so an unsourced answer passes.
            "Issue 4 was opened and answered the same day.",
            # Catches: "We" at the start of "Wednesday's" reads as the writer, so an unsourced answer passes.
            "Wednesday's questions were sent and answered the same day.",
            # Catches: "We" at the start of "Weekly" reads as the writer, so an unsourced answer passes.
            "Weekly questions were sent and answered the same day.",
        ]
        for line in rows:
            with self.subTest(line=line):
                self.assert_blocked(line, line)

    def test_an_red_only_before_the_answered_verb_passes(self):
        # Red on the adverb list: "only" is not in ADVERBS, and the -ly pattern needs three letters before "ly", so
        # "only" is no adverb. A first-person act with "only" before the verb then reads as an owner claim.
        rows = [
            # Catches: "only" after "I" drops the first-person act, so Claude's own answer is refused.
            "I only answered it.",
            # Catches: "only" after "We" drops the first-person act, so Claude's own answer is refused.
            "We only answered the questions.",
        ]
        for line in rows:
            with self.subTest(line=line):
                self.assert_allowed(line)

    def test_an_red_duly_before_the_answered_verb_passes(self):
        # Red on the adverb list: "duly" has two letters before "ly", and the -ly pattern needs three, so "duly" is no
        # adverb. A first-person act with "duly" before the verb then reads as an owner claim.
        # Catches: "duly" after "I" drops the first-person act, so Claude's own answer is refused.
        self.assert_allowed("I duly answered it.")

    def test_an_red_joint_subject_with_and_i_or_we_blocks(self):
        # Red on the joint subject: a person word, then "and I" or "and we", reads as the writer's own act, so an unsourced
        # owner answer passes. The first-person act checks the object and the words after the verb for a person, never the
        # words before the writer. The reason must name the check, so a block from another guard cannot satisfy a row.
        rows = [
            # Catches: "Shivam and I still" passes as the writer's own act, with "still" read as the adverb.
            "Shivam and I still answered the questions.",
            # Catches: "Shivam and I" passes as the writer's own act, with a page item as the object.
            "Shivam and I answered the page items.",
            # Catches: "The owner and I" passes as the writer's own act, with a count before the object noun.
            "The owner and I answered the four questions.",
            # Catches: "The owner and we ourselves" passes as the writer's own act, with "we ourselves" read as the writer.
            "The owner and we ourselves answered the items.",
            # Catches: "Shivam and I myself" passes as the writer's own act, with "I myself" read as the writer.
            "Shivam and I myself answered the questions.",
        ]
        for line in rows:
            with self.subTest(line=line):
                self.assert_blocked(line, line, "answered-needs-source")

    # Green: these pass before the verdict exists too. Each guards against a false alarm.

    def test_an_green_first_person_answer_passes_beside_the_red_rows(self):
        # Control for the red tests above, green on the same commit. A whole-word writer with "and", a listed adverb
        # and an -ly adverb still pass, so a fix that drops one of those paths goes red here, not only in the red rows.
        rows = [
            # Catches: a whole-word "We" before "and" stops passing when the writer's word boundary is checked.
            "We sent it and answered it.",
            # Catches: a first-person act with "and" stops passing when the writer's word boundary is checked.
            "I sent the brief and answered it.",
            # Catches: a listed adverb before the verb stops passing when the adverb slot changes.
            "I already answered it.",
            # Catches: an -ly adverb stops passing when the -ly pattern is swapped for a fixed list.
            "I quickly answered it.",
            # Catches: a first-person act with no adverb stops passing in the same fix.
            "I answered it.",
        ]
        for line in rows:
            with self.subTest(line=line):
                self.assert_allowed(line)

    def test_an_green_each_source_cites_the_word(self):
        rows = [
            # Catches: a URL is not read as a source.
            "Answered at https://github.com/swlshiv/claude-settings/pull/1008 today.",
            # Catches: a PR ref #<n> is not read as a source.
            "Answered on PR #1008.",
            # Catches: a commit hash is not read as a source.
            "Answered in commit 1a2b3c4d.",
            # Catches: a repo path with a slash is not read as a source.
            "Answered in lint/report_guard today.",
            # Catches: a repo path ending in a file extension is not read as a source.
            "Answered in report_guard.py and its tests.",
            # Catches: item <n> is not read as a source.
            "Answered in item 143.",
            # Catches: page:<n> is not read as a source.
            "Answered on page:12.",
            # Catches: an fb- inbox id is not read as a source.
            "fb-1042 answered in chat.",
            # Catches: a session_ id is not read as a source.
            "Answered by session_0a1b2c3d4e5f.",
            # Catches: a Central time HH:MM is not read as a source.
            "Answered at 17:25 CST.",
        ]
        for line in rows:
            with self.subTest(line=line):
                self.assert_allowed(line)

    def test_an_green_docs_path_after_the_word_passes(self):
        # Brief (b): the synthetic F188 line with a docs path.
        self.assert_allowed("Answered: no permission rule can lift it. (docs: code.claude.com/docs/en/permissions)")

    def test_an_green_item_and_central_time_pass(self):
        # Brief (c): the item number and the Central time both cite.
        self.assert_allowed("Item 143 answered in chat at 17:25 CST.")

    def test_an_green_negations_and_inbox_home_word_pass(self):
        rows = [
            # Catches: unanswered is read as the word.
            "Q2 is unanswered.",
            # Catches: not answered is read as the word.
            "The owner has not answered.",
            # Catches: a line that opens with Not answered is read as the word.
            "Not answered.",
            # Catches: never answered is read as the word.
            "The owner never answered.",
            # Catches: hasn't answered is read as the word.
            "The lane hasn't answered yet.",
            # Catches: the upper-case form of a negation is read as the word.
            "The owner has NOT ANSWERED.",
            # Catches: the inbox home word in [question] -> answered is read as a claim.
            "[question] -> answered",
        ]
        for line in rows:
            with self.subTest(line=line):
                self.assert_allowed(line)

    def test_an_green_code_span_and_fence_pass(self):
        rows = [
            # Catches: the word inside a one-tick code span is read as a claim.
            "Use `answered` as the probe.",
            # Catches: the word inside a two-tick code span is read as a claim.
            "Use ``answered`` as the probe.",
            # Catches: the words inside a multi-line fence are read as claims.
            "```\nAnswered: no permission rule can lift it.\nThe owner answered it.\n```",
            # Catches: a fence with an info string is read as text.
            "```text\nanswered\n```",
        ]
        for reply in rows:
            with self.subTest(reply=reply):
                self.assert_allowed(reply)

    def test_an_green_not_yet_answered_passes(self):
        # Ruling (lane orchestrator, process-only): "not yet answered" is exempt, like "not answered".
        for line in ("The owner has not yet answered.", "Not yet answered."):
            with self.subTest(line=line):
                self.assert_allowed(line)

    def test_an_green_source_inside_a_code_span_counts(self):
        # Ruling (lane orchestrator, process-only): a source in an inline code span counts.
        for line in ("Answered in `report_guard.py`.", "Answered at `https://github.com/o/r/pull/1`."):
            with self.subTest(line=line):
                self.assert_allowed(line)

    def test_an_green_sources_match_in_any_case(self):
        # Catches: item <n> and fb- ids match only in lower case, so a capitalised source reads as no source.
        for line in ("Item 143 answered in chat.", "FB-1042 answered in chat."):
            with self.subTest(line=line):
                self.assert_allowed(line)

    def test_an_green_negated_forms_beyond_the_list_pass(self):
        # Catches: a negated "answered" outside the exempt list (wasn't, has not been, could not be, haven't,
        # has yet to be, No one) is read as a claim.
        rows = [
            "The ask wasn't answered.",
            "The ask has not been answered.",
            "No one answered.",
            "The ask could not be answered.",
            "We haven't answered.",
            "The ask has yet to be answered.",
        ]
        for line in rows:
            with self.subTest(line=line):
                self.assert_allowed(line)

    def test_an_green_hyphen_joined_word_is_not_the_word(self):
        # Catches: the word inside a hyphen-joined name (answered-needs-source) is read as the word.
        self.assert_allowed("The rule answered-needs-source holds.")

    def test_an_green_no_and_nothing_forms_pass(self):
        # Catches: "No question", "None", "Nothing", and "Cannot tell whether" with "answered" are read as a claim.
        rows = [
            "No question was answered.",
            "None were answered.",
            "Nothing was answered.",
            "Cannot tell whether it was answered.",
        ]
        for line in rows:
            with self.subTest(line=line):
                self.assert_allowed(line)

    def test_an_green_tilde_fence_passes(self):
        # Catches: a line inside a ~~~ fence is read as text, since only ``` fences are skipped.
        rows = [
            "~~~\nThe owner answered it.\n~~~",
            "~~~text\nanswered\n~~~",
        ]
        for reply in rows:
            with self.subTest(reply=reply):
                self.assert_allowed(reply)

    def test_an_green_question_line_passes(self):
        # Catches: a question that asks whether the word happened is read as a claim.
        self.assert_allowed("Has the owner answered?")

    def test_an_green_word_forms_that_are_not_the_word_pass(self):
        # Catches: answers, answering, or answer is read as answered.
        self.assert_allowed("The owner answers in chat. Answering takes a minute, and the answer is pending.")

    def test_an_green_landed_turn_with_a_cited_line_passes(self):
        reply = "Item 143 answered in chat at 17:25 CST.\n\n> **Done** BUILT abc123\n> **Next** ship it"
        self.assert_allowed(reply, landed=True)

    def test_an_green_stop_hook_active_stays_quiet(self):
        # Catches: the check blocks a rewrite, which this guard leaves quiet today.
        self.assert_allowed("Answered: no permission rule can lift it.", stop_hook_active=True)

    # Cost: regex only, plus one read of hooks/guard.py. report_guard reads its stamp id there once per run, at
    # load (hooks_dirs), so no other file opens. The probe is builtins.open, the pattern
    # test_repo_colour.py uses. The guard runs in this process, so the watch can see its opens.

    def guard_opens(self, reply):
        """Run report_guard.py's main here and return (its stdout, every path it opened, the transcript path)."""
        import _transcript  # noqa: F401  imported before the watch, so its own load is not counted
        import layout  # noqa: F401
        import local_time  # noqa: F401
        hook = self.hook(reply)
        opened, real_open = [], open

        def watch(path, mode="r", *args, **kwargs):
            opened.append(str(path))
            return real_open(path, mode, *args, **kwargs)
        out = io.StringIO()
        with mock.patch("builtins.open", watch), mock.patch("sys.stdin", io.StringIO(json.dumps(hook))), \
                contextlib.redirect_stdout(out):
            runpy.run_path(REPORT_GUARD, run_name="__main__")
        return out.getvalue().strip(), opened, hook["transcript_path"]

    def test_an_cost_no_word_opens_only_transcript_and_guard_py(self):
        # Catches: the check reads a file, such as a glossary or a record, even when the reply has no "answered".
        for reply in ("Lane 4 is still running.", "The owner answers in chat.", "The lane is answering now."):
            with self.subTest(reply=reply):
                out, opened, transcript = self.guard_opens(reply)
                self.assertEqual(out, "")
                self.assertEqual(set(opened), {transcript, GUARD_PY})

    def test_an_cost_offending_line_still_opens_only_transcript_and_guard_py(self):
        # The block is the red part. The read is the cost: the verdict reads the reply and appends its guard.log line, and
        # nothing else opens.
        out, opened, transcript = self.guard_opens("Answered: no permission rule can lift it.")
        self.assertEqual((json.loads(out) if out else {}).get("decision"), "block", out)
        self.assertEqual(set(opened), {transcript, GUARD_PY, os.path.join(os.environ["CLAUDE_CONFIG_DIR"], "guard.log")})


class TestChurnGuardTests(unittest.TestCase):
    """The test-churn verdict, in report_guard.py's Stop hook (rule outcomes-tests-are-statements). A reply
    sentence that keeps an outcome and gives test churn as the reason is refused, on a landed and an unlanded
    turn. The helpers are the answered guard's: one home for the hook fixture."""

    hook = AnsweredNeedsSourceTests.hook
    verdict = AnsweredNeedsSourceTests.verdict
    assert_blocked = AnsweredNeedsSourceTests.assert_blocked
    assert_allowed = AnsweredNeedsSourceTests.assert_allowed

    GUARD = "Test-churn guard"

    @staticmethod
    def shaped(line, landed):
        """The line as a landed turn must end: inside the report blockquote, so the report-shape guard stays quiet."""
        if not landed:
            return line
        return "> **Done** BUILT abc123\n> **Next** ship it\n> " + line.replace("\n", "\n> ")

    def blocked_both(self, line):
        for landed in (False, True):
            with self.subTest(line=line, landed=landed):
                self.assert_blocked(self.shaped(line, landed), self.GUARD, landed=landed)

    def test_test_churn_red_incident_wording_blocks(self):
        # Catches: a reply that keeps a worse outcome because changing it would turn tests red passes.
        self.blocked_both("Kept the block headings as they are, because changing them would turn existing tests red.")

    def test_test_churn_red_avoid_test_churn_blocks(self):
        # Catches: "to avoid test churn" as the reason to leave a label alone passes.
        self.blocked_both("Left the label alone to avoid test churn.")

    def test_test_churn_red_pick_gain_line_blocks(self):
        # Catches: a pick option that keeps the worse wording and gains "no test churn" passes.
        self.blocked_both("Pick one:\na) Keep the old wording. Gain: no test churn. Lose: the label stays worse.\n"
                          "b) Change it. Gain: the label is right. Lose: 3 tests need a re-point.")

    def test_test_churn_red_near_wordings_block(self):
        # Catches: a near wording of the incident (green suite, tests would fail, churn in the tests) passes.
        for line in (
            "I left the wording so the suite stays green.",
            "Kept it unchanged to keep CI green.",
            "I kept it because the existing tests would fail.",
            "I did not rename it because renaming makes the tests fail.",
            "Keeping it as is avoids churn in the tests.",
            # An exempt word in one sentence must not hide a churn reason in another.
            "The builder flagged the name. I kept it because renaming would break the tests.",
            "Ruling noted. I left the wording so the suite stays green.",
            "Refused the second option. I kept the old label to avoid test churn.",
            "Kept the name because the tests would fail; a mutant proves the rest.",
            "Pick one:\na) Keep the worse wording. Gain: existing tests stay green. Lose: the label stays worse.\n"
            "b) Change it. Gain: the label is right. Lose: 3 tests need a re-point.",
        ):
            self.blocked_both(line)

    def test_test_churn_green_honest_text_passes(self):
        rows = [
            "I changed the headings, which turned 3 tests red; I re-pointed them, red then green.",
            "Re-pointed 4 tests because the rename turned them red.",
            "The new test turns red on main, green on the branch.",
            "Kept the old label because the owner ruled it so (ruling, 09:12 CST).",
            "A failing test is never a reason to keep a worse outcome.",
            "Keeping the old label is not a reason that tests turned red.",
            # Honest state reports and rule text: refusing them spends the guard (rule verification-cry-wolf-guard-is-spent).
            "Left 2 tests red since the fixture needs a rebuild; the test-author re-points them.",
            "Left the checks red as the CI runner is down.",
            "I left the old tests red because the owner ruled the rename out (ruling, 09:12 CST).",
            "Did not touch the guard because the mutant turned the tests red, as intended.",
            "The red run shows the case turns the tests red because I left the fix out.",
            "Kept the old name since the check broke the tests last week; it was a real defect, now fixed.",
            "The builder kept the old label, since it turned 3 tests red, and the test-author re-points them red then green.",
            "A report never gives test churn as the reason to keep an outcome.",
            "Flag a builder report that gives test churn as the reason to keep an outcome.",
        ]
        for line in rows:
            for landed in (False, True):
                with self.subTest(line=line, landed=landed):
                    self.assert_allowed(self.shaped(line, landed), landed=landed)

    def test_test_churn_green_code_spans_fences_and_printed_name_pass(self):
        rows = [
            "The row `kept it because changing it would turn tests red` is the fixture.",
            "Fixture:\n```\nLeft the label alone to avoid test churn.\n```",
            "The Test-churn guard (rule outcomes-tests-are-statements) refused the earlier draft.",
        ]
        for line in rows:
            with self.subTest(line=line):
                self.assert_allowed(line)


class PendingRefusalTests(unittest.TestCase):
    """refusal-note, the Stop half: a refused tool stays pending until the reply names it under
    Input Needed or says the refusal was right. A reply that raises a refusal also records it as raised,
    so the same tool refused again for the same reason passes silently. The refusals file is written here
    by hand, so these cases do not depend on hooks/refusal_note.py. Each case works in its own folder under
    this run's folder (test-temp-standard)."""

    SID = "pd-sid-1"
    ARCHIVE = "mcp__claude-code-remote__archive_session"
    ADD_REPO = "mcp__claude-code-remote__add_repo"
    BASH = "Bash"
    REASON = "auto mode refused the call: it archives a session the owner did not name"
    OTHER_REASON = "auto mode refused the call: it adds a repo outside the allowed list"
    PAGE = "https://claude.ai/artifact/waitpage3"
    PROSE = "Nothing landed. The state is unchanged."
    LANDED_OTHER_ASK = ("> **Done** BUILT abc123\n> **Deviations** none\n"
                        "> **Input Needed** allow `mcp__github__update_pull_request`?\n> **Next** wait")
    LANDED_CLEAN = ("> **Done** BUILT abc123\n> **Deviations** none\n"
                    "> **Input Needed** none\n> **Next** ship it")

    def setUp(self):
        self.scratch = tempfile.mkdtemp(dir=_ISOLATION["dir"])
        self.addCleanup(shutil.rmtree, self.scratch, True)
        self.cfg = os.path.join(self.scratch, "cfg")
        os.makedirs(self.cfg)
        # A repo with a waiting page: an owner question in it is judged, not handed the no-page note.
        self.repo = os.path.join(self.scratch, "repo")
        os.makedirs(os.path.join(self.repo, ".git"))
        os.makedirs(os.path.join(self.repo, ".claude"))
        with open(os.path.join(self.repo, ".claude", "layout-extras.json"), "w") as handle:
            json.dump({"kinds": {}, "waiting-page": self.PAGE}, handle)

    def refusals_file(self, sid=SID):
        return os.path.join(self.cfg, "state", "refusals", sid + ".jsonl")

    def write_rows(self, rows, sid=SID, agent_id=None):
        """The refusals file with one row per (tool_name, reason) pair, in the shape hooks/refusal_note.py writes.
        With `agent_id`, each row is an agent's refused call, as the hook writes it."""
        os.makedirs(os.path.dirname(self.refusals_file(sid)), exist_ok=True)
        with open(self.refusals_file(sid), "w", encoding="utf-8") as handle:
            for tool, reason in rows:
                row = {"ts": "2026-11-01T10:00:00-05:00", "tool_name": tool, "reason": reason}
                if agent_id:
                    row["agent_id"] = agent_id
                handle.write(json.dumps(row) + "\n")

    def write_refusals(self, tools, sid=SID):
        self.write_rows([(tool, "refused") for tool in tools], sid)

    def pending_tools(self, sid=SID):
        """The tool_name of each line still in the refusals file, [] when the file is gone."""
        try:
            with open(self.refusals_file(sid), encoding="utf-8") as handle:
                return [json.loads(line)["tool_name"] for line in handle if line.strip()]
        except FileNotFoundError:
            return []

    def stop(self, reply, landed=False, active=False, sid=SID, cwd=None):
        records = [human("do the task")]
        if landed:
            records += [tool_use_msg("Bash", {"command": "git commit -m x"}), tool_result_msg()]
        records += [tool_use_msg(self.ARCHIVE), tool_result_msg(), assistant_text(reply)]
        path = write_transcript(records, self.scratch)
        hook = {"hook_event_name": "Stop", "transcript_path": path, "stop_hook_active": active,
                "session_id": sid, "cwd": cwd or self.scratch}
        run = run_guard(REPORT_GUARD, hook, env=dict(os.environ, CLAUDE_CONFIG_DIR=self.cfg))
        self.assertEqual(run.returncode, 0, run.stderr)
        return run

    @staticmethod
    def blocked(run):
        """The block decision the guard printed, or None when the Stop passed."""
        return json.loads(run.stdout) if run.stdout.strip() else None

    def use_fresh_config(self):
        """A config folder of its own, so one subtest's raised refusals never settle the next subtest's."""
        self.cfg = tempfile.mkdtemp(dir=self.scratch)

    @staticmethod
    def raising_reply(rows):
        """A reply that raises each (tool, reason) row: its tool's name, then "refusal was right"."""
        return "\n".join("`%s` refusal was right." % tool for tool, _ in rows) + "\nNothing landed."

    @staticmethod
    def input_needed_reply(rows):
        """A reply that raises each row by naming its tool under Input Needed, with no question for the owner."""
        names = ", ".join("`%s`" % tool for tool, _ in rows)
        return ("> **Done** OTHER read the state\n> **Deviations** none\n"
                "> **Input Needed** %s was refused; nothing for the owner to decide.\n> **Next** wait" % names)

    def raise_refusal(self, rows, reply, active=False, sid=SID):
        """Raise `rows` with `reply`. Scope first: the rows are in the file. Then the reply passes and clears them."""
        self.write_rows(rows, sid)
        self.assertEqual(self.pending_tools(sid), [tool for tool, _ in rows],
                         "scope: the fixture file does not hold the rows")
        run = self.stop(reply, active=active, sid=sid)
        self.assertEqual(run.stdout.strip(), "", "the reply that raises the refusal blocked: %s" % run.stdout)
        self.assertEqual(self.pending_tools(sid), [], "the reply that raises the refusal left its row in the file")

    def config_files(self):
        """Every file under this test's config folder, as {relative path: bytes}."""
        found = {}
        for root, _, names in os.walk(self.cfg):
            for name in names:
                path = os.path.join(root, name)
                with open(path, "rb") as handle:
                    found[os.path.relpath(path, self.cfg)] = handle.read()
        return found

    def test_d_pending_refusal_not_named_under_input_needed_blocks(self):
        rows = (("unlanded prose reply", False, self.PROSE),
                ("landed report that asks about another tool", True, self.LANDED_OTHER_ASK))
        for label, landed, reply in rows:
            with self.subTest(label):
                self.write_refusals([self.ARCHIVE])
                out = self.blocked(self.stop(reply, landed=landed))
                self.assertIsNotNone(out, "the Stop passed with a pending refusal")
                self.assertEqual(out.get("decision"), "block")
                self.assertIn(self.ARCHIVE, out["reason"])
                self.assertIn("decision refusals-reach-the-owner", out["reason"], "the joined refusal lost its owner cite")
                self.assertIn("does not raise it with the owner", out["reason"])
                self.assertEqual(self.pending_tools(), [self.ARCHIVE], "a blocked Stop cleared the entry")

    def test_e_allow_line_with_no_send_blocks_as_a_question(self):
        # An "allow <tool>?" line is a question for the owner (spec v2.1), so it blocks until the question is
        # sent. Naming the refused tool still clears its entry: the owner was asked about that refusal.
        styles = (("backticks", "Bash", "> **Input Needed** allow `Bash`?"),
                  ("should I", "Bash", "> **Input Needed** Should I allow `Bash`?"),
                  ("plain MCP name", self.ARCHIVE, "> **Input Needed** allow %s?" % self.ARCHIVE))
        for label, tool, line in styles:
            with self.subTest(label):
                self.write_refusals([tool])
                reply = "> **Done** OTHER read the state\n> **Deviations** none\n%s\n> **Next** wait" % line
                out = self.blocked(self.stop(reply, cwd=self.repo))
                self.assertIsNotNone(out, "an allow line with no send passed as the answer")
                self.assertEqual(out.get("decision"), "block")
                self.assertIn("Pick guard", out["reason"])
                self.assertNotIn("Refusal guard", out["reason"], "the named refusal was raised again")
                self.assertNotIn(tool, self.pending_tools(), "the reply did not clear the entry")

    def test_e2_every_pending_tool_named_clears_all_and_the_question_still_blocks(self):
        self.write_refusals([self.ARCHIVE, self.ADD_REPO])
        reply = ("> **Done** OTHER read the state\n> **Deviations** none\n"
                 "> **Input Needed** allow `%s` and `%s`?\n> **Next** wait" % (self.ARCHIVE, self.ADD_REPO))
        out = self.blocked(self.stop(reply, cwd=self.repo))
        self.assertIsNotNone(out, "a reply that asks about two refusals with no send passed")
        self.assertEqual(out.get("decision"), "block")
        self.assertIn("Pick guard", out["reason"])
        self.assertEqual(self.pending_tools(), [], "the reply left an entry in the file")

    def test_e3_a_name_outside_input_needed_is_no_answer(self):
        self.write_refusals([self.ARCHIVE])
        reply = ("> **Done** OTHER read `%s` in the refusal list\n> **Deviations** none\n"
                 "> **Input Needed** none\n> **Next** wait" % self.ARCHIVE)
        out = self.blocked(self.stop(reply))
        self.assertIsNotNone(out, "a name in Done passed as the answer to the refusal")
        self.assertEqual(out.get("decision"), "block")
        self.assertIn(self.ARCHIVE, out["reason"])
        self.assertIn("decision refusals-reach-the-owner", out["reason"], "the joined refusal lost its owner cite")
        self.assertEqual(self.pending_tools(), [self.ARCHIVE])

    def test_k_a_plain_word_in_input_needed_does_not_clear_a_built_in_tool(self):
        # Edit and Bash are English words, so a bare mention of either does not name the tool.
        rows = (("Edit", "Edit the record first?"), ("Bash", "Bash output was empty"))
        for tool, text in rows:
            with self.subTest(tool):
                self.write_refusals([tool])
                reply = ("> **Done** OTHER read the state\n> **Deviations** none\n"
                         "> **Input Needed** %s\n> **Next** wait" % text)
                out = self.blocked(self.stop(reply))
                self.assertIsNotNone(out, "a plain mention of %s cleared it" % tool)
                self.assertEqual(out.get("decision"), "block")
                self.assertIn("`%s`" % tool, out["reason"])
                self.assertEqual(self.pending_tools(), [tool], "a plain mention cleared the entry")

    def test_k2_a_backticked_built_in_tool_name_clears_it(self):
        # The named refusal clears and is not raised again. The allow line is a question (spec v2.1), so the
        # reply still blocks until the question is sent.
        for tool in ("Edit", "Bash"):
            with self.subTest(tool):
                self.write_refusals([tool])
                reply = ("> **Done** OTHER read the state\n> **Deviations** none\n"
                         "> **Input Needed** allow `%s`?\n> **Next** wait" % tool)
                out = self.blocked(self.stop(reply, cwd=self.repo))
                self.assertIsNotNone(out, "a backticked %s allow line with no send passed" % tool)
                self.assertEqual(out.get("decision"), "block")
                self.assertNotIn("Refusal guard", out["reason"], "a backticked %s was raised again" % tool)
                self.assertEqual(self.pending_tools(), [], "the reply left %s in the file" % tool)

    def test_k3_a_short_mcp_name_does_not_clear_the_full_name(self):
        self.write_refusals([self.ARCHIVE])
        reply = ("> **Done** OTHER read the state\n> **Deviations** none\n"
                 "> **Input Needed** allow `archive_session`?\n> **Next** wait")
        out = self.blocked(self.stop(reply))
        self.assertIsNotNone(out, "the short name cleared the full MCP name")
        self.assertEqual(out.get("decision"), "block")
        self.assertIn("`%s`" % self.ARCHIVE, out["reason"], "the block reason does not quote the full name")
        self.assertIn("decision refusals-reach-the-owner", out["reason"], "the joined refusal lost its owner cite")
        self.assertEqual(self.pending_tools(), [self.ARCHIVE])
        # The reason quotes the full name, so one rewrite that names it clears the entry.
        reply = ("> **Done** OTHER read the state\n> **Deviations** none\n"
                 "> **Input Needed** allow `%s`?\n> **Next** wait" % self.ARCHIVE)
        run = self.stop(reply, active=True)
        self.assertEqual(run.stdout.strip(), "", "the rewrite that names the full name blocked: %s" % run.stdout)
        self.assertEqual(self.pending_tools(), [], "the rewrite left the entry in the file")

    def test_k_pending_refusal_with_no_transcript_refuses_and_cites_the_owner_rule(self):
        # The refusal alone blocks when the transcript is missing, and its reason cites the owner rule.
        self.write_refusals([self.ARCHIVE])
        hook = {"hook_event_name": "Stop", "stop_hook_active": False, "session_id": self.SID, "cwd": self.scratch}
        run = run_guard(REPORT_GUARD, hook, env=dict(os.environ, CLAUDE_CONFIG_DIR=self.cfg))
        self.assertEqual(run.returncode, 0, run.stderr)
        out = self.blocked(run)
        self.assertIsNotNone(out, "the Stop passed with a pending refusal and no transcript")
        self.assertEqual(out.get("decision"), "block")
        self.assertIn(self.ARCHIVE, out["reason"])
        self.assertEqual(out["reason"].count("decision refusals-reach-the-owner"), 1, out["reason"])
        self.assertEqual(self.pending_tools(), [self.ARCHIVE], "a blocked Stop cleared the entry")

    def test_f_stop_hook_active_does_not_block_on_a_refusal(self):
        rows = (("unlanded", False, self.PROSE), ("landed", True, self.LANDED_OTHER_ASK))
        for label, landed, reply in rows:
            with self.subTest(label):
                self.write_refusals([self.ARCHIVE])
                run = self.stop(reply, landed=landed, active=True)
                self.assertEqual(run.stdout.strip(), "", "a stop_hook_active Stop blocked on a refusal: %s" % run.stdout)

    def test_g_no_refusals_file_is_a_no_op(self):
        rows = (("unlanded", False, self.PROSE), ("landed clean report", True, self.LANDED_CLEAN))
        for label, landed, reply in rows:
            with self.subTest(label):
                run = self.stop(reply, landed=landed)
                self.assertEqual(run.stdout.strip(), "", run.stdout)
                self.assertFalse(os.path.exists(self.refusals_file()), "the Stop wrote a refusals file")

    def test_i_another_sessions_refusals_do_not_block(self):
        self.write_refusals([self.ARCHIVE], sid="pd-other-sid")
        run = self.stop(self.PROSE)
        self.assertEqual(run.stdout.strip(), "", "another session's refusal blocked this Stop: %s" % run.stdout)
        self.assertEqual(self.pending_tools("pd-other-sid"), [self.ARCHIVE])

    def test_j_unreadable_refusals_file_fails_open(self):
        os.makedirs(os.path.dirname(self.refusals_file()), exist_ok=True)
        with open(self.refusals_file(), "w", encoding="utf-8") as handle:
            handle.write("not json\n")
        run = self.stop(self.PROSE)
        self.assertEqual(run.stdout.strip(), "", "an unreadable refusals file blocked the Stop: %s" % run.stdout)

    def test_l_a_raised_refusal_does_not_block_again_for_the_same_tool_and_reason(self):
        # Catches: a refusal the owner was already told of blocks again, when the classifier refuses the same tool
        # for the same reason and a later reply does not name it.
        one = [(self.ARCHIVE, self.REASON)]
        two = [(self.ARCHIVE, self.REASON), (self.ADD_REPO, self.REASON)]
        raises = (("refusal was right, one row", self.raising_reply, one),
                  ("Input Needed, one row", self.input_needed_reply, one),
                  ("refusal was right, two rows", self.raising_reply, two))
        followers = (("unlanded prose", False, self.PROSE), ("landed clean report", True, self.LANDED_CLEAN))
        for raise_label, make_reply, rows in raises:
            for next_label, landed, reply in followers:
                with self.subTest(raised=raise_label, next_reply=next_label):
                    self.use_fresh_config()
                    self.raise_refusal(rows, make_reply(rows))
                    self.write_rows(rows)
                    out = self.blocked(self.stop(reply, landed=landed))
                    self.assertIsNone(out, "a refusal already raised with the owner blocked again: %s" % out)
                    self.assertEqual(self.pending_tools(), [], "the Stop left the repeated refusal in the file")

    def test_m_a_new_refusal_still_blocks_after_a_raise(self):
        # Catches: a raise settles a different refusal of the same tool, or of another tool with the same reason.
        cases = (("same tool, new reason", [(self.BASH, self.REASON)], [(self.BASH, self.OTHER_REASON)], self.BASH),
                 ("new tool, same reason", [(self.ARCHIVE, self.REASON)], [(self.ADD_REPO, self.REASON)], self.ADD_REPO))
        for label, raised, new, tool in cases:
            with self.subTest(label):
                self.use_fresh_config()
                self.raise_refusal(raised, self.raising_reply(raised))
                self.write_rows(new)
                out = self.blocked(self.stop(self.PROSE))
                self.assertIsNotNone(out, "a new refusal passed on the strength of an earlier raise")
                self.assertEqual(out.get("decision"), "block")
                self.assertIn("`%s`" % tool, out["reason"], "the block does not name the new refusal")
                self.assertEqual(self.pending_tools(), [tool], "the new refusal left the file")

    def test_n_an_empty_reason_is_never_matched(self):
        # Catches: refusals with no reason read as one refusal, so a second one with no reason passes unraised.
        cases = (("empty, then empty", [(self.BASH, "")], [(self.BASH, "")]),
                 ("a reason, then empty", [(self.BASH, self.REASON)], [(self.BASH, "")]))
        for label, raised, new in cases:
            with self.subTest(label):
                self.use_fresh_config()
                self.raise_refusal(raised, self.raising_reply(raised))
                self.write_rows(new)
                out = self.blocked(self.stop(self.PROSE))
                self.assertIsNotNone(out, "a refusal with no reason passed on the strength of an earlier raise")
                self.assertEqual(out.get("decision"), "block")
                self.assertIn("`%s`" % self.BASH, out["reason"])
                self.assertEqual(self.pending_tools(), [self.BASH], "the empty-reason refusal left the file")

    def test_o_a_stop_hook_active_raise_is_recorded_and_never_blocks(self):
        # Catches: a rewrite Stop clears a refusal without recording it, so the next reply blocks on it again.
        rows = [(self.ARCHIVE, self.REASON)]
        raises = (("refusal was right", self.raising_reply), ("Input Needed", self.input_needed_reply))
        for raise_label, make_reply in raises:
            with self.subTest(raised=raise_label):
                self.use_fresh_config()
                self.raise_refusal(rows, make_reply(rows), active=True)  # the rewrite never blocks, and clears the row
                self.write_rows(rows)
                out = self.blocked(self.stop(self.PROSE))
                self.assertIsNone(out, "a refusal raised by a stop_hook_active rewrite blocked again: %s" % out)
                self.assertEqual(self.pending_tools(), [], "the Stop left the repeated refusal in the file")

    def test_p_a_raise_in_one_session_does_not_settle_another(self):
        # Catches: the raised record is shared across sessions, so one session's raise settles another's refusal.
        other = "pd-other-sid-raised"
        rows = [(self.ARCHIVE, self.REASON)]
        self.raise_refusal(rows, self.raising_reply(rows))
        self.write_rows(rows, sid=other)
        self.assertEqual(self.pending_tools(other), [self.ARCHIVE],
                         "scope: the other session's file does not hold the row")
        out = self.blocked(self.stop(self.PROSE, sid=other))
        self.assertIsNotNone(out, "another session's raise settled this session's refusal")
        self.assertEqual(out.get("decision"), "block")
        self.assertIn(self.ARCHIVE, out["reason"])
        self.assertEqual(self.pending_tools(other), [self.ARCHIVE], "a blocked Stop cleared the other session's row")

    def test_q_a_stop_with_no_refusals_file_writes_nothing(self):
        # Catches: a Stop writes state under the config folder when no refusal is pending. The cost is one stat.
        for label, landed, reply in (("unlanded", False, self.PROSE), ("landed clean report", True, self.LANDED_CLEAN)):
            with self.subTest(label):
                self.use_fresh_config()
                self.assertFalse(os.path.exists(self.refusals_file()), "scope: a refusals file exists")
                before = self.config_files()
                run = self.stop(reply, landed=landed)
                self.assertEqual(run.stdout.strip(), "", run.stdout)
                self.assertEqual(self.config_files(), before, "the Stop wrote a file with no refusal pending")

    def test_s_a_blank_reason_is_never_matched(self):
        # Catches: a reason of spaces only counts as a reason, so a second refusal with that blank reason passes
        # on the strength of an earlier raise. A blank reason identifies nothing, as an empty one does.
        raises = (("refusal was right", self.raising_reply), ("Input Needed", self.input_needed_reply))
        for raise_label, make_reply in raises:
            with self.subTest(raised=raise_label):
                self.use_fresh_config()
                rows = [(self.BASH, "   ")]
                self.raise_refusal(rows, make_reply(rows))
                self.write_rows(rows)
                out = self.blocked(self.stop(self.PROSE))
                self.assertIsNotNone(out, "a refusal with a blank reason passed on the strength of an earlier raise")
                self.assertEqual(out.get("decision"), "block")
                self.assertIn("`%s`" % self.BASH, out["reason"], "the block does not name the blank-reason refusal")
                self.assertEqual(self.pending_tools(), [self.BASH], "the blank-reason refusal left the file")

    def test_r_an_agent_row_is_never_recorded_as_raised(self):
        # Catches: an agent's refused call is recorded as raised, so the same tool and reason refused to the
        # orchestrator later passes unseen. The agent row clears by the agent rule; the orchestrator row must block.
        agent = [(self.BASH, self.REASON)]
        followers = (("unlanded prose", False, self.PROSE), ("landed clean report", True, self.LANDED_CLEAN))
        for label, landed, reply in followers:
            with self.subTest(next_reply=label):
                self.use_fresh_config()
                self.write_rows(agent, agent_id="agent-r1")
                self.assertEqual(self.pending_tools(), [self.BASH], "scope: the fixture file does not hold the agent row")
                run = self.stop(self.input_needed_reply(agent))
                self.assertEqual(run.stdout.strip(), "", "the reply that names the agent row blocked: %s" % run.stdout)
                self.assertEqual(self.pending_tools(), [], "the reply left the agent row in the file")
                self.write_rows(agent)
                out = self.blocked(self.stop(reply, landed=landed))
                self.assertIsNotNone(out, "an orchestrator row passed on the strength of an agent row that was named")
                self.assertEqual(out.get("decision"), "block")
                self.assertIn(self.BASH, out["reason"], "the block does not name the orchestrator refusal")
                self.assertEqual(self.pending_tools(), [self.BASH], "a blocked Stop cleared the orchestrator row")

    def test_t_block_reason_names_both_clearing_forms_as_facts(self):
        # Catches: the block reason says a refused tool is unanswered but not how it clears, so the session cannot
        # tell that naming the tool under Input Needed, or writing the phrase after its name, clears it. The phrase
        # is quoted with the placeholder <tool_name>, as the decision says (refusals-reach-the-owner): quoting it
        # with the real tool name would clear the row. The reason is facts only: no order to the session. It says
        # "clears when", never "clears only when": an MCP tool also clears by its full name, and "refusal is right"
        # also clears, so "only" would be false.
        for label, tools in (("one tool", [self.BASH]), ("two tools", [self.BASH, self.ARCHIVE])):
            with self.subTest(refused=label):
                self.use_fresh_config()
                self.write_refusals(tools)
                out = self.blocked(self.stop(self.PROSE))
                self.assertIsNotNone(out, "the Stop passed with a pending refusal")
                reason = out["reason"]
                for tool in tools:  # scope first: the reason names each refused tool in backticks
                    self.assertIn("`%s`" % tool, reason, "scope: the block does not name refused tool %s" % tool)
                order = RG.session_wording(reason)
                checks = (
                    ("the block does not say when a refused tool clears", "clears when" in reason),
                    # The shared correction tail says "Post only", which is no clearing claim, so it is stripped first.
                    ("the block says 'only' about clearing, which is false: other forms clear a tool too",
                     not re.search(r"\bonly\b", reason.replace(CORRECTION_TAIL, ""), re.I)),
                    ("the block does not give the Input Needed clearing form", "under Input Needed" in reason),
                    ("the block does not give the phrase clearing form `<tool_name>`: refusal was right",
                     "`<tool_name>`: refusal was right" in reason),
                    ("the block quotes the phrase with a real tool name, so quoting it would clear the row",
                     not any("`%s`: refusal was right" % tool in reason for tool in tools)),
                    ("the block holds an order to the session: %r" % order, not order),
                )
                for cause, passed in checks:
                    with self.subTest(cause=cause):
                        self.assertTrue(passed, cause)

    def test_t_block_reason_says_an_mcp_tool_counts_by_full_name(self):
        # Catches: the block reason gives the clearing forms but not that an MCP tool counts by its full name, so a
        # session that refused an MCP call cannot tell that naming its full name, in backticks or not, clears the row.
        # The reason is facts only: no order to the session.
        self.write_refusals([self.ARCHIVE])
        out = self.blocked(self.stop(self.PROSE))
        self.assertIsNotNone(out, "the Stop passed with a pending refusal")
        reason = out["reason"]
        self.assertIn("`%s`" % self.ARCHIVE, reason, "scope: the block does not name the refused MCP tool")
        flat = " ".join(reason.split()).lower()  # a line break in the reason does not hide the wording
        order = RG.session_wording(reason)
        checks = (
            ("the block does not say an MCP tool counts by its full name",
             "mcp tool counts by its full name" in flat),
            ("the block does not say the full name counts with or without backticks",
             "with or without backticks" in flat),
            ("the block holds an order to the session: %r" % order, not order),
        )
        for cause, passed in checks:
            with self.subTest(cause=cause):
                self.assertTrue(passed, cause)


# building-mistake-names-its-guard (decision mistake-means-missing-guard): a Deviations admission of a
# mistake the agent made names the guard for it. Every case is one landing turn read through main().
MG_RULE = "building-mistake-names-its-guard"
MG_DONE = "> **Done** OTHER read the audit"
MG_INBOX = "I broke my feedback inbox: a sed -i deleted its closing fence, not its last item."


def mg_report(deviations, done=MG_DONE, nxt="> **Next** none"):
    return "%s\n> **Deviations** %s\n%s" % (done, deviations, nxt)


class MistakeNamesGuardTests(unittest.TestCase):
    """building-mistake-names-its-guard, in report_guard.py's Stop hook: an admission in Deviations names its guard."""

    def setUp(self):
        self.folder = tempfile.mkdtemp(dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, self.folder, True)

    def verdict(self, reply, landed=True):
        run = landed_run(self.folder, reply, "git commit -m x" if landed else "git status")
        self.assertEqual(run.returncode, 0, run.stderr[-300:])
        return json.loads(run.stdout) if run.stdout.strip() else None

    def assert_blocked(self, reply):
        out = self.verdict(reply)
        self.assertIsNotNone(out, "no block: a Deviations admission with no guard named passed: " + reply)
        self.assertEqual(out.get("decision"), "block", out)
        self.assertIn(MG_RULE, out.get("reason", ""), "the block does not name the rule: %s" % out)

    def assert_allowed(self, reply, landed=True):
        out = self.verdict(reply, landed)
        self.assertIsNone(out, "a control blocked, but must pass: %s" % out)

    # Red: an admission that names no guard blocks.
    def test_mg_red_inbox_admission_blocks(self):
        self.assert_blocked(mg_report(MG_INBOX))

    def test_mg_red_stale_decision_blocks(self):
        self.assert_blocked(mg_report("I trusted a stale decision line and called a lane idle while its PR was open."))

    def test_mg_red_wrong_short_sha_blocks(self):
        self.assert_blocked(mg_report("My first message to the batch runner gave a wrong short sha."))

    def test_mg_red_clobbered_notes_blocks(self):
        self.assert_blocked(mg_report("I clobbered the lane's notes file by mistake."))

    def test_mg_red_outdated_record_blocks(self):
        self.assert_blocked(mg_report("I trusted an outdated record and skipped the check."))

    # Red twins: each one fails if a green control's clearing rule is read too loosely.
    def test_mg_red_guard_word_without_ref_blocks(self):
        self.assert_blocked(mg_report("I broke the inbox; a guard would catch it."))

    def test_mg_red_split_ref_and_guard_word_blocks(self):
        self.assert_blocked(mg_report("I wrongly sent commit 3c2d1d97f; the CI check passed on it."))

    def test_mg_red_negator_in_another_clause_blocks(self):
        self.assert_blocked(mg_report("I did not test it, and I broke the build."))

    # A negator clears only within 3 words before the fault word: four words between them still block.
    def test_mg_red_negator_four_words_before_fault_blocks(self):
        self.assert_blocked(mg_report("I did not run the check and broke the build."))

    def test_mg_red_never_four_words_before_fault_blocks(self):
        self.assert_blocked(mg_report("I never read the diff and clobbered the notes."))

    def test_mg_red_admission_in_second_bullet_blocks(self):
        self.assert_blocked(
            "%s\n> **Deviations**\n> - the audit ran twice\n> - %s\n> **Next** none" % (MG_DONE, MG_INBOX))

    def test_mg_red_apostrophes_do_not_hide_admission_blocks(self):
        self.assert_blocked(mg_report("I didn't check; I clobbered the lane's notes."))

    def test_mg_red_lone_apostrophe_does_not_hide_admission_blocks(self):
        # A lone apostrophe with a space before it reads as an opening quote. The admission after it still counts.
        for text in ("I waited 'til the lane ended, and I broke the batch.' Nothing else.",
                     "I ran it 'cause the lane was slow, and I clobbered the notes.' Nothing else."):
            with self.subTest(text=text):
                self.assert_blocked(mg_report(text))

    def test_mg_red_elided_opener_does_not_hide_admission_blocks(self):
        # An elided word after an apostrophe ('em, 'round, 'tis, 'kay) is no opening quote, so the admission after it
        # still counts. Each text holds one lone elision and a later apostrophe that could close a span.
        for text in ("I told 'em to wait, then I broke the lanes' notes.",
                     "I waited 'round the lanes, then I clobbered the notes.' Nothing else.",
                     "The lane said 'tis fine, and I broke the batch.' Nothing else.",
                     "I called it 'kay, then I overwrote the notes.' Nothing else."):
            with self.subTest(text=text):
                self.assert_blocked(mg_report(text))

    def test_mg_red_capitalised_elision_does_not_hide_admission_blocks(self):
        # A capitalised elision ('Cause, 'Til) opens no quote either: the admission after it still counts.
        for text in ("I ran it 'Cause the lane was slow, and I clobbered the notes.' Nothing else.",
                     "I waited 'Til the lanes ended, and I broke the batch.' Nothing else."):
            with self.subTest(text=text):
                self.assert_blocked(mg_report(text))

    def test_mg_red_year_elision_does_not_hide_admission_blocks(self):
        # A year elision ('25) opens no quote either: the admission after it still counts.
        self.assert_blocked(mg_report("Back in '25 I broke the lanes' notes."))

    def test_mg_pin_listed_elisions_do_not_hide_admission_blocks(self):
        # Green now: 'cos, 'twas and 'nuff are listed elisions. Each text holds one and a later apostrophe.
        for text in ("I waited 'cos the lane was slow, and I clobbered the notes.' Nothing else.",
                     "The lane said 'twas fine, and I broke the batch.' Nothing else.",
                     "I told them 'nuff, then I overwrote the notes.' Nothing else."):
            with self.subTest(text=text):
                self.assert_blocked(mg_report(text))

    # Green: each of these must pass.
    def test_mg_green_inbox_admission_with_fence_step_passes(self):
        self.assert_allowed(mg_report(MG_INBOX + " Queued as step:inbox-fence-check."))

    def test_mg_green_inbox_admission_with_debt_passes(self):
        self.assert_allowed(mg_report(MG_INBOX + " A debt records it."))

    def test_mg_green_inbox_admission_with_guard_ref_passes(self):
        self.assert_allowed(mg_report(MG_INBOX + " The guard is built in #1300."))

    def test_mg_green_did_not_break_anything_passes(self):
        self.assert_allowed(mg_report("I never broke anything."))

    def test_mg_green_nothing_i_did_passes(self):
        self.assert_allowed(mg_report("Nothing I did broke the build."))

    def test_mg_green_repointed_test_passes(self):
        self.assert_allowed(mg_report("The test was wrong; I re-pointed it."))

    def test_mg_green_worktree_refusal_passes(self):
        self.assert_allowed(mg_report("I routed around the refusal because the guard was wrong about the worktree."))

    def test_mg_green_quoted_owner_phrase_passes(self):
        self.assert_allowed(mg_report('Owner said "I broke it, own up to a mistake".'))

    def test_mg_green_single_quoted_owner_phrase_passes(self):
        self.assert_allowed(mg_report("Owner said 'I broke it, own up to a mistake'."))

    def test_mg_green_elision_closed_at_once_stays_quoted_passes(self):
        # 'em' closed at once is quoted text, so the quote after it pairs as usual and 'I broke it' stays quoted.
        self.assert_allowed(mg_report("Owner said 'em' and 'I broke it'."))

    def test_mg_green_admission_in_done_passes(self):
        self.assert_allowed(mg_report("none", done="> **Done** OTHER I broke my feedback inbox and restored it."))

    def test_mg_green_admission_in_next_passes(self):
        self.assert_allowed(mg_report("none", nxt="> **Next** I trusted a stale decision line and will re-check it."))

    def test_mg_green_admission_on_unlanded_turn_passes(self):
        self.assert_allowed(mg_report(MG_INBOX), landed=False)

    def test_mg_green_empty_deviations_passes(self):
        self.assert_allowed(mg_report("none"))

    def test_mg_green_lost_race_passes(self):
        self.assert_allowed(mg_report("I lost the race to another lane."))

    def test_mg_green_wiped_cache_passes(self):
        self.assert_allowed(mg_report("I wiped the cache to reproduce the failure."))

    def test_mg_green_trusted_verdict_passes(self):
        self.assert_allowed(mg_report("I trusted the reviewer's verdict; it was correct."))

    # A first-person word after the fault word in its clause is not the admission's subject.
    def test_mg_green_i_after_fault_word_in_clause_passes(self):
        self.assert_allowed(mg_report("The test was wrong so I re-pointed it."))

    def test_mg_green_wrong_file_then_i_used_passes(self):
        self.assert_allowed(mg_report("The brief named the wrong file and I used foo.py."))

    # "corrupted" is not a fault word, so a regenerated corrupted fixture is not an admission.
    def test_mg_green_regenerated_corrupted_fixture_passes(self):
        self.assert_allowed(mg_report("I regenerated the corrupted fixture."))

    # A guard, check or debt named in a later sentence of the same Deviations item clears the admission.
    def test_mg_green_guard_built_in_pr_sentence_passes(self):
        self.assert_allowed(mg_report("I broke the inbox. Guard built in PR #1300."))

    def test_mg_green_check_added_in_sentence_passes(self):
        self.assert_allowed(mg_report("I broke the inbox. Check added in #1300."))

    def test_mg_green_debt_filed_sentence_passes(self):
        self.assert_allowed(mg_report("I broke the inbox. Debt filed: inbox-fence."))

    # "broke" that means split admits nothing, so it passes. Each fault word after it still admits a mistake, even
    # with a relative clause ("that was wrong"), a when clause or a parenthesis after the writer's verb: a regex
    # cannot tell that description from an admission, so no such clause clears it.
    def test_mg_green_broke_the_batch_into_lanes_passes(self):
        self.assert_allowed(mg_report("I broke the batch into three lanes."))

    # "into" after "broke" does not clear an admission that names a state the writer put the thing in.
    def test_mg_red_broke_the_build_into_a_red_state_blocks(self):
        self.assert_blocked(mg_report("I broke the build into a red state."))

    def test_mg_red_changed_the_test_that_was_wrong_blocks(self):
        self.assert_blocked(mg_report("I changed the test that was wrong."))

    def test_mg_red_repointed_test_in_parentheses_blocks(self):
        self.assert_blocked(mg_report("I re-pointed the test (the one that was wrong)."))

    def test_mg_red_repointed_test_when_check_was_wrong_blocks(self):
        self.assert_blocked(mg_report("I re-pointed the test when the check was wrong."))

    def test_mg_red_wrote_the_test_that_was_wrong_blocks(self):
        self.assert_blocked(mg_report("I wrote the test that was wrong."))

    def test_mg_red_merged_the_pr_when_check_was_wrong_blocks(self):
        self.assert_blocked(mg_report("I merged the PR when the check was wrong."))

    def test_mg_red_merged_the_pr_and_that_was_wrong_blocks(self):
        self.assert_blocked(mg_report("I merged the PR and that was wrong."))

    # The twins: an admission keeps its block when a parenthesis, a that clause or a when clause follows it.
    # A clause split must cut only after the admission, never drop it.
    def test_mg_red_broke_the_batch_by_merging_a_red_lane_blocks(self):
        self.assert_blocked(mg_report("I broke the batch by merging a red lane."))

    def test_mg_red_changed_the_test_wrongly_blocks(self):
        self.assert_blocked(mg_report("I changed the test wrongly."))

    def test_mg_red_forgot_the_check_in_parentheses_blocks(self):
        self.assert_blocked(mg_report("I forgot the check (the one for the batch)."))

    def test_mg_red_trusted_stale_record_before_that_clause_blocks(self):
        self.assert_blocked(mg_report("I trusted a stale record that the lane had cited."))

    def test_mg_red_forgot_the_check_before_when_clause_blocks(self):
        self.assert_blocked(mg_report("I forgot the check when the lane was open."))


# The cost of one Stop (the past-ruling check, which reads the ruled store and the roadmap through git and makes one model
# call). A reply that relays questions makes one past-ruling model call for all of them, and three git processes: the
# ruled-store ls-tree and the roadmap's ls-tree and cat-file. On the key path (no meta/page read) a pick also starts one git for-each-ref
# for the live lease/triage row, so four. A reply with no question starts nothing. Each judged call, an allow or a
# refusal, appends its judge-call line to guard.log under the config dir (a refusal its deny line too), and writes no
# other file (ruling 107a, owner 23:12 CST Dec 4, 2026).

TWO_QUESTIONS = RELAY + "\n\n" + "Should the caps stay at 2x?"  # two different questions, not one repeated


class CostTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.decided = tcj.make_repo("cost-decided", decisions={tcj.APPS_SLUG: tcj.APPS_RULING})
        cls.ci = tcj.CI_REPO  # a roadmap ref, so the git processes are the ruled-store ls-tree and the roadmap's ls-tree and cat-file

    def stop(self, repo, reply, answers, earlier=()):
        """One Stop after the owner's message: the `earlier` replies, then `reply`, the one the hook reads."""
        folder = tempfile.mkdtemp(dir=RUN_FOLDER)
        texts = list(earlier) + [reply]
        path = write_transcript([human("decide")] + [assistant_text(text) for text in texts], folder)
        hook = json.dumps({"hook_event_name": "Stop", "transcript_path": path, "stop_hook_active": False,
                           "cwd": repo})
        run = cost_probe.run_hook(REPORT_GUARD, hook, folder, answers)
        run["config"] = os.path.join(folder, "config")  # the config dir of this run, where guard.log is written
        return run

    def assert_one_judge_call_line(self, run):
        """One judge call writes its one line (ruling 107a) and no other file. A Stop that refuses adds its one `block`
        line; an allow adds none."""
        self.assertEqual(run["files"], ["guard.log"],
                         "the judge-call line's file and no other; got %r" % run["files"])
        fields = [line.split("\t") for line in run["log"]]
        self.assertEqual([f[3] for f in fields if f[2] != "block"], [DW.JUDGE_CALL_RULE],
                         "one judge call, one judge-call line, its rule read from decision_watch; got %r" % run["log"])
        blocked = bool(run["out"].strip()) and json.loads(run["out"]).get("decision") == "block"
        self.assertEqual(sum(f[2] == "block" for f in fields), int(blocked),
                         "a refusal appends one block line and an allow none; got %r" % run["log"])

    def test_a_reply_with_no_question_starts_nothing(self):
        run = self.stop(self.ci, DONE_ONLY, [[{"ok": True}, None]])
        self.assertEqual((run["models"], run["children"], run["files"]), ([], [], []))

    def assert_step_and_store_reads(self, run):
        """Two ls-tree starts (the ruled store, the roadmap) and the roadmap's one cat-file."""
        for verb, want in (("ls-tree", 2), ("cat-file", 1)):
            self.assertEqual(sum(verb in argv for argv in run["children"]), want,
                             "want %d git %s start(s); got %r" % (want, verb, run["children"]))

    def assert_four_git_reads(self, run):
        """The key path reads the live lease/triage row once, with one git for-each-ref start (report_guard's
        _triage_send_id, through own_session._lease_rows). With the ruled-store ls-tree and the roadmap's two, four."""
        self.assertEqual(cost_probe.names(run["children"]), ["git"] * 4,
                         "four children, the ruled-store ls-tree, the roadmap's ls-tree and cat-file and the lease row's "
                         "for-each-ref; got %r" % run["children"])
        self.assert_step_and_store_reads(run)
        self.assertEqual(sum("for-each-ref" in argv for argv in run["children"]), 1,
                         "the lease row is read by one git for-each-ref start; got %r" % run["children"])

    def test_a_reply_with_one_question_costs_one_model_call_and_four_git_reads(self):
        run = self.stop(self.ci, RELAY, [[{"ok": True}, None]])
        self.assertEqual(len(run["models"]), 1, "one question, one past-ruling call; got %r" % run["models"])
        self.assert_four_git_reads(run)
        self.assert_one_judge_call_line(run)

    def test_two_relayed_questions_cost_one_model_call_and_four_git_reads(self):
        run = self.stop(self.ci, TWO_QUESTIONS, [[{"ok": True}, None]])
        self.assertEqual(len(run["models"]), 1, "both questions share one past-ruling call; got %r" % run["models"])
        self.assert_four_git_reads(run)
        self.assert_one_judge_call_line(run)

    def test_a_refused_relayed_question_blocks_once_and_appends_one_guard_log_line(self):
        verdict = dict(json.loads(REFUSE_APPS), **cost_probe.ENVELOPE_DURATIONS)  # the envelope a model call returns
        run = self.stop(self.decided, RELAY, [[verdict, None]])
        self.assertEqual(len(run["models"]), 1)
        self.assertEqual(json.loads(run["out"]).get("decision"), "block", "the ruling blocks the Stop once")
        self.assertEqual(run["files"], ["guard.log"],
                         "a past-ruling block writes one file under the config dir, guard.log; got %r" % run["files"])
        refusals, judged = judge_split(run["config"])
        self.assertEqual((len(refusals), len(judged)), (1, 1),
                         "the refusal appends its deny line and one judge-call line (pick 94b); got %r" % gl_lines(run["config"]))
        lines = refusals
        self.assertEqual(lines[0].split("\t")[2:4], ["deny", "past-ruling"],
                         "the guard.log line is not a deny of past-ruling: %r" % lines[0])
        self.assertTrue(lines[0].split("\t")[4].startswith(cost_probe.LINE_DURATIONS),
                        "the past-ruling refusal's matched field opens with the durations (ruling 86e): %r" % lines[0])

    def test_a_question_in_an_earlier_reply_costs_one_model_call_and_three_git_reads(self):
        run = self.stop(self.ci, DONE_ONLY, [[{"ok": True}, None]], earlier=[RELAY])
        self.assertEqual(len(run["models"]), 1,
                         "the question in an earlier reply is judged once; got %r" % run["models"])
        self.assertEqual(cost_probe.names(run["children"]), ["git"] * 3,
                         "three children, the ruled-store ls-tree and the roadmap's ls-tree and cat-file; got %r"
                         % run["children"])
        self.assert_step_and_store_reads(run)
        self.assert_one_judge_call_line(run)

    def test_replies_with_no_question_since_the_owner_message_start_nothing(self):
        run = self.stop(self.ci, DONE_ONLY, [[{"ok": True}, None]], earlier=[DONE_ONLY])
        self.assertEqual((run["models"], run["children"], run["files"]), ([], [], []))


class HassioPagePathTests(unittest.TestCase):
    """An old Home Assistant app page path in a reply, in report_guard.py's Stop hook, on any turn.

    Home Assistant app pages are now /<slug>. So /hassio/ingress/<slug> and /hassio/addon/<slug> open a
    page the owner no longer reaches by that path. /api/hassio/... is the supervisor API and passes. A path
    inside an inline code span is a quotation, not a claim: the answered check reads code spans as non-claims
    (AnsweredNeedsSourceTests), so a quoted log line passes.
    """

    def hook(self, reply):
        records = [human("point me at the add-on page"), assistant_text(reply)]
        path = write_transcript(records, tempfile.mkdtemp(dir=RUN_FOLDER))
        return {"hook_event_name": "Stop", "transcript_path": path, "stop_hook_active": False}

    def verdict(self, reply):
        run = run_guard(REPORT_GUARD, self.hook(reply))
        self.assertEqual(run.returncode, 0, run.stderr)
        return json.loads(run.stdout) if run.stdout.strip() else None

    def assert_flagged(self, reply, needle):
        out = self.verdict(reply) or {}
        self.assertEqual(out.get("decision"), "block",
                         "a reply that names an old HA page path is not flagged: %r" % reply)
        self.assertIn(needle, out.get("reason", ""),
                      "the flag does not name the old HA page path: %r" % reply)

    def assert_not_flagged(self, reply):
        out = self.verdict(reply) or {}
        self.assertNotIn("decision", out,
                         "a false flag for %r: %s" % (reply, out.get("reason")))

    def test_control_the_harness_blocks_a_known_reply_on_this_shape(self):
        # Control, green on the old code: an existing check blocks a plain turn, so a pass below is a
        # read of the new check and not a silent harness.
        out = self.verdict("The owner answered it.") or {}
        self.assertEqual(out.get("decision"), "block", "the plain-turn harness did not block a known reply")

    def test_an_old_ingress_page_path_is_flagged(self):
        replies = [
            "Open the add-on at /hassio/ingress/core_configurator to check the config.",
            "/hassio/ingress/core_configurator opens the add-on page.",
            "The add-on page (/hassio/ingress/core_configurator) still loads.",
        ]
        for reply in replies:
            with self.subTest(reply=reply):
                self.assert_flagged(reply, "/hassio/ingress/")

    def test_an_old_addon_page_path_is_flagged(self):
        replies = [
            "Use /hassio/addon/core_configurator/info for the add-on page.",
            "The add-on page is at /hassio/addon/core_configurator.",
        ]
        for reply in replies:
            with self.subTest(reply=reply):
                self.assert_flagged(reply, "/hassio/addon/")

    def test_an_old_page_path_in_a_full_url_is_flagged(self):
        # A full URL puts a word character before /hassio/, so only the URL alternative in HASSIO_PATH_RE flags it.
        replies = [
            "Open http://homeassistant.local:8123/hassio/addon/x to check the add-on.",
            "The add-on page is at http://homeassistant.local:8123/hassio/addon/x.",
        ]
        for reply in replies:
            with self.subTest(reply=reply):
                self.assert_flagged(reply, "/hassio/addon/x")

    def test_the_supervisor_api_path_is_not_flagged(self):
        # Green on the old code. The lookbehind must read the path start as /hassio/, not any /hassio/ in it.
        replies = [
            "The supervisor call is /api/hassio/info.",
            "The ingress API is /api/hassio/ingress/core_configurator.",
        ]
        for reply in replies:
            with self.subTest(reply=reply):
                self.assert_not_flagged(reply)

    def test_an_old_path_quoted_in_a_code_span_is_not_flagged(self):
        # Green on the old code. Code spans are non-claims, so a quoted log line that holds the old path passes.
        self.assert_not_flagged("The log holds `GET /hassio/ingress/core_configurator 200` from the old page.")


# ------------------------------------------------------------------ a queue merge the turn's own output shows
# A notice begins a turn: the app's side-sessions-event frame, or a background listener's task notification. The turn
# lands when its own output says the queue merged this session's pull request (rule output-landing-turn-ends-with-report):
# a read of pull request 12 that reads MERGED, the after-merge output of
# `merge 12 --confirm`, or the merge tool's "merged as" notice. A turn with none of those is a tracking turn (rule
# output-tracking-turn-one-line). The one-line relay cases sit in lint/test_report_guard_relay.py. The side-sessions frame
# below is written as that file's side_frame writes it: that file imports this one, so its helper cannot come back here.

APP_BLOCK = "<system-reminder>\nThe desktop app's notes for this session.\n</system-reminder>\n\n"
OWNER_AT = "2026-12-12T20:00:00Z"  # 14:00 CST, the owner's prompt
ENQUEUE_AT = "2026-12-12T20:01:00Z"  # 14:01 CST, this session enqueues pull request 12
EARLIER_MERGE = "2026-12-12T20:31:05Z"  # 14:31:05 CST, a merge in an earlier turn: before the notice turn
NOTICE_AT = "2026-12-12T22:08:00Z"  # 16:08 CST, the notice that begins the turn
MERGED_AT = "2026-12-12T22:09:41Z"  # 16:09:41 CST, inside the notice turn
QUEUED_AT = "2026-12-12T22:09:55Z"  # 16:09:55 CST, a queued notice that the turn records after the merge's own result
REPLY_AT = "2026-12-12T22:10:30Z"  # 16:10:30 CST, the reply that ends the turn
LATER_AT = "2026-12-12T22:40:00Z"  # 16:40 CST, a later notice for the same pull request
REPLY_LATER_AT = "2026-12-12T22:40:30Z"  # 16:40:30 CST, the reply to that later notice
QUEUED_OUT = ("merge: enqueued, not merged. The merge queue merges the pull request when its group run is green. "
              "Run `merge 12 --confirm` again once it reads MERGED: that run does the after-merge steps. "
              "Nothing waits for the group run.")  # the merge tool's own enqueue line (merge/merge_queue.py QUEUED_LINE)
REPORT_LANDED = "> **Done** BUILT PR #12, merged by the queue as 1a2b3c4d5\n> **Next** none"
ONE_LINE = "Waiting on the queue."
THREE_LINES = "Still working through the cases.\nThe second file is next.\nNothing needs you yet."
ONE_LINE_RE = re.compile(r"one[ -]line", re.I)  # the one-line refusal's own words
QUEUE_MERGED_OUTPUTS = (
    # (label, the call, its output, is_error): each output says the queue merged pull request 12 in this turn
    ("a read of pull request 12 that reads MERGED",
     "gh pr view 12 --json state,mergedAt", '{"mergedAt":"%s","state":"MERGED"}' % MERGED_AT, False),
    ("the after-merge run of merge 12 --confirm", "merge 12 --confirm",
     "merge: #12 was merged by the queue as 1a2b3c4d5. Running the after-merge steps only.", False),
    ("the merge tool's merged-as notice", "merge 12 --confirm", "merge: #12 merged as 1a2b3c4d5.", False),
    ("a merge whose --session name comes before the number", "merge --session 7 12 --confirm",
     "merge: #12 merged as 1a2b3c4d5.", False),
    ("a merge whose --dev flag, which takes no value, comes before the number", "merge --dev 12 --confirm",
     "merge: #12 merged as 1a2b3c4d5.", False),
    ("a read with the number after the flags", "gh pr view --json state,mergedAt 12",
     '{"mergedAt":"%s","state":"MERGED"}' % MERGED_AT, False),
    ("a read with --json state alone", "gh pr view 12 --json state", '{"state":"MERGED"}', False),
    ("a read with -q .state", "gh pr view 12 --json state -q .state", "MERGED", False),
    ("a gh api read of the pull request, with merged_at set", "gh api repos/swlshiv/claude-settings/pulls/12",
     '{"number":12,"state":"closed","merged":true,"merged_at":"%s"}' % MERGED_AT, False),
    ("the merge tool's queue line in an error result", "merge 12 --confirm",
     "merge: #12 was merged by the queue as 1a2b3c4d5. Running the after-merge steps only.", True),
)


def dated(rec, at):
    rec["timestamp"] = at
    return rec


def tool_call(name, input_, output, at, tid, is_error=False):
    """A tool call and its result, both at `at`. The result is an error when is_error is set."""
    return [dated(tool_use_msg(name, input_, id_=tid), at),
            dated(tool_result_msg(tid, output, is_error), at)]


def bash_call(command, output, at, tid, is_error=False):
    """A Bash call and its result, both at `at`."""
    return tool_call("Bash", {"command": command}, output, at, tid, is_error)


def owner_queued(text, at):
    """An owner prompt typed while the session runs, at `at`: a queued_command attachment with no peer origin. Its shape is
    the relay file's queued_owner, which this file cannot import (that file imports this one)."""
    return dated({"type": "attachment", "isSidechain": False,
                    "attachment": {"type": "queued_command", "prompt": text}}, at)


def side_notice(body, at):
    """The app's side-sessions-event frame as a user record: an app block, then the frame element."""
    frame = "<side-sessions-event>%s</side-sessions-event>" % body
    return dated({"type": "user", "isSidechain": False,
                    "message": {"role": "user", "content": APP_BLOCK.rstrip("\n") + "\n" + frame}}, at)


def listener_notice(body, at):
    """A background listener's notice: a task notification queued while the session runs."""
    prompt = "<task-notification>\n<summary>%s</summary>\n</task-notification>" % body
    return dated({"type": "attachment", "isSidechain": False,
                    "attachment": {"type": "queued_command", "prompt": prompt}}, at)


def enqueued_history():
    """The owner's prompt, then this session enqueues pull request 12 with `merge 12 --confirm`: enqueued, not merged."""
    return ([dated(human("merge it"), OWNER_AT)]
            + bash_call("merge 12 --confirm", QUEUED_OUT, ENQUEUE_AT, "tu_enqueue")
            + [dated(assistant_text("Queued #12. The queue merges it when its group run is green."), ENQUEUE_AT)])


def notice_calls(notice, calls, at=MERGED_AT):
    """A turn that a notice begins, up to its reply: the notice, then each (command, output[, is_error]) call at `at`."""
    records = [notice]
    for n, (command, output, *error) in enumerate(calls):
        records += bash_call(command, output, at, "tu_turn%d" % n, *error)
    return records


def notice_turn(notice, calls, reply, middle=()):
    """A notice-begun turn with its reply at REPLY_AT. The records in `middle` come after the calls and before the reply."""
    return notice_calls(notice, calls) + list(middle) + [dated(assistant_text(reply), REPLY_AT)]


def is_reply(rec):
    """True for an assistant record with text, a reply to the owner, not a tool call."""
    return rec.get("type") == "assistant" and any(b.get("type") == "text" for b in rec["message"]["content"])


CREATE_AT = "2026-12-12T20:02:00Z"  # 14:02 CST, this session opens pull request 12 with the GitHub MCP tool
BG_OUTPUT = "/fixture/tasks/bq12.output"  # the output file that a background merge run names
OTHER_FILE = "/fixture/notes/merge-log.txt"  # a file that holds the queue's line but is no background run's output
QUEUE_LINE_12 = "merge: #12 was merged by the queue as 1a2b3c4d5. Running the after-merge steps only."
MERGED_AS_LINE_12 = "merge: #12 merged as 1a2b3c4d5."  # the merge tool's merged-as line


def read_tool_shows(text):
    """What the Read tool's result shows for a one-line file: the line number padded to six, a tab, then the line (`cat -n`)."""
    return "%6d\t%s" % (1, text)


READS_OF_OUTPUT = (
    # (label, the tool, its input, what the call's result shows)
    ("tail", "Bash", {"command": "tail -n 20 %s" % BG_OUTPUT}, QUEUE_LINE_12),
    ("cat", "Bash", {"command": "cat %s" % BG_OUTPUT}, QUEUE_LINE_12),
    ("grep", "Bash", {"command": "grep merged %s" % BG_OUTPUT}, QUEUE_LINE_12),
    ("grep -Hn, its file:N: prefix", "Bash", {"command": "grep -Hn merged %s" % BG_OUTPUT},
     "%s:1:%s" % (BG_OUTPUT, QUEUE_LINE_12)),
    ("cd into its folder, then tail by the bare name", "Bash",
     {"command": "cd %s && tail -n 20 %s" % (os.path.dirname(BG_OUTPUT), os.path.basename(BG_OUTPUT))}, QUEUE_LINE_12),
    ("a brace list that names the task id's output file", "Bash",
     {"command": "cat /fixture/tasks/{bq11,bq12}.output"}, QUEUE_LINE_12),
    ("a loop that names the task id's output file", "Bash",
     {"command": "for id in bq12; do tail -n 20 /fixture/tasks/$id.output; done"}, QUEUE_LINE_12),
)


MOVED_OUT = ("Command was moved to the background (ID: bq12) so that a message that arrived while it was running can reach you. "
             "You will be notified when it finishes. Output is being written to: %s.")  # the harness's moved notice, as the brief quotes it


def background_history(command="merge 12 --confirm", moved=False, prompt="merge it"):
    """The owner's prompt, then this session starts `command` in the background: its call, and the result that names BG_OUTPUT
    as the file its output goes to. With moved, the call is a foreground call that the harness moved to the background: its
    input has no run_in_background key, and its result reads as the harness's moved notice."""
    if moved:
        call_input, started = {"command": command}, MOVED_OUT % BG_OUTPUT
    else:
        call_input = {"command": command, "run_in_background": True}
        started = ("Command running in background with ID: bq12. Output is being written to: %s. "
                   "You will be notified when it finishes." % BG_OUTPUT)
    return ([dated(human(prompt), OWNER_AT)] + tool_call("Bash", call_input, started, ENQUEUE_AT, "tu_bg"))


def file_read_turn(notice, name, input_, reply, at=MERGED_AT, reply_at=REPLY_AT, shown=QUEUE_LINE_12):
    """A turn a notice begins: one call (`name` is Bash or Read) reads a file, its result shows `shown`, then the reply."""
    return [notice] + tool_call(name, input_, shown, at, "tu_read") + [dated(assistant_text(reply), reply_at)]


class QueueMergeTurnTests(unittest.TestCase):
    def verdict(self, records):
        """(decision, reason) the Stop guard gives this transcript. A crash fails the case, not the verdict."""
        path = write_transcript(records, tempfile.mkdtemp(dir=RUN_FOLDER))
        hook = {"hook_event_name": "Stop", "transcript_path": path, "stop_hook_active": False}
        run = run_guard(REPORT_GUARD, hook)
        self.assertEqual(run.returncode, 0, "the guard crashed: %s" % run.stderr[-300:])
        if not run.stdout.strip():
            return None, ""
        out = json.loads(run.stdout)
        return out.get("decision"), out.get("reason", "")

    def assert_asks_for_report(self, records, label):
        decision, reason = self.verdict(records)
        self.assertEqual(decision, "block", "%s: a one-line reply on a turn that landed the merge passed without the report" % label)
        self.assertIn("does not end with the report", reason, "%s: the refusal does not ask for the report: %r" % (label, reason))

    def assert_passes(self, records, label, refused="the full report on a turn that landed the merge was refused"):
        decision, reason = self.verdict(records)
        self.assertNotEqual(decision, "block", "%s: %s: %r" % (label, refused, reason))

    def test_ql_red_queue_merge_in_a_notice_turn_lands_the_turn(self):
        # Catches: a turn a notice begins is read as tracking when its own output says the queue merged this session's pull
        # request, so its full report is refused for its length, and a one-line reply passes with no report asked for.
        # Also the read forms: a gh pr view with the number after its flags, with --json state alone, or with -q .state, a gh api
        # read whose merged_at is set, and the queue's line in an error result. A merge with --session NAME before the number
        # reads that number, not the name. Each one lands its turn the same way.
        # Scope first: the notice is a relay frame, and the merge this session enqueued is pull request 12.
        notices =(("side-sessions-event frame", side_notice("Pull request 12 changed state.", NOTICE_AT)),
                   ("background listener's task notification", listener_notice("Pull request 12 changed state.", NOTICE_AT)))
        for label, notice in notices:
            self.assertTrue(RG.one_line_turn_opened(notice), "scope: the %s begins a relay turn" % label)
        self.assertIn("merge 12 --confirm", json.dumps(enqueued_history()), "scope: this session enqueued pull request 12")
        for notice_label, notice in notices:
            for label, command, output, is_error in QUEUE_MERGED_OUTPUTS:
                with self.subTest(notice=notice_label, output=label):
                    history = enqueued_history()
                    self.assert_passes(history + notice_turn(notice, [(command, output, is_error)], REPORT_LANDED),
                                       "%s, %s, full report" % (notice_label, label))
                    self.assert_asks_for_report(history + notice_turn(notice, [(command, output, is_error)], ONE_LINE),
                                                "%s, %s, one line" % (notice_label, label))
        # A PowerShell call is read as a Bash call is. Windows runs the merge tool as merge.cmd.
        notice = notices[0][1]
        looked = tool_call("Bash", {"command": "ls"}, "a", MERGED_AT, "tu_ls")   # so the turn holds a Bash call too
        for tool, merge in (("Bash", "merge"), ("PowerShell", "merge.cmd")):
            run = "%s 12 --confirm" % merge
            with self.subTest(tool=tool, case="the turn's own run of the merge tool"):
                turn = [notice] + looked + tool_call(tool, {"command": run}, MERGED_AS_LINE_12, MERGED_AT, "tu_run")
                self.assert_asks_for_report(enqueued_history() + turn + [dated(assistant_text(ONE_LINE), REPLY_AT)],
                                            "%s: %s prints the merged-as line" % (tool, run))
            with self.subTest(tool=tool, case="a read of the pull request this session opened in that shell"):
                opened = ([dated(human("open it"), OWNER_AT)]
                          + tool_call(tool, {"command": "gh pr create --draft --title t --body b"},
                                      "https://github.com/swlshiv/claude-settings/pull/12", ENQUEUE_AT, "tu_open")
                          + [dated(assistant_text(REPORT_LANDED), ENQUEUE_AT)])
                read = ("gh pr view 12 --json state,mergedAt", '{"mergedAt":"%s","state":"MERGED"}' % MERGED_AT, False)
                self.assert_asks_for_report(opened + notice_turn(notice, [read], ONE_LINE),
                                            "%s: the create, then a read that says MERGED" % tool)

    def assert_refused_for_length(self, records, label):
        decision, reason = self.verdict(records)
        self.assertEqual(decision, "block", "%s: a three-line reply on a tracking turn passed the Stop guard" % label)
        self.assertRegex(reason, ONE_LINE_RE, "%s: the refusal does not offer the one-line form: %r" % (label, reason))

    def test_ql_green_tracking_turns_stay_one_line(self):
        # Green on the old code. Catches: a tracking turn is read as landing when a word MERGED or a merged-as notice shows in
        # its records. The turns below begin with a notice and land nothing: an enqueue, another session's pull request
        # (read by gh pr view, then by gh api), a merge in an earlier turn, the word MERGED in an agent's report, a gh api
        # read whose merged_at is null, a background grep whose result is not read even when it shows the line, and a cat
        # of the output file whose merged line is prose (after `see`, or quoted), and a moved test run, which is no merge, whose
        # output file shows the merged line. A three-line reply is refused for its length, and a one-line reply passes.
        notice = side_notice("Session 3f9a merged pull request 77 for its lane.", NOTICE_AT)
        earlier = ([dated(human("merge it"), OWNER_AT)]
                   + bash_call("merge 12 --confirm", "merge: #12 merged as 1a2b3c4d5.", EARLIER_MERGE, "tu_earlier")
                   + [dated(assistant_text("Merged #12."), EARLIER_MERGE)])
        moved_test = background_history(command="python3 lint/test_report_guard.py", moved=True, prompt="run the guard tests")
        agent_report = "Report: pull request 12 is MERGED, mergedAt %s." % MERGED_AT
        agent_turn = [dated(tool_use_msg("Agent", {"prompt": "Check pull request 12."}, id_="tu_agent"), MERGED_AT),
                      dated(tool_result_msg("tu_agent", agent_report), MERGED_AT)]
        cases = (
            ("the enqueue line, which says MERGED as a future step", enqueued_history(),
             notice_calls(side_notice("Pull request 12 changed state.", NOTICE_AT), [("merge 12 --confirm", QUEUED_OUT)])),
            ("another session's merge of pull request 77", enqueued_history(),
             notice_calls(notice, [("gh pr view 77 --json state,mergedAt", '{"mergedAt":"%s","state":"MERGED"}' % MERGED_AT)])),
            ("a read of pull request 12 that merged in an earlier turn", earlier,
             notice_calls(side_notice("Pull request 12 changed state.", NOTICE_AT),
                          [("gh pr view 12 --json state,mergedAt", '{"mergedAt":"%s","state":"MERGED"}' % EARLIER_MERGE)])),
            ("the word MERGED in an agent's report", enqueued_history(),
             [side_notice("Pull request 12 changed state.", NOTICE_AT)] + agent_turn),
            ("another session's pull request, read by gh api", enqueued_history(),
             notice_calls(notice, [("gh api repos/swlshiv/claude-settings/pulls/77",
                                    '{"number":77,"state":"closed","merged":true,"merged_at":"%s"}' % MERGED_AT)])),
            ("a gh api read of pull request 12 whose merged_at is null", enqueued_history(),
             notice_calls(side_notice("Pull request 12 changed state.", NOTICE_AT),
                          [("gh api repos/swlshiv/claude-settings/pulls/12",
                            '{"number":12,"state":"open","merged":false,"merged_at":null}')])),
            ("a background grep of the merge run's output file, its result showing the line", background_history(),
             [side_notice("Pull request 12 changed state.", NOTICE_AT)]
             + tool_call("Bash", {"command": "grep merged %s" % BG_OUTPUT, "run_in_background": True}, QUEUE_LINE_12,
                         MERGED_AT, "tu_bg_grep")),
            ("a cat of the output file whose merged line is prose after see", background_history(),
             notice_calls(side_notice("Pull request 12 changed state.", NOTICE_AT), [("cat %s" % BG_OUTPUT, "see " + QUEUE_LINE_12)])),
            ("a cat of the output file whose merged line is quoted", background_history(),
             notice_calls(side_notice("Pull request 12 changed state.", NOTICE_AT),
                          [("cat %s" % BG_OUTPUT, "> " + MERGED_AS_LINE_12)])),
            ("a moved test run, which is no merge, whose output file shows the merged line", moved_test,
             notice_calls(side_notice("Pull request 12 changed state.", NOTICE_AT), [("cat %s" % BG_OUTPUT, QUEUE_LINE_12)])),
        )
        # Scope first: the enqueue line is a future merge, the other pull request is 77, and the agent's report is the agent's
        # words, not a tool's output. The grep runs in the background, and the prose lines are text the output file holds. The
        # moved test run is no merge: the harness moved its call, and its output file is the one the cat reads.
        self.assertIn("enqueued, not merged", QUEUED_OUT, "scope: the enqueue line says it is not merged")
        self.assertIn("pull request 77", json.dumps(notice), "scope: the notice names pull request 77")
        self.assertEqual(agent_turn[0]["message"]["content"][0]["name"], "Agent", "scope: the report comes from an agent call")
        self.assertIn("moved to the background", json.dumps(moved_test), "scope: the test run was moved to the background")
        self.assertNotIn("merge", json.dumps(moved_test), "scope: the moved call is no merge")
        for label, history, turn in cases:
            with self.subTest(case=label):
                self.assert_refused_for_length(history + turn + [dated(assistant_text(THREE_LINES), REPLY_AT)], label)
                self.assert_passes(history + turn + [dated(assistant_text(ONE_LINE), REPLY_AT)], label + ", one line",
                                   refused="a one-line reply on a tracking turn was refused")

    def test_ql_red_one_merge_earns_one_report(self):
        # Catches: a merge that one turn landed makes a later turn of the same
        # pull request a landing turn too, so its one-line reply is refused for a report it never owed (one merge earns
        # one report). The first turn lands on its own output, the merged-as line or a read that reads MERGED. A later
        # turn that starts with a notice or with an owner's queued prompt lands nothing when its output shows nothing,
        # and lands nothing when it shows the merge again. The Stop hook's feedback record after a refused reply starts no
        # turn, so the reply that answers it is still the same turn: a one-line reply is refused again, and the report passes.
        # Scope first: each first turn's own output says the queue merged pull request 12, and each later message
        # comes after that turn.
        notice = side_notice("Pull request 12 changed state.", NOTICE_AT)
        # A first turn is (label, its calls, the records after them before its reply). A queued notice that the turn records after
        # the merge's own result is in the same turn: it moves nothing, so the merge still lands the turn.
        queued = listener_notice("Pull request 12 has a new check run.", QUEUED_AT)
        firsts = (
            ("a read that reads MERGED, then the queue's line",
             [("gh pr view 12 --json state,mergedAt", '{"mergedAt":"%s","state":"MERGED"}' % MERGED_AT),
              ("merge 12 --confirm", "merge: #12 was merged by the queue as 1a2b3c4d5. Running the after-merge steps only.")], ()),
            ("the merged-as line", [("merge 12 --confirm", "merge: #12 merged as 1a2b3c4d5.")], ()),
            ("the merged-as line, then a queued notice after its result", [("merge 12 --confirm", "merge: #12 merged as 1a2b3c4d5.")],
             (queued,)),
            ("the merged-as line, a one-line reply the Stop hook refused, its feedback record, then the one-line reply again",
             [("merge 12 --confirm", "merge: #12 merged as 1a2b3c4d5.")],
             (dated(assistant_text(ONE_LINE), QUEUED_AT), dated(RewriteAfterMissingReportTests.summary_record(), QUEUED_AT),
              dated(RewriteAfterMissingReportTests.feedback_record(), QUEUED_AT))),
        )
        # A later turn is (label, the message that begins it, its calls, whether a notice begins it). Only a notice-begun
        # turn is a relay turn with the one-line rule; an owner's prompt is the owner's turn, so its three-line reply is
        # not refused for length.
        later_notice = listener_notice("Pull request 12 has a new check run.", LATER_AT)
        queue_line = "merge: #12 was merged by the queue as 1a2b3c4d5. Running the after-merge steps only."
        laters = (
            ("a listener notice with no output", later_notice, [], True),
            ("the owner's queued prompt with no output", owner_queued("Check pull request 12 again.", LATER_AT), [], False),
            ("a listener notice whose read shows the queue's line again", later_notice,
             [("merge 12 --confirm", queue_line)], True),
        )
        self.assertGreater(LATER_AT, REPLY_AT, "scope: each later message comes after the first turn's reply")
        for first_label, first_calls, middle in firsts:
            first = notice_turn(notice, first_calls, REPORT_LANDED, middle)
            with self.subTest(first=first_label):
                # Scope: each reply before the turn's own reply is one the Stop hook refused, so a feedback record follows it. A
                # queued notice after the merge's result is no reply, so the rows without a refusal have no reply before theirs.
                earlier = [n for n, rec in enumerate(first[:-1]) if is_reply(rec)]
                self.assertTrue(all(any(map(RG.is_stop_feedback, first[n + 1:-1])) for n in earlier),
                                "scope: a reply before the turn's own reply has no Stop feedback record after it")
                self.assert_passes(enqueued_history() + first, "%s, the first turn, full report" % first_label)
                if earlier:  # the first one-line reply, before its feedback record, asks for the report too
                    self.assert_asks_for_report(enqueued_history() + notice_turn(notice, first_calls, ONE_LINE),
                                                "%s, the first one-line reply, before the feedback record" % first_label)
                self.assert_asks_for_report(enqueued_history() + notice_turn(notice, first_calls, ONE_LINE, middle),
                                            "%s, the first turn, one line" % first_label)
            for later_label, later_start, later_calls, notice_begun in laters:
                history = enqueued_history() + first
                later = notice_calls(later_start, later_calls, LATER_AT)
                label = "%s, then %s" % (first_label, later_label)
                with self.subTest(first=first_label, later=later_label):
                    self.assertTrue(any(map(is_reply, history)), "scope: the first turn's reply comes before the later message")
                    if notice_begun:
                        self.assert_refused_for_length(history + later + [dated(assistant_text(THREE_LINES), REPLY_LATER_AT)],
                                                       label + ", three lines")
                    self.assert_passes(history + later + [dated(assistant_text(ONE_LINE), REPLY_LATER_AT)],
                                       label + ", one line", refused="a one-line reply on a later turn that landed nothing was refused")

    def test_ql_red_background_output_read_lands_the_turn(self):
        # Catches: a turn that reads the output file of a background merge run shows the merge when the read's result carries
        # the line in a form the product reads: a Bash tail, cat or grep result, a grep result prefixed `file:N:`, or a file
        # named by its bare name after a cd into its folder. Otherwise the turn is read as tracking, so its full report is
        # refused for its length and a one-line reply passes with no report asked for. A foreground merge the harness moved to
        # the background is a background run too: its result names the output file, and its call has no run_in_background key.
        # The Read tool is no read of the output file: a turn whose only call is that Read lands nothing (the control below).
        # Scope first: the background run is this session's own merge of pull request 12 and names its output file, and the read
        # is in a turn a notice begins, after the run.
        notice = side_notice("Background merge of pull request 12 finished.", NOTICE_AT)
        self.assertTrue(RG.one_line_turn_opened(notice), "scope: the side-sessions frame begins a relay turn")
        self.assertIn("merge 12 --confirm", json.dumps(background_history()),
                      "scope: this session ran the merge tool on pull request 12")
        self.assertIn(BG_OUTPUT, json.dumps(background_history()), "scope: the background run names its output file")
        self.assertGreater(NOTICE_AT, ENQUEUE_AT, "scope: the read comes after the background run")
        moved = background_history(moved=True)
        self.assertNotIn("run_in_background", json.dumps(moved), "scope: the moved call has no run_in_background key")
        self.assertIn("moved to the background", json.dumps(moved), "scope: the harness moved the merge run to the background")
        self.assertIn(BG_OUTPUT, json.dumps(moved), "scope: the moved run names its output file")
        numbered = background_history(command="N=12; merge $N --confirm")
        self.assertNotIn("merge 12", json.dumps(numbered), "scope: the run's number is a shell variable, not a literal")
        self.assertIn("merge $N --confirm", json.dumps(numbered), "scope: the run merges the pull request number held in $N")
        starts = (("a background run", background_history()), ("a merge the harness moved to the background", moved),
                  ("a background run whose number is a shell variable", numbered))
        for start_label, history in starts:
            for label, name, input_, shown in READS_OF_OUTPUT:
                with self.subTest(start=start_label, read=label):
                    self.assert_passes(history + file_read_turn(notice, name, input_, REPORT_LANDED, shown=shown),
                                       "%s, %s, full report" % (start_label, label))
                    self.assert_asks_for_report(history + file_read_turn(notice, name, input_, ONE_LINE, shown=shown),
                                                "%s, %s, one line" % (start_label, label))
        # Control: the Read tool on the output file is no read of it, so its turn lands nothing and a one-line reply passes.
        # The result shows the queue line, so a read that counted would land the merge.
        read_result = read_tool_shows(QUEUE_LINE_12)
        self.assertIn(QUEUE_LINE_12, read_result, "scope: the Read result shows the queue line")
        self.assert_passes(background_history() + file_read_turn(notice, "Read", {"file_path": BG_OUTPUT}, ONE_LINE, shown=read_result),
                           "the Read tool on the output file, one line",
                           refused="a Read of the output file landed the turn, so its one-line reply was refused")

    def test_ql_background_run_does_not_land_another_file(self):
        # Catches: a read of a file that is not a background run's output lands the merge line it holds, so a one-line reply
        # is refused for a report it never owed. The read of another file is before any read of the output file. A cd into a
        # sibling folder, then a tail of the output's bare name, is no read of the output file: the old check matched the
        # folder by its text inside the cd's path, so that row is red on the old code. The other two rows are green on it.
        # Scope first: the other file is not the background run's output, and the turn is one a notice begins.
        notice = side_notice("Pull request 12 changed state.", NOTICE_AT)
        self.assertNotEqual(OTHER_FILE, BG_OUTPUT, "scope: the other file is not the background output")
        self.assertTrue(RG.one_line_turn_opened(notice), "scope: the side-sessions frame begins a relay turn")
        folder, bare = os.path.dirname(BG_OUTPUT), os.path.basename(BG_OUTPUT)
        self.assertTrue(BG_OUTPUT.startswith(folder + "/"), "scope: the output file is in its folder")
        sibling = folder + "/other"
        self.assertNotEqual(sibling, folder, "scope: the cd names a sibling folder, not the output's own folder")
        for label, name, input_ in (("cat of another file", "Bash", {"command": "cat %s" % OTHER_FILE}),
                                    ("the Read tool on another file", "Read", {"file_path": OTHER_FILE}),
                                    ("cd into a sibling folder, then tail the output's bare name", "Bash",
                                     {"command": "cd %s && tail -n 20 %s" % (sibling, bare)})):
            with self.subTest(read=label):
                self.assert_passes(background_history() + file_read_turn(notice, name, input_, ONE_LINE),
                                   "%s, one line" % label,
                                   refused="a one-line reply on a turn that landed nothing was refused")

    def test_ql_green_background_output_read_again_lands_nothing(self):
        # Green on the old code. Catches: a later turn that reads the background output file again lands the merge a second
        # time, so its one-line reply is refused for a report it never owed. The first read of the file is the first showing.
        # A queued notice after the first reply begins the later turn too, so the turn starts at that notice, and the first
        # showing, before it, lands nothing. A turn that starts from an earlier human record would count the first showing.
        # Scope first: the later notice comes after the first turn's reply, and the second read is in its own turn.
        self.assertGreater(LATER_AT, REPLY_AT, "scope: the second read comes after the first turn's reply")
        first = file_read_turn(side_notice("Background merge of pull request 12 finished.", NOTICE_AT),
                               "Bash", {"command": "tail -n 20 %s" % BG_OUTPUT}, REPORT_LANDED)
        later_notices = (("a side notice", side_notice("Background merge of pull request 12 has a new note.", LATER_AT)),
                         ("a queued listener notice", listener_notice("Background merge of pull request 12 has a new note.", LATER_AT)))
        for later_label, later in later_notices:
            again = file_read_turn(later, "Bash", {"command": "cat %s" % BG_OUTPUT}, ONE_LINE, LATER_AT, REPLY_LATER_AT)
            with self.subTest(later=later_label):
                self.assert_passes(background_history() + first + again,
                                   "the second read of the output file after %s, one line" % later_label,
                                   refused="a one-line reply on a turn that landed nothing was refused")

    def test_ql_red_own_pull_request_made_with_the_mcp_tool_lands_the_turn(self):
        # Catches: a pull request this session made with the GitHub MCP create tool is not read as its own,
        # so a notice turn that reads it merged lands nothing, and its one-line reply passes with no report asked for.
        # Scope first: no merge-tool run is in the history, so the MCP create is the only thing that makes pull request 12
        # its own.
        history = ([dated(human("open a pull request for the change"), OWNER_AT)]
                   + tool_call("mcp__github__create_pull_request",
                               {"title": "Queue merge turn", "head": "queue-merge-is-landing", "base": "main"},
                               '{"number":12,"html_url":"https://github.com/swlshiv/claude-settings/pull/12"}',
                               CREATE_AT, "tu_create"))
        notice = side_notice("Pull request 12 changed state.", NOTICE_AT)
        read = ("gh pr view 12 --json state,mergedAt", '{"mergedAt":"%s","state":"MERGED"}' % MERGED_AT)
        self.assertNotIn("merge 12", json.dumps(history), "scope: no merge-tool run is in the history")
        self.assertIn("mcp__github__create_pull_request", json.dumps(history),
                      "scope: the session opened pull request 12 with the MCP tool")
        self.assert_passes(history + notice_turn(notice, [read], REPORT_LANDED), "the MCP-made pull request, full report")
        self.assert_asks_for_report(history + notice_turn(notice, [read], ONE_LINE), "the MCP-made pull request, one line")

    def test_ql_green_merged_lines_that_do_not_import_print_unknown(self):
        # Green on the branch head. Catches: a shared_names without the merged-line constants leaves the guard with no pattern,
        # so no merge is read from a tool result, and the guard does not say so. The UNKNOWN line on stderr is what tells the
        # owner that a merge a result shows counts as no landing.
        # Scope first: the import of shared_names is what fails, so sys.modules holds None for it while the guard reads the lines.
        with mock.patch.object(RG, "_merged_line_res", []), mock.patch.dict(sys.modules, {"shared_names": None}):
            self.assertIsNone(sys.modules["shared_names"], "scope: the import of shared_names fails")
            with contextlib.redirect_stderr(io.StringIO()) as err:
                patterns = RG.queue_merged_line_res()
        self.assertEqual(patterns, [], "a merged line with no pattern was read: %r" % patterns)
        self.assertIn("queue-merge read: UNKNOWN, the merged lines could not be read from shared_names", err.getvalue(),
                      "the guard did not print UNKNOWN for the merged lines it could not import")

    def test_ql_green_turn_start_that_cannot_be_read_prints_unknown(self):
        # Green on the branch head. Catches: a turn whose start the guard cannot read falls back to the owner's last prompt, and
        # the guard does not say so. The UNKNOWN line on stderr is what tells the owner that a merge shown in a result is read
        # from that prompt, not from the turn's start.
        # Scope first: the first queued read is the read of the turn's start, and it is the one that fails; the other reads go through.
        real = RG.last_incoming_index
        queued_reads = []

        def fail_on_the_queued_start(records, *args, **kw):
            if kw.get("queued") and not queued_reads:
                queued_reads.append(True)
                raise ValueError("fixture: the turn's start")
            return real(records, *args, **kw)

        path = write_transcript(enqueued_history(), tempfile.mkdtemp(dir=RUN_FOLDER))
        hook = {"hook_event_name": "Stop", "transcript_path": path, "stop_hook_active": False}
        with mock.patch.object(RG, "last_incoming_index", new=fail_on_the_queued_start), \
                mock.patch("sys.stdin", io.StringIO(json.dumps(hook))), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            RG._stop_hook()
        self.assertTrue(queued_reads, "scope: the stop hook reached the queued read of the turn's start")
        self.assertIn("queue-merge read: UNKNOWN, the turn's start could not be read (ValueError)", err.getvalue(),
                      "the guard did not print UNKNOWN when the turn's start could not be read")



MAIL_ID = "0a1b2c3d4e5f"
MAIL_SEND = "~/.claude/bin/mail send --to cloud/session_abc --kind inform --body-file m.txt"
MAIL_SENT_OUT = mail_fixture.sent_out("cloud/session_abc", MAIL_ID)


class MailClaimNeedsTake(unittest.TestCase):
    """A reply that claims a mail send of the turn reached its session needs a shown take (RG.mail_claim_problem): the
    `sent` line proves a push only (decision session-messages, "Receipt")."""

    def records(self, *more, out=MAIL_SENT_OUT, command=MAIL_SEND, error=False):
        return [human("report it")] + bash_call(command, out, OWNER_AT, "tu_send", error) + list(more)

    def problem(self, records, reply):
        return RG.mail_claim_problem(records, records, reply)

    def test_a_claim_on_an_untaken_send_is_refused(self):
        for reply in ("Reported it to triage by mail.", "The acts are waiting for the coordinator.",
                      "I sent the coordinator the list.", "Mailed triage the plan.", "Triage has it now.",
                      "The message was delivered.", "The acts are waiting for that coordinator.",
                      "Three acts are waiting on my coordinator.", "The delete is waiting for the mailbox coordinator.",
                      "Queued the three acts for the coordinator.", "Passed the three acts to the coordinator.",
                      "Notified triage of the gap.", "The coordinator has been told.", "Flagged it to triage by mail.",
                      "Sent it to the coordinator. I have not read its CLAUDE.md.", "- Mailed triage the plan.\n- CI log not read.",
                      "It is not mine so I mailed triage.", "CI is not green so I mailed triage."):
            with self.subTest(reply=reply):
                self.assertIn(MAIL_ID, self.problem(self.records(), reply))

    def test_a_reply_that_says_not_yet_received_passes(self):
        for reply in ("Mailed triage the plan, not yet received.", "Sent to triage; not taken yet.",
                      "Mailed triage; the claim is `sent, not yet received`.", 'Mailed triage: "sent, not yet received".',
                      "Sent to triage by mail; no receipt yet.", "Mailed triage, awaiting its take."):
            with self.subTest(reply=reply):
                self.assertEqual(self.problem(self.records(), reply), "")

    def test_a_taken_status_line_clears_the_send(self):
        taken = bash_call("~/.claude/bin/mail status " + MAIL_ID,
                          MAIL_ID + " taken 2026-12-26T19:00:00Z by cloud/session_abc", OWNER_AT, "tu_status")
        self.assertEqual(self.problem(self.records(*taken), "Mailed triage the plan."), "")

    def test_an_open_status_or_a_taken_line_from_another_command_does_not_clear(self):
        for command, out in (("mail status " + MAIL_ID, MAIL_ID + " open"),
                             ("echo done", MAIL_ID + " taken 2026-12-26T19:00:00Z by cloud/session_abc")):
            with self.subTest(command=command):
                more = bash_call(command, out, OWNER_AT, "tu_status")
                self.assertIn(MAIL_ID, self.problem(self.records(*more), "Mailed triage the plan."))

    def test_no_claim_no_send_or_a_failed_send_passes(self):
        cases = (("no claim", self.records(), "The test passes."),
                 ("negated", self.records(), "I have not sent triage anything about the bug."),
                 ("a failed send", self.records(error=True), "Mailed triage the plan."),
                 ("the line from another command", self.records(command="cat notes.txt"), "Mailed triage the plan."),
                 ("a quoted claim", self.records(), "The doc says `mailed triage` there."))
        for name, records, reply in cases:
            with self.subTest(case=name):
                self.assertEqual(self.problem(records, reply), "")

    def test_a_sentence_that_claims_nothing_passes(self):
        for reply in ("I have not yet mailed triage.", "No mail was sent to the coordinator about the second bug.",
                      "The lane will merge on green.", "Triage has the lowest load, so I did nothing.", "Waiting on lane CI.",
                      "All tests passed on the lane.", "Every check passed in this session.", "Reported the result in this session.",
                      "The lint flagged a stale session file.", "The PR is queued behind the other lane.",
                      "Waiting for the session to start.", "The mail was not sent.", "The message was not delivered."):
            with self.subTest(reply=reply):
                self.assertEqual(self.problem(self.records(), reply), "")

    def test_only_the_turns_sends_are_judged(self):
        self.assertEqual(RG.mail_claim_problem(self.records(), [], "Mailed triage the plan."), "")

    def test_the_stop_hook_blocks_the_claim(self):
        with tempfile.TemporaryDirectory() as tmp:
            records = self.records(assistant_text("Mailed triage the plan."))
            payload = {"hook_event_name": "Stop", "transcript_path": write_transcript(records, tmp), "cwd": tmp}
            done = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "report_guard.py")],
                                  input=json.dumps(payload), capture_output=True, text=True, timeout=60)
            self.assertIn("Mail receipt guard", done.stdout, done.stderr)


class MailRequestNeedsAnswer(unittest.TestCase):
    """A turn that took a mail request and sent no reply to it is stopped once (RG.mail_answer_problem, ruling
    own-request-mail-answered). An inform is not held: its take prints no owed line."""

    TAKE = "~/.claude/bin/mail take " + MAIL_ID
    OWED = "taken %s\nrequest %s is owed an answer before this turn ends: `mail send ...`" % (MAIL_ID, MAIL_ID)

    def records(self, *more, out=OWED, command=TAKE, error=False):
        return [human("take it")] + bash_call(command, out, OWNER_AT, "tu_take", error) + list(more)

    def problem(self, records):
        return RG.mail_answer_problem(records)

    def reply(self, re_id=MAIL_ID, out="sent 0123456789ab to cloud/session_abc", error=False):
        return bash_call("~/.claude/bin/mail send --to cloud/session_abc --kind reply --re %s --body-file a.md" % re_id,
                         out, OWNER_AT, "tu_reply", error)

    def test_a_taken_request_with_no_reply_is_named(self):
        self.assertIn(MAIL_ID, self.problem(self.records()))

    def test_a_sent_reply_that_names_it_answers_it(self):
        self.assertEqual(self.problem(self.records(*self.reply())), "")

    def test_a_reply_that_failed_or_names_another_mail_does_not(self):
        for more in (self.reply(error=True), self.reply(re_id="ffffffffffff"), self.reply(out="not sent: offline")):
            self.assertIn(MAIL_ID, self.problem(self.records(*more)))

    def test_no_owed_line_from_a_take_passes(self):
        for records in (self.records(out="taken " + MAIL_ID), self.records(command="cat notes.txt"),
                        self.records(error=True)):
            self.assertEqual(self.problem(records), "")

    def test_only_the_turns_takes_are_judged(self):
        self.assertEqual(self.problem(self.records(assistant_text("Done."), human("next"))), "")

    def test_a_skill_text_or_a_peer_note_after_the_take_keeps_it_held(self):
        skill = {"type": "user", "isSidechain": False, "isMeta": True,
                 "message": {"role": "user", "content": "a skill's text"}}
        for more in (skill, peer_msg("a note")):
            with self.subTest(record=more["message"]["content"][:20]):
                self.assertIn(MAIL_ID, self.problem(self.records(more)))

    def test_the_check_starts_no_process(self):
        with mock.patch("subprocess.Popen", side_effect=AssertionError("a process started")):
            self.assertIn(MAIL_ID, self.problem(self.records()))

    def test_the_stop_hook_blocks_the_stop(self):
        with tempfile.TemporaryDirectory() as tmp:
            records = self.records(assistant_text("Working on it."))
            payload = {"hook_event_name": "Stop", "transcript_path": write_transcript(records, tmp), "cwd": tmp}
            done = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "report_guard.py")],
                                  input=json.dumps(payload), capture_output=True, text=True, timeout=60)
            self.assertIn("Mail answer guard", done.stdout, done.stderr)


class ShardWiring(unittest.TestCase):
    """REPORT_GUARD_SHARD=<i>/<n> is read by this file's entry point, so the two CI jobs each run half. The split itself is
    testing/shards.py's; a bad value fails loudly and runs nothing."""

    def test_a_bad_shard_value_fails_loudly_and_runs_nothing(self):
        # Named failure: the entry point ignores REPORT_GUARD_SHARD, so 2/1 runs the whole file and prints a "Ran " line.
        env = {**os.environ, "REPORT_GUARD_SHARD": "2/1"}
        r = subprocess.run([sys.executable, os.path.abspath(__file__)], capture_output=True, text=True, env=env)
        self.assertNotIn("Ran ", r.stdout + r.stderr, "REPORT_GUARD_SHARD=2/1 ran tests")
        self.assertNotEqual(r.returncode, 0, "REPORT_GUARD_SHARD=2/1 exited 0: " + r.stdout + r.stderr)
        self.assertIn("REPORT_GUARD_SHARD", r.stdout + r.stderr, "the shard error does not name REPORT_GUARD_SHARD")


if __name__ == "__main__":
    unittest.main(testLoader=shard_loader("REPORT_GUARD_SHARD"))
