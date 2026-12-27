#!/usr/bin/env python3
"""Cases for hooks/sendmessage_state.py, the SendMessage PreToolUse command hook.
Standard library only, and no test runner.

Run it from the repository root:

    python hooks/test_sendmessage_state.py

Each hook case runs the real script as a child, with the harness's stdin shape, and reads back
its exit code, stdout and stderr. Two fakes sit under it:
- `claude -p` (the model). A sitecustomize.py on the child's PYTHONPATH wraps subprocess.run, as
  hooks/test_reply_judge.py does, and answers `claude -p` with the JSON envelope that
  decision_watch.invoke_model parses. The real invoke_model runs on each canned answer.
- The reader stub (STUB_READER). Every hook run points the hook's pointer checkout at a temp clone
  whose receiver-state.mjs is that stub. Real node runs it. The stub reads the rows file the case
  wrote and prints the state with the repo's lib.mjs, so the rows-to-state mapping is real. Only the
  `claude agents --json` read is stubbed, and a stub failure prints unseen, as the real reader does.
  fake_claude.py's agents branch is now unused. The claude launcher stays on PATH for the model call.
Every claude call is recorded, so "no model call" is read from the record, not assumed.
CLAUDE_CONFIG_DIR is a fresh temp folder: no real pointer file or token is read.

Canary: every hook run must leave a `loaded` file (the sitecustomize ran) and, when the hook
reaches the reader, exactly one stub call naming the peer, with no agents call. Without them, a
"no model call" pass proves nothing.

Git: the sitecustomize also records every git start (kind git), so a rulings read is counted, not
assumed. The past-ruling cases put the fixture repo only in the payload's cwd. The child's own cwd
is a folder with no store, so a hook that reads the process cwd finds nothing and fails.

Timing: the answer cases set READER_TIMEOUT to None, so a slow runner cannot cut the stub short. A stub
that never answers ends at run_hook's cap as one FAIL line that names the case: a hang guard, not a speed
check. Only the hang and hold cases set a short timeout, and they need it to fire.

Mutation: SENDMESSAGE_STATE_UNDER_TEST names another copy of the hook to run instead.
"""
import atexit
import contextlib
import importlib.util
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import types
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
HOOK = os.environ.get("SENDMESSAGE_STATE_UNDER_TEST") or os.path.join(HERE, "sendmessage_state.py")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lint"))
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (the one home, lint/_test_temp.py)
ROOT = _test_temp.run_folder()  # every temp file of this run, fixture repos included, lives under it
sys.path.insert(0, os.path.join(HERE, "..", "testing"))
import cost_probe  # noqa: E402  the shared cost counters (testing/cost_probe.py)
import silent_child  # noqa: E402  a git that is silent or slow (testing/silent_child.py)
import lease_fixture  # noqa: E402  the lease record fixtures (testing/lease_fixture.py)
sys.path.insert(0, os.path.join(HERE, "..", "tests"))
import lift_line  # noqa: E402  the one reader of the lift line (tests/lift_line.py)
import limits  # noqa: E402  the one reader of the fixed limits (hooks/limits.json)
atexit.register(shutil.rmtree, ROOT, ignore_errors=True)  # a pass, a failed case or a crash leaves no folder
STUB_DIR = os.path.join(ROOT, "stub")
FAILED = []
SKIPPED = []
RUNS = [0]
PEER, OTHER = "peer", "other"
SID_A, SID_B = "ses00001", "ses00002"
ALLOW = '{"ok": true}'
FLAG = '{"ok": false, "reason": "parallelism-no-mid-task-talk: send only what changes the work."}'
READER_SECONDS = 3  # the hook's READER_TIMEOUT for the hang and hold cases, set by TIMED_HOOK
NO_BOUND = None  # the hook's READER_TIMEOUT for every answer case: the stub is never cut short
HOLD_MS = 30000  # the held child writes "done" only after this, far later than the hook's return
HARNESS_CAP = HOLD_MS // 1000 + 30  # a hang guard for the harness call, never a timing check

STUB_SITE = r'''
import itertools, json, os, subprocess, uuid
_real_run = subprocess.run
_real_popen = subprocess.Popen
_seq = itertools.count()


def _record(entry):
    """One file per call under SM_RECORD. No two writers share a file, so no line is cut; the name sorts in call order."""
    folder = os.environ["SM_RECORD"]
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "%06d-%s.json" % (next(_seq), uuid.uuid4().hex)), "x", encoding="utf-8") as f:
        f.write(json.dumps(entry))


class _RecordingPopen(_real_popen):
    """Writes one record per git start (subprocess.run and Popen both come here), then starts it as usual."""

    def __init__(self, args, *a, **kw):
        try:
            argv = [str(x) for x in args] if isinstance(args, (list, tuple)) else [str(args)]
            if argv and os.path.basename(argv[0]).lower() in ("git", "git.exe"):
                _record({"argv": argv, "kind": "git"})
        except Exception:
            pass  # a record that cannot be written never stops the git start
        _real_popen.__init__(self, args, *a, **kw)


subprocess.Popen = _RecordingPopen


def _fake_run(argv, **kwargs):
    if not (isinstance(argv, (list, tuple)) and argv
            and os.path.basename(str(argv[0])).lower() in ("claude", "claude.exe", "claude.cmd")):
        return _real_run(argv, **kwargs)
    prompt = kwargs.get("input") or b""
    prompt = prompt.decode("utf-8", "replace") if isinstance(prompt, bytes) else str(prompt)
    kind = "wording" if prompt.startswith("Judge this SendMessage call") else "busy"
    _record({"argv": list(argv), "kind": kind})
    if os.environ.get("SM_MODEL_FAIL"):
        return subprocess.CompletedProcess(argv, 1, stdout="", stderr="stub model failure")
    answer = os.environ["SM_WORDING_ANSWER" if kind == "wording" else "SM_ANSWER"]
    envelope = dict(json.loads(os.environ.get("SM_DURATIONS") or "{}"), result=answer)
    return subprocess.CompletedProcess(argv, 0, stdout=json.dumps(envelope), stderr="")


subprocess.run = _fake_run
with open(os.path.join(os.environ["SM_LOADED_DIR"], "loaded"), "w", encoding="utf-8") as f:
    f.write("1")
'''

FAKE_CLAUDE = r'''
import json, os, sys, uuid
folder = os.environ["SM_RECORD"]
os.makedirs(folder, exist_ok=True)
with open(os.path.join(folder, "000000-%s.json" % uuid.uuid4().hex), "x", encoding="utf-8") as f:
    f.write(json.dumps({"argv": sys.argv[1:]}))
if os.environ.get("SM_AGENTS_FAIL"):
    sys.exit(1)
if "-p" in sys.argv:
    sys.stdout.write(json.dumps(dict(json.loads(os.environ.get("SM_DURATIONS") or "{}"), result=os.environ["SM_ANSWER"])))
else:
    with open(os.environ["SM_AGENTS_FILE"], encoding="utf-8") as f:
        sys.stdout.write(f.read())
'''


# The reader stub: real node runs it in place of hooks/mods/session-board/hooks/receiver-state.mjs.
# idle or waiting prints that word. hang sleeps with no child. hold starts a child that keeps this
# process's stdout open, writes "started" first and "done" last; the hook must return before "done".
STUB_READER = r'''
import { spawn } from "node:child_process";
import { appendFileSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const dir = process.env.SM_READER_DIR;
const mode = process.env.SM_READER_MODE;
const holdMs = Number(process.env.SM_READER_HOLD_MS || "30000");
appendFileSync(join(dir, "reader.jsonl"), JSON.stringify({ argv: process.argv.slice(2) }) + "\n");
function report(word) {
    writeFileSync(join(dir, "word.txt"), word);  // written before the answer, so a crash leaves no word
    process.stdout.write(word + "\n");
}
if (mode === "idle" || mode === "waiting") {
    report(mode);
} else if (mode === "board") {
    // Only the claude board read is stubbed. The rows-to-state step is the repo's lib.mjs.
    if (process.env.SM_AGENTS_FAIL) {
        report("unseen");  // a failed board read prints unseen, as receiver-state.mjs does
    } else {
        const lib = await import(pathToFileURL(process.env.SM_LIB_PATH).href);
        report(lib.receiverState(lib.parseAgentsJson(readFileSync(process.env.SM_AGENTS_FILE, "utf8")), process.argv[2]));
    }
} else {
    if (mode === "hold") {
        // The child writes "started" first, holds the inherited stdout for the hold, and writes "done"
        // as its last act, so it must outlive a kill of node alone. On Windows, node puts each plain
        // child in a job that dies with node, so the done-writer is detached; a tree kill still reaches
        // it. "&&" holds done until the hold finishes: a kill of the hold must not reach it. Relative
        // names, with cwd set, keep the cmd quoting free of spaces.
        const secs = Math.ceil(holdMs / 1000);
        const stdio = ["ignore", "inherit", "inherit"];
        const child = process.platform === "win32"
            ? spawn("cmd.exe", ["/d", "/c", "echo 1 > started.flag & ping -n " + (secs + 1) + " 127.0.0.1 > nul && echo 1 > done.flag"],
                     { stdio, cwd: dir, windowsHide: true, detached: true })
            : spawn("sh", ["-c", "echo 1 > started.flag && sleep " + secs + " && echo 1 > done.flag"], { stdio, cwd: dir });
        child.on("error", () => {});
    }
    setTimeout(() => {}, holdMs + 5000);  // exits by itself if nothing kills it
}
'''

# Runs the hook with READER_TIMEOUT set: a number, or None for no wait bound. The product reads that
# module global at call time, so a fix that changes how the reader is run still meets this seam.
TIMED_HOOK = r'''
import importlib.util, sys
spec = importlib.util.spec_from_file_location("sendmessage_state_timed", %r)
hook = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hook)
hook.READER_TIMEOUT = %r
sys.exit(hook.main())
'''


def check(name, ok, detail=""):
    if ok:
        print("ok   " + name)
    else:
        FAILED.append(name)
        print("FAIL " + name + (" :: " + detail if detail else ""))


def skip(name, detail=""):
    """NOT-RUN: the case could not reach its precondition in time. Reported as SKIP, never PASS or FAIL."""
    SKIPPED.append(name)
    print("SKIP " + name + (" :: " + detail if detail else ""))
    if os.environ.get("GITHUB_ACTIONS"):  # a SKIP leaves the step green, so CI shows it as a warning
        print("::warning::SKIP " + name.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A"))


def write_launchers():
    os.makedirs(STUB_DIR, exist_ok=True)
    for name, text in (("sitecustomize.py", STUB_SITE), ("fake_claude.py", FAKE_CLAUDE)):
        with open(os.path.join(STUB_DIR, name), "w", encoding="utf-8") as f:
            f.write(text)
    fake = os.path.join(STUB_DIR, "fake_claude.py")
    posix = os.path.join(STUB_DIR, "claude")
    with open(posix, "w", encoding="utf-8", newline="\n") as f:
        f.write('#!/bin/sh\nexec "%s" "%s" "$@"\n' % (sys.executable, fake))
    os.chmod(posix, 0o755)
    with open(os.path.join(STUB_DIR, "claude.cmd"), "w", encoding="utf-8", newline="\r\n") as f:
        f.write('@"%s" "%s" %%*\r\n' % (sys.executable, fake))


def argv_lines(path, kind=None):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]
    return [r["argv"] for r in rows if kind is None or r.get("kind") == kind]


def record_lines(folder, kind=None):
    """The argv of each call record under one folder, in call order, of one kind (or of all kinds)."""
    if not os.path.isdir(folder):
        return []
    rows = []
    for name in sorted(os.listdir(folder)):
        with open(os.path.join(folder, name), encoding="utf-8") as f:
            rows.append(json.load(f))
    return [r["argv"] for r in rows if kind is None or r.get("kind") == kind]


def read_text(path):
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return f.read()


class Run:
    def __init__(self, proc, base, elapsed):
        self.base = base
        self.code = proc.returncode
        self.out = proc.stdout or ""
        self.err = proc.stderr or ""
        self.elapsed = elapsed
        self.loaded = os.path.exists(os.path.join(base, "loaded"))
        self.started = os.path.exists(os.path.join(base, "started.flag"))  # the hold child's first act
        self.done = os.path.exists(os.path.join(base, "done.flag"))  # the hold child's last act
        self.word = read_text(os.path.join(base, "word.txt"))  # the state the stub printed, if it got that far
        self.calls = record_lines(os.path.join(base, "calls"))
        self.reader_calls = argv_lines(os.path.join(base, "reader.jsonl"))
        self.model_calls = [a for a in record_lines(os.path.join(base, "calls"), "busy") if "-p" in a]  # the busy judge
        self.wording_calls = [a for a in record_lines(os.path.join(base, "calls"), "wording") if "-p" in a]
        self.log = read_text(os.path.join(base, "config", "guard.log")) or ""
        self.agents_calls = [a for a in self.calls if a[:2] == ["agents", "--json"]]
        self.git_starts = record_lines(os.path.join(base, "calls"), "git")
        self.rulings_reads = [a for a in self.git_starts if "grep" in a and any("roadmap/rulings" in x for x in a)]  # the store read
        self.roster_reads = [a for a in self.git_starts if is_lease_read(a)]  # the hat lease read: one for-each-ref of the lease refs

    def deny(self):
        """The hookSpecificOutput of a deny, or None when stdout is empty."""
        if not self.out.strip():
            return None
        return json.loads(self.out)["hookSpecificOutput"]


def detail(r):
    return "code=%s out=%r err=%r busy=%d wording=%d agents=%d reader=%d word=%r loaded=%s wall=%.1fs" % (
        r.code, r.out[:160], r.err[-200:], len(r.model_calls), len(r.wording_calls), len(r.agents_calls),
        len(r.reader_calls), r.word, r.loaded, r.elapsed)


def point_reader_at_stub(cfg, base):
    """Put STUB_READER where the session-board reader would be found, so a reader start shows in the record.
    No send starts the reader now, so a case that counts reader calls expects none."""
    clone = os.path.join(base, "clone")
    reader = os.path.join(clone, "mods", "session-board", "hooks", "receiver-state.mjs")
    os.makedirs(os.path.dirname(reader))
    with open(reader, "w", encoding="utf-8") as f:
        f.write(STUB_READER)
    with open(os.path.join(cfg, "CLAUDE.md"), "w", encoding="utf-8") as f:
        f.write("@%s/CLAUDE.md\n" % clone.replace("\\", "/"))


def run_hook(stdin_text, rows=None, answer=ALLOW, model_fail=False, agents_fail=False,
             reader_mode="board", reader_seconds=NO_BOUND, direct=False, cap=120, wording=ALLOW,
             override=None, base=None, cwd=None):
    RUNS[0] += 1
    base = os.path.join(ROOT, "run-%03d" % RUNS[0])
    cfg = os.path.join(base, "config")
    os.makedirs(cfg)
    if override is not None:  # (session id, override file body): the override the owner's prompt would write
        write_pass(cfg, *override)
    agents = os.path.join(base, "agents.json")
    with open(agents, "w", encoding="utf-8") as f:
        f.write(json.dumps(rows if rows is not None else []))
    env = {k: v for k, v in os.environ.items() if not k.startswith(("SM_", "GIT_"))}  # GIT_DIR would move the hook's git
    env.update({
        "CLAUDE_CONFIG_DIR": cfg,
        "PATH": STUB_DIR + os.pathsep + os.environ.get("PATH", ""),
        "PYTHONPATH": STUB_DIR,
        "SM_LOADED_DIR": base,
        "SM_RECORD": os.path.join(base, "calls"),
        "SM_AGENTS_FILE": agents,
        "SM_ANSWER": answer,
        "SM_WORDING_ANSWER": wording,
        "SM_DURATIONS": json.dumps(cost_probe.ENVELOPE_DURATIONS),  # the envelope a model call returns (ruling 86e)
    })
    if model_fail:
        env["SM_MODEL_FAIL"] = "1"
    if agents_fail:
        env["SM_AGENTS_FAIL"] = "1"
    script = HOOK
    point_reader_at_stub(cfg, base)  # every run: no case reaches the real reader
    env.update({"SM_READER_DIR": base, "SM_READER_MODE": reader_mode, "SM_READER_HOLD_MS": str(HOLD_MS),
                "SM_LIB_PATH": os.path.join(os.path.dirname(HERE), "mods", "session-board", "hooks", "lib.mjs")})
    if not direct:  # the hook's own READER_TIMEOUT is replaced here; direct runs the script as shipped
        script = os.path.join(base, "hook_timed.py")
        with open(script, "w", encoding="utf-8") as f:
            f.write(TIMED_HOOK % (HOOK, reader_seconds))
    started = time.monotonic()
    proc = subprocess.run([sys.executable, script], input=stdin_text, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=env, timeout=cap, cwd=cwd)
    return Run(proc, base, time.monotonic() - started)


def hook_input(to=PEER, message="Status: the step is done, no change for you.", session=SID_A, agent=None, cwd=None,
               transcript=None):
    payload = {"session_id": session, "tool_name": "SendMessage", "tool_input": {"to": to, "message": message}}
    if agent:
        payload["agent_id"] = agent
    if cwd:  # the payload's cwd: the repo the hook reads (Claude Code sends it on each tool call)
        payload["cwd"] = cwd
    if transcript:  # the payload's transcript_path: the sender's own transcript, where a reply's from is read
        payload["transcript_path"] = transcript
    return json.dumps(payload)


def write_pass(cfg, session, body):
    """Write <config>/state/override/<session>.json, the owner override (hooks/override.py)."""
    folder = os.path.join(cfg, "state", "override")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, session + ".json"), "w", encoding="utf-8") as f:
        f.write(body if isinstance(body, str) else json.dumps(body))


def row(sid, name, status, cwd="/x/app"):
    return {"sessionId": sid, "cwd": cwd, "name": name, "status": status}


# ---- the hook helpers

def load_hook():
    spec = importlib.util.spec_from_file_location("sendmessage_state_under_test", HOOK)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def wording_row():
    """(model, effort) of the SendMessage wording judge's row, read by the reader the call uses (guard_agent_spawn.judge_rows
    on the record beside this checkout). The hook types neither, so the
    expected model is the row's, and None when the row is gone."""
    from guard_agent_spawn import judge_rows
    return (judge_rows(os.path.dirname(HERE)) or {}).get("sendmessage wording judge")


# ---- the hook, run as a child with the harness's stdin shape

def case_idle_and_waiting_allow_with_no_model_call():
    # The busy judge is retired for SendMessage (the fast loosening of
    # parallelism-no-mid-task-talk), so no board read runs for any receiver. The stub reader is that read:
    # its record must stay empty. The wording judge reads every send, once.
    for status in ("idle", "waiting"):
        r = run_hook(hook_input(), reader_mode=status)
        check("%s receiver: allow, no busy call, no board read, one wording call, no output" % status,
              r.code == 0 and r.out == "" and r.err == "" and not r.model_calls and not r.agents_calls
              and len(r.wording_calls) == 1 and r.loaded and r.reader_calls == [], detail(r))


def case_busy_flag_rows():
    # A busy receiver. The busy judge is never called, so its FLAG cannot refuse and no board read runs. The wording
    # judge still reads the send; its blank-reason FLAG keeps the default-reason branch under test.
    r = run_hook(hook_input(), rows=[row(SID_A, PEER, "busy")], answer=FLAG)
    check("busy receiver + busy-judge FLAG: allow, no busy call, no board read, one wording call",
          r.code == 0 and r.out == "" and r.err == "" and not r.model_calls and not r.reader_calls
          and len(r.wording_calls) == 1, detail(r))
    r = run_hook(hook_input(), rows=[row(SID_A, PEER, "busy")], wording='{"ok": false, "reason": "   "}')
    check("busy receiver + wording FLAG with a blank reason: a note with the default reason, no busy call",
          is_note(r) and "the receiver must hear only what changes its work." in (note_of(r) or "")
          and not r.model_calls and not r.reader_calls, detail(r))


def case_busy_allows_when_the_model_does_not_flag():
    r = run_hook(hook_input(), rows=[row(SID_A, PEER, "busy")], answer=ALLOW)
    check("busy receiver: allow, no busy call, no board read, one wording call",
          r.code == 0 and r.out == "" and r.err == "" and not r.model_calls and not r.reader_calls
          and len(r.wording_calls) == 1, detail(r))


def case_unseen_receivers_allow_with_no_model_call():
    cases = [
        ("no board row for the name", [row(SID_B, OTHER, "busy")]),
        ("a duplicate name", [row(SID_A, PEER, "busy"), row(SID_B, PEER, "idle")]),
        ("an unknown status", [row(SID_A, PEER, "running")]),
    ]
    for label, rows in cases:
        r = run_hook(hook_input(), rows=rows)
        check("unseen (%s): allow, no busy call, no board read, one wording call" % label,
              r.code == 0 and r.out == "" and r.err == "" and not r.model_calls and not r.reader_calls
              and len(r.wording_calls) == 1, detail(r))
    # SM_AGENTS_FAIL: the stub stands in for a failed claude read. No board read runs, so the failure cannot refuse.
    r = run_hook(hook_input(), rows=[row(SID_A, PEER, "busy")], agents_fail=True)
    check("unseen (agents list fails): allow, no busy call, no board read",
          r.code == 0 and r.out == "" and r.err == "" and not r.model_calls and not r.reader_calls, detail(r))


def case_advisor_named_receiver_is_a_peer():
    # The terminal advisor is retired (questions-go-to-owner), so no name is carved out: a busy session named
    # advisor-ab is judged by the wording judge like any peer, and never by a busy call.
    for name in ("advisor-ab", "advisorx", "advisor-asks-xx", "advisor-a", "advisor-abcdefg"):
        r = run_hook(hook_input(to=name, message="Chat."), rows=[row(SID_A, name, "busy")], wording=FLAG)
        check("%s is a peer, judged by the wording judge, no busy call" % name,
              is_note(r) and len(r.wording_calls) == 1 and not r.model_calls, detail(r))


def case_malformed_input_fails_open_with_no_deny():    # direct=True runs the script as shipped, so its __main__ line is under test. The first two raise
    # inside main() and print the failed-open line, with no judge call. The rest are not a plain message
    # to a named receiver: no board read and no busy call, but the wording judge still reads them.
    for label, text, opened, wording in (
        ("stdin is not JSON", "not json", True, 0),
        ("tool_input is not an object", '{"tool_input": "oops"}', True, 0),
        ("to is not a string", '{"tool_input": {"to": 5, "message": "x"}}', False, 1),
        ("to is blank", '{"tool_input": {"to": "  ", "message": "x"}}', False, 1),
        ("message is an object", '{"tool_input": {"to": "peer", "summary": "s", "message": {"type": "x"}}}', False, 1),
    ):
        r = run_hook(text, rows=[row(SID_A, PEER, "busy")], answer=FLAG, direct=True)
        check("malformed input (%s): exit 0, no deny, no busy call, %d wording call, no reader call, failed-open line %s"
              % (label, wording, "printed" if opened else "absent"),
              r.code == 0 and r.out == "" and not r.model_calls and len(r.wording_calls) == wording
              and r.reader_calls == [] and ("failed open" in r.err) == opened, detail(r))
    r = run_hook('{"session_id": "%s", "tool_input": {"to": "peer", "summary": "chat about X", "message": {"type": "x"}}}'
                 % SID_A, wording=FLAG, direct=True)
    check("a structured message the wording judge flags: one note, no board read",
          is_note(r) and len(r.wording_calls) == 1 and r.reader_calls == [], detail(r))


def case_busy_receiver_never_starts_a_hanging_reader():
    # A reader that would hang with no child, under the short timeout. No board read runs, so no reader starts, no busy
    # call is made, and no board-timeout line prints. The busy FLAG would refuse if the busy judge ran.
    r = run_hook(hook_input(), rows=[row(SID_A, PEER, "busy")], answer=FLAG,
                 reader_mode="hang", reader_seconds=READER_SECONDS)
    check("busy receiver, reader that would hang: exit 0, no deny, no reader start, no busy call, no board-timeout line",
          r.code == 0 and r.out == "" and not r.model_calls and not r.reader_calls
          and "board read timed out" not in r.err, detail(r))


def case_busy_receiver_never_starts_a_holding_reader():
    # A reader whose child would hold the stdout pipe (HOLD_MS). No board read runs, so no child is started, held or
    # waited on. The harness cap is a hang guard only: a run that reaches it is NOT-RUN, never a pass.
    try:
        r = run_hook(hook_input(), rows=[row(SID_A, PEER, "busy")], answer=FLAG,
                     reader_mode="hold", reader_seconds=READER_SECONDS, cap=HARNESS_CAP)
    except subprocess.TimeoutExpired:  # the hold ends at HOLD_MS and the stub by itself 5 s later
        skip("busy receiver, reader that holds the pipe: the hook returned before the harness cap",
             "still running after %d s: a slow runner, so the hold is not tested" % HARNESS_CAP)
        return
    check("busy receiver, reader that would hold the pipe: exit 0, no deny, no reader start, no busy call",
          r.code == 0 and r.out == "" and not r.model_calls and not r.reader_calls and not r.done, detail(r))


def case_model_failures_fail_open_with_no_deny():
    # The wording judge is the only model call a send makes. A failure of it fails open, and no busy call runs.
    # A failed wording call prints the shared alert (decision judge-fail-alert, owner 23:32 CST Dec 16, 2026).
    r = run_hook(hook_input(), rows=[row(SID_A, PEER, "busy")], model_fail=True)
    check("busy receiver + model exits non-zero: exit 0, no deny, wording failed-open line, no busy call, shared alert",
          r.code == 0 and "Judge call failed: sendmessage wording judge error" in r.out and "failed open" in r.err
          and len(r.wording_calls) == 1 and not r.model_calls, detail(r))
    r = run_hook(hook_input(), rows=[row(SID_A, PEER, "busy")], wording='{"verdict": "FLAG"}')
    check("busy receiver + off-shape wording answer: exit 0, no deny, failed-open line, no busy call, shared alert",
          r.code == 0 and "Judge call failed: sendmessage wording judge error" in r.out and "failed open" in r.err
          and len(r.wording_calls) == 1 and not r.model_calls, detail(r))


def case_model_row_names_the_call():
    # The model-per-role table has one row per model call of this hook; each row's model and effort
    # must equal what the call uses.
    # Wording judge: its row's model, and no --effort (the model's default).
    # The busy judge is retired for SendMessage, so its row goes from the table.
    record = os.path.join(os.path.dirname(HERE), "docs", "decisions", "agent-model-cap.md")
    try:
        with open(record, encoding="utf-8") as f:
            lines = [line for line in f if line.startswith("|")]
    except OSError as exc:
        lines = []
        check("model table: record readable", False, str(exc))
    busy_rows = [line for line in lines if line.startswith("| SendMessage busy judge")]
    wording_rows = [line for line in lines if line.startswith("| SendMessage wording judge")]
    check("model table: no row for the SendMessage busy judge (no busy call is made)", len(busy_rows) == 0,
          repr(busy_rows)[:200])
    check("model table: exactly one row for the SendMessage wording judge", len(wording_rows) == 1,
          repr(wording_rows)[:200])
    if len(wording_rows) == 1:
        cells = [c.strip() for c in wording_rows[0].strip().strip("|").split("|")]
        model = (wording_row() or (None, None))[0]  # None when the row is gone: a FAIL
        check("model table: wording row names the model its row reads (%s)" % model,
              bool(model) and model in cells[1], repr(cells[1:2]))
        check("model table: wording row effort is the model default", cells[2].startswith("model default"),
              repr(cells[2:3]))


def case_wording_call_carries_its_model_and_no_effort():
    model = (wording_row() or (None, None))[0]
    r = run_hook(hook_input(), reader_mode="idle")
    argv = r.wording_calls[0] if len(r.wording_calls) == 1 else []
    pairs = list(zip(argv, argv[1:]))
    check("wording call: --model %s, no --effort" % model,
          bool(model) and ("--model", model) in pairs and "--effort" not in argv, detail(r) + " argv=%r" % argv)


NOTE_HEAD = "parallelism-no-mid-task-talk: this message was sent; note: "  # the wording note's lead (hooks/sendmessage_state.py note)


def note_of(r):
    """The additionalContext of a wording note on stdout, or None when stdout holds no note (a deny has a
    permissionDecision, so it is no note)."""
    try:
        hook_out = json.loads(r.out)["hookSpecificOutput"]
    except (ValueError, KeyError, TypeError):
        return None
    if not isinstance(hook_out, dict) or "permissionDecision" in hook_out:
        return None
    text = hook_out.get("additionalContext")
    return text if isinstance(text, str) else None


def is_note(r):
    """True for a run that lets the send through and prints one wording note: exit 0, a note on stdout, no deny."""
    note = note_of(r)
    return r.code == 0 and note is not None and note.startswith(NOTE_HEAD)


def noted_lines(r):
    """The guard.log lines of the wording finding itself (the judge-call line of the model call is not one)."""
    return [line for line in r.log.split("\n") if "\tnoted\tparallelism-no-mid-task-talk\t" in line]


def case_wording_judge_notes_any_receiver():
    # The wording judge reads every send, so an idle, busy or unseen receiver gets a note on its FLAG. The send goes
    # through: exit 0, no deny. The note names the rule once, says the message was sent, and ends with the record it
    # cites (NOTE_CITE, the hook's one home).
    cite = getattr(load_hook(), "NOTE_CITE", None)
    for label, kwargs in (("idle", {"reader_mode": "idle"}),
                          ("unseen", {"rows": [row(SID_B, OTHER, "busy")]}),
                          ("busy, busy judge ok", {"rows": [row(SID_A, PEER, "busy")], "answer": ALLOW})):
        r = run_hook(hook_input(message="Chat."), wording=FLAG, **kwargs)
        note = note_of(r) or ""
        check("wording FLAG (%s): one note carrying the rule and where to send, the send goes through" % label,
              is_note(r) and bool(cite) and note.rstrip().endswith(cite)
              and note.count("parallelism-no-mid-task-talk") == 1
              and len(r.wording_calls) == 1, detail(r))
    r = run_hook(hook_input(message="Chat."), reader_mode="idle", wording=FLAG)
    check("wording FLAG: the note writes one noted line for the rule, and no deny line",
          len(noted_lines(r)) == 1 and "\tdeny\t" not in r.log, detail(r) + " log=%r" % r.log)
    fields = noted_lines(r)[0].split("\t") if noted_lines(r) else []
    check("wording FLAG: the noted line's matched field opens with the envelope's durations (ruling 86e)",
          len(fields) >= 5 and fields[4].startswith(cost_probe.LINE_DURATIONS), detail(r) + " fields=%r" % (fields,))


FUTURE, PAST = "2099-01-01T00:00:00+00:00", "2000-01-01T00:00:00+00:00"
TIMED = {"kind": "timed", "until": FUTURE}
ONCE = {"kind": "once", "until": FUTURE, "id": "0" * 32}


def claims(r):
    folder = os.path.join(r.base, "config", "state", "override")
    return [n for n in os.listdir(folder) if n.endswith(".claim")] if os.path.isdir(folder) else []


def case_override_does_not_touch_a_wording_note():
    # decision owner-override lifts a refusal. A wording finding is a note, never a refusal, so no override state changes
    # it: the send goes through with its note, no override line is written, and no one-act override is spent.
    both = {"rows": [row(SID_A, PEER, "busy")], "answer": FLAG, "wording": FLAG}
    for label, override, inp, kwargs in (
        ("timed override, both judges FLAG", (SID_A, TIMED), hook_input(), both),
        ("timed override, an agent's call", (SID_A, TIMED), hook_input(agent="a1"), both),
        ("one-act override, wording FLAG", (SID_A, ONCE), hook_input(), {"reader_mode": "idle", "wording": FLAG}),
        ("one-act override, busy receiver, wording FLAG", (SID_A, ONCE), hook_input(), {"rows": [row(SID_A, PEER, "busy")], "wording": FLAG}),
        ("one-act override, an agent's call", (SID_A, ONCE), hook_input(agent="a1"), both),
        ("an ended override", (SID_A, dict(TIMED, until=PAST)), hook_input(), both),
        ("another session's override", (SID_B, TIMED), hook_input(), both),
        ("a corrupt override file", (SID_A, "{not json"), hook_input(), both),
        ("no override", None, hook_input(), both),
    ):
        r = run_hook(inp, override=override, **kwargs)
        check("%s: the send goes through with its note, no override line, no claim spent" % label,
              is_note(r) and "\toverride\t" not in r.log and not claims(r), detail(r) + " log=%r" % r.log)
    r = run_hook(hook_input(), override=(SID_A, ONCE), reader_mode="idle", wording=ALLOW)
    check("one-act override: an allowed send leaves it unspent", r.out == "" and claims(r) == [], detail(r))


ACT_MESSAGE = "Act: merge PR 4752 once the checks are green.\nThe owner's yes covers this one merge."
AGENT_ID = "a3f9c1d07e2b4a851"  # an agent's id: `a` and 16 hex digits (hooks/sendmessage_state.py AGENT_ID_TO)


def case_note_names_where_to_go_and_offers_no_override():
    # A note ends with where to send instead (GO_INSTEAD, the hook's one home). It offers no override: it refuses nothing,
    # so there is nothing an override would lift.
    go_instead = getattr(load_hook(), "GO_INSTEAD", None)
    for label, inp in (("main session", hook_input()), ("agent's call", hook_input(agent="a1"))):
        r = run_hook(inp, reader_mode="idle", wording=FLAG)
        note = note_of(r) or ""
        check("a note for the %s names where to send instead and offers no override" % label,
              is_note(r) and bool(go_instead) and go_instead in note and "override" not in note, detail(r))


def case_a_wording_note_never_denies():
    # A note refuses nothing. Across each receiver state, a busy receiver, an override in place and a structured message,
    # a wording FLAG leaves exit 0 and one note, and no permissionDecision.
    runs = [run_hook(hook_input(message="Chat."), reader_mode=state, wording=FLAG) for state in ("idle", "waiting")]
    runs.append(run_hook(hook_input(message="Chat."), rows=[row(SID_A, PEER, "busy")], wording=FLAG))
    runs.append(run_hook(hook_input(message="Chat."), override=(SID_A, ONCE), reader_mode="idle", wording=FLAG))
    runs.append(run_hook('{"session_id": "%s", "tool_input": {"to": "peer", "summary": "chat", "message": {"type": "x"}}}'
                         % SID_A, wording=FLAG, direct=True))
    check("a wording FLAG across receivers, an override and a structured message: each is a note, none a deny",
          all(is_note(r) and r.deny() is not None and "permissionDecision" not in r.deny() for r in runs),
          detail(runs[-1]))


def case_act_message_skips_the_wording_judge():
    # A lane instruction opens with `Act:` on its first non-blank line, and the wording judge never reads it: no call,
    # no note, no output. Controls: the marker on a later line is read like any message, and a past-ruling refusal still
    # comes first (the skip runs after it).
    r = run_hook(hook_input(message=ACT_MESSAGE), reader_mode="idle", wording=FLAG)
    check("Act: on the first non-blank line: exit 0, no wording call, no note, empty stdout",
          r.code == 0 and r.out == "" and r.err == "" and not r.wording_calls and not r.model_calls, detail(r))
    r = run_hook(hook_input(message="\n  \n" + ACT_MESSAGE), reader_mode="idle", wording=FLAG)
    check("Act: after blank lines is still the first non-blank line: no wording call, empty stdout",
          r.code == 0 and r.out == "" and not r.wording_calls, detail(r))
    r = run_hook(hook_input(message="Status: the step is done.\n" + ACT_MESSAGE), reader_mode="idle", wording=FLAG)
    check("control: Act: on a later line is read by the wording judge, one call and one note",
          is_note(r) and len(r.wording_calls) == 1, detail(r))
    text = settled_text(SETTLING[0][1], "`decision %s`" % SLUG)
    r = run_hook(hook_input(message="Act: " + text, cwd=store("roster")), reader_mode="idle", cwd=store("plain"),
                 wording=FLAG)
    reason = denied(r) or ""
    check("Act: with a settling message that cites a superseded decision: past-ruling still denies, no wording call",
          reason.startswith("past-ruling: ") and not r.wording_calls, detail(r))


def case_agent_id_recipient_skips_the_wording_judge():
    # A send to an agent's id (`a` and 16 hex digits) is never read by the wording judge: no call, no note, no output.
    # Control: a 15-digit id is no agent id, so the wording judge reads the send and its FLAG notes it.
    r = run_hook(hook_input(to=AGENT_ID, message=ROLE_MESSAGE), reader_mode="idle", wording=FLAG)
    check("send to an agent id: exit 0, no wording call, no note, empty stdout",
          r.code == 0 and r.out == "" and not r.wording_calls and not r.model_calls, detail(r))
    r = run_hook(hook_input(to=AGENT_ID[:-1], message=ROLE_MESSAGE), reader_mode="idle", wording=FLAG)
    check("control: a 15-digit id is no agent id, the wording judge reads it and its FLAG notes it",
          is_note(r) and len(r.wording_calls) == 1, detail(r))


# ---- the past-ruling check: a settling message that cites a decision a ruling superseded
#
# The check reads the rulings store (the roadmap ref's roadmap/rulings tree) with git, in the payload's cwd.
# Each past-ruling case runs the child with its own cwd in a folder with no store (the "plain" kind), and
# puts the fixture repo only in the payload, so a hook that reads the process cwd finds no store and fails.


class FixtureError(Exception):
    """A fixture repo did not build. Its case records one FAIL line, and the other cases still run."""


SETTLING = (  # one phrase per message: a check that matches only some of the phrases fails the others
    ("settled", "This is settled."),
    ("no owner item", "There is no owner item for it."),
    ("already ruled", "It is already ruled."),
    ("owner already decided", "The owner already decided it."),
)
SLUG = "action-pins-follow-sessions"  # the decision R44 supersedes: the incident's decision
KEPT = "kept-decision"  # cited by no ruling's ref line
FREE = "free-text-decision"  # named only in r46's free ruling text
PREFIX = "action-pins"  # a true prefix of SLUG, cited by no ruling
FORK = "roadmap-fork"  # a fork worktree's record branch, which the layout extras key record-branch names
BAD_KEY = "roadmap fork"  # a record-branch key that is no branch name: it has a space
R44_PATH = "roadmap/rulings/r44.json"
R44_REF = ('docs/decisions/%s.md: "Pins stay current on demand: the session that runs the tool sees the drift '
           'and moves the pin. No bot and no schedule."' % SLUG)
R44_TEXT = ("- **R44. Child repos follow claude-settings, with cited exceptions only.** Free text: decision %s "
            "says pins move only when a session sees drift." % SLUG)
R46_TEXT = "- **R46. Fixture ruling with a free-text mention only.** Free text: decision %s stands as written." % FREE
R47_REF = "test-strategy-reset: Reset of the test strategy: the old plan applies no longer, and the new plan replaces it."
R47_TEXT = "- **R47. Fixture ruling that replaces the test strategy.** Free text: a new strategy note, nothing more."
R48_REF = ('docs/decisions/punct-case-decision.md: "CURRENT demand: the Session sees the DRIFT, and it moves on; '
           'no SCHEDULE!"')  # the same key words as R44's sentence, in other case and punctuation
R48_TEXT = "- **R48. Fixture ruling whose quoted sentence has other case and punctuation.** Free text: none."
R49_TEXT = "- **R49. Fixture ruling that retires a whole decision by its docs path.** Free text: none."
R50_TEXT = "- **R50. Fixture ruling that retires a whole decision by its bare slug.** Free text: none."
LAST_SLUGS = ("list-oxford-last", "semi-last-decision", "paren-last-decision", "slash-last-decision")  # r51 retires each
R51_TEXT = "- **R51. Fixture ruling that retires the last slug of each cite list.** Free text: none."
R52_REF = "lint/report_guard.py:36: 'The refusal remedy never names an owner, per decision guard-remedy-not-to-owner.'"
R52_TEXT = "- **R52. Fixture ruling whose code-style ref mentions a decision in the middle of its text.** Free text: none."
KEY_SENTENCE = "The session sees the drift."  # two key words shared with R44's sentence: the deny threshold
CITE_FORMS = ("docs/decisions/%s.md", "`docs/decisions/%s`", "decision %s", "decisions `%s`", "decision `%s`")
GIT_IDENT = {"GIT_AUTHOR_NAME": "fixture", "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
             "GIT_COMMITTER_NAME": "fixture", "GIT_COMMITTER_EMAIL": "fixture@example.invalid"}
STORES = {}  # one fixture repo per kind, built on first use and shared by the cases of this run
# The roster store (decision lease). The send check reads each hat's lease ref on origin, and the record's Standing sessions
# rows are stale hand rows that name no lease: a send to a lease holder passes, and a send to a hand row is judged.
HAND_ROW_IDS = (("Coordinator", "session_0c01"), ("Triage", "session_0t01"), ("Consultant", "session_0k01"),
                ("Batch runner", "session_0b01"), ("Resource manager", "session_0r01"))  # the rows the record still holds
LOCAL_COORD = "local_1c0a2e4f-6b8d-4f10-9a2c-3e5f7a9b1d20"  # the coordinator's desktop id, in no hand row: its lease's local line names it
ROLE_IDS = (("Coordinator", LOCAL_COORD), ("Triage", "session_0t01"), ("Consultant", "session_0k02"))  # a hat lease holder's send id
# session_0b02 holds a lease of the removed batch-runner hat (ruling own-eliminate-batch-runner), which is no lease.
NO_LEASE_IDS = (("Consultant", "session_0k01"), ("Batch runner", "session_0b01"), ("Batch runner", "session_0b02"),
                ("Resource manager", "session_0r01"))  # a hand row's id: no lease names it, so the send is judged
ROLE_SID = dict(ROLE_IDS)
LEASES = {"coordinator": lease_fixture.lease_text("coordinator", LOCAL_COORD[len("local_"):], "coordinator", local=LOCAL_COORD),
          "triage": lease_fixture.lease_text("triage", "session_0t01", "triage"),
          "consultant": lease_fixture.lease_text("consultant", "session_0k02", "consultant"),
          "batch-runner": lease_fixture.lease_text("batch-runner", "session_0b02", "batch runner 10")}
ROSTER_MD = ("# Fixture record\n\n## Standing sessions\n\n"  # the stale row shape of the record, which no reader reads for a send
             + "".join('- %s (a standing session): "fixture %s", %s, since 2026-11-10 14:29 CST.\n'
                       % (role, role.lower(), sid) for role, sid in HAND_ROW_IDS)
             + "\n## Next\n\n- nothing\n")


def is_lease_read(argv):
    """True for the one git start that reads the hat lease refs: a for-each-ref of refs/remotes/origin/lease/ (decision lease)."""
    return "for-each-ref" in argv and any(str(a).startswith("refs/remotes/origin/lease") for a in argv)

FROM_CLOUD, FROM_DESKTOP, OTHER_PEER = "session_0p01", "session_0p02", "session_0p09"  # peers that sent a reply


def settled_text(sentence, cite):
    return "%s Pin the four actions to a main commit, per %s. %s" % (sentence, cite, KEY_SENTENCE)


def ruling_json(rid, ruling, refs=()):
    """refs: a ref string (kind main-sentence, the docs-path shape) or a {"kind", "ref"} dict."""
    supersedes = [r if isinstance(r, dict) else {"kind": "main-sentence", "ref": r} for r in refs]
    return json.dumps({"id": rid, "at": "2026-11-11T14:05:00-06:00", "ruling": ruling, "status": "open",
                       "supersedes": supersedes, "title": "Fixture ruling %s." % rid}, indent=1) + "\n"


def store_files():
    """The rulings a real store holds: r44 supersedes SLUG in the docs-path shape, r47 supersedes a slug in the
    slug-first shape, r46 names FREE in its free text, r48 quotes a sentence in other case and punctuation,
    r49 and r50 retire a whole decision (no quoted sentence), and the filler brings the store to full size."""
    files = {"r44.json": ruling_json("r44", R44_TEXT, (R44_REF,)), "r46.json": ruling_json("r46", R46_TEXT),
             "r47.json": ruling_json("r47", R47_TEXT, ({"kind": "decision", "ref": R47_REF},)),
             "r48.json": ruling_json("r48", R48_TEXT, (R48_REF,)),
             "r49.json": ruling_json("r49", R49_TEXT, ("docs/decisions/bare-path-retired.md",)),
             "r50.json": ruling_json("r50", R50_TEXT, ({"kind": "decision", "ref": "bare-slug-retired"},)),
             "r51.json": ruling_json("r51", R51_TEXT, tuple({"kind": "decision", "ref": s} for s in LAST_SLUGS)),
             "r52.json": ruling_json("r52", R52_TEXT, ({"kind": "main-sentence", "ref": R52_REF},))}
    for n in range(1, 151):
        files.setdefault("r%d.json" % n, ruling_json("r%d" % n, "Filler ruling %d, supersedes nothing." % n))
    return files


def git_out(repo, *args, check=True):
    """One git call in a fixture repo. Identity and config come from the fixture, not the reader's environment."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_IDENT)
    proc = subprocess.run(["git", "-C", repo, "-c", "commit.gpgsign=false", *args],
                          capture_output=True, text=True, env=env, timeout=60)
    if check and proc.returncode:
        raise FixtureError("git %s in %s: %s" % (args[0], os.path.basename(repo), " ".join(proc.stderr.split())))
    return proc


def ref_resolves(repo, ref):
    return git_out(repo, "rev-parse", "--verify", "--quiet", ref, check=False).returncode == 0


def make_repo(name, rulings=None, ref="roadmap", origin_extra=None, record=None, leases=None, branch="roadmap", extras=None):
    """A repo under the run folder, with a main commit. `rulings` (file name -> JSON text) makes a store commit
    under roadmap/rulings/. `ref` names the store commit: "roadmap" (the local branch `branch`, roadmap unless a
    case names its record branch), "origin" (the remote-tracking ref refs/remotes/origin/roadmap) or None (no store
    ref). `extras` (a dict) is written, uncommitted, as .claude/layout-extras.json, the file lint/layout.py reads.
    With no rulings, the store commit
    is the main commit, so the ref holds no rulings. `origin_extra` (file name -> JSON text) is committed on top
    of the store as origin/roadmap, so the local ref can lack a ruling that origin has. `record` (the text of
    CLAUDE.md) is committed on top of the store as origin/roadmap: its stale Standing sessions rows, which no send reads (decision
    lease). `leases` (hat -> lease record text) makes each hat's tracking ref refs/remotes/origin/lease/<hat>, the lease the
    standing-session pass reads."""
    repo = os.path.join(ROOT, name)
    os.makedirs(repo)
    git_out(repo, "init", "-q")
    with open(os.path.join(repo, "README.md"), "w", encoding="utf-8") as f:
        f.write("fixture\n")
    git_out(repo, "add", "README.md")
    main = git_out(repo, "commit-tree", git_out(repo, "write-tree").stdout.strip(), "-m", "main").stdout.strip()
    git_out(repo, "update-ref", "refs/heads/main", main)
    store = main
    if rulings is not None:
        folder = os.path.join(repo, "roadmap", "rulings")
        os.makedirs(folder)
        for fname, text in rulings.items():
            with open(os.path.join(folder, fname), "w", encoding="utf-8") as f:
                f.write(text)
        git_out(repo, "add", "roadmap")
        tree = git_out(repo, "write-tree").stdout.strip()
        store = git_out(repo, "commit-tree", tree, "-p", main, "-m", "store").stdout.strip()
    if ref == "roadmap":
        git_out(repo, "update-ref", "refs/heads/%s" % branch, store)
    elif ref == "origin":
        git_out(repo, "update-ref", "refs/remotes/origin/roadmap", store)
    if origin_extra:
        folder = os.path.join(repo, "roadmap", "rulings")
        os.makedirs(folder, exist_ok=True)
        for fname, text in origin_extra.items():
            with open(os.path.join(folder, fname), "w", encoding="utf-8") as f:
                f.write(text)
        git_out(repo, "add", "roadmap")
        tree = git_out(repo, "write-tree").stdout.strip()
        origin = git_out(repo, "commit-tree", tree, "-p", store, "-m", "origin").stdout.strip()
        git_out(repo, "update-ref", "refs/remotes/origin/roadmap", origin)
    if record is not None:
        with open(os.path.join(repo, "CLAUDE.md"), "w", encoding="utf-8") as f:
            f.write(record)
        git_out(repo, "add", "CLAUDE.md")
        tree = git_out(repo, "write-tree").stdout.strip()
        origin = git_out(repo, "commit-tree", tree, "-p", store, "-m", "record").stdout.strip()
        git_out(repo, "update-ref", "refs/remotes/origin/roadmap", origin)
    if extras is not None:
        os.makedirs(os.path.join(repo, ".claude"), exist_ok=True)
        with open(os.path.join(repo, ".claude", "layout-extras.json"), "w", encoding="utf-8") as f:
            json.dump(extras, f)
    for hat, text in (leases or {}).items():
        sha = git_out(repo, "commit-tree", lease_fixture.EMPTY_TREE, "-m", text).stdout.strip()
        git_out(repo, "update-ref", lease_fixture.lease_ref(hat), sha)
    return repo


def drop_blob(repo, ref, path):
    """Delete the loose object of one file's blob: the ref still resolves, and git cannot read that file."""
    sha = git_out(repo, "rev-parse", "%s:%s" % (ref, path)).stdout.strip()
    obj = os.path.join(repo, ".git", "objects", sha[:2], sha[2:])
    os.chmod(obj, stat.S_IWRITE)  # git makes objects read-only, and Windows will not delete one otherwise
    os.remove(obj)


def store(kind):
    """The fixture repo of one kind. Built once per run; no case writes to one."""
    if kind not in STORES:
        if kind == "full":
            STORES[kind] = make_repo("full", store_files())
        elif kind == "origin":
            STORES[kind] = make_repo("origin-only", store_files(), ref="origin")
        elif kind == "empty":
            STORES[kind] = make_repo("empty", None, ref="roadmap")
        elif kind == "absent":
            STORES[kind] = make_repo("absent", None, ref=None)
        elif kind == "stale-local":  # the local roadmap ref lacks r44, and origin/roadmap has it
            full = store_files()
            STORES[kind] = make_repo("stale-local", {k: v for k, v in full.items() if k != "r44.json"},
                                     ref="roadmap", origin_extra={"r44.json": full["r44.json"]})
        elif kind == "roster":  # the rulings store, the stale hand rows on origin/roadmap, and each hat's lease ref
            STORES[kind] = make_repo("roster", store_files(), ref=None, record=ROSTER_MD, leases=LEASES)
        elif kind == "fork":  # the store on the record branch the extras key names; the default branch roadmap has no ref
            STORES[kind] = make_repo("fork", store_files(), branch=FORK, extras={"kinds": {}, "record-branch": FORK})
        elif kind == "bad-key":  # a record-branch key that is no branch name, over a roadmap that holds the full store
            STORES[kind] = make_repo("bad-key", store_files(), extras={"kinds": {}, "record-branch": BAD_KEY})
        elif kind == "broken":
            STORES[kind] = make_repo("broken", store_files())
            drop_blob(STORES[kind], "roadmap", R44_PATH)
        else:  # "plain": a folder that is no repository
            STORES[kind] = os.path.join(ROOT, "plain")
            os.makedirs(STORES[kind], exist_ok=True)
    return STORES[kind]


def past_run(text, kind, **kwargs):
    """Run the hook on `text`, the payload's cwd in store `kind`, the child's own cwd in the plain folder."""
    return run_hook(hook_input(message=text, cwd=store(kind)), reader_mode="idle", cwd=store("plain"), **kwargs)


def denied(r):
    """The deny's reason, or None when the hook did not deny. Output that is not a deny reads as no deny."""
    try:
        d = r.deny()
    except (ValueError, KeyError, TypeError):
        return None
    if not d or d.get("permissionDecision") != "deny":
        return None
    return d.get("permissionDecisionReason", "")


def store_text(repo, ref, path):
    return git_out(repo, "show", "%s:%s" % (ref, path), check=False).stdout


def check_allow_with_no_git(r, label):
    check("%s: allow (exit 0, no output, no stderr)" % label, r.code == 0 and r.out == "" and r.err == "", detail(r))
    check("%s: the send reaches the wording judge once" % label, len(r.wording_calls) == 1, detail(r))
    # These two sends make at most one git start, the hat lease read (one for-each-ref of refs/remotes/origin/lease/), and never reads
    # the rulings store.
    check("%s: no rulings store read, and at most one git start, the hat lease read" % label,
          not r.rulings_reads and len(r.git_starts) <= 1 and len(r.roster_reads) == len(r.git_starts),
          detail(r) + " git=%r" % r.git_starts)


def case_git_popen_is_recorded():
    base = os.path.join(ROOT, "git-canary")
    os.makedirs(base)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("SM_", "GIT_"))}
    env.update({"PYTHONPATH": STUB_DIR, "SM_LOADED_DIR": base, "SM_RECORD": os.path.join(base, "calls")})
    code = ("import subprocess\n"
            "subprocess.run(['git', '--version'], capture_output=True)\n"
            "subprocess.Popen(['git', '--version'], stdout=subprocess.DEVNULL).wait()\n")
    subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=60)
    starts = record_lines(os.path.join(base, "calls"), "git")
    check("git recorder (canary): the stub loaded, and subprocess.run and Popen each recorded one git start",
          os.path.exists(os.path.join(base, "loaded")) and len(starts) == 2, "starts=%r" % starts)


def case_settled_superseded_is_denied():
    text = store_text(store("full"), "roadmap", R44_PATH)
    check("fixture: the full store's r44 ref line names docs/decisions/%s.md" % SLUG,
          '"ref": "docs/decisions/%s.md' % SLUG in text, " ".join(text.split())[:160])
    runs = {}
    for phrase, sentence in SETTLING:
        runs[phrase] = past_run(settled_text(sentence, "`decision %s`" % SLUG), "full")
        reason = denied(runs[phrase])
        check("settling phrase %r + superseded decision: deny, rule past-ruling, naming %s and r44" % (phrase, SLUG),
              reason is not None and reason.startswith("past-ruling: ") and SLUG in reason and "r44" in reason,
              detail(runs[phrase]))
    r = runs["settled"]
    check("settled + superseded decision: the check runs before the judges (no model call)",
          not r.wording_calls and not r.model_calls, detail(r))
    check("settled + superseded decision: one past-ruling deny line in guard.log",
          r.log.count("\tdeny\tpast-ruling\t") == 1, detail(r) + " log=%r" % r.log)
    check("settled + superseded decision: the store is read by one git start", len(r.rulings_reads) == 1, detail(r))


def case_two_cited_ids_read_the_store_once():
    r = past_run(settled_text(SETTLING[0][1], "`docs/decisions/%s.md` and `decision %s`" % (KEPT, SLUG)), "full")
    reason = denied(r)
    check("settled + two cited ids, one superseded: deny naming %s and r44" % SLUG,
          reason is not None and SLUG in reason and "r44" in reason, detail(r))
    check("settled + two cited ids: one store read, not one per id", len(r.rulings_reads) == 1, detail(r))


def case_origin_only_store_is_read():
    check("fixture: the origin-only store has no local roadmap ref",
          not ref_resolves(store("origin"), "refs/heads/roadmap"))
    r = past_run(settled_text(SETTLING[0][1], "`decision %s`" % SLUG), "origin")
    reason = denied(r)
    check("store on origin/roadmap only: deny naming %s and r44" % SLUG,
          reason is not None and SLUG in reason and "r44" in reason, detail(r))


def case_override_lifts_a_past_ruling_refusal():
    r = past_run(settled_text(SETTLING[0][1], "`decision %s`" % SLUG), "full", override=(SID_A, TIMED))
    check("past-ruling override: the send lands (exit 0, one stdout line that names past-ruling)",
          r.code == 0 and lift_line.names_lift(r.out.strip(), "past-ruling"), detail(r))
    check("past-ruling override: one override line for past-ruling, no deny line",
          r.log.count("\toverride\tpast-ruling\t") == 1 and "\tdeny\tpast-ruling\t" not in r.log,
          detail(r) + " log=%r" % r.log)


def case_settled_citing_an_unsuperseded_decision_is_allowed():
    r = past_run(settled_text(SETTLING[1][1], "`docs/decisions/%s.md`" % KEPT), "full")
    check("settled + a decision nothing supersedes: allow (exit 0, no output, no stderr)",
          r.code == 0 and r.out == "" and r.err == "", detail(r))
    check("settled + a decision nothing supersedes: the send reaches the wording judge once",
          len(r.wording_calls) == 1, detail(r))
    check("settled + a decision nothing supersedes: the store is read by one git start",
          len(r.rulings_reads) == 1, detail(r))


def case_unsettled_citing_a_superseded_decision_is_allowed_with_no_git():
    r = past_run("Still checking whether `docs/decisions/%s.md` applies to the four actions." % SLUG, "full")
    check_allow_with_no_git(r, "not settling, cites the superseded decision")


def case_settled_citing_nothing_is_allowed_with_no_git():
    r = past_run("This is settled: no change for you, the step is done.", "full")
    check_allow_with_no_git(r, "settled, cites nothing")


def case_cite_forms_are_caught():
    for form in CITE_FORMS:
        cite = form % SLUG
        r = past_run(settled_text(SETTLING[2][1], cite), "full")
        reason = denied(r)
        check("cite form %s: deny naming %s and r44" % (cite, SLUG),
              reason is not None and SLUG in reason and "r44" in reason, detail(r))
    r = past_run("%s Don't reopen it.\n- decision %s. %s" % (SETTLING[0][1], SLUG, KEY_SENTENCE), "full")
    reason = denied(r)
    check("cite after a lone apostrophe and a newline: deny naming %s and r44" % SLUG,
          reason is not None and SLUG in reason and "r44" in reason, detail(r))


def case_absent_store_allows_silently():
    absent = store("absent")
    check("fixture: the absent repo has no roadmap ref, local or origin",
          not ref_resolves(absent, "roadmap") and not ref_resolves(absent, "origin/roadmap"))
    empty = store("empty")
    check("fixture: the empty store's roadmap ref holds no rulings",
          ref_resolves(empty, "roadmap")
          and git_out(empty, "ls-tree", "-r", "--name-only", "roadmap", "--", "roadmap/rulings",
                      check=False).stdout.strip() == "")
    for kind, label in (("absent", "no roadmap ref"), ("empty", "a roadmap ref with no rulings"),
                        ("plain", "no repo at all")):
        r = past_run(settled_text(SETTLING[0][1], "`decision %s`" % SLUG), kind)
        check("absent store (%s): allow silently (exit 0, no output, no stderr), the send reaches the judge" % label,
              r.code == 0 and r.out == "" and r.err == "" and len(r.wording_calls) == 1, detail(r))


def case_broken_store_fails_open_with_one_stderr_line():
    broken = store("broken")
    check("fixture: the broken store's roadmap ref resolves, and r44's blob is gone",
          ref_resolves(broken, "roadmap")
          and git_out(broken, "cat-file", "-e", "roadmap:%s" % R44_PATH, check=False).returncode != 0)
    r = past_run(settled_text(SETTLING[3][1], "`decision %s`" % SLUG), "broken")
    check("broken store: allow (exit 0, no output, no deny)", r.code == 0 and r.out == "", detail(r))
    check("broken store: exactly one stderr line", len(r.err.strip().splitlines()) == 1, detail(r))
    check("broken store: the send reaches the wording judge once", len(r.wording_calls) == 1, detail(r))


def extras_key(repo):
    """The record-branch value of the layout extras file in a fixture repo, None when the file or the key is absent."""
    with open(os.path.join(repo, ".claude", "layout-extras.json"), encoding="utf-8") as f:
        return json.load(f).get("record-branch")


def case_record_branch_key_names_the_store_read():
    """The rulings are read on the record branch the layout extras key names, and roadmap is not read in its place."""
    repo = store("fork")
    check("fixture: the extras key names %s, which holds the full store, and roadmap has no ref" % FORK,
          extras_key(repo) == FORK and ref_resolves(repo, "refs/heads/%s" % FORK) and not ref_resolves(repo, "refs/heads/roadmap"),
          "key=%r" % extras_key(repo))
    r = past_run(settled_text(SETTLING[0][1], "`decision %s`" % SLUG), "fork")
    reason = denied(r)
    check("record branch %s holds r44: deny naming %s and r44" % (FORK, SLUG),
          reason is not None and SLUG in reason and "r44" in reason, detail(r))
    check("record branch %s: the store is read by one git start, on that branch" % FORK,
          len(r.rulings_reads) == 1 and "refs/heads/%s" % FORK in r.rulings_reads[0], detail(r) + " git=%r" % r.git_starts)


def case_bad_record_branch_key_allows_with_one_stderr_line():
    """A record-branch key that is no branch name reads no store: the send allows with one stderr line, and roadmap, which
    holds the superseded ruling, is not read in its place."""
    repo = store("bad-key")
    check("fixture: the extras key is %r, which is no branch name, and roadmap holds r44" % BAD_KEY,
          extras_key(repo) == BAD_KEY and '"ref": "docs/decisions/%s.md' % SLUG in store_text(repo, "roadmap", R44_PATH),
          "key=%r" % extras_key(repo))
    r = past_run(settled_text(SETTLING[0][1], "`decision %s`" % SLUG), "bad-key")
    check("bad record-branch key: allow (exit 0, no output, no deny)", r.code == 0 and r.out == "", detail(r))
    check("bad record-branch key: exactly one stderr line", len(r.err.strip().splitlines()) == 1, detail(r))
    check("bad record-branch key: the send reaches the wording judge once", len(r.wording_calls) == 1, detail(r))


def case_free_text_decision_is_not_superseded():
    check("fixture: %s is in r46's free text and in no ref line" % FREE,
          FREE in R46_TEXT and FREE not in R44_REF
          and FREE in store_text(store("full"), "roadmap", "roadmap/rulings/r46.json"))
    r = past_run(settled_text(SETTLING[1][1], "`docs/decisions/%s.md`" % FREE), "full")
    check("free-text-only decision: allow (exit 0, no output, no stderr)", r.code == 0 and r.out == "" and r.err == "",
          detail(r))
    check("free-text-only decision: the send reaches the wording judge once", len(r.wording_calls) == 1, detail(r))
    check("free-text-only decision: the store is read by one git start", len(r.rulings_reads) == 1, detail(r))


def case_prefix_slug_does_not_match():
    check("fixture: %s is a true prefix of %s" % (PREFIX, SLUG), SLUG.startswith(PREFIX + "-"))
    r = past_run(settled_text(SETTLING[0][1], "`decision %s` and `docs/decisions/%s.md`" % (PREFIX, PREFIX)), "full")
    check("prefix slug %s: allow (exit 0, no output, no stderr)" % PREFIX,
          r.code == 0 and r.out == "" and r.err == "", detail(r))
    check("prefix slug %s: the send reaches the wording judge once" % PREFIX, len(r.wording_calls) == 1, detail(r))
    check("prefix slug %s: the store is read by one git start" % PREFIX, len(r.rulings_reads) == 1, detail(r))


# ---- past-ruling check: a later slug in a list, the slug-first ref shape, more settling
# phrases, negations, a payload with no cwd, a stale local ref, and the refusal's remedy text.


def case_second_slug_in_a_list_is_caught():
    check("fixture: test-practices is in no ref line, so only the later slug is superseded",
          "test-practices" not in R44_REF + R47_REF)
    for text in ("Settled, per decisions test-practices and %s. %s" % (SLUG, KEY_SENTENCE),
                 "Settled. Decision: %s. %s" % (SLUG, KEY_SENTENCE),
                 "Settled. decisions/%s.md. %s" % (SLUG, KEY_SENTENCE)):
        r = past_run(text, "full")
        reason = denied(r) or ""
        check("second slug in a list (%r): deny naming %s and r44, not test-practices" % (text, SLUG),
              reason.startswith("past-ruling: ") and SLUG in reason and "r44" in reason
              and "test-practices" not in reason, detail(r))


def case_slug_first_ref_shape_supersedes():
    text = store_text(store("full"), "roadmap", "roadmap/rulings/r47.json")
    check("fixture: r47's ref line is slug first: \"ref\": \"test-strategy-reset: ...\"",
          '"ref": "test-strategy-reset: ' in text, " ".join(text.split())[:160])
    r = past_run("Settled, per decision test-strategy-reset: the old plan applies no longer.", "full")
    reason = denied(r) or ""
    check("slug-first ref shape (r47): deny naming test-strategy-reset and r47",
          reason.startswith("past-ruling: ") and "test-strategy-reset" in reason and "r47" in reason, detail(r))
    r = past_run("Settled, per decision %s. %s" % (SLUG, KEY_SENTENCE), "full")
    reason = denied(r) or ""
    check("the docs-path ref shape (r44) still denies, naming %s and r44" % SLUG,
          reason.startswith("past-ruling: ") and SLUG in reason and "r44" in reason, detail(r))


def case_already_decided_phrase_denies():
    r = past_run("Already decided: see decision %s. %s" % (SLUG, KEY_SENTENCE), "full")
    reason = denied(r) or ""
    check("'already decided' settles: deny naming %s and r44" % SLUG,
          reason.startswith("past-ruling: ") and SLUG in reason and "r44" in reason, detail(r))


def case_negated_settling_word_is_allowed():
    for text in ("Not settled yet: decision %s may still apply. %s" % (SLUG, KEY_SENTENCE),
                 "This isn't settled: decision %s may still apply. %s" % (SLUG, KEY_SENTENCE),
                 "It is unsettled: decision %s may still apply. %s" % (SLUG, KEY_SENTENCE)):
        r = past_run(text, "full")
        check("negated settling word (%r): allow (exit 0, no output, no stderr), no rulings read, judge reached" % text,
              r.code == 0 and r.out == "" and r.err == "" and not r.rulings_reads and len(r.git_starts) <= 1
              and len(r.wording_calls) == 1, detail(r) + " git=%r" % r.git_starts)


def case_no_cwd_allows_with_one_stderr_line():
    r = run_hook(hook_input(message=settled_text(SETTLING[0][1], "`decision %s`" % SLUG)),
                 reader_mode="idle", cwd=store("plain"))
    lines = r.err.strip().splitlines()
    check("no cwd in the payload: one stderr line saying the rulings store was not read",
          len(lines) == 1 and "rulings store" in lines[0] and "not read" in lines[0], detail(r))
    check("no cwd in the payload: allow (exit 0, no output), no git start",
          r.code == 0 and r.out == "" and not r.git_starts, detail(r))


def case_stale_local_ref_checks_origin():
    repo = store("stale-local")
    check("fixture: the local roadmap ref lacks r44, and origin/roadmap has it",
          store_text(repo, "roadmap", R44_PATH) == ""
          and '"ref": "docs/decisions/%s.md' % SLUG in store_text(repo, "origin/roadmap", R44_PATH))
    r = past_run(settled_text(SETTLING[0][1], "`decision %s`" % SLUG), "stale-local")
    reason = denied(r) or ""
    check("local roadmap stale, origin/roadmap has the ruling: deny naming %s and r44" % SLUG,
          reason.startswith("past-ruling: ") and SLUG in reason and "r44" in reason, detail(r))


def case_refusal_remedy_is_generic():
    r = past_run(settled_text(SETTLING[0][1], "`decision %s`" % SLUG), "full")
    reason = denied(r) or ""
    check("refusal names the decision and the ruling (r44)", SLUG in reason and "r44" in reason,
          detail(r) + " reason=%r" % reason)
    check("refusal has no 'reply without citing %s' sentence" % SLUG,
          ("reply without citing %s" % SLUG) not in reason.lower(), detail(r) + " reason=%r" % reason)
    check("refusal remedy is generic: re-check the later ruling, and an owner override lifts it",
          "re-check" in reason.lower() and "override" in reason.lower(), detail(r) + " reason=%r" % reason)


# ---- A quoted sentence refuses a reply only when the two share at least two key words. Key words:
# lowercase words of 5+ letters in the sentence, minus question_form.STOPWORDS and minus the words of the
# decision's own slug. A ref with no quoted sentence (a bare slug, or a docs path with nothing after) refuses
# any settling cite of that decision.


def case_real_sentence_refuses_a_reply_with_two_key_words():
    check("fixture: r44's ref quotes the real sentence",
          '"Pins stay current on demand: the session that runs the tool sees the drift and moves the pin. '
          'No bot and no schedule."' in R44_REF)
    r = past_run("Settled per decision %s: no bot, the session sees the drift and moves the pin" % SLUG, "full")
    reason = denied(r) or ""
    check("real r44 sentence, reply shares session, drift and moves: deny naming %s and r44" % SLUG,
          reason.startswith("past-ruling: ") and SLUG in reason and "r44" in reason, detail(r))


def case_reply_under_two_key_words_is_allowed():
    r = past_run("Settled per decision %s: the zizmor twin runs in place" % SLUG, "full")
    check("real r44 sentence, reply shares no key word: allow (exit 0, no output, no stderr), judge reached",
          r.code == 0 and r.out == "" and r.err == "" and len(r.wording_calls) == 1, detail(r))


def case_threshold_is_two_shared_key_words():
    r = past_run("Settled per decision %s: the session stays put." % SLUG, "full")
    check("exactly one shared key word (session): allow (exit 0, no output)",
          r.code == 0 and r.out == "" and denied(r) is None, detail(r))
    r = past_run("Settled per decision %s: the session sees the drift." % SLUG, "full")
    reason = denied(r) or ""
    check("exactly two shared key words (session, drift): deny naming %s and r44" % SLUG,
          reason.startswith("past-ruling: ") and SLUG in reason and "r44" in reason, detail(r))


def case_whole_decision_ref_refuses_any_settling_cite():
    full = store("full")
    check("fixture: r49 and r50 are whole-decision refs, with no quoted sentence",
          '"ref": "docs/decisions/bare-path-retired.md"' in store_text(full, "roadmap", "roadmap/rulings/r49.json")
          and '"ref": "bare-slug-retired"' in store_text(full, "roadmap", "roadmap/rulings/r50.json"))
    for slug, rid in (("bare-path-retired", "r49"), ("bare-slug-retired", "r50")):
        r = past_run("Settled, per decision %s." % slug, "full")
        reason = denied(r) or ""
        check("whole-decision ref (%s): deny with no key word shared, naming %s and %s" % (slug, slug, rid),
              reason.startswith("past-ruling: ") and slug in reason and rid in reason, detail(r))


def case_slug_words_do_not_count():
    check("fixture: r47's quoted sentence has strategy and reset, which are slug words",
          "strategy" in R47_REF and "reset" in R47_REF)
    r = past_run("Settled per decision %s: pins and sessions follow the action." % SLUG, "full")
    check("reply repeating only the slug's own words (pins, sessions, follow, action): allow, no deny",
          denied(r) is None and r.code == 0 and r.out == "", detail(r))
    r = past_run("Settled, per decision test-strategy-reset: the strategy reset and the test strategy.", "full")
    check("reply repeating slug words the quoted sentence also has (strategy, reset): allow, no deny",
          denied(r) is None and r.code == 0 and r.out == "", detail(r))


def case_sentence_matches_case_and_punctuation_blind():
    check("fixture: r48's quoted sentence is in other case and punctuation (Session, DRIFT)",
          "Session" in R48_REF and "DRIFT" in R48_REF)
    r = past_run("Settled per decision punct-case-decision: the session sees the drift.", "full")
    reason = denied(r) or ""
    check("stored sentence in other case and punctuation: two key words still deny, naming punct-case-decision and r48",
          reason.startswith("past-ruling: ") and "punct-case-decision" in reason and "r48" in reason, detail(r))


# ---- Cite parsing: every slug in a cite list counts, whatever separates them, and a code-style
# ref that names a decision mid-text (no usable sentence after the cite) refuses no reply per decision.


def case_every_slug_in_a_cite_list_is_kept():
    text = store_text(store("full"), "roadmap", "roadmap/rulings/r51.json")
    check("fixture: r51 retires each last slug whole, and names no first slug",
          all('"ref": "%s"' % s in text for s in LAST_SLUGS)
          and not any(s in text for s in ("test-practices", "question-form", "semi-first-decision",
                                          "paren-first-decision", "slash-first-decision")))
    for cited, last in (
        ("Settled per decisions test-practices, question-form, and list-oxford-last.", "list-oxford-last"),
        ("Settled: decisions semi-first-decision; semi-last-decision", "semi-last-decision"),
        ("Settled (decisions paren-first-decision, paren-last-decision)", "paren-last-decision"),
        ("Settled, per decisions slash-first-decision / slash-last-decision.", "slash-last-decision"),
    ):
        r = past_run(cited, "full")
        reason = denied(r) or ""
        check("cite list (%r): deny naming %s and r51" % (cited, last),
              reason.startswith("past-ruling: ") and last in reason and "r51" in reason, detail(r))


def case_mid_text_code_ref_does_not_refuse_per_decision():
    text = store_text(store("full"), "roadmap", "roadmap/rulings/r52.json")
    check("fixture: r52's only ref for guard-remedy-not-to-owner is a code-style line naming it mid-text",
          "lint/report_guard.py:36" in text and "per decision guard-remedy-not-to-owner." in text
          and '"ref": "guard-remedy-not-to-owner"' not in text)
    r = past_run("Settled, per decision guard-remedy-not-to-owner: names its guard.", "full")
    check("mid-text code ref, no usable sentence after the cite: allow (exit 0, no output, no stderr), judge reached",
          r.code == 0 and r.out == "" and r.err == "" and len(r.wording_calls) == 1, detail(r))
    r = past_run("Settled, per decision bare-slug-retired.", "full")
    reason = denied(r) or ""
    check("bare {kind: decision, ref: <slug>} still denies: deny naming bare-slug-retired and r50",
          reason.startswith("past-ruling: ") and "bare-slug-retired" in reason and "r50" in reason, detail(r))


def slow_past_ruling(**options):
    """past_ruling_hit in this process on the full store, its grep held by testing/silent_child.py.
    -> (the hit, the stderr lines, the number of greps started)."""
    mod = load_hook()
    cwd = store("full")  # built before the block: its git starts are not the check's
    buffer = io.StringIO()
    with silent_child.silent_child(mod._nowindow, lambda argv: "grep" in argv, then_run=True,
                                   **options) as reached, contextlib.redirect_stderr(buffer):
        hit = mod.past_ruling_hit({"cwd": cwd}, settled_text(SETTLING[0][1], "`decision %s`" % SLUG))
    return hit, buffer.getvalue().strip().splitlines(), len(reached)


def case_slow_past_ruling_read_still_refuses():
    hit, lines, greps = slow_past_ruling(delay=7, window=None)  # past the old 5 s total, far under the window
    check("past-ruling grep that answers after 7 s: the superseded decision is still hit (%s, r44)" % SLUG,
          greps == 1 and hit == (SLUG, "r44"), "greps=%d hit=%r stderr=%r" % (greps, hit, lines))


def case_silent_past_ruling_read_allows_with_one_line():
    hit, lines, greps = slow_past_ruling()  # silent well past the short window, then the real answer
    check("past-ruling grep that stays silent: allow with one stderr line",
          greps == 1 and hit is None and len(lines) == 1, "greps=%d hit=%r stderr=%r" % (greps, hit, lines))


def case_hook_runs():
    for case in (case_model_row_names_the_call,
                 case_wording_call_carries_its_model_and_no_effort,
                 case_wording_judge_notes_any_receiver,
                 case_a_wording_note_never_denies,
                 case_override_does_not_touch_a_wording_note,
                 case_note_names_where_to_go_and_offers_no_override,
                 case_act_message_skips_the_wording_judge,
                 case_agent_id_recipient_skips_the_wording_judge,
                 case_idle_and_waiting_allow_with_no_model_call,
                 case_busy_flag_rows,
                 case_busy_allows_when_the_model_does_not_flag,
                 case_unseen_receivers_allow_with_no_model_call,
                 case_advisor_named_receiver_is_a_peer,
                 case_malformed_input_fails_open_with_no_deny,
                 case_model_failures_fail_open_with_no_deny,
                 case_busy_receiver_never_starts_a_hanging_reader,
                 case_busy_receiver_never_starts_a_holding_reader,
                 case_standing_role_target_passes_with_no_judge_call,
                 case_reply_to_a_peer_passes_with_no_judge_call,
                 case_only_the_latest_peer_record_licenses_a_reply,
                 case_a_peer_message_answered_or_overtaken_is_no_reply,
                 case_mid_turn_peer_attachments_license_replies_by_their_from,
                 case_settled_superseded_is_refused_for_a_reply_and_for_a_role,
                 case_git_popen_is_recorded,
                 case_settled_superseded_is_denied,
                 case_slow_past_ruling_read_still_refuses,
                 case_silent_past_ruling_read_allows_with_one_line,
                 case_two_cited_ids_read_the_store_once,
                 case_origin_only_store_is_read,
                 case_override_lifts_a_past_ruling_refusal,
                 case_settled_citing_an_unsuperseded_decision_is_allowed,
                 case_unsettled_citing_a_superseded_decision_is_allowed_with_no_git,
                 case_settled_citing_nothing_is_allowed_with_no_git,
                 case_cite_forms_are_caught,
                 case_absent_store_allows_silently,
                 case_broken_store_fails_open_with_one_stderr_line,
                 case_record_branch_key_names_the_store_read,
                 case_bad_record_branch_key_allows_with_one_stderr_line,
                 case_free_text_decision_is_not_superseded,
                 case_prefix_slug_does_not_match,
                 case_second_slug_in_a_list_is_caught,
                 case_slug_first_ref_shape_supersedes,
                 case_already_decided_phrase_denies,
                 case_negated_settling_word_is_allowed,
                 case_no_cwd_allows_with_one_stderr_line,
                 case_stale_local_ref_checks_origin,
                 case_refusal_remedy_is_generic,
                 case_real_sentence_refuses_a_reply_with_two_key_words,
                 case_reply_under_two_key_words_is_allowed,
                 case_threshold_is_two_shared_key_words,
                 case_whole_decision_ref_refuses_any_settling_cite,
                 case_slug_words_do_not_count,
                 case_sentence_matches_case_and_punctuation_blind,
                 case_every_slug_in_a_cite_list_is_kept,
                 case_mid_text_code_ref_does_not_refuse_per_decision):
        try:
            case()
        except subprocess.TimeoutExpired as exc:  # run_hook's cap: one FAIL line naming the case, no traceback
            check(case.__name__, False, "the hook run hit its %s s cap (a hang guard)" % exc.timeout)
        except FixtureError as exc:  # a fixture repo did not build: one FAIL line, and the other cases still run
            check("fixture: %s" % case.__name__, False, " ".join(str(exc).split()))


# ---- the standing-role pass and the reply pass (the fast loosening of
# parallelism-no-mid-task-talk). A send to a standing session passes with no judge call: a hat lease holder's send id (decision
# lease). So does a reply: its target is the from of a peer record in the sender's own transcript. A standing session is read
# from the lease refs refs/remotes/origin/lease/<hat> in the payload's cwd (one local git for-each-ref, the one git start that
# pass makes); a reply is read from the payload's transcript_path in process, with no start.

def peer_transcript(name, records):
    """A transcript file under the run folder, one JSON record per line."""
    path = os.path.join(ROOT, name)
    with open(path, "w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec) + "\n")
    return path


def cloud_peer_record(sender):
    """A peer message record in the cloud form: origin.fromSession names the sender."""
    return {"type": "user", "origin": {"kind": "peer", "fromSession": sender},
            "message": {"role": "user", "content": REPLY}}


def desktop_peer_record(sender):
    """A peer message record in the desktop form: the sender's id is the from attribute of its cross-session tag."""
    text = '<cross-session-message from="%s">%s</cross-session-message>' % (sender, REPLY)
    return {"type": "user", "origin": {"kind": "peer"}, "message": {"role": "user", "content": text}}


REPLY = "Reply: the step is done, no change for you."
ROLE_MESSAGE = "Status: the step is done, no change for you."


def case_standing_role_target_passes_with_no_judge_call():
    # A send to a hat lease holder's send id passes with no judge call, one git start and no board read: that start is the
    # for-each-ref of the lease refs (decision lease). A send to a hand row that no lease names is judged, so its FLAG notes it.
    # Control: an id on no roster source still reaches the wording judge, and its FLAG notes it.
    roster = store("roster")
    for role, sid in ROLE_IDS:
        r = run_hook(hook_input(to=sid, message=ROLE_MESSAGE, cwd=roster), rows=[row(sid, role, "busy")],
                     answer=FLAG, wording=FLAG)
        check("lease holder %s: allow, no wording call, no busy call, no board read" % role,
              r.code == 0 and r.out == "" and r.err == "" and not r.wording_calls and not r.model_calls
              and not r.reader_calls, detail(r))
        check("lease holder %s: one git start, the for-each-ref of the lease refs" % role,
              len(r.git_starts) == 1 and len(r.roster_reads) == 1, detail(r) + " git=%r" % r.git_starts)
    for role, sid in NO_LEASE_IDS:
        r = run_hook(hook_input(to=sid, message=ROLE_MESSAGE, cwd=roster), rows=[row(sid, role, "busy")], wording=FLAG)
        check("hand row with no lease (%s): the send reaches the wording judge once, and its FLAG notes it" % role,
              is_note(r) and len(r.wording_calls) == 1 and not r.model_calls, detail(r))
    r = run_hook(hook_input(to=OTHER_PEER, message=ROLE_MESSAGE, cwd=roster), wording=FLAG)
    check("control: an id on no roster source still reaches the wording judge, and its FLAG notes it",
          is_note(r) and len(r.wording_calls) == 1, detail(r))


def case_reply_to_a_peer_passes_with_no_judge_call():
    # A reply to the from of a peer record in the sender's transcript, in both record shapes (lint/_transcript.peer_sender).
    # The wording judge would flag it, and the receiver is busy. Controls: a target no peer record names, no transcript_path
    # and a missing transcript each still reach the wording judge, and its FLAG refuses.
    cloud = peer_transcript("reply-cloud.jsonl", [cloud_peer_record(FROM_CLOUD)])
    desktop = peer_transcript("reply-desktop.jsonl", [desktop_peer_record(FROM_DESKTOP)])
    missing = os.path.join(ROOT, "no-such-transcript.jsonl")
    for label, to, path in (("cloud form", FROM_CLOUD, cloud), ("desktop form", FROM_DESKTOP, desktop)):
        r = run_hook(hook_input(to=to, message=REPLY, transcript=path), rows=[row(to, "peer", "busy")],
                     answer=FLAG, wording=FLAG)
        check("reply to a peer's from (%s): allow, no wording call, no busy call, no board read" % label,
              r.code == 0 and r.out == "" and r.err == "" and not r.wording_calls and not r.model_calls
              and not r.reader_calls, detail(r))
    for label, to, path in (("a target no peer record names", OTHER_PEER, cloud),
                            ("no transcript_path", FROM_CLOUD, None),
                            ("a missing transcript", FROM_CLOUD, missing)):
        r = run_hook(hook_input(to=to, message=REPLY, transcript=path), wording=FLAG)
        check("control, %s: the wording judge reads the reply, and its FLAG notes it" % label,
              is_note(r) and len(r.wording_calls) == 1, detail(r))


def own_send_record(to, n):
    """The sender's own SendMessage in an assistant turn: a tool_use block whose input names `to`."""
    block = {"type": "tool_use", "id": "toolu_fixture%d" % n, "name": "SendMessage",
             "input": {"to": to, "message": "Answer."}}
    return {"type": "assistant", "isSidechain": False, "message": {"role": "assistant", "content": [block]}}


def owner_record(text):
    """A message from the owner: a user record with text and no origin."""
    return {"type": "user", "isSidechain": False, "message": {"role": "user", "content": text}}


def attachment_peer_record(sender):
    """A mid-turn peer message, in the shape real transcripts hold: an attachment record whose attachment.origin has
    kind peer and names the sender in `from`. There is no top-level origin. Shape copied from local transcripts; the
    content is a fixture."""
    return {"type": "attachment", "isSidechain": False, "renderedRole": "system",
            "rendered": [{"content": REPLY}],
            "attachment": {"type": "queued_command", "prompt": REPLY, "commandMode": "prompt", "isMeta": False,
                           "origin": {"kind": "peer", "from": sender, "fromMode": "fixture", "name": "fixture"}},
            "sessionId": "fixture-session", "timestamp": "2026-12-06T14:00:00Z", "uuid": "fixture-attachment"}


def plain_assistant_text(text):
    return {"type": "assistant", "isSidechain": False, "message": {"role": "assistant",
            "content": [{"type": "text", "text": text}]}}


def case_a_peer_message_answered_or_overtaken_is_no_reply():
    # After M1 from FROM_CLOUD, the sender's own SendMessage to FROM_CLOUD already sits newer than M1: that answer is given,
    # so a further send to FROM_CLOUD is no reply. A newer owner record after M1 makes the owner's message the one that
    # licenses a reply, so a send to M1's sender is no reply either. With nothing after M1, a send to its sender passes.
    m1 = cloud_peer_record(FROM_CLOUD)
    answered = peer_transcript("f2-answered.jsonl", [m1, own_send_record(FROM_CLOUD, 1)])
    r = run_hook(hook_input(to=FROM_CLOUD, message=REPLY, transcript=answered), wording=FLAG)
    check("M1 answered by the sender's own SendMessage to its sender: a further send is no reply, the wording judge notes it",
          is_note(r) and len(r.wording_calls) == 1 and not r.model_calls, detail(r))
    overtaken = peer_transcript("f2-owner.jsonl", [m1, owner_record("Owner text.")])
    r = run_hook(hook_input(to=FROM_CLOUD, message=REPLY, transcript=overtaken), wording=FLAG)
    check("M1, then a newer owner record: a send to M1's sender is no reply, the wording judge notes it",
          is_note(r) and len(r.wording_calls) == 1 and not r.model_calls, detail(r))
    pending = peer_transcript("f2-pending.jsonl", [m1])
    r = run_hook(hook_input(to=FROM_CLOUD, message=REPLY, transcript=pending), wording=FLAG)
    check("M1 with nothing after it: a send to M1's sender is a reply, allow with no judge call",
          r.code == 0 and r.out == "" and r.err == "" and not r.wording_calls and not r.model_calls
          and not r.reader_calls, detail(r))


def case_mid_turn_peer_attachments_license_replies_by_their_from():
    # A mid-turn peer message is an attachment record, with the sender in attachment.origin.from and no top-level origin.
    # Its sender is a peer for reply purposes exactly as a top-level peer record's sender is.
    m1 = cloud_peer_record(FROM_CLOUD)
    m2 = attachment_peer_record(OTHER_PEER)
    mixed = peer_transcript("f3-mixed.jsonl", [m1, m2])
    r = run_hook(hook_input(to=FROM_CLOUD, message=REPLY, transcript=mixed), wording=FLAG)
    check("M1 top-level, then M2 as an attachment from another session: a send to M1's sender is no reply, the wording judge notes it",
          is_note(r) and len(r.wording_calls) == 1 and not r.model_calls, detail(r))
    r = run_hook(hook_input(to=OTHER_PEER, message=REPLY, transcript=mixed), wording=FLAG)
    check("M2 as an attachment is the latest peer message: a send to its sender passes with no judge call",
          r.code == 0 and r.out == "" and r.err == "" and not r.wording_calls and not r.model_calls
          and not r.reader_calls, detail(r))
    only = peer_transcript("f3-attachment-only.jsonl", [attachment_peer_record(FROM_CLOUD)])
    r = run_hook(hook_input(to=FROM_CLOUD, message=REPLY, transcript=only), wording=FLAG)
    check("only an attachment peer record M1: a send to its sender passes with no judge call",
          r.code == 0 and r.out == "" and r.err == "" and not r.wording_calls and not r.model_calls
          and not r.reader_calls, detail(r))


def case_only_the_latest_peer_record_licenses_a_reply():
    # Only the most recent peer record in the sender's transcript licenses a reply. M1 comes from FROM_CLOUD, then 40
    # assistant turns, then M2 from OTHER_PEER. A send to FROM_CLOUD is no reply now: the wording judge reads it, and its
    # FLAG refuses. A send to OTHER_PEER, the latest peer record, passes with no judge call.
    turns = [{"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": "Working."}]}}
             for _ in range(40)]
    path = peer_transcript("latest-peer.jsonl", [cloud_peer_record(FROM_CLOUD)] + turns + [cloud_peer_record(OTHER_PEER)])
    r = run_hook(hook_input(to=FROM_CLOUD, message=REPLY, transcript=path), wording=FLAG)
    check("reply to M1's sender, 40 turns after M1 and M2 since: not a reply, the wording judge reads it and notes it",
          is_note(r) and len(r.wording_calls) == 1 and not r.model_calls, detail(r))
    r = run_hook(hook_input(to=OTHER_PEER, message=REPLY, transcript=path), wording=FLAG)
    check("reply to M2's sender, the latest peer record: allow, no wording call, no busy call, no board read",
          r.code == 0 and r.out == "" and r.err == "" and not r.wording_calls and not r.model_calls
          and not r.reader_calls, detail(r))


def case_settled_superseded_is_refused_for_a_reply_and_for_a_role():
    # The past-ruling check runs before the pass: a settling message that cites a superseded decision is refused by
    # past-ruling whether it is a reply or a send to a standing role, and no judge runs.
    text = settled_text(SETTLING[0][1], "`decision %s`" % SLUG)
    cloud = peer_transcript("past-reply.jsonl", [cloud_peer_record(FROM_CLOUD)])
    for label, to, path in (("a reply", FROM_CLOUD, cloud), ("a standing role", ROLE_SID["Coordinator"], None)):
        r = run_hook(hook_input(to=to, message=text, cwd=store("roster"), transcript=path),
                     reader_mode="idle", cwd=store("plain"))
        reason = denied(r) or ""
        check("settled + superseded decision, %s: deny, rule past-ruling, naming %s and r44, no judge call" % (label, SLUG),
              reason.startswith("past-ruling: ") and SLUG in reason and "r44" in reason
              and not r.wording_calls and not r.model_calls, detail(r))


# What one SendMessage costs (decision sendmessage-state). The hook runs as a child under cost_probe.run_hook, which
# stands in the model call and counts each child start. A malformed call starts nothing. A plain send starts the wording
# call's model process and, when its roster is read, one git start; no reader child starts.

POSIX_ONLY = unittest.skipIf(os.name == "nt", "the fake model and the fake reader are POSIX shell scripts")


class CostTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = os.path.join(ROOT, "cost")  # a subfolder of this run's ROOT: the run removes ROOT, not this
        os.makedirs(cls.base, exist_ok=True)
        spec = importlib.util.spec_from_file_location("sendmessage_state_cost", HOOK)
        cls.sm = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.sm)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.base, ignore_errors=True)

    def folder(self):
        return tempfile.mkdtemp(dir=self.base)

    @staticmethod
    def fake_node(folder, state):
        """A `node` on PATH that prints `state`: the reader's answer, with no board read."""
        bin_dir = os.path.join(folder, "bin")
        os.makedirs(bin_dir)
        path = os.path.join(bin_dir, "node")
        with open(path, "w", encoding="utf-8") as f:
            f.write("#!/bin/sh\necho %s\n" % state)
        os.chmod(path, 0o755)
        return bin_dir

    def hook(self, stdin, state=None, folder=None, clock=None):
        """One run of the hook. `clock` is (start, step): the run's synthetic clock, which moves `step` s per child start."""
        folder = folder or self.folder()
        env = {}
        if state is not None:
            env["PATH"] = self.fake_node(folder, state) + os.pathsep + os.environ.get("PATH", "")
        if clock is not None:
            env.update(COST_CLOCK=str(clock[0]), COST_CLOCK_STEP=str(clock[1]))
        return cost_probe.run_hook(HOOK, stdin, folder, [[{"ok": True}, None]], env=env)

    @staticmethod
    def send(to, message):
        return json.dumps({"session_id": "cost-send", "tool_name": "SendMessage",
                           "tool_input": {"to": to, "message": message}})

    def test_a_malformed_call_starts_nothing(self):
        run = self.hook("not json")
        self.assertEqual((run["code"], run["models"], run["children"], run["files"], run["out"]), (0, [], [], [], ""))

    @POSIX_ONLY
    def test_a_plain_message_to_a_busy_receiver_costs_one_wording_call_and_no_reader_child(self):
        # The busy judge is retired for SendMessage: the send costs its wording call only, and no
        # node reader starts. The hat lease read is the one git start of the standing-session pass; it needs a session-id
        # target and a payload cwd, and this send has neither, so it starts no git process.
        run = self.hook(self.send("peer", "Done"), state="busy")
        self.assertEqual(len(run["models"]), 1, "the wording call only; got %r" % run["models"])
        self.assertNotIn("node", cost_probe.names(run["children"]), "no reader child: got %r" % run["children"])
        self.assertEqual(run["files"], ["guard.log"], "the judge call writes its judge-call line and no other file; got %r"
                         % run["files"])
        self.assertEqual([line.split("\t")[3] for line in run["log"]], ["judge-call"],
                         "one judge call, one judge-call line (pick 94b); got %r" % run["log"])

    def test_the_busy_call_is_never_made_on_any_clock(self):
        # The busy judge is retired for SendMessage: no busy model call, whatever the clock.
        fast = self.hook(self.send("peer", "Done"), state="busy", clock=(1000.0, 0))
        slow = self.hook(self.send("peer", "Done"), state="busy", clock=(1000.0, 10))
        wording = (wording_row() or (None, None))[0]
        busy = [m for runs in (fast, slow) for m in runs["models"] if m["model"] != wording]
        self.assertEqual(busy, [], "no busy call in either run; got %r" % busy)

    def test_the_wording_call_and_join_wait_the_time_left_of_the_deadline_on_every_platform(self):
        # Pick 92b, on a fake clock in this process, so it holds on Windows too. The wording call waits the 600 s row less
        # one full hang stop. The join waits for that bounded call: longer than the call and short of the app's cut, or
        # with no limit of its own. No busy call runs and no board read runs (the reader stub counts any call).
        import contextlib
        import io
        import threading

        clock = cost_probe.FakeClock(start=1000.0)
        calls, joins, reads = [], [], []

        def fake_ask(answers, key, prompt, **kwargs):
            calls.append((key, kwargs.get("timeout")))
            answers[key] = ({"ok": True}, None)

        def reader_state(to):
            reads.append(to)
            return "busy"

        class RecordingThread(threading.Thread):
            def join(self, timeout=None):
                joins.append(timeout)
                return super().join(timeout)

        payload = json.dumps({"session_id": "cost-send", "tool_name": "SendMessage",
                              "tool_input": {"to": "peer", "message": "Done"}})
        with mock.patch.object(self.sm, "time", clock), mock.patch.object(self.sm, "ask", fake_ask), \
                mock.patch.object(self.sm, "receiver_state", reader_state, create=True), \
                mock.patch.object(self.sm, "threading", types.SimpleNamespace(Thread=RecordingThread)), \
                mock.patch.object(sys, "stdin", io.StringIO(payload)), contextlib.redirect_stdout(io.StringIO()):
            code = self.sm.main()
        self.assertEqual(code, 0, "an ok wording answer allows the send")
        self.assertEqual(reads, [], "no board read runs for a send; got %r" % reads)
        self.assertEqual([key for key, _ in calls], ["wording"], "the wording call only; got %r" % calls)
        row = limits.limit(limits.COMMAND_HOOK_ROW)
        room = cost_probe.judge_room()  # the clock is frozen, so no time is spent
        self.assertEqual(calls[0][1], room,
                         "the wording call waits %r s, want the 600 s row less one hang stop, %r s" % (calls[0][1], room))
        self.assertEqual(len(joins), 1, "one join of the wording call; got %r" % (joins,))
        self.assertTrue(joins[0] is None or calls[0][1] < joins[0] < row,
                        "the join waits %r s: it must outlast the %r s call and end before the app's %r s cut"
                        % (joins[0], calls[0][1], row))

    def test_the_send_judge_calls_name_their_log_on_every_platform(self):
        # Pick 94b, in this process so it holds on Windows too: the wording call names the log its judge-call line goes to, by
        # tool (SendMessage) and by the send's session. The real invoke_model writes the line. No busy call runs (owner,
        # so no busy call names a log.
        import contextlib
        import io
        named, reads = {}, []

        def fake_ask(answers, key, prompt, **kwargs):
            named[key] = kwargs.get("log_as")
            answers[key] = ({"ok": True}, None)

        payload = json.dumps({"session_id": "cost-send", "tool_name": "SendMessage",
                              "tool_input": {"to": "peer", "message": "Done"}})
        with mock.patch.object(self.sm, "ask", fake_ask), \
                mock.patch.object(self.sm, "receiver_state", lambda to: reads.append(to) or "busy", create=True), \
                mock.patch.object(sys, "stdin", io.StringIO(payload)), contextlib.redirect_stdout(io.StringIO()):
            code = self.sm.main()
        self.assertEqual(code, 0, "an ok wording answer allows the send")
        self.assertEqual(reads, [], "no board read runs for a send; got %r" % reads)
        self.assertEqual(named, {"wording": ("SendMessage", "cost-send")},
                         "the wording call names its log (tool, session), and no busy call runs; got %r" % (named,))

    def test_a_wording_note_prints_inside_the_app_cut_when_the_wording_call_runs_to_its_limit(self):
        # The wording call returns its finding after running to the limit it was given. main() prints that note after its
        # judge calls return, so the limit sets when it prints. That limit must end inside the app's cut for this hook (the
        # command-hook-timeout row), or the app kills the hook first and the send passes. The clock is fake: the stub adds
        # the limit it was given, and no wall-clock time passes. main() runs in this process, so the case holds on Windows
        # too. No busy call runs, so the only time added is the wording call's.
        import contextlib
        import io
        row = limits.limit("command-hook-timeout")
        reason = "this message is mid-task talk to a busy receiver"
        clock = {"seconds": 0}

        def fake_ask(answers, key, prompt, **kwargs):
            clock["seconds"] += kwargs.get("timeout") or 0  # the call runs to the limit it was given
            answers[key] = ({"ok": False, "reason": reason}, None)

        payload = json.dumps({"session_id": "cost-refuse", "tool_name": "SendMessage",
                              "tool_input": {"to": "peer", "message": "Done"}})
        out = io.StringIO()
        with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": os.path.join(self.folder(), "config")}), \
                mock.patch.object(self.sm, "ask", fake_ask), \
                mock.patch.object(self.sm, "receiver_state", lambda to: "busy", create=True), \
                mock.patch.object(sys, "stdin", io.StringIO(payload)), contextlib.redirect_stdout(out):
            try:
                self.sm.main()
            except SystemExit:  # guard_core.refuse prints its deny and exits
                pass
        printed = out.getvalue()
        self.assertIn("additionalContext", printed, "the wording note prints one stdout note; stdout %r" % printed[:300])
        self.assertNotIn('"permissionDecision"', printed, "the wording note refuses nothing; stdout %r" % printed[:300])
        self.assertIn(reason, printed, "the note carries the wording finding's reason; stdout %r" % printed[:300])
        self.assertLess(clock["seconds"], row,
                        "the refusal prints when the wording call returns, at %r s, but the app cuts the hook at %r s"
                        % (clock["seconds"], row))

    @POSIX_ONLY
    def test_a_plain_message_to_an_idle_receiver_costs_one_model_call_and_no_reader_child(self):
        run = self.hook(self.send("peer", "Done"), state="idle")
        self.assertEqual(len(run["models"]), 1, "only the wording call; got %r" % run["models"])
        self.assertNotIn("node", cost_probe.names(run["children"]), "no reader child: got %r" % run["children"])

    def test_a_structured_message_costs_one_wording_call_and_no_reader(self):
        run = self.hook(json.dumps({"session_id": "cost-send", "tool_name": "SendMessage",
                                    "tool_input": {"to": ["peer"], "message": {"text": "Done"}}}))
        self.assertEqual(len(run["models"]), 1, "the wording call only; got %r" % run["models"])
        self.assertEqual(run["children"], [], "a structured message reads no board")

    @POSIX_ONLY
    def test_a_busy_receiver_starts_no_reader_so_a_hanging_reader_never_runs(self):
        # The busy judge is retired for SendMessage: a send starts no reader, so a reader that
        # would hang and spawn a child is never run. The marker is the reader's first act: it exists only if the reader ran.
        import contextlib
        import io
        folder = self.folder()
        marker = os.path.join(folder, "spawned")
        reader = os.path.join(folder, "reader.py")
        with open(reader, "w", encoding="utf-8") as f:
            f.write("import subprocess, sys, time\n"
                    "open(%r, 'w').close()\n"
                    "subprocess.Popen([sys.executable, '-c', 'import time\\nwhile True: time.sleep(1)'])\n"
                    "time.sleep(600)\n" % marker)
        payload = json.dumps({"session_id": "cost-send", "tool_name": "SendMessage",
                              "tool_input": {"to": "peer", "message": "Done"}})

        def ask_ok(answers, key, prompt, **kwargs):
            answers[key] = ({"ok": True}, None)

        with mock.patch.object(self.sm, "READER_TIMEOUT", 2, create=True), \
                mock.patch.object(self.sm, "find_reader", lambda: reader, create=True), \
                mock.patch.object(self.sm, "shutil", types.SimpleNamespace(which=lambda name: sys.executable), create=True), \
                mock.patch.object(self.sm, "ask", ask_ok), \
                mock.patch.object(sys, "stdin", io.StringIO(payload)), \
                mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": os.path.join(folder, "config")}), \
                contextlib.redirect_stdout(io.StringIO()):
            with cost_probe.children() as log:
                code = self.sm.main()
        if log.procs:  # a failing case must not leave a reader running
            self.addCleanup(cost_probe.stop_group, log.procs[0])
        self.assertEqual(code, 0, "an ok wording answer allows the send; got %r" % code)
        self.assertFalse(os.path.exists(marker), "the busy receiver's reader ran (its child started): a board read was made")

    @POSIX_ONLY
    def test_group_members_lists_the_live_group_when_proc_is_missing(self):
        # macOS has no /proc. With /proc missing from the helper's view, group_members must list the live members
        # of the group it is given, must not raise, and its own read must start no child that children() counts.
        child = subprocess.Popen([sys.executable, "-c", "import time\nwhile True: time.sleep(1)"], start_new_session=True)
        self.addCleanup(cost_probe.stop_group, child)
        real_listdir = os.listdir

        def listdir_without_proc(path="."):
            if path == "/proc":
                raise FileNotFoundError("No such file or directory: '/proc'")
            return real_listdir(path)

        argv = [sys.executable, "-c", "pass"]
        with mock.patch.object(cost_probe.os, "listdir", listdir_without_proc):
            self.assertRaises(FileNotFoundError, os.listdir, "/proc")  # the scope: /proc is missing in this case
            with cost_probe.children() as log:
                try:
                    members = cost_probe.group_members(child.pid)
                except OSError as err:
                    self.fail("group_members raised %s with /proc missing" % type(err).__name__)
                subprocess.run(argv, check=True)  # a known start, so the counter is live
        self.assertEqual(log.argvs, [argv], "group_members starts no child that children() counts; got %r" % log.argvs)
        self.assertEqual(members, [child.pid], "the one live member of the group it was given; got %r" % members)

    def send_once(self, breakage, to="peer", message="Done"):
        """One send to a busy receiver, `to` with `message` (a plain peer message by default), in this process, with the limits
        read broken as `breakage` says: "none" (the repo's limits file), "import" (limits cannot be imported) or "json" (the
        limits file is not JSON). The judge calls answer ok, so only the limits read can refuse. Returns (exit code, stdout,
        the exception the hook raised or None)."""
        import contextlib
        import io
        folder = self.folder()
        bad_file = os.path.join(folder, "limits.json")
        with open(bad_file, "w", encoding="utf-8") as handle:
            handle.write("{ not json")
        payload = json.dumps({"session_id": "cost-send", "tool_name": "SendMessage",
                              "tool_input": {"to": to, "message": message}})

        def ask_ok(answers, key, prompt, **kwargs):
            answers[key] = ({"ok": True}, None)

        patches = [mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": os.path.join(folder, "config")}),
                   mock.patch.object(self.sm, "ask", ask_ok),
                   mock.patch.object(self.sm, "receiver_state", lambda to: "busy", create=True),
                   mock.patch.object(sys, "stdin", io.StringIO(payload))]
        if breakage == "import":
            patches.append(mock.patch.dict(sys.modules, {"limits": None}))
        elif breakage == "json":
            patches.append(mock.patch.object(limits, "limits_path", lambda: bad_file))
        out, code, error = io.StringIO(), None, None
        with contextlib.ExitStack() as stack:
            for patch in patches:
                stack.enter_context(patch)
            stack.enter_context(contextlib.redirect_stdout(out))
            try:
                code = self.sm.main()
            except SystemExit as done:  # guard_core.refuse prints its deny and exits
                code = done.code
            except Exception as exc:  # a crash is what this run reports, not an error of the case
                error = exc
        return code, out.getvalue(), error

    def test_an_unreadable_limits_file_refuses_the_send_without_a_crash(self):
        # Control: with the repo's limits the send is allowed. Then a limits.py that cannot be imported, and a limits.json that
        # cannot be read: each refuses the send by the hook's deny line (exit 0) and neither crashes the hook.
        code, printed, error = self.send_once("none")
        self.assertEqual((code, printed, error), (0, "", None),
                         "control: healthy limits allow the send; got code %r, stdout %r, error %r" % (code, printed, error))
        for breakage in ("import", "json"):
            with self.subTest(limits=breakage):
                code, printed, error = self.send_once(breakage)
                self.assertIsNone(error, "the hook crashed with %r when its limits were %s, so it did not refuse the send"
                                  % (error, breakage))
                self.assertEqual(code, 0, "the refusal exits %r, want 0" % (code,))
                self.assertIn('"deny"', printed, "the send was not refused when its limits were %s; stdout %r"
                              % (breakage, printed[:300]))
                self.assertIn(self.sm.RULE, printed, "the refusal does not name rule %s; stdout %r"
                              % (self.sm.RULE, printed[:300]))
        # The limits read runs before the wording skips (an `Act:` first line, an agent id as the recipient), so unreadable
        # limits refuse those sends too. The control is the same send with healthy limits, which passes.
        for to, message in (("peer", ACT_MESSAGE), (AGENT_ID, "Done")):
            with self.subTest(to=to, first_line=message.split("\n")[0][:12]):
                code, printed, error = self.send_once("none", to=to, message=message)
                self.assertEqual((code, printed, error), (0, "", None),
                                 "control: healthy limits let this send through; got code %r, stdout %r, error %r"
                                 % (code, printed, error))
                for breakage in ("import", "json"):
                    code, printed, error = self.send_once(breakage, to=to, message=message)
                    self.assertIsNone(error, "the hook crashed with %r when its limits were %s" % (error, breakage))
                    self.assertIn('"deny"', printed, "unreadable limits (%s) let the send to %s through; stdout %r"
                                  % (breakage, to, printed[:300]))


if __name__ == "__main__":
    write_launchers()
    case_hook_runs()
    if not cost_probe.run_class(CostTests):
        FAILED.append("CostTests")
    if FAILED:
        print("%d check(s) failed" % len(FAILED))
    elif SKIPPED:
        print("SKIP: %d check(s) not run, none failed" % len(SKIPPED))  # never "all checks passed"
    else:
        print("all checks passed")
    sys.exit(1 if FAILED else 0)
