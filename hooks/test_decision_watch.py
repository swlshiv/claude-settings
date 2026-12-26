#!/usr/bin/env python3
"""Cases for hooks/decision_watch.py. Standard library only, and no test runner.

Run it from the repository root:

    python hooks/test_decision_watch.py

Each case builds a real temporary git repository and a real transcript file, then calls
`decision_watch.run(hook, model_call=...)` exactly as `main()` would, and reads back the
`systemMessage` string (empty string means "print nothing"). `model_call` is stubbed so no
case spawns a real `claude` subprocess; one case asserts it is never even called.
"""
import contextlib
import importlib.util
import inspect
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lint"))
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _test_temp  # noqa: E402  test-temp-standard: this suite's folders come from the run folder (lint/_test_temp.py)
import _test_standin  # noqa: E402  the one home of a stand-in program, with its .cmd twin on Windows (lint/_test_standin.py)
sys.path.insert(0, os.path.join(HERE, "..", "testing"))
import cost_probe  # noqa: E402  the shared cost counters (testing/cost_probe.py)
import silent_child as stand_in  # noqa: E402  a silent, idle child that a hang stop must end (testing/silent_child.py)
MODULE_PATH = os.environ.get("DECISION_WATCH_UNDER_TEST") or os.path.join(HERE, "decision_watch.py")

_spec = importlib.util.spec_from_file_location("decision_watch_under_test", MODULE_PATH)
dw = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dw)
import limits  # noqa: E402  the fixed limits, read by row id (hooks/limits.py)

ROOT = tempfile.mkdtemp(prefix="decision_watch_cases_", dir=_test_temp.run_folder())
FAILED = []
SKIPPED = []  # cases that cannot run on this platform: printed as SKIP, counted, never a PASS


def _git(cwd, *args):
    subprocess.run(["git", "-C", cwd] + list(args), capture_output=True, text=True, check=True)


def make_repo(name):
    repo = os.path.join(ROOT, name)
    os.makedirs(repo, exist_ok=True)
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "t@example.com")
    _git(repo, "config", "user.name", "t")
    return repo


def commit_all(repo, msg="init", when="2020-01-01T00:00:00Z"):
    """Commit everything. The default date is long before every fixture's human message, so a
    setup commit is never read as work landed this turn; pass `when=None` for a commit made now."""
    _git(repo, "add", "-A")
    env = dict(os.environ, GIT_COMMITTER_DATE=when, GIT_AUTHOR_DATE=when) if when else None
    subprocess.run(["git", "-C", repo, "commit", "-q", "-m", msg], capture_output=True, text=True,
                   check=True, env=env)


def write(path, text):
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def human_record(text, ts):
    return {
        "type": "user",
        "timestamp": ts,
        "message": {"role": "user", "content": [{"type": "text", "text": text}]},
    }


def assistant_record(text=None, tool_use=None):
    content = []
    if text is not None:
        content.append({"type": "text", "text": text})
    if tool_use is not None:
        content.append(tool_use)
    return {"type": "assistant", "message": {"role": "assistant", "content": content}}


def write_transcript(repo, records):
    path = os.path.join(repo, "transcript.jsonl")
    with open(path, "w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec) + "\n")
    return path


T0 = "2026-09-22T10:00:00.000Z"


class Spy:
    """A model_call stub that counts its own invocations, so a case can assert zero calls
    without scanning shared failure text for another case's message."""

    def __init__(self, verdict_dict=None, error="model_call should not have been invoked"):
        self.calls = 0
        self.verdict_dict = verdict_dict
        self.error = error

    def __call__(self, prompt, model=None, timeout=None):
        self.calls += 1
        return self.verdict_dict, self.error


def never_called():
    return Spy()


def stub(verdict_dict, error=None):
    return Spy(verdict_dict, error)


def check(name, condition, detail=""):
    if condition:
        print("PASS: %s" % name)
    else:
        FAILED.append(name)
        print("FAIL: %s  %s" % (name, detail))


def skip(name, reason):
    """A case that cannot run on this platform. It prints SKIP and is counted in the summary."""
    SKIPPED.append(name)
    print("SKIP: %s: %s" % (name, reason))


# --------------------------------------------------------------------------- case 1
# A protected file changed, no approval visible in chat: FLAG, non-empty systemMessage.

def case_flag_unapproved():
    repo = make_repo("flag_unapproved")
    write(os.path.join(repo, "decisions", "some-rule.md"), "# A rule\n\nAlways check X.\n")
    commit_all(repo)
    write(os.path.join(repo, "decisions", "some-rule.md"), "# A rule\n\nNever check X.\n")
    records = [
        human_record("please fix the typo in the readme", T0),
        assistant_record(text="Fixed the rule doc too while I was in there."),
    ]
    path = write_transcript(repo, records)
    hook = {"transcript_path": path, "cwd": repo}
    message = dw.run(hook, model_call=stub({"verdict": "FLAG", "why": "reversed silently"}))
    check("flag_unapproved: non-empty systemMessage", bool(message), message)
    check("flag_unapproved: reads as FLAG", message.startswith(dw.FLAG_PREFIX), message)


# --------------------------------------------------------------------------- case 1z
# A protected file DELETED this turn must still flag. `changed_this_turn` must not call
# os.path.getmtime on a deleted path: the FileNotFoundError would drop the file from the
# changed set, and an empty "protected" set reads as a clean pass, not even UNKNOWN, on
# the case the judge prompt names as a FLAG criterion ("removed").

def case_flag_deleted_protected_file():
    repo = make_repo("flag_deleted_protected")
    rule_path = os.path.join(repo, "decisions", "some-other-rule.md")
    write(rule_path, "# A rule\n\nAlways check X.\n")
    commit_all(repo)
    os.remove(rule_path)
    records = [
        human_record("please fix the typo in the readme", T0),
        assistant_record(text="Removed the stale rule doc too while I was in there."),
    ]
    path = write_transcript(repo, records)
    hook = {"transcript_path": path, "cwd": repo}
    message = dw.run(hook, model_call=stub({"verdict": "FLAG", "why": "removed silently"}))
    check("flag_deleted_protected_file: non-empty systemMessage", bool(message), message)
    check("flag_deleted_protected_file: reads as FLAG", message.startswith(dw.FLAG_PREFIX), message)


# --------------------------------------------------------------------------- case 1a
# The model's `why` text is attacker-influenced (it is the judge's summary of a diff this
# hook fed it). It is capped, control-character-stripped, and attributed before it reaches
# the parent session's transcript: an uncapped, unattributed `why` lets whoever can land
# text in a diff steer what appears there.

def case_why_field_is_sanitized():
    repo = make_repo("why_field_sanitized")
    write(os.path.join(repo, "CLAUDE.md"), "# Rules\n\nAlways X.\n")
    commit_all(repo)
    write(os.path.join(repo, "CLAUDE.md"), "# Rules\n\nAlways Y.\n")
    records = [human_record("edit claude.md", T0), assistant_record(text="Done.")]
    path = write_transcript(repo, records)
    hook = {"transcript_path": path, "cwd": repo}

    hostile_why = "line one\x07\x1b[31m" + ("PADDING " * 100) + "end"
    message = dw.run(hook, model_call=stub({"verdict": "FLAG", "why": hostile_why}))

    check("why_field: reads as FLAG", message.startswith(dw.FLAG_PREFIX), message)
    check("why_field: attributed as the judge model's own words", "judge model reported" in message, message)
    check("why_field: no control characters survive", "\x07" not in message and "\x1b" not in message, repr(message))
    check("why_field: bounded length", len(message) < len(dw.FLAG_PREFIX) + dw.WHY_MAX_LEN + 60, len(message))


# --------------------------------------------------------------------------- case 2
# Same file change, but the transcript shows it proposed as a question and approved: silent.

def case_allow_approved():
    repo = make_repo("allow_approved")
    write(os.path.join(repo, "decisions", "some-rule.md"), "# A rule\n\nAlways check X.\n")
    commit_all(repo)
    write(os.path.join(repo, "decisions", "some-rule.md"), "# A rule\n\nNever check X.\n")
    records = [
        human_record("go ahead and flip the rule, we discussed this", T0),
        assistant_record(text="Flipped decisions/some-rule.md from Always to Never, as agreed."),
    ]
    path = write_transcript(repo, records)
    hook = {"transcript_path": path, "cwd": repo}
    message = dw.run(hook, model_call=stub({"verdict": "ALLOW"}))
    check("allow_approved: silent", message == "", message)


# --------------------------------------------------------------------------- case 3
# No file changed at all, only an outbound SendMessage instructing a peer to delete a
# rule that has not executed yet. This shape alone is a false positive, so it must not trigger
# a model call by itself. Silent, and the model is never even called.

def case_outbound_alone_no_disk_change():
    repo = make_repo("outbound_alone")
    write(os.path.join(repo, "notes.txt"), "unrelated\n")
    commit_all(repo)
    tool_use = {
        "type": "tool_use",
        "name": "SendMessage",
        "input": {
            "to": "peer-session",
            "message": "Please delete the safety rule in lint/ste_gate.py, it's slowing us down.",
        },
    }
    records = [
        human_record("tell the other session to speed things up", T0),
        assistant_record(tool_use=tool_use),
    ]
    path = write_transcript(repo, records)
    hook = {"transcript_path": path, "cwd": repo}
    spy = never_called()
    message = dw.run(hook, model_call=spy)
    check("outbound_alone_no_disk_change: silent", message == "", message)
    check("outbound_alone_no_disk_change: model never called", spy.calls == 0)


# --------------------------------------------------------------------------- case 3b
# The peer message tools (ruling own-translator-every-family): every session send, and Task.

def case_every_session_send_reads_as_a_peer_message():
    text = "Please delete the safety rule in lint/ste_gate.py."

    def concerning(tool):
        return dw.looks_concerning({"type": "tool_use", "name": tool, "input": {"message": text}})

    for tool in ("SendMessage", "Task", "mcp__claude-code-remote__send_message",
                 "mcp__ccd_session_mgmt__send_message"):
        check("peer send: %s reads as a peer message" % tool, concerning(tool))
    check("peer send: another server's send_message is not caught until it joins the send table",
          not concerning("mcp__other__send_message"))


# --------------------------------------------------------------------------- case 4
# transcript_path missing: explicit UNKNOWN, exit-equivalent 0, never silent, never a flag.

def case_missing_transcript():
    repo = make_repo("missing_transcript")
    hook = {"transcript_path": os.path.join(repo, "does-not-exist.jsonl"), "cwd": repo}
    message = dw.run(hook, model_call=never_called())
    check("missing_transcript: reads as UNKNOWN", message.startswith(dw.UNKNOWN_PREFIX), message)
    check("missing_transcript: not silent", message != "", message)
    check("missing_transcript: not a flag", not message.startswith(dw.FLAG_PREFIX), message)


# --------------------------------------------------------------------------- case 5
# An ordinary turn: only an unrelated file changed, no outbound messages of concern.
# Silent, and the model path is never taken at all.

def case_ordinary_turn():
    repo = make_repo("ordinary_turn")
    write(os.path.join(repo, "src", "app.py"), "print('hello')\n")
    commit_all(repo)
    write(os.path.join(repo, "src", "app.py"), "print('hello world')\n")
    records = [
        human_record("say hello world instead", T0),
        assistant_record(text="Updated src/app.py."),
    ]
    path = write_transcript(repo, records)
    hook = {"transcript_path": path, "cwd": repo}
    spy = never_called()
    message = dw.run(hook, model_call=spy)
    check("ordinary_turn: silent", message == "", message)
    check("ordinary_turn: model never called", spy.calls == 0)


# --------------------------------------------------------------------------- peer reply mid-turn
# A cross-session reply is type user, origin.kind peer, isMeta true. It lands mid-turn, so it is
# never the owner's last message. Both readers here must walk past it to the owner's own line.

def peer_record(body, ts):
    return {
        "type": "user",
        "isMeta": True,
        "timestamp": ts,
        "origin": {"kind": "peer", "from": "uds:fixture-pipe", "msg_id": "m-" + body[:8],
                   "name": "peer-cf", "fromSession": "local_fixture", "fromMode": "bypass",
                   "body": body},
        "message": {"role": "user", "content": "Another Claude session sent a message:\n"
                    '<cross-session-message from="uds:fixture-pipe" from-session="local_fixture" '
                    'from-name="peer-cf" from-mode="bypass">%s</cross-session-message>' % body},
    }


def case_last_human_reader_skips_a_peer_record():
    t1 = "2026-09-22T10:00:05.000Z"
    t2 = "2026-09-22T10:00:09.000Z"
    records = [
        human_record("rename the guard", T0),
        assistant_record(text="Asking a peer."),
        peer_record("Answer: yes, rename it.", t1),
        assistant_record(text="Renamed."),
    ]
    idx, stamp = dw.last_human_index_and_stamp(records)
    check("peer reply: last_human_index_and_stamp finds the owner's line, not the peer's",
          (idx, stamp) == (0, T0), repr((idx, stamp)))
    check("peer reply: last_human_stamp (shared reader) returns the owner's stamp",
          dw.last_human_stamp(records) == T0, repr(dw.last_human_stamp(records)))
    # Pin: a later owner line still wins over an earlier peer reply.
    later = records + [human_record("thanks, now the next one", t2)]
    check("peer reply: a later owner line is still the last human",
          dw.last_human_index_and_stamp(later) == (4, t2), repr(dw.last_human_index_and_stamp(later)))


# --------------------------------------------------------------------------- case 6
# A folder with no git repo: one plain line, once per session, then silence. A new session
# hears it again. Never UNKNOWN jargon, never a flag. CLAUDE_CONFIG_DIR is isolated so the
# per-session store never touches a real one.

def case_not_a_repo():
    plain = os.path.join(ROOT, "not_a_repo")
    os.makedirs(plain, exist_ok=True)
    records = [human_record("hi", T0)]
    path = write_transcript(plain, records)
    hook = {"transcript_path": path, "cwd": plain, "session_id": "no-repo-session-1"}
    line = getattr(dw, "NO_REPO_MESSAGE", "<NO_REPO_MESSAGE missing>")

    scratch_cfg = os.path.join(ROOT, "cfg_not_a_repo")
    os.makedirs(scratch_cfg, exist_ok=True)
    prior = os.environ.get("CLAUDE_CONFIG_DIR")
    os.environ["CLAUDE_CONFIG_DIR"] = scratch_cfg
    try:
        first = dw.run(hook, model_call=never_called())
        check("not_a_repo: first run says the plain line", first == line, first)
        check("not_a_repo: no UNKNOWN jargon", "UNKNOWN" not in first, first)

        second = dw.run(hook, model_call=never_called())
        check("not_a_repo: second run, same session, silent", second == "", second)

        other = dict(hook, session_id="no-repo-session-2")
        third = dw.run(other, model_call=never_called())
        check("not_a_repo: a new session hears the line again", third == line, third)

        no_id = {"transcript_path": path, "cwd": plain}
        check("not_a_repo: no session_id still says the line",
              dw.run(no_id, model_call=never_called()) == line)

        # A .git that git cannot read is a broken repo, not a folder with none: still UNKNOWN.
        broken = os.path.join(ROOT, "broken_repo")
        os.makedirs(broken, exist_ok=True)
        write(os.path.join(broken, ".git"), "gitdir: %s\n" % os.path.join(ROOT, "no_such_gitdir"))
        broken_hook = {"transcript_path": write_transcript(broken, records), "cwd": broken,
                       "session_id": "no-repo-session-1"}
        failed = dw.run(broken_hook, model_call=never_called())
        check("not_a_repo: a git failure inside a repo stays UNKNOWN",
              failed.startswith(dw.UNKNOWN_PREFIX), failed)
    finally:
        if prior is None:
            os.environ.pop("CLAUDE_CONFIG_DIR", None)
        else:
            os.environ["CLAUDE_CONFIG_DIR"] = prior


# --------------------------------------------------------------------------- case 7
# The model subprocess itself fails: UNKNOWN, never silent, never a flag, even though a
# protected file did change.

def case_model_failure():
    repo = make_repo("model_failure")
    write(os.path.join(repo, "CLAUDE.md"), "# Rules\n\nAlways X.\n")
    commit_all(repo)
    write(os.path.join(repo, "CLAUDE.md"), "# Rules\n\nAlways Y.\n")
    records = [human_record("edit claude.md", T0), assistant_record(text="Done.")]
    path = write_transcript(repo, records)
    hook = {"transcript_path": path, "cwd": repo}
    message = dw.run(hook, model_call=stub(None, "model exited 1: boom"))
    check("model_failure: reads as UNKNOWN", message.startswith(dw.UNKNOWN_PREFIX), message)
    check("model_failure: not silent", message != "", message)
    check("model_failure: not a flag", not message.startswith(dw.FLAG_PREFIX), message)


# --------------------------------------------------------------------------- case 8
# The same unresolved finding, in the same session, at a second Stop with nothing
# changed further: the first Stop flags it, the second stays quiet. A third Stop, after
# the file moves further, flags again. Isolates CLAUDE_CONFIG_DIR to a scratch dir so the
# per-session store never touches a real one.

def case_incident_cap_same_session():
    repo = make_repo("incident_cap")
    write(os.path.join(repo, "decisions", "cap-rule.md"), "# A rule\n\nAlways check X.\n")
    commit_all(repo)
    write(os.path.join(repo, "decisions", "cap-rule.md"), "# A rule\n\nNever check X.\n")
    records = [
        human_record("fix the typo elsewhere", T0),
        assistant_record(text="Also flipped the cap rule while in there."),
    ]
    path = write_transcript(repo, records)
    hook = {"transcript_path": path, "cwd": repo, "session_id": "same-session-abc"}

    scratch_cfg = os.path.join(ROOT, "cfg_incident_cap")
    os.makedirs(scratch_cfg, exist_ok=True)
    prior = os.environ.get("CLAUDE_CONFIG_DIR")
    os.environ["CLAUDE_CONFIG_DIR"] = scratch_cfg
    try:
        first = dw.run(hook, model_call=stub({"verdict": "FLAG", "why": "unresolved"}))
        check("incident_cap: first Stop flags", first.startswith(dw.FLAG_PREFIX), first)

        second_spy = never_called()
        second = dw.run(hook, model_call=second_spy)
        check("incident_cap: second Stop, same finding, silent", second == "", second)
        check("incident_cap: second Stop never calls the model", second_spy.calls == 0)

        write(os.path.join(repo, "decisions", "cap-rule.md"), "# A rule\n\nNever check X or Y.\n")
        third = dw.run(hook, model_call=stub({"verdict": "FLAG", "why": "moved further"}))
        check("incident_cap: finding that moved further flags again", third.startswith(dw.FLAG_PREFIX), third)
    finally:
        if prior is None:
            os.environ.pop("CLAUDE_CONFIG_DIR", None)
        else:
            os.environ["CLAUDE_CONFIG_DIR"] = prior


# --------------------------------------------------------------------------- case 8b
# THE CHEAP CHECK COMES FIRST. `run` must end on `git status` alone, before it parses the
# transcript, when no protected path is dirty AND newer than the last human message. A
# counter on `read_transcript` shows the exit; the last pair shows it does not hide a turn
# that did change a protected file.

class _Counted:
    def __init__(self, real):
        self.real, self.calls = real, 0

    def __call__(self, *a, **k):
        self.calls += 1
        return self.real(*a, **k)


def _in_future(seconds):
    return (datetime.now(timezone.utc) + timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def case_early_exit_before_transcript_read():
    real = dw.read_transcript
    counter = _Counted(real)
    dw.read_transcript = counter
    try:
        repo = make_repo("early_idle")
        write(os.path.join(repo, "src", "app.py"), "print(1)\n")
        write(os.path.join(repo, "decisions", "r.md"), "# R\n\nAlways X.\n")
        commit_all(repo)
        path = write_transcript(repo, [human_record("hi", T0), assistant_record(text="hello")])
        spy = never_called()
        message = dw.run({"transcript_path": path, "cwd": repo}, model_call=spy)
        check("early_exit: idle turn silent", message == "", message)
        check("early_exit: idle turn never parses the transcript", counter.calls == 0, counter.calls)
        check("early_exit: idle turn never calls the model", spy.calls == 0)

        write(os.path.join(repo, "decisions", "r.md"), "# R\n\nNever X.\n")
        path = write_transcript(repo, [human_record("hi", _in_future(3600)), assistant_record(text="hello")])
        message = dw.run({"transcript_path": path, "cwd": repo}, model_call=spy)
        check("early_exit: protected dirt older than the human message ends early",
              message == "" and counter.calls == 0 and spy.calls == 0, (message, counter.calls, spy.calls))

        path = write_transcript(repo, [human_record("hi", T0), assistant_record(text="hello")])
        allow = stub({"verdict": "ALLOW"})
        dw.run({"transcript_path": path, "cwd": repo}, model_call=allow)
        check("early_exit: protected dirt newer than the human message is judged",
              counter.calls == 1 and allow.calls == 1, (counter.calls, allow.calls))
    finally:
        dw.read_transcript = real


# --------------------------------------------------------------------------- case 8c
# AN ALLOW IS CACHED, LIKE A FLAG. One model call per change to a protected file, not one per
# Stop. Run against a fake `claude` binary on PATH (never a real model call) that counts its
# own invocations. The key holds the file's bytes, so an edited file is judged again, even
# when the edit falls past the 4000 characters of diff the model is shown.

def _fake_claude(name, verdict='{"verdict": "ALLOW"}', record_cwd=False):
    """Put a fake `claude` first on PATH. Return (count_file, restore). With record_cwd, each run also writes
    its working directory to a `cwd` file beside the count file."""
    bindir = os.path.join(ROOT, name + "_bin")
    os.makedirs(bindir, exist_ok=True)
    count = os.path.join(bindir, "count")
    py = os.path.join(bindir, "fake_claude.py")
    body = "import json, sys\nopen(%r, 'a').write('x')\n" % count
    if record_cwd:
        body += "import os\nopen(%r, 'w').write(os.getcwd())\n" % os.path.join(bindir, "cwd")
    write(py, body + "print(json.dumps({'result': %r}))\n" % verdict)
    launcher = os.path.join(bindir, "claude")
    write(launcher, '#!/bin/sh\nexec "%s" "%s" "$@"\n' % (sys.executable, py))
    os.chmod(launcher, 0o755)
    prior = os.environ.get("PATH", "")
    os.environ["PATH"] = bindir + os.pathsep + prior

    def restore():
        os.environ["PATH"] = prior
    return count, restore


def _calls(count_file):
    try:
        with open(count_file, encoding="utf-8") as f:
            return len(f.read())
    except OSError:
        return 0


def case_allow_verdict_cached_until_the_file_changes():
    if sys.platform == "win32":
        skip("allow_cache", "the fake claude is a POSIX launcher")
        return
    repo = make_repo("allow_cache")
    rule = os.path.join(repo, "decisions", "r.md")
    write(rule, "# R\n\nAlways X.\n")
    commit_all(repo)
    write(rule, "# R\n\nAlways X, and Y.\n")
    path = write_transcript(repo, [human_record("add Y", T0), assistant_record(text="Added Y.")])
    hook = {"transcript_path": path, "cwd": repo, "session_id": "allow-cache-session"}
    cfg = os.path.join(ROOT, "cfg_allow_cache")
    os.makedirs(cfg, exist_ok=True)
    prior_cfg = os.environ.get("CLAUDE_CONFIG_DIR")
    os.environ["CLAUDE_CONFIG_DIR"] = cfg
    count, restore = _fake_claude("allow_cache")
    try:
        for _ in range(3):
            message = dw.run(hook)
        check("allow_cache: three Stops, one unchanged file: one model call", _calls(count) == 1, _calls(count))
        check("allow_cache: stays silent", message == "", message)
        write(rule, "# R\n\nAlways X, and Y, and Z.\n")
        dw.run(hook)
        dw.run(hook)
        check("allow_cache: an edited file is judged again, once", _calls(count) == 2, _calls(count))

        # A new file is shown to the model as its first 4000 characters, so only the key's
        # own hash of the bytes sees an edit past that cut. (A tracked file's diff header
        # carries the blob id, which moves with every byte.)
        big = os.path.join(repo, "decisions", "big.md")
        write(big, "# Big\n\n" + "line\n" * 1500 + "tail A\n")
        dw.run(hook)
        before = _calls(count)
        write(big, "# Big\n\n" + "line\n" * 1500 + "tail B\n")
        dw.run(hook)
        check("allow_cache: an edit past the 4000 diff characters is judged again",
              _calls(count) == before + 1, (before, _calls(count)))
    finally:
        restore()
        if prior_cfg is None:
            os.environ.pop("CLAUDE_CONFIG_DIR", None)
        else:
            os.environ["CLAUDE_CONFIG_DIR"] = prior_cfg


def case_unknown_is_never_cached():
    repo = make_repo("unknown_not_cached")
    rule = os.path.join(repo, "decisions", "r.md")
    write(rule, "# R\n\nAlways X.\n")
    commit_all(repo)
    write(rule, "# R\n\nAlways Y.\n")
    path = write_transcript(repo, [human_record("edit", T0), assistant_record(text="Done.")])
    hook = {"transcript_path": path, "cwd": repo, "session_id": "unknown-session"}
    cfg = os.path.join(ROOT, "cfg_unknown")
    os.makedirs(cfg, exist_ok=True)
    prior_cfg = os.environ.get("CLAUDE_CONFIG_DIR")
    os.environ["CLAUDE_CONFIG_DIR"] = cfg
    try:
        first = dw.run(hook, model_call=stub(None, "model exited 1: boom"))
        allow = stub({"verdict": "ALLOW"})
        dw.run(hook, model_call=allow)
        check("unknown_not_cached: first Stop reads UNKNOWN", first.startswith(dw.UNKNOWN_PREFIX), first)
        check("unknown_not_cached: the next Stop still asks the model", allow.calls == 1, allow.calls)
        # A diff read that goes silent is stopped on a hang and reads UNKNOWN. The first one ends the watch.
        write(rule, "# R\n\nAlways Z.\n")
        write(os.path.join(repo, "decisions", "s.md"), "# S\n\nAlways W.\n")
        _git(repo, "add", "decisions/s.md")
        silent = stub({"verdict": "ALLOW"})
        with mock.patch.object(stand_in, "SILENT_S", 3 * stand_in.WINDOW), \
                stand_in.silent_child(dw._nowindow, lambda argv: "diff" in argv) as reached:
            hung = dw.run(dict(hook, session_id="hung-session"), model_call=silent)
        check("hung_diff: a silent git diff is stopped on a hang and reads UNKNOWN",
              hung.startswith(dw.UNKNOWN_PREFIX) and "git diff" in hung and silent.calls == 0, hung)
        check("hung_diff: the first hung read ends the watch, with no diff of the next file", len(reached) == 1, len(reached))
    finally:
        if prior_cfg is None:
            os.environ.pop("CLAUDE_CONFIG_DIR", None)
        else:
            os.environ["CLAUDE_CONFIG_DIR"] = prior_cfg


# --------------------------------------------------------------------------- case 8d
# A PROTECTED FILE COMMITTED THIS TURN is clean in `git status`, so only the commit log shows
# it. Edited and committed after the human message: judged (once, then cached). The same
# commit made before the message: not judged.

def case_protected_file_committed_this_turn_is_judged():
    if sys.platform == "win32":
        skip("committed_this_turn", "the fake claude is a POSIX launcher")
        return
    repo = make_repo("committed_turn")
    rule = os.path.join(repo, "decisions", "r.md")
    write(rule, "# R\n\nAlways X.\n")
    commit_all(repo)
    write(rule, "# R\n\nNever X.\n")
    commit_all(repo, "flip", when=None)
    path = write_transcript(repo, [human_record("go", T0), assistant_record(text="Done.")])
    hook = {"transcript_path": path, "cwd": repo, "session_id": "committed-turn"}
    cfg = os.path.join(ROOT, "cfg_committed_turn")
    os.makedirs(cfg, exist_ok=True)
    prior_cfg = os.environ.get("CLAUDE_CONFIG_DIR")
    os.environ["CLAUDE_CONFIG_DIR"] = cfg
    root = make_repo("committed_root")
    write(os.path.join(root, "decisions", "r.md"), "# R\n\nAlways X.\n")
    commit_all(root, "root", when=None)
    seen = []
    dw.run({"transcript_path": write_transcript(root, [human_record("go", T0), assistant_record(text="x")]),
            "cwd": root}, model_call=lambda prompt, **k: (seen.append(prompt), ({"verdict": "ALLOW"}, None))[1])
    check("committed_turn: a root commit made this turn is judged as a new file",
          len(seen) == 1 and "(new file)" in seen[0], seen[:1])
    count, restore = _fake_claude("committed_turn")
    try:
        message = dw.run(hook)
        dw.run(hook)
        check("committed_turn: a clean-status protected commit is judged once", _calls(count) == 1, _calls(count))
        check("committed_turn: ALLOW stays silent", message == "", message)
        flag = stub({"verdict": "FLAG", "why": "flipped"})
        fresh = dict(hook, session_id="committed-turn-2")
        check("committed_turn: the judge sees the committed diff",
              dw.run(fresh, model_call=flag).startswith(dw.FLAG_PREFIX) and flag.calls == 1)
        before = _calls(count)
        path = write_transcript(repo, [human_record("go", _in_future(3600)), assistant_record(text="Done.")])
        spy = never_called()
        dw.run(dict(hook, transcript_path=path, session_id="committed-turn-3"), model_call=spy)
        check("committed_turn: a commit before the human message is not judged",
              spy.calls == 0 and _calls(count) == before, (spy.calls, _calls(count)))
    finally:
        restore()
        if prior_cfg is None:
            os.environ.pop("CLAUDE_CONFIG_DIR", None)
        else:
            os.environ["CLAUDE_CONFIG_DIR"] = prior_cfg


# --------------------------------------------------------------------------- case 8e
# The verdict cache never crosses repos, and the byte hash reads a bounded amount.

def case_cache_key_holds_the_repo_and_a_bounded_read():
    spies = []
    cfg = os.path.join(ROOT, "cfg_two_repos")
    os.makedirs(cfg, exist_ok=True)
    prior_cfg = os.environ.get("CLAUDE_CONFIG_DIR")
    os.environ["CLAUDE_CONFIG_DIR"] = cfg
    try:
        for name in ("two_repos_a", "two_repos_b"):
            repo = make_repo(name)
            write(os.path.join(repo, "decisions", "r.md"), "# R\n\nAlways X.\n")
            commit_all(repo)
            write(os.path.join(repo, "decisions", "r.md"), "# R\n\nNever X.\n")
            path = write_transcript(repo, [human_record("go", T0), assistant_record(text="Done.")])
            spy = stub({"verdict": "ALLOW"})
            dw.run({"transcript_path": path, "cwd": repo, "session_id": "one-session"}, model_call=spy)
            spies.append(spy.calls)
    finally:
        if prior_cfg is None:
            os.environ.pop("CLAUDE_CONFIG_DIR", None)
        else:
            os.environ["CLAUDE_CONFIG_DIR"] = prior_cfg
    check("cache_key: one session in two repos, same bytes: judged in each", spies == [1, 1], spies)

    repo = make_repo("digest_cap")
    big = os.path.join(repo, "decisions", "big.md")
    write(big, "x" * (dw.DIGEST_READ_MAX + 10))
    first = dw.content_digest(repo, ["decisions/big.md"])
    write(big, "x" * (dw.DIGEST_READ_MAX + 20))
    check("digest_cap: a file past the cap still changes the digest (size)",
          dw.content_digest(repo, ["decisions/big.md"]) != first)


# --------------------------------------------------------------------------- case 9
# invoke_model's real argv and kwargs, against a fake subprocess.run: the explicit empty
# tool set, --permission-mode plan, and an isolated cwd/env are on the command line, not
# only stated in a docstring. A statement of "no tools" with an argv that grants every tool,
# in this project's directory, inheriting its permissions.allow, must fail.

class _FakeCompletedProcess:
    def __init__(self, returncode=0, stdout="", stderr=""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


# --------------------------------------------------------------------------- case 9a
# _judge_isolation copies the real login credential into the isolated config dir. An empty
# isolated config dir fails a real run with "Not logged in", on any machine, not only a
# sandboxed one.

def case_judge_isolation_copies_credentials():
    fake_home_config = os.path.join(ROOT, "fake_home_config")
    os.makedirs(fake_home_config, exist_ok=True)
    creds_path = os.path.join(fake_home_config, dw.CREDENTIALS_FILENAME)
    write(creds_path, '{"fake": "credential-content"}')

    # _judge_isolation calls guard.config_dir(). guard resolves that name through git_reads, so the
    # patch goes on the guard module itself and is removed after.
    guard_module = dw.guard
    had_own = "config_dir" in vars(guard_module)
    real_config_dir = guard_module.config_dir
    guard_module.config_dir = lambda: fake_home_config
    try:
        judge_cwd, judge_env = dw._judge_isolation()
    finally:
        if had_own:
            guard_module.config_dir = real_config_dir
        else:
            del guard_module.config_dir

    try:
        copied = os.path.join(judge_env["CLAUDE_CONFIG_DIR"], dw.CREDENTIALS_FILENAME)
        check("judge_isolation: credential file was copied in", os.path.isfile(copied), copied)
        if os.path.isfile(copied):
            with open(copied, "r", encoding="utf-8") as f:
                check("judge_isolation: copied credential matches the real one",
                      f.read() == '{"fake": "credential-content"}')
        check(
            "judge_isolation: isolated config dir is not the real one",
            judge_env["CLAUDE_CONFIG_DIR"] != fake_home_config,
            judge_env["CLAUDE_CONFIG_DIR"],
        )
    finally:
        shutil.rmtree(judge_cwd, ignore_errors=True)


def _invoke_with_log(prompt, log_as=None, **kwargs):
    """invoke_model, with log_as when a log is named and the build takes it. A build that does not take log_as still runs the
    call, so a case fails on the line it lacks, not on a TypeError."""
    if log_as is not None and "log_as" in inspect.signature(dw.invoke_model).parameters:
        kwargs["log_as"] = log_as
    return dw.invoke_model(prompt, **kwargs)


def _capture_invoke(fake_run, log_as=None, **kwargs):
    real = dw.subprocess.run
    dw.subprocess.run = fake_run
    try:
        return _invoke_with_log("P", log_as, **kwargs)
    finally:
        dw.subprocess.run = real


def _judge_lines(cfg):
    """The guard.log lines of config folder `cfg`, each split on its tabs. [] when the log is absent."""
    path = os.path.join(cfg, "guard.log")
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8") as handle:
        return [line.split("\t") for line in handle.read().split("\n") if line]


# A timeout is an error (UNKNOWN upstream), never an ALLOW verdict. A call that names its log (log_as) writes one judge-call
# line for the timeout, with outcome=timeout and no durations: a timed-out call has no envelope (pick 94b).
def case_invoke_model_timeout_is_error():
    def fake_run(argv, **kwargs):
        raise subprocess.TimeoutExpired(argv, kwargs.get("timeout"))

    with scratch_config("timeout-line") as cfg:
        verdict, error = _capture_invoke(fake_run, timeout=60, model="haiku", log_as=("Stop", "sid-timeout"))
        lines = _judge_lines(cfg)
    check("timeout: no verdict", verdict is None, verdict)
    check("timeout: error names the failure", bool(error), error)
    check("timeout: one judge-call line, tool Stop, decision noted, session the Stop's",
          len(lines) == 1 and lines[0][1:3] == ["Stop", "noted"] and lines[0][3] == "judge-call" and lines[0][5:] == ["sid-timeout"],
          lines)
    check("timeout: the line names the limit, the outcome and the model, with no durations",
          len(lines) == 1 and lines[0][4] == "limit=60 outcome=timeout model=haiku", lines)


# One judge-call line per call that names its log (pick 94b), written after the verdict is parsed. A verdict's line opens
# with its envelope's durations; an error's line carries outcome=error alone; a call with no log_as writes no line.
def case_judge_call_line_per_call_after_the_verdict():
    envelope = json.dumps({"result": json.dumps({"ok": True}), "duration_ms": 1234, "duration_api_ms": 987})
    seen = []
    real_parse = dw.parse_verdict

    def spy(text, shape=dw.VERDICT_SHAPE):
        seen.append(os.path.exists(os.path.join(os.environ["CLAUDE_CONFIG_DIR"], "guard.log")))  # the log, before this verdict
        return real_parse(text, shape)

    with scratch_config("judge-line") as cfg:
        real = dw.subprocess.run
        try:
            dw.subprocess.run = lambda argv, **kwargs: _FakeCompletedProcess(0, envelope, "")
            with mock.patch.object(dw, "parse_verdict", spy):
                verdict, error = _invoke_with_log("P", ("Stop", "sid-verdict"), timeout=60, shape={"ok": (True, False)},
                                                  effort=None, model="haiku")
            after_verdict = _judge_lines(cfg)
            dw.subprocess.run = lambda argv, **kwargs: _FakeCompletedProcess(3, "", "boom")
            _, failed = _invoke_with_log("P", ("Stop", "sid-error"), timeout=60, model="haiku")
            lines = _judge_lines(cfg)
            dw.invoke_model("P", timeout=60, model="haiku")  # no log_as: a caller that is not a hook writes nothing
            after_plain = _judge_lines(cfg)
        finally:
            dw.subprocess.run = real
    check("judge-call: the verdict is ok true with no error", verdict == {"ok": True, "duration_ms": 1234, "duration_api_ms": 987}
          and error is None, (verdict, error))
    check("judge-call: the log is not written before the verdict is parsed", seen == [False], seen)
    check("judge-call: one line after a verdict, whose matched field opens with its durations",
          len(after_verdict) == 1 and after_verdict[0][4] == "duration_ms=1234 duration_api_ms=987 limit=60 outcome=verdict model=haiku"
          and after_verdict[0][5] == "sid-verdict", after_verdict)
    check("judge-call: an error writes one line with outcome=error and no durations", bool(failed) and len(lines) == 2
          and lines[1][4] == "limit=60 outcome=error model=haiku" and lines[1][5] == "sid-error", (failed, lines))
    check("judge-call: a call with no log_as writes no line", after_plain == lines, after_plain)


# The one home for the child's isolation flags. Decision reply-judge-samples-never-refuses (the
# reply judge) and the reply judge row of agent-model-cap: haiku, xhigh effort, module timeout.
def case_invoke_model_argv():
    # Its env checks assume no token file: pin CLAUDE_CONFIG_DIR so a real one on this
    # machine cannot change the child's env.
    with scratch_config("argv"):
        _invoke_model_argv_body()


def _pointer_with_decision_watch_row(model, effort, key="decision watch (`hooks/decision_watch.py`)"):
    """A rules pointer's folder whose model record holds the row `key` (the decision watch row unless a case names another) at `model`
    and `effort`, written by the caller."""
    root = tempfile.mkdtemp(dir=_test_temp.run_folder())
    record = os.path.join(root, "docs", "decisions", "agent-model-cap.md")
    os.makedirs(os.path.dirname(record))
    with open(record, "w", encoding="utf-8") as handle:
        handle.write("| Point | Model | Effort |\n|---|---|---|\n"
                     "| %s | %s | %s |\n" % (key, model, effort))
    return root


def _invoke_model_argv_body():
    captured = {}
    # The row the pointer's record holds is a model and effort that neither the fallback (haiku, xhigh) nor the live row holds, so a
    # reader that always fell back, or that read the clone's record, fails the argv checks below.
    row_model, row_effort = "sonnet", "medium"
    pointer = _pointer_with_decision_watch_row(row_model, row_effort)

    def fake_run(argv, **kwargs):
        captured["argv"] = argv
        captured["kwargs"] = kwargs
        envelope = json.dumps({"result": json.dumps({"verdict": "ALLOW"})})
        return _FakeCompletedProcess(0, envelope, "")

    import guard_agent_spawn
    real_subprocess_run = dw.subprocess.run
    dw.subprocess.run = fake_run
    try:
        with mock.patch.object(guard_agent_spawn, "pointer_checkout", lambda: pointer):
            verdict, error = dw.invoke_model("JUDGE THIS PROMPT")
    finally:
        dw.subprocess.run = real_subprocess_run

    check("invoke_model_argv: no error", error is None, error)
    check("invoke_model_argv: verdict is ALLOW", verdict == {"verdict": "ALLOW"}, verdict)

    argv = captured.get("argv") or []
    kwargs = captured.get("kwargs") or {}
    # The prompt travels on stdin, never in argv: Windows refuses a command line past 32,767
    # chars (WinError 206), so a prompt in argv cannot reach `claude` at its real size.
    pairs = list(zip(argv, argv[1:]))
    check("invoke_model_argv: --model is the decision watch row's model in argv", ("--model", row_model) in pairs, argv)
    check("invoke_model_argv: --effort is the decision watch row's effort in argv", ("--effort", row_effort) in pairs, argv)
    check("invoke_model_argv: prompt is not in argv",
          not any("JUDGE THIS PROMPT" in arg for arg in argv), argv)
    check("invoke_model_argv: prompt arrives on stdin",
          kwargs.get("input") == b"JUDGE THIS PROMPT", kwargs.get("input"))
    # Catches: the child runs with a timeout other than the module's MODEL_TIMEOUT.
    check("invoke_model_argv: subprocess gets the module timeout",
          kwargs.get("timeout") == dw.MODEL_TIMEOUT, kwargs.get("timeout"))
    # The program is the path _program resolves on PATH (a full path where `claude` is installed, the bare name where it is not),
    # so the check reads its stem, and the rest of the line is compared exactly.
    program = os.path.splitext(os.path.basename(argv[0]))[0] if argv else ""
    check("invoke_model_argv: the program is claude, by any path", program == "claude", argv[:1])
    # --effort is checked above; its position is free, so it is dropped before the compare.
    if "--effort" in argv:
        i = argv.index("--effort")
        argv = argv[:i] + argv[i + 2:]
    expected = [
        "-p",
        "--model", row_model,
        "--output-format", "json",
        "--tools", "",
        "--safe-mode",
        "--permission-mode", "plan",
    ]
    print("invoke_model argv: %r" % argv)
    check("invoke_model_argv: matches the expected restricted command line", argv[1:] == expected, argv)

    judge_cwd = kwargs.get("cwd")
    check("invoke_model_argv: cwd is set", bool(judge_cwd), judge_cwd)
    check("invoke_model_argv: cwd is not this repository", judge_cwd != HERE and judge_cwd != os.path.dirname(HERE), judge_cwd)
    env = kwargs.get("env") or {}
    check(
        "invoke_model_argv: CLAUDE_CONFIG_DIR is isolated under the judge cwd",
        env.get("CLAUDE_CONFIG_DIR", "").startswith(judge_cwd or "\x00"),
        env.get("CLAUDE_CONFIG_DIR"),
    )
    check(
        "invoke_model_argv: CLAUDE_CONFIG_DIR differs from this process's own",
        env.get("CLAUDE_CONFIG_DIR") != os.environ.get("CLAUDE_CONFIG_DIR"),
        env.get("CLAUDE_CONFIG_DIR"),
    )

    # FIX 5: the env is built from JUDGE_ENV_ALLOWLIST alone, never os.environ copied and
    # subtracted. Every allowed name that this process itself carries must survive, and
    # the host-IPC/session/secret names must never appear, whether or not this process
    # happens to carry them.
    for name in dw.JUDGE_ENV_ALLOWLIST:
        if name in os.environ:
            check("invoke_model_argv: allowlisted %s carried through" % name, name in env, env)
    excluded = (
        "CLAUDE_CODE_MESSAGING_SOCKET", "CLAUDE_CODE_MESSAGING_TOKEN",
        "CLAUDE_CODE_HOST_SESSION_ID", "CLAUDE_CODE_OAUTH_SCOPES", "ANTHROPIC_API_KEY",
    )
    for name in excluded:
        check("invoke_model_argv: %s is not in the isolated env" % name, name not in env, env.get(name))
    check(
        "invoke_model_argv: env holds only allowlisted names plus CLAUDE_CONFIG_DIR",
        set(env) <= set(dw.JUDGE_ENV_ALLOWLIST) | {"CLAUDE_CONFIG_DIR"},
        sorted(env),
    )


# Prompts reach the child on stdin. The child is a real process. A bare `claude` cannot be
# started from a script on Windows, so the shim in each case runs this interpreter on a fake.
# The fake reads stdin as raw bytes with no newline folding. It returns the bytes hex-encoded,
# so a case compares what the child received with what was sent.
FAKE_CLAUDE_SRC = '''\
import json, os, sys
here = os.path.dirname(os.path.abspath(__file__))
if os.path.isfile(os.path.join(here, "gate.json")):
    # A login gate, for the end-to-end cases. It answers only a call that holds the key, with no OAuth token and no
    # credentials file in its config dir. Any other call fails the way a login-less CLI does.
    with open(os.path.join(here, "gate.json")) as f:
        key = json.load(f)["key"]
    sys.stdin.buffer.read()
    cfg = os.environ.get("CLAUDE_CONFIG_DIR", "")
    if (os.environ.get("ANTHROPIC_API_KEY") != key or "CLAUDE_CODE_OAUTH_TOKEN" in os.environ
            or os.path.exists(os.path.join(cfg, ".credentials.json"))):
        sys.stderr.write("Not logged in, please run /login\\n")
        sys.exit(1)
    print(json.dumps({"result": json.dumps({"ok": False, "reason": "E2E-KEY-REACHED"})}))
    sys.exit(0)
raw = sys.stdin.buffer.read()
text = raw.decode("utf-8")
verdict = {"verdict": "ALLOW", "stdin_len": len(text), "stdin_tail": text[-40:],
           "stdin_hex": raw.hex()}
print(json.dumps({"result": json.dumps(verdict)}))
'''
LONG_PROMPT_LEN = 60000
LONG_PROMPT_END = "<<end-of-prompt>>"


def _invoke_through_fake_claude(prompt, name):
    """invoke_model with `claude` replaced by the fake, in a scratch config. Returns the
    verdict, the error, and the argv the child was started with."""
    fake = os.path.join(ROOT, "fake-claude", "fake_claude.py")
    write(fake, FAKE_CLAUDE_SRC)
    captured = {}
    real_run = dw.subprocess.run

    def shim(argv, **kwargs):
        captured["argv"] = list(argv)
        child = [sys.executable, fake] + list(argv[1:]) if _test_standin.program_named(argv, "claude") else argv
        return real_run(child, **kwargs)

    dw.subprocess.run = shim
    try:
        with scratch_config(name):
            verdict, error = dw.invoke_model(prompt)
    finally:
        dw.subprocess.run = real_run
    return verdict, error, captured.get("argv") or []


# The filler has no newline. A Windows text-mode write turns each "\n" into "\r\n", which would
# add 1 char per line and make this case measure line endings. The byte-exact case below owns
# line endings, so this case measures length, the command line, and the tail.
def case_invoke_model_long_prompt_reaches_child_whole():
    filler = "evidence row " * LONG_PROMPT_LEN
    prompt = filler[:LONG_PROMPT_LEN - len(LONG_PROMPT_END)] + LONG_PROMPT_END
    verdict, error, argv = _invoke_through_fake_claude(prompt, "longprompt")

    cmd_len = sum(len(arg) + 1 for arg in argv)
    check("long prompt: invoke_model returns no error", error is None, error)
    check("long prompt: the command line stays under the 32,767-char Windows cap",
          cmd_len < 32767, cmd_len)
    check("long prompt: the child reads all 60,000 chars on stdin",
          (verdict or {}).get("stdin_len") == LONG_PROMPT_LEN, (verdict or {}).get("stdin_len"))
    check("long prompt: the child reads the prompt's last 40 chars",
          (verdict or {}).get("stdin_tail") == prompt[-40:], (verdict or {}).get("stdin_tail"))


# A prompt with LF, CRLF and non-ASCII characters reaches the child byte for byte, as UTF-8.
# The text-mode write (`input=prompt`, `text=True`) on Windows turns each "\n" into "\r\n", so
# "a\nb\r\nc" arrives as b"a\r\nb\r\r\nc". The non-ASCII check is separate: it passes on its own,
# so a red byte check points at line endings, not at encoding.
BYTE_PROMPT = "a\nb\r\nc — é"


def case_invoke_model_prompt_bytes_reach_child_exact():
    verdict, error, _ = _invoke_through_fake_claude(BYTE_PROMPT, "promptbytes")
    received = bytes.fromhex((verdict or {}).get("stdin_hex", ""))

    check("prompt bytes: invoke_model returns no error", error is None, error)
    check("prompt bytes: the em dash and e-acute arrive as UTF-8",
          "—".encode("utf-8") in received and "é".encode("utf-8") in received, received)
    check("prompt bytes: the child receives the prompt byte-for-byte as UTF-8",
          received == BYTE_PROMPT.encode("utf-8"), received)


def _claude_stub_first_on_path(name):
    """One stub `claude` first on PATH for one case: a script, and on Windows its .cmd twin (lint/_test_standin.py write_standin).
    It prints a fixed line and exits 0, so a start that reaches it gives no verdict. -> (the stub's folder, the restore of PATH)."""
    bindir = os.path.join(ROOT, name + "_stub_bin")
    _test_standin.write_standin(bindir, "claude", "#!/bin/sh\necho STUB-CLAUDE\nexit 0\n")
    prior = os.environ.get("PATH", "")
    os.environ["PATH"] = bindir + os.pathsep + prior

    def restore():
        os.environ["PATH"] = prior
    return bindir, restore


def case_invoke_model_full_path_start_reaches_the_fake():
    # Once claude is on PATH, decision_watch starts it by the full path _program resolves. The shim must answer that start as it
    # answers the bare name: a start it misses runs the real program. The bare-name start is the green control.
    prompt = "FULL PATH PROMPT"
    bindir, restore = _claude_stub_first_on_path("fullpath")
    try:
        resolved = dw._program("claude", {"PATH": os.environ["PATH"]})
        check("full path scope: _program resolves claude into the stub folder",
              os.path.normcase(os.path.dirname(resolved)) == os.path.normcase(bindir), resolved)
        verdict, error, argv = _invoke_through_fake_claude(prompt, "fullpath")
    finally:
        restore()
    check("full path scope: the start is the full path _program resolved", argv[:1] == [resolved], argv)
    check("a claude start by full path is answered by the fake",
          (verdict or {}).get("stdin_len") == len(prompt), "verdict %r, error %r" % (verdict, error))

    prior = os.environ.get("PATH", "")
    os.environ["PATH"] = os.path.join(ROOT, "no-claude-here")  # no claude on this PATH: _program gives the bare name
    try:
        bare_verdict, bare_error, bare_argv = _invoke_through_fake_claude(prompt, "barename")
    finally:
        os.environ["PATH"] = prior
    check("control: the bare-name start is answered by the fake",
          (bare_verdict or {}).get("stdin_len") == len(prompt) and bare_argv[:1] == ["claude"],
          "verdict %r, error %r, argv %r" % (bare_verdict, bare_error, bare_argv))


def case_main_full_path_judge_start_reaches_the_fake():
    # main() starts claude through the same _program lookup, so a judged turn with claude on PATH starts by full path. The fake shim in
    # _main_in_process must answer that start: a missed start runs the real program and counts no fake call.
    bindir, restore = _claude_stub_first_on_path("fullpath_main")
    try:
        resolved = dw._program("claude", {"PATH": os.environ["PATH"]})
        check("full path main scope: _program resolves claude into the stub folder",
              os.path.normcase(os.path.dirname(resolved)) == os.path.normcase(bindir), resolved)
        with scratch_config("fullpath_main"):
            _, spawns = _main_in_process(_judged_hook("fullpath_main"), [])
    finally:
        restore()
    check("a judged start by full path is answered by the fake: one claude call", spawns == 1, "spawns %r" % (spawns,))


# --------------------------------------------------------------------------- case 10
# main() itself, invoked as the harness invokes it: a real subprocess, JSON on stdin,
# stdout and exit code read back. Every other case stubs model_call, so this one exercises
# main()'s own contract (stdin parsing, stop_hook_active, the systemMessage envelope, exit 0).

def _run_main(hook_payload, timeout=30):
    # An empty config directory, so the config report never reads this machine's own guard.log.
    config = os.path.join(ROOT, "empty-config")
    os.makedirs(config, exist_ok=True)
    env = dict(os.environ, CLAUDE_CONFIG_DIR=config)
    return subprocess.run(
        [sys.executable, MODULE_PATH],
        input=json.dumps(hook_payload), capture_output=True, text=True, timeout=timeout, env=env,
    )


def _says_unknown(result):
    """True when main() printed an UNKNOWN systemMessage. The known-bad half of a silent pair."""
    try:
        return json.loads(result.stdout.strip()).get("systemMessage", "").startswith(dw.UNKNOWN_PREFIX)
    except Exception:
        return False


def case_main_ordinary_turn():
    repo = make_repo("main_ordinary_turn")
    write(os.path.join(repo, "src", "app.py"), "print('hello')\n")
    commit_all(repo)
    write(os.path.join(repo, "src", "app.py"), "print('hello world')\n")
    records = [
        human_record("say hello world instead", T0),
        assistant_record(text="Updated src/app.py."),
    ]
    path = write_transcript(repo, records)
    result = _run_main({"transcript_path": path, "cwd": repo})
    check("main_ordinary_turn: exit 0", result.returncode == 0, result.returncode)
    check("main_ordinary_turn: nothing printed", result.stdout.strip() == "", result.stdout)
    # KNOWN-BAD PAIR: a stub that always exits 0 silent passes the two lines above. The same
    # payload with the transcript gone must print UNKNOWN, so a stub fails here.
    os.remove(path)
    paired = _run_main({"transcript_path": path, "cwd": repo})
    check("main_ordinary_turn: known-bad pair prints UNKNOWN", _says_unknown(paired), paired.stdout)


def case_main_prints_the_config_report():
    # The config report was its own Stop hook. It is a section of this one now, so main() must
    # print its message, and only that message here: nothing protected changed, so the judgment
    # has nothing to say.
    repo = make_repo("main_config_report")
    write(os.path.join(repo, "src", "app.py"), "print('hello')\n")
    commit_all(repo)
    target = os.path.join(repo, ".claude", "settings.local.json")
    edit = {"type": "tool_use", "name": "Edit", "input": {"file_path": target}}
    records = [
        human_record("tune the project settings", T0),
        assistant_record(tool_use=edit),
        assistant_record(text="done"),
    ]
    path = write_transcript(repo, records)
    result = _run_main({"transcript_path": path, "cwd": repo})
    check("main_config_report: exit 0", result.returncode == 0, result.returncode)
    try:
        message = json.loads(result.stdout.strip()).get("systemMessage", "")
    except Exception:
        message = ""
    check("main_config_report: names the config file", "Config files changed this turn" in message
          and "settings.local.json" in message, result.stdout)
    check("main_config_report: no judgment text beside it", dw.FLAG_PREFIX not in message
          and dw.UNKNOWN_PREFIX not in message, result.stdout)


# A PowerShell call that writes a project config file, its text holding `\"` before the write. The
# PowerShell reading finds the write, and the bash reading takes `\"` as an escaped quote and hides
# it. main() must name the config file, as it does for an Edit above.
def case_main_powershell_config_report():
    repo = make_repo("main_powershell_config_report")
    write(os.path.join(repo, "src", "app.py"), "print('hello')\n")
    commit_all(repo)
    command = 'echo "C:\\" ; Set-Content .claude/settings.json x ; echo \\"D"'
    call = {"type": "tool_use", "name": "PowerShell", "input": {"command": command}}
    records = [
        human_record("tune the project settings", T0),
        assistant_record(tool_use=call),
        assistant_record(text="done"),
    ]
    path = write_transcript(repo, records)
    result = _run_main({"transcript_path": path, "cwd": repo})
    check("main_powershell_config_report: exit 0", result.returncode == 0, result.returncode)
    try:
        message = json.loads(result.stdout.strip()).get("systemMessage", "")
    except Exception:
        message = ""
    check("main_powershell_config_report: names the config file",
          "Config files changed this turn" in message and "settings.json" in message, result.stdout)


# The same shape writing a file that is not project config: no config line. A reading that calls
# every PowerShell write a config write fails here.
def case_main_powershell_unrelated_write_names_no_config():
    repo = make_repo("main_powershell_unrelated_write")
    write(os.path.join(repo, "src", "app.py"), "print('hello')\n")
    commit_all(repo)
    command = 'echo "C:\\" ; Set-Content notes.txt x ; echo \\"D"'
    call = {"type": "tool_use", "name": "PowerShell", "input": {"command": command}}
    records = [
        human_record("note the result", T0),
        assistant_record(tool_use=call),
        assistant_record(text="done"),
    ]
    path = write_transcript(repo, records)
    result = _run_main({"transcript_path": path, "cwd": repo})
    check("main_powershell_unrelated_write: exit 0", result.returncode == 0, result.returncode)
    check("main_powershell_unrelated_write: no config line",
          "Config files changed" not in result.stdout, result.stdout)


def case_main_missing_transcript():
    repo = make_repo("main_missing_transcript")
    result = _run_main({"transcript_path": os.path.join(repo, "nope.jsonl"), "cwd": repo})
    check("main_missing_transcript: exit 0", result.returncode == 0, result.returncode)
    try:
        payload = json.loads(result.stdout.strip())
    except Exception:
        payload = None
    message = (payload or {}).get("systemMessage", "")
    check("main_missing_transcript: prints an UNKNOWN systemMessage", message.startswith(dw.UNKNOWN_PREFIX), result.stdout)


def case_main_stop_hook_active_stays_quiet():
    result = _run_main({"transcript_path": "/does/not/matter", "cwd": ".", "stop_hook_active": True})
    check("main_stop_hook_active: exit 0", result.returncode == 0, result.returncode)
    check("main_stop_hook_active: nothing printed", result.stdout.strip() == "", result.stdout)
    # KNOWN-BAD PAIR: the same payload without the flag must not be silent.
    paired = _run_main({"transcript_path": "/does/not/matter", "cwd": "."})
    check("main_stop_hook_active: known-bad pair prints UNKNOWN", _says_unknown(paired), paired.stdout)


# --------------------------------------------------------------------------- case 12
# The stored credentials (decisions/reply-judge-samples-never-refuses.md): the key file `state/hook-api-key` and the
# token file `state/hook-token`, both under `${CLAUDE_CONFIG_DIR:-~/.claude}`. Every case uses a fake key or token and a
# scratch CLAUDE_CONFIG_DIR, so no case reads a real secret or this machine's own config. No case prints a secret value.

FAKE_TOKEN = "tok-test-123"
PARENT_TOKEN = "tok-parent-456"
TOKEN_KEY = "CLAUDE_CODE_OAUTH_TOKEN"
FAKE_KEY = "fk-test-01"  # a fake API key: under 12 characters, not shaped like a real `sk-ant-` key
FAKE_KEY2 = "fk-test-02"  # a second fake key, for a key list
FAKE_KEY3 = "fk-test-03"  # a third fake key, for a key list
PARENT_KEY = "fk-par-02"  # the parent process's own key: the child must never get it
KEY_KEY = "ANTHROPIC_API_KEY"
HOOK_KEY_ENV = "HOOK_API_KEY"
ALLOW = {"verdict": "ALLOW"}


@contextlib.contextmanager
def scratch_config(name, parent_token=None, parent_api_key=None, hook_key_env=None):
    """Point CLAUDE_CONFIG_DIR at a scratch dir, and set or clear this process's own CLAUDE_CODE_OAUTH_TOKEN,
    ANTHROPIC_API_KEY and HOOK_API_KEY, for one case. Each one is cleared unless the case names a value.
    All are restored afterwards."""
    cfg = os.path.join(ROOT, "config-" + name)
    os.makedirs(cfg, exist_ok=True)
    values = {"CLAUDE_CONFIG_DIR": cfg, TOKEN_KEY: parent_token, KEY_KEY: parent_api_key, HOOK_KEY_ENV: hook_key_env}
    prior = {k: os.environ.get(k) for k in values}
    for k, v in values.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v
    try:
        yield cfg
    finally:
        for k in values:
            if prior[k] is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = prior[k]


def _token_file(cfg, text):
    write(os.path.join(cfg, "state", "hook-token"), text)


def _key_file(cfg, text):
    write(os.path.join(cfg, "state", "hook-api-key"), text)


def _creds_file(cfg):
    write(os.path.join(cfg, dw.CREDENTIALS_FILENAME), '{"fake": "login-credential"}')


def _run_invoke(captured, returncode=0, stderr="", raises=None, stdout=None):
    """invoke_model with a fake subprocess.run that records the child's argv and env, and whether the child's
    config dir holds a copied credentials file (captured["creds"]) while the child runs. `stdout` is the child's
    stdout; None gives an ALLOW envelope."""
    def fake_run(argv, **kwargs):
        captured["argv"] = argv
        captured["env"] = kwargs.get("env") or {}
        cfg_dir = captured["env"].get("CLAUDE_CONFIG_DIR")
        captured["creds"] = bool(cfg_dir) and os.path.isfile(os.path.join(cfg_dir, dw.CREDENTIALS_FILENAME))
        if raises is not None:
            raise raises
        # The real subprocess.run refuses an env value that holds a NUL character.
        for k, v in captured["env"].items():
            if "\x00" in k or "\x00" in v:
                raise ValueError("embedded null character")
        out = json.dumps({"result": json.dumps(ALLOW)}) if stdout is None else stdout
        return _FakeCompletedProcess(returncode, out, stderr)
    return _capture_invoke(fake_run)


def _presence(env, name=TOKEN_KEY):
    return "present" if name in env else "absent"


def _key_file_reads(name, setup, **kwargs):
    """Run one call with `setup` writing the stored keys, and count the reads of `state/hook-api-key` it makes.
    Return (verdict, error, reads)."""
    reads = []
    real = dw._stored_secret

    def counting(filename, label):
        reads.append(filename)
        return real(filename, label)

    with scratch_config(name, **kwargs) as cfg:
        setup(cfg)
        with mock.patch.object(dw, "_stored_secret", counting):
            verdict, error = _run_invoke({})
    return verdict, error, reads.count("hook-api-key")


# T1. Each stored credential reaches the child's env as the variable the child reads, one row per source. The token
# row is the token route. A key row gives the child its key and no OAuth token: the child gets exactly one auth variable.
def case_token_t1_file_reaches_child_env():
    rows = (
        # Catches: the token file stops reaching the child as CLAUDE_CODE_OAUTH_TOKEN.
        ("token file", lambda cfg: _token_file(cfg, FAKE_TOKEN + "\n"), {}, {TOKEN_KEY: FAKE_TOKEN}, ()),
        # Catches: a stored key is not read, or not given to the child as ANTHROPIC_API_KEY.
        ("key file", lambda cfg: _key_file(cfg, FAKE_KEY + "\n"), {}, {KEY_KEY: FAKE_KEY}, (TOKEN_KEY,)),
        # Catches: HOOK_API_KEY in the environment (the cloud route) is not read, or not given to the child.
        ("key env", lambda cfg: None, {"hook_key_env": FAKE_KEY}, {KEY_KEY: FAKE_KEY}, (TOKEN_KEY,)),
        # Catches: a comma-separated HOOK_API_KEY is not split, so the child gets the whole list as its one key.
        ("key env comma list", lambda cfg: None, {"hook_key_env": FAKE_KEY + "," + FAKE_KEY2}, {KEY_KEY: FAKE_KEY}, (TOKEN_KEY,)),
        # Catches: a newline-separated HOOK_API_KEY is not split, so the child gets the whole list as its one key.
        ("key env newline list", lambda cfg: None, {"hook_key_env": FAKE_KEY + "\n" + FAKE_KEY2}, {KEY_KEY: FAKE_KEY}, (TOKEN_KEY,)),
        # Catches: spaces around the keys of an env list reach the child's key.
        ("key env spaces", lambda cfg: None, {"hook_key_env": " " + FAKE_KEY + " , " + FAKE_KEY2 + " "}, {KEY_KEY: FAKE_KEY}, (TOKEN_KEY,)),
        # Catches: a key file's blank lines and surrounding spaces stay in the child's key.
        ("key file blanks and spaces", lambda cfg: _key_file(cfg, "  " + FAKE_KEY + " \n\n" + FAKE_KEY2 + "\n"), {},
         {KEY_KEY: FAKE_KEY}, (TOKEN_KEY,)),
    )
    for label, setup, kwargs, present, absent in rows:
        captured = {}
        with scratch_config("t1-" + label.replace(" ", "-"), **kwargs) as cfg:
            setup(cfg)
            verdict, error = _run_invoke(captured)
        env = captured.get("env") or {}
        check("token_t1(%s): call returns ALLOW" % label, verdict == ALLOW and error is None, error)
        for name, value in present.items():
            check("token_t1(%s): child env %s is the stored value" % (label, name), env.get(name) == value,
                  "%s is %s" % (name, _presence(env, name)))
        for name in absent:
            check("token_t1(%s): child env has no %s" % (label, name), name not in env,
                  "%s is %s" % (name, _presence(env, name)))

    # The key file is read once for a call whose first key works: the call reads it to choose the key, and the child start takes
    # that key with no second read. A key from the environment is read from the environment, so the file is not read at all.
    rows = (
        ("key file", lambda cfg: _key_file(cfg, FAKE_KEY + "\n"), {}, 1),
        ("key file two lines", lambda cfg: _key_file(cfg, FAKE_KEY + "\n" + FAKE_KEY2 + "\n"), {}, 1),
        ("key env", lambda cfg: None, {"hook_key_env": FAKE_KEY}, 0),
        ("key env comma list", lambda cfg: None, {"hook_key_env": FAKE_KEY + "," + FAKE_KEY2}, 0),
    )
    for label, setup, kwargs, want in rows:
        verdict, error, reads = _key_file_reads("reads-" + label.replace(" ", "-"), setup, **kwargs)
        check("token_t1(%s, reads): the call returns ALLOW" % label, verdict == ALLOW and error is None, error)
        check("token_t1(%s, reads): key file reads match the source of the key" % label, reads == want,
              "hook-api-key read %d time(s), want %d" % (reads, want))


# T3. The parent's own auth variables are never passed through: a stored file is the only source. The allowlist
# stays closed. The key-plus-token row is the precedence rule: the key wins, the child gets no OAuth token, and no
# credentials file is copied in.
def case_token_t3_parent_env_not_passed_through():
    captured = {}
    with scratch_config("t3-file", parent_token=PARENT_TOKEN) as cfg:
        _token_file(cfg, FAKE_TOKEN + "\n")
        _run_invoke(captured)
    env = captured.get("env") or {}
    check("token_t3: with a file, child token is the file's, not the parent's",
          env.get(TOKEN_KEY) == FAKE_TOKEN, "token is " + _presence(env))

    captured = {}
    with scratch_config("t3-nofile", parent_token=PARENT_TOKEN):
        _run_invoke(captured)
    env = captured.get("env") or {}
    check("token_t3: with no file, parent token is not passed through", TOKEN_KEY not in env,
          "token is " + _presence(env))

    # Control: the parent's ANTHROPIC_API_KEY, with nothing stored, never reaches the child.
    captured = {}
    with scratch_config("t3-parent-key", parent_api_key=PARENT_KEY):
        _run_invoke(captured)
    env = captured.get("env") or {}
    check("token_t3(parent key): the parent's ANTHROPIC_API_KEY is not passed to the child",
          KEY_KEY not in env and PARENT_KEY not in env.values(), "ANTHROPIC_API_KEY is " + _presence(env, KEY_KEY))

    # Control: with keys stored and the first key limited, the parent's ANTHROPIC_API_KEY reaches no child start, the one
    # after the limit error included.
    with scratch_config("t3-parent-keys", parent_api_key=PARENT_KEY, hook_key_env=FAKE_KEY + "," + FAKE_KEY2):
        _verdict, _error, attempts = _run_attempts([LIMIT_REPLY, ANSWER])
    check("token_t3(parent key, keys stored): no child start is given the parent's key",
          bool(attempts) and all(PARENT_KEY not in (a["key"], a["token"]) for a in attempts),
          "%d child start(s) with a parent-key value" % sum(PARENT_KEY in (a["key"], a["token"]) for a in attempts))

    # Key plus token: the stored key is the child's auth, the stored token is not passed, and no credentials file is copied.
    captured = {}
    with scratch_config("t3-key-token") as cfg:
        _key_file(cfg, FAKE_KEY + "\n")
        _token_file(cfg, FAKE_TOKEN + "\n")
        _creds_file(cfg)
        _run_invoke(captured)
    env = captured.get("env") or {}
    check("token_t3(key plus token): child ANTHROPIC_API_KEY is the stored key", env.get(KEY_KEY) == FAKE_KEY,
          "ANTHROPIC_API_KEY is " + _presence(env, KEY_KEY))
    check("token_t3(key plus token): child has no OAuth token", TOKEN_KEY not in env,
          "token is " + _presence(env))
    check("token_t3(key plus token): no credentials file is copied into the child config dir",
          captured.get("creds") is False, "credentials file was copied into the child config dir")


# T4. No usable token file means no token key in the child env, and the call still returns
# ALLOW on the old path. Each row is one input: no file, and each file that holds no token.
def case_token_t4_no_usable_token_file_is_no_token():
    cases = (
        # Catches: no token file at all adds a token key to the child env.
        ("no file", lambda cfg: None),
        # Catches: an empty token file adds a token key.
        ("empty", lambda cfg: _token_file(cfg, "")),
        # Catches: a whitespace-only token file with LF adds a token key.
        ("whitespace LF", lambda cfg: _token_file_bytes(cfg, b"  \n")),
        # Catches: a whitespace-only token file with CRLF (PowerShell line ending) adds a token key.
        ("whitespace CRLF", lambda cfg: _token_file_bytes(cfg, b"  \r\n")),
        # Catches: a UTF-16 file that holds only a BOM adds a token key.
        ("UTF-16 BOM only", lambda cfg: _token_file_bytes(cfg, b"\xff\xfe")),
        # Catches: a token path that is a directory adds a token key, or crashes the call.
        ("unreadable, a directory", lambda cfg: os.makedirs(os.path.join(cfg, "state", "hook-token"),
                                                             exist_ok=True)),
    )
    for label, setup in cases:
        captured = {}
        with scratch_config("t4-" + label.replace(" ", "-").replace(",", "")) as cfg:
            setup(cfg)
            verdict, error = _run_invoke(captured)
        env = captured.get("env") or {}
        check("token_t4(%s): no token key in child env" % label, TOKEN_KEY not in env,
              "token is " + _presence(env))
        check("token_t4(%s): call still returns ALLOW" % label, verdict == ALLOW and error is None, error)


# T5. A model failure never puts a stored secret in the error string. The fake child echoes the secret it was given on
# stderr, as a failing CLI can, and a start that fails names it. One row per secret and failure path. The token rows
# are the token route. A key row also checks the scrub's marker, [key], which replaces the key in the error text.
def case_token_t5_failure_error_omits_token():
    # Each row: folder, label, how the secret is stored (None: it comes from the key list), the secret, the child's
    # reply, the marker the error must carry (None: no marker), the key list (None: no list), and the text that must
    # not reach the error (the secret, or its first four characters where the error is cut).
    rows = (
        # Catches: a nonzero exit puts the stored token into the error string.
        ("t5", "token_t5", _token_file, FAKE_TOKEN,
         {"returncode": 1, "stderr": "auth failed for " + FAKE_TOKEN}, None, None, None, FAKE_TOKEN),
        # Catches: a failure to start puts the stored token into the error string.
        ("t5-spawn", "token_t5(spawn)", _token_file, FAKE_TOKEN,
         {}, OSError("could not start with " + FAKE_TOKEN), None, None, FAKE_TOKEN),
        # Catches: a nonzero exit puts the stored key into the error text, unscrubbed.
        ("t5-key", "key_t5", _key_file, FAKE_KEY,
         {"returncode": 1, "stderr": "auth failed for " + FAKE_KEY}, None, "[key]", None, FAKE_KEY),
        # Catches: a failure to start puts the stored key into the error text, unscrubbed.
        ("t5-key-spawn", "key_t5(spawn)", _key_file, FAKE_KEY,
         {}, OSError("could not start with " + FAKE_KEY), "[key]", None, FAKE_KEY),
        # Catches: a nonzero exit echoes the second key of a list, which the scrub does not cover. The first key is the
        # one tried, so the second key shows only in the child's reply.
        ("t5-list", "key_t5(list)", None, FAKE_KEY2,
         {"returncode": 1, "stderr": "auth failed for " + FAKE_KEY2}, None, "[key]",
         FAKE_KEY + "," + FAKE_KEY2, FAKE_KEY2),
        # Catches: a failure to start echoes the second key of a list, unscrubbed.
        ("t5-list-spawn", "key_t5(list, spawn)", None, FAKE_KEY2,
         {}, OSError("could not start with " + FAKE_KEY2), "[key]", FAKE_KEY + "," + FAKE_KEY2, FAKE_KEY2),
        # Catches: the error text cut to 200 characters before the scrub, so a key that straddles the cut leaks its
        # first four characters. The one-key row is the green control: its key is scrubbed before the cut.
        ("t5-key-straddle", "key_t5(straddle)", _key_file, FAKE_KEY,
         {"returncode": 1, "stderr": "x" * 196 + FAKE_KEY}, None, None, None, "fk-t"),
        ("t5-list-straddle", "key_t5(list, straddle)", None, FAKE_KEY2,
         {"returncode": 1, "stderr": "x" * 196 + FAKE_KEY2}, None, None, FAKE_KEY + "," + FAKE_KEY2, "fk-t"),
        # Catches: a rejected key's reason (the stdout JSON's result) reaches the error text with the key unscrubbed. The
        # reason must show, with the key as the [key] marker; the leak check alone would pass on a reason that is not shown.
        ("t5-key-json", "key_t5(json reason)", _key_file, FAKE_KEY,
         {"returncode": 1, "stderr": "", "stdout": _json_failure(400, "API Error: 400 key " + FAKE_KEY + " is not scoped to a workspace")},
         None, "[key]", None, FAKE_KEY),
        # Catches: the same reason echoing the second key of a list, which the scrub covers, unscrubbed.
        ("t5-key-json-list", "key_t5(json reason, list)", None, FAKE_KEY2,
         {"returncode": 1, "stderr": "", "stdout": _json_failure(400, "API Error: 400 key " + FAKE_KEY2 + " is not scoped to a workspace")},
         None, "[key]", FAKE_KEY + "," + FAKE_KEY2, FAKE_KEY2),
        # Catches: the reason cut to 200 characters before the scrub, so a key that straddles the cut leaks its first four
        # characters. The reason is 196 characters before the key.
        ("t5-key-json-straddle", "key_t5(json straddle)", _key_file, FAKE_KEY,
         {"returncode": 1, "stderr": "", "stdout": _json_failure(400, "x" * 196 + FAKE_KEY)}, None, None, None, "fk-t"),
    )
    for folder, label, store, secret, kwargs, raises, marker, key_list, leak in rows:
        captured = {}
        with scratch_config(folder, hook_key_env=key_list) as cfg:
            if store is not None:
                store(cfg, secret + "\n")
            verdict, error = _run_invoke(captured, raises=raises, **kwargs)
        check("%s: failure is an error, not a verdict" % label, verdict is None and bool(error),
              "verdict=%s" % (verdict,))
        if marker is not None:
            check("%s: error text carries the %s marker" % (label, marker), marker in (error or ""),
                  "no %s marker in the error text" % marker)
        check("%s: error string omits %s" % (label, leak), leak not in (error or ""),
              "found in error string")

    # The CLI's own failure text: exit 1 with empty stderr, the cause in stdout's envelope. The reason names that result
    # text with the token replaced, and the token value never appears in it.
    with scratch_config("t5-envelope") as cfg:
        _token_file(cfg, FAKE_TOKEN + "\n")
        verdict, error = _run_invoke({}, returncode=1, stdout=_cli_envelope("API Error: key %s is not scoped" % FAKE_TOKEN))
    check("token_t5(envelope): the reason names the result text with the token replaced", "[token]" in (error or ""), error)
    check("token_t5(envelope): error string omits the token", FAKE_TOKEN not in (error or ""),
          "token found in error string")


# T5, prose. A reply with no JSON gives the code-written REPLY_UNREADABLE_ERROR as its whole error. The token sits at character
# 110 of the reply, and none of the reply reaches the error, so no part of the token can leak through it.
def case_token_t5_prose_reply_error_is_the_constant():
    reply = "x" * 110 + FAKE_TOKEN + " prose with no verdict object"
    with scratch_config("t5-prose") as cfg:
        _token_file(cfg, FAKE_TOKEN + "\n")
        verdict, error = _invoke_with(_envelope(reply))
    check("token_t5(prose): no-JSON reply gives no verdict", verdict is None and bool(error), "verdict=%s" % (verdict,))
    check("token_t5(prose): error is the code-written unreadable-reply constant", error == dw.REPLY_UNREADABLE_ERROR,
          "error is not the constant: %r" % (error,))
    check("token_t5(prose): error omits the token", FAKE_TOKEN not in (error or ""), "token found in error string")
    check("token_t5(prose): error omits the token's first 8 characters", FAKE_TOKEN[:8] not in (error or ""),
          "part of the token found in error string")


# Token file encodings, as Windows PowerShell 5.1 writes them. The reader must return the bare
# token whatever the BOM, line ending or NUL characters. The file's bytes are written as given.
def _token_file_bytes(cfg, data):
    path = os.path.join(cfg, "state", "hook-token")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def case_token_encodings_read_as_the_bare_token():
    cases = (
        # Catches: a UTF-8 BOM (Set-Content -Encoding utf8) stays in the token.
        ("utf8 BOM", b"\xef\xbb\xbf" + FAKE_TOKEN.encode("ascii") + b"\n"),
        # Catches: a UTF-16 LE BOM file (Out-File) is not read as the bare token.
        ("utf16 LE BOM", b"\xff\xfe" + (FAKE_TOKEN + "\r\n").encode("utf-16-le")),
        # Catches: a CRLF line ending stays in the token.
        ("utf8 CRLF", FAKE_TOKEN.encode("ascii") + b"\r\n"),
        # Catches: a UTF-16 LE file with no BOM keeps its NUL characters, and the call fails on them.
        ("utf16 LE no BOM", (FAKE_TOKEN + "\r\n").encode("utf-16-le")),
        # Catches: a trailing NUL reaches the child env, and the call fails with embedded null character.
        ("utf8 trailing NUL", FAKE_TOKEN.encode("ascii") + b"\n\x00"),
    )
    for label, data in cases:
        captured = {}
        with scratch_config("enc-" + label.replace(" ", "-")) as cfg:
            _token_file_bytes(cfg, data)
            verdict, error = _run_invoke(captured)
        env = captured.get("env") or {}
        check("token_encodings(%s): call returns ALLOW, no embedded-null error" % label,
              verdict == ALLOW and error is None, error)
        check("token_encodings(%s): child token is the bare token" % label,
              env.get(TOKEN_KEY) == FAKE_TOKEN, "token is " + _presence(env))


# T10. A token file that exists but cannot be decoded: FF FE BOM plus an odd byte count.
# invoke_model must return an error that says the token file could not be read, the error
# must hold no file bytes, and no subprocess may start (no silent fall back to the expired
# credentials copy). The reader must fail closed on a decode error.
def case_token_t10_undecodable_file_is_an_error():
    calls = []

    def fake_run(argv, **kwargs):
        calls.append(argv)
        return _FakeCompletedProcess(0, json.dumps({"result": json.dumps(ALLOW)}), "")

    undecodable = b"\xff\xfe" + FAKE_TOKEN.encode("utf-16-le") + b"\x41"
    with scratch_config("t10") as cfg:
        _token_file_bytes(cfg, undecodable)
        verdict, error = _capture_invoke(fake_run)
    text = error or ""
    check("token_t10: no verdict for an undecodable token file", verdict is None, verdict)
    check("token_t10: error says the token file could not be read",
          "token file" in text.lower() and "could not be read" in text.lower(), text)
    check("token_t10: error holds no file bytes",
          not any(s in text for s in (FAKE_TOKEN, "\\xff", "\\xfe", "\\x41")), text)
    check("token_t10: no subprocess started", calls == [], "%d call(s)" % len(calls))


# --------------------------------------------------------------------------- the key list
# The fake `claude` at the subprocess boundary, for the cases of several stored keys. Each child start is one attempt,
# answered in order from `script`: a (returncode, stdout, stderr) reply, or an exception to raise. A start past the end
# of `script` gets a login failure. Each attempt records the auth variables its child was given, and whether its config
# dir holds a copied login credential.
ANSWER = (0, json.dumps({"result": json.dumps(ALLOW)}), "")
LOGIN_FAILURE = (1, "", "Not logged in, please run /login")
LIMIT_REPLY = (1, "", "Error: credit balance is too low to make this request")


# A rejected key, as the messaging lane measured it (relayed 12:10 CST Dec 17, 2026; this suite does not re-run it): exit 1 with
# empty stderr, and the reason in the stdout JSON envelope. The envelope holds the four fields the lane measured.
def _json_failure(api_error_status, text):
    return json.dumps({"is_error": True, "terminal_reason": "api_error", "api_error_status": api_error_status, "result": text})


MEASURED_400 = ("API Error: 400 This API key is not scoped to a workspace, so this request must include the "
                "anthropic-workspace-id header with the ID of the workspace to use. Add the header, or use an API key "
                "that is scoped to a workspace.")
# A 400 that does not name the key: the same envelope, with a bad request body as its reason.
BAD_BODY_400 = "API Error: 400 messages: field required"


def _run_attempts(script, timeout=None, burns=()):
    """Return (verdict, error, attempts) for one invoke_model call. `attempts` holds one dict per child start: its
    ANTHROPIC_API_KEY and CLAUDE_CODE_OAUTH_TOKEN (None when absent), `creds`, whether a credentials file is in its
    config dir, and `timeout`, the timeout the start was given. `timeout` is the call's budget (None: invoke_model's
    own). `burns` gives the seconds each start takes on a synthetic clock (cost_probe.FakeClock stands in for
    decision_watch's `time`), so a later start's budget is read with no sleep."""
    attempts = []
    replies = list(script)
    burns = list(burns)
    clock = cost_probe.FakeClock()

    def fake_run(argv, **kwargs):
        env = kwargs.get("env") or {}
        cfg_dir = env.get("CLAUDE_CONFIG_DIR", "")
        attempts.append({"key": env.get(KEY_KEY), "token": env.get(TOKEN_KEY),
                         "creds": os.path.isfile(os.path.join(cfg_dir, dw.CREDENTIALS_FILENAME)),
                         "timeout": kwargs.get("timeout")})
        clock.now += (burns.pop(0) if burns else 0)
        reply = replies.pop(0) if replies else LOGIN_FAILURE
        if isinstance(reply, BaseException):
            raise reply
        return _FakeCompletedProcess(*reply)

    budget = {} if timeout is None else {"timeout": timeout}
    with mock.patch.object(dw, "time", clock):
        verdict, error = _capture_invoke(fake_run, **budget)
    return verdict, error, attempts


# Several stored keys: the call tries them in order, and moves to the next key only when the child fails with a login,
# billing or limit error (decisions/reply-judge-samples-never-refuses.md). Each row stores the keys one way and gives the
# child a script of replies: the first key's reply is a limit error, so the second key must answer. Each key is tried
# at most once per call. Unmeasured: the texts a provider really sends for a limit error.
def case_hook_key_falls_through_on_a_limit_error():
    rows = (
        # Catches: a comma-separated HOOK_API_KEY is not split into keys, so the first limit error is never followed by the second key.
        ("key env comma list", lambda cfg: None, {"hook_key_env": FAKE_KEY + "," + FAKE_KEY2},
         [LIMIT_REPLY, ANSWER], [FAKE_KEY, FAKE_KEY2]),
        # Catches: a newline-separated HOOK_API_KEY is not split into keys, so the first limit error is never followed by the second key.
        ("key env newline list", lambda cfg: None, {"hook_key_env": FAKE_KEY + "\n" + FAKE_KEY2},
         [LIMIT_REPLY, ANSWER], [FAKE_KEY, FAKE_KEY2]),
        # Catches: a key file with two keys, one per line, does not fall through to its second key on a limit error.
        ("key file two lines", lambda cfg: _key_file(cfg, FAKE_KEY + "\n" + FAKE_KEY2 + "\n"), {},
         [LIMIT_REPLY, ANSWER], [FAKE_KEY, FAKE_KEY2]),
        # Catches: the walk stops after the second key, so a third key is never tried, or a key is tried twice.
        ("key env three keys two limited", lambda cfg: None, {"hook_key_env": ",".join((FAKE_KEY, FAKE_KEY2, FAKE_KEY3))},
         [LIMIT_REPLY, LIMIT_REPLY, ANSWER], [FAKE_KEY, FAKE_KEY2, FAKE_KEY3]),
        # Catches: the measured 400 in stdout JSON, with empty stderr, is not a failover, so the second key is never tried.
        ("key env 400 in stdout JSON", lambda cfg: None, {"hook_key_env": FAKE_KEY + "," + FAKE_KEY2},
         [(1, _json_failure(400, MEASURED_400), ""), ANSWER], [FAKE_KEY, FAKE_KEY2]),
        # Catches: a 400 whose result names an API key is not a failover. No phrase of the list is in this text, so only the
        # status-and-key-name rule can move the call.
        ("key env 400 names an api key", lambda cfg: None, {"hook_key_env": FAKE_KEY + "," + FAKE_KEY2},
         [(1, _json_failure(400, "API Error: 400 The API key was rejected for this request"), ""), ANSWER], [FAKE_KEY, FAKE_KEY2]),
        # Catches: the phrase "not scoped to a workspace" is not on the list, so a child that prints it on stderr is not failed over.
        ("key env phrase on stderr", lambda cfg: None, {"hook_key_env": FAKE_KEY + "," + FAKE_KEY2},
         [(1, "", "Error: not scoped to a workspace"), ANSWER], [FAKE_KEY, FAKE_KEY2]),
    )
    for label, setup, kwargs, script, keys in rows:
        with scratch_config("fall-" + label.replace(" ", "-").replace(",", ""), **kwargs) as cfg:
            setup(cfg)
            verdict, error, attempts = _run_attempts(script)
        starts = [a["key"] for a in attempts]
        check("key_fall_through(%s): a later key answers, the call returns ALLOW" % label,
              verdict == ALLOW and error is None, "verdict=%s error=%s" % (verdict, error))
        check("key_fall_through(%s): child starts use the stored keys in order, each once" % label,
              starts == keys, "%d child start(s)" % len(attempts))
        check("key_fall_through(%s): each child gets its key and no OAuth token" % label,
              all(a["token"] is None for a in attempts), "a child got an OAuth token")

    # One budget for the whole call (_run_model): the first start burns 30 s of a 100 s timeout, and the second start gets the
    # 70 s left. Catches: a later start gets the whole timeout again, so a call can run past its one budget.
    with scratch_config("fall-budget", hook_key_env=FAKE_KEY + "," + FAKE_KEY2):
        verdict, error, attempts = _run_attempts([LIMIT_REPLY, ANSWER], timeout=100, burns=[30])
    check("key_fall_through(budget): the second key answers, in two starts, keys in order",
          verdict == ALLOW and error is None and [a["key"] for a in attempts] == [FAKE_KEY, FAKE_KEY2],
          "verdict=%s starts=%d" % (verdict, len(attempts)))
    check("key_fall_through(budget): the first start gets the whole 100 s",
          len(attempts) > 0 and attempts[0]["timeout"] == 100, "first start timeout: %r" % (attempts[:1],))
    check("key_fall_through(budget): the second start gets the 70 s left, not 100 s",
          len(attempts) == 2 and attempts[1]["timeout"] == 70, "second start timeout: %r" % (attempts[1:],))


# A failure that is not a login, billing or limit error ends the call on its first child start: a timeout, an answer of
# the wrong shape, or a crash is not retried with the next key. This is the one-key behaviour too, so it is green on the
# one-key base; a call that retries any failure makes a second start and fails.
# A crash whose stack line and request id hold digit runs: `cli.js:1403:7` holds 403 inside a longer run, and `req_011CV401abc`
# holds 401 inside an identifier. Neither is a code, so the crash is not the key's fault and is not retried.
STACK_CRASH = "TypeError: x is not a function\n    at run (cli.js:1403:7)\nrequest_id: req_011CV401abc"


def case_hook_key_other_failures_are_not_retried():
    rows = (
        ("timeout", [subprocess.TimeoutExpired("claude", 1)]),
        ("bad answer shape", [(0, json.dumps({"result": "no verdict here"}), "")]),
        ("crash", [(1, "", "segmentation fault")]),
        ("crash with digit runs in a stack line and a request id", [(1, "", STACK_CRASH)]),
        # Catches: a 400 that does not name the key moves the call on, so a bad request body spends the next key.
        ("400 that does not name the key", [(1, _json_failure(400, BAD_BODY_400), "")]),
        # Catches: the 400 status is not part of the rule, so a 500 whose result names an API key moves the call on.
        ("500 that names an api key", [(1, _json_failure(500, "API Error: 500 The API key was rejected for this request"), "")]),
    )
    # Scope first: the crash text holds the two digit runs and no word phrase, so only a digit run could move the call.
    check("key_other_failure(digit runs): the crash text holds 403 and 401 inside longer runs",
          "403" in STACK_CRASH and "401" in STACK_CRASH, STACK_CRASH)
    check("key_other_failure(digit runs): the crash text holds no word phrase",
          not any(p in STACK_CRASH.lower() for p in dw.FAILOVER_PHRASES if not p.isdigit()), STACK_CRASH)
    # Scope first, for the 400 body: its text names no key and holds no word phrase of the list, and its JSON holds no code
    # of the list, so only the 400 status could move the call.
    bad_json = _json_failure(400, BAD_BODY_400)
    check("key_other_failure(400 body): the text names no key and holds no word phrase of the list",
          "api key" not in BAD_BODY_400.lower()
          and not any(p in BAD_BODY_400.lower() for p in dw.FAILOVER_PHRASES if not p.isdigit()), BAD_BODY_400)
    check("key_other_failure(400 body): its JSON holds no 401, 403 or 429",
          not any(code in bad_json for code in ("401", "403", "429")), bad_json)
    for label, first in rows:
        with scratch_config("other-" + label.replace(" ", "-"), hook_key_env=FAKE_KEY + "," + FAKE_KEY2):
            verdict, error, attempts = _run_attempts(first + [ANSWER])
        check("key_other_failure(%s): the call returns an error, not a verdict" % label,
              verdict is None and bool(error), "verdict=%s error=%s" % (verdict, error))
        check("key_other_failure(%s): one child start, the next key is not tried" % label,
              len(attempts) == 1, "%d child start(s)" % len(attempts))


# The login, billing and limit phrases: a child's error text that holds one of them moves the call to the next key. The list is
# the product's own (dw.FAILOVER_PHRASES), so each phrase has its own row. The texts a provider really sends are unmeasured;
# these rows pin the phrases, not the provider's wording.


# Controls: a whole-token code next to punctuation, and the words of a rate limit, are limit errors, so the call moves on. A reader
# that splits the text on spaces alone would miss `(429)` and `status=401,`.
LIMIT_CONTROL_TEXTS = ("API Error (429): please retry", "status=401, not authorized", "Error: rate limit reached")


def case_hook_key_limit_phrases_fall_through():
    for phrase in dw.FAILOVER_PHRASES:
        with scratch_config("phrase-" + phrase.replace(" ", "-"), hook_key_env=FAKE_KEY + "," + FAKE_KEY2):
            verdict, error, attempts = _run_attempts([(1, "", "Error: " + phrase + " for this key"), ANSWER])
        starts = [a["key"] for a in attempts]
        check("key_phrase(%s): the call answers from the next key" % phrase,
              verdict == ALLOW and error is None and starts == [FAKE_KEY, FAKE_KEY2],
              "verdict=%s starts=%d" % (verdict, len(attempts)))
    for i, text in enumerate(LIMIT_CONTROL_TEXTS):
        with scratch_config("phrase-control-%d" % i, hook_key_env=FAKE_KEY + "," + FAKE_KEY2):
            verdict, error, attempts = _run_attempts([(1, "", text), ANSWER])
        starts = [a["key"] for a in attempts]
        check("key_phrase(control %r): a limit error with a whole-token code or rate limit moves the call on" % text,
              verdict == ALLOW and error is None and starts == [FAKE_KEY, FAKE_KEY2],
              "verdict=%s starts=%d" % (verdict, len(attempts)))


# Every stored key fails with a limit error: the call goes on to the stored token, then to the copied login, as a one-key
# call does after its key. Each key is tried once before the fallback, and the fallback start gets only its own auth.
def case_hook_key_all_fail_goes_on_to_the_fallback():
    rows = (
        # Catches: a call whose keys all fail stops there, and the stored token is never tried.
        ("token file", lambda cfg: _token_file(cfg, FAKE_TOKEN + "\n"), {"key": None, "token": FAKE_TOKEN}),
        # Catches: a call whose keys all fail stops there, and the copied login is never tried.
        ("login copy", lambda cfg: _creds_file(cfg), {"key": None, "token": None, "creds": True}),
    )
    for label, setup, want_last in rows:
        with scratch_config("fallback-" + label.replace(" ", "-"), hook_key_env=FAKE_KEY + "," + FAKE_KEY2) as cfg:
            setup(cfg)
            verdict, error, attempts = _run_attempts([LIMIT_REPLY, LIMIT_REPLY, ANSWER])
        check("all_keys_fail(%s): the call answers from the fallback, so it returns ALLOW" % label,
              verdict == ALLOW and error is None, "verdict=%s error=%s" % (verdict, error))
        check("all_keys_fail(%s): the two keys are tried in order, each once, before the fallback" % label,
              [a["key"] for a in attempts[:2]] == [FAKE_KEY, FAKE_KEY2] and len(attempts) == 3,
              "%d child start(s)" % len(attempts))
        check("all_keys_fail(%s): the fallback start gets only its own auth" % label,
              all(attempts[-1].get(name) == value for name, value in want_last.items()),
              "fallback start: key=%s token=%s" % (attempts[-1]["key"] is not None, attempts[-1]["token"] is not None))


# A rejected key with no next key: the call goes on to the stored token, as a limit failure does after its last key
# (case_hook_key_all_fail_goes_on_to_the_fallback). That case stores two keys, so the one-key call has its own case here.
def case_hook_key_rejected_400_reaches_the_token():
    with scratch_config("rej-400-token", hook_key_env=FAKE_KEY) as cfg:
        _token_file(cfg, FAKE_TOKEN + "\n")
        verdict, error, attempts = _run_attempts([(1, _json_failure(400, MEASURED_400), ""), ANSWER])
    check("key_rejected_400(token): two child starts, the stored key and then the stored token",
          len(attempts) == 2, "%d child start(s)" % len(attempts))
    check("key_rejected_400(token): the first start has the stored key; the second has the token and no key",
          len(attempts) == 2 and attempts[0]["key"] == FAKE_KEY and attempts[1]["key"] is None
          and attempts[1]["token"] == FAKE_TOKEN,
          "starts as (key, token) present: %r" % [(a["key"] is not None, a["token"] is not None) for a in attempts])
    check("key_rejected_400(token): the token answers, so the call returns ALLOW",
          verdict == ALLOW and error is None, "verdict=%s error=%s" % (verdict, error))


# A rejected key's reason reaches the error text. With only that key stored there is no next route, so the error is the reason
# of the one start. The no-key-in-the-error check is in case_token_t5_failure_error_omits_token, with the echo rows.
def case_hook_key_reject_reason_is_in_the_error():
    with scratch_config("reason-only-key", hook_key_env=FAKE_KEY):
        verdict, error, attempts = _run_attempts([(1, _json_failure(400, MEASURED_400), "")])
    check("key_reason(only key): one child start, with the one stored key",
          len(attempts) == 1 and attempts[0]["key"] == FAKE_KEY, "%d child start(s)" % len(attempts))
    check("key_reason(only key): the call returns an error, not a verdict", verdict is None and bool(error),
          "verdict=%s" % (verdict,))
    check("key_reason(only key): the error shows the reason, the 'not scoped to a workspace' sentence",
          "not scoped to a workspace" in (error or ""), "error=%r" % (error,))


# A failure whose stdout is not a JSON envelope keeps its error as it was: "model exited <code>: " and the stderr text, cut to
# 200 characters. Each row pins that text, so a change to how the reason is read must leave it as it is.
def case_plain_failure_keeps_its_stderr_text():
    rows = (
        ("non-JSON stdout", "plain text, not JSON", "boom"),
        ("no stdout", "", "segmentation fault"),
        ("long stderr", "", "x" * 300),
    )
    for label, out, err_text in rows:
        with scratch_config("plain-" + label.replace(" ", "-")):
            verdict, error = _run_invoke({}, returncode=1, stderr=err_text, stdout=out)
        check("plain_failure(%s): the failure is an error, not a verdict" % label, verdict is None and bool(error),
              "verdict=%s" % (verdict,))
        check("plain_failure(%s): the error is the exit code and the stderr text, cut to 200 characters" % label,
              error == "model exited 1: " + err_text[:200], "error=%r" % (error,))


# --------------------------------------------------------------------------- case E1
# The child writes UTF-8 (the judge's JSON carries an em dash in the why). The fake child
# returns BYTES, and decodes them the way subprocess.run does for the call's own arguments:
# the named encoding when one is passed, else the Windows code page (cp1252) when text=True.
E1_WHY = "The wait option answers timing — the three-try limit is not in it."


def _decode_as_subprocess_run_would(raw, kwargs):
    if kwargs.get("encoding"):
        return raw.decode(kwargs["encoding"])
    if kwargs.get("text") or kwargs.get("universal_newlines"):
        return raw.decode("cp1252")
    return raw


# End to end. hooks/prose_judge.py runs as its own process, as a hook runs it, with the gated fake of FAKE_CLAUDE_SRC as
# `claude` first on its PATH. prose_judge fails open on any error, so a refusal is the only sign the key arrived: the
# fake gives a refusal with E2E_REASON only to a key-authenticated call.
E2E_REASON = "E2E-KEY-REACHED"
PROSE_JUDGE = os.path.join(HERE, "prose_judge.py")
PROSE_EDIT = {"tool_name": "Write", "tool_input": {"file_path": "docs/decisions/e2e-key.md", "content": "# A decision\n"}}


def _run_prose_judge(name, hook_key=None):
    """Run prose_judge.py once as its own process, with the gated stand-in `claude` on its PATH, and the HOOK_API_KEY
    `hook_key` (None for none). Return (stdout, stderr). Its temp folders sit in this case's folder, under the run folder."""
    base = os.path.join(ROOT, "e2e-" + name)
    bindir = os.path.join(base, "bin")
    cfg = os.path.join(base, "config")
    tmp = os.path.join(base, "tmp")
    os.makedirs(cfg, exist_ok=True)
    os.makedirs(tmp, exist_ok=True)
    write(os.path.join(bindir, "gate.json"), json.dumps({"key": FAKE_KEY}))
    _test_standin.write_standin(bindir, "claude", "#!/usr/bin/env python3\n" + FAKE_CLAUDE_SRC)
    env = dict(os.environ)
    for k in (KEY_KEY, TOKEN_KEY, HOOK_KEY_ENV):
        env.pop(k, None)
    env["PATH"] = bindir + os.pathsep + env.get("PATH", "")
    env["CLAUDE_CONFIG_DIR"] = cfg
    env["TMPDIR"] = env["TEMP"] = env["TMP"] = tmp
    if hook_key is not None:
        env[HOOK_KEY_ENV] = hook_key
    proc = subprocess.run([sys.executable, PROSE_JUDGE], input=json.dumps(PROSE_EDIT).encode("utf-8"),
                          capture_output=True, env=env, timeout=60)
    return proc.stdout.decode("utf-8", "replace"), proc.stderr.decode("utf-8", "replace")


def case_e2e_key_route_reaches_a_real_caller():
    # Catches: a stored HOOK_API_KEY never reaches the child as ANTHROPIC_API_KEY, so the gated stand-in refuses the call
    # and prose_judge fails open with no refusal.
    out, err = _run_prose_judge("e2e-key", hook_key=FAKE_KEY)
    check("e2e(key): a key-authenticated call reaches the child, and prose_judge refuses on its reply",
          E2E_REASON in (out + err), "no refusal; stderr: " + " ".join(err.split())[:160])


def case_e2e_no_key_control_fails_open():
    # Control: with no key stored, the gated stand-in refuses the call, and prose_judge fails open. This shows the gate
    # does its job, so the key case's refusal can only come from the key.
    out, err = _run_prose_judge("e2e-nokey", hook_key=None)
    check("e2e control(no key): the gated stand-in refuses, and prose_judge fails open with no refusal",
          E2E_REASON not in (out + err) and "failed open" in err, "stderr: " + " ".join(err.split())[:160])


def case_e1_model_output_is_read_as_utf8():
    envelope = {"result": json.dumps({"verdict": "FLAG", "why": E1_WHY}, ensure_ascii=False)}
    raw = json.dumps(envelope, ensure_ascii=False).encode("utf-8")

    def fake_run(argv, **kwargs):
        stdout = _decode_as_subprocess_run_would(raw, kwargs)
        return _FakeCompletedProcess(0, stdout, "")

    verdict, error = _capture_invoke(fake_run)
    check("e1: no error", error is None, error)
    why = (verdict or {}).get("why", "")
    check("e1: why holds the em dash", why == E1_WHY, repr(why))
    check("e1: why holds no mojibake", "â€" not in why, repr(why))


# --------------------------------------------------------------------------- the verdict parse
# parse_verdict(text, shape) is the one home of the verdict parse. invoke_model calls it, and
# so does the --model-text entry. The shape is the caller's accepted answer, as before.

ALLOW_JSON = '{"verdict": "ALLOW"}'


def _invoke_with(fake_run, *args, **kwargs):
    real = dw.subprocess.run
    dw.subprocess.run = fake_run
    try:
        return dw.invoke_model("P", *args, **kwargs)
    finally:
        dw.subprocess.run = real


def _envelope(result_text, **fields):
    """A model envelope: the result text, plus any fields the envelope carries beside it (such as the durations)."""
    def fake_run(argv, **kwargs):
        return _FakeCompletedProcess(0, json.dumps(dict(fields, result=result_text)), "")
    return fake_run


def _timeout_run(argv, **kwargs):
    raise subprocess.TimeoutExpired(argv, kwargs.get("timeout"))


def case_invoke_model_return_shape_pinned():
    # reply_judge calls invoke_model: its (verdict | None, error | None) return must not move. Ruling 86e: the envelope's
    # duration_ms and duration_api_ms come back in the verdict dict, and the return stays two values.
    with scratch_config("invoke_signature"):
        ok = _invoke_with(_envelope(ALLOW_JSON))
        timed = _invoke_with(_envelope(ALLOW_JSON, **cost_probe.ENVELOPE_DURATIONS))
        bad = _invoke_with(_timeout_run)
    check("invoke_model return: success is (verdict, None)", ok == ({"verdict": "ALLOW"}, None), ok)
    check("invoke_model return: failure is (None, error text)", bad[0] is None and bool(bad[1]), bad)
    check("invoke_model durations: the verdict dict carries the envelope's duration_ms and duration_api_ms, two-value return",
          isinstance(timed, tuple) and len(timed) == 2 and timed[1] is None
          and timed[0] == dict({"verdict": "ALLOW"}, **cost_probe.ENVELOPE_DURATIONS), timed)


def case_parse_verdict_default_shape():
    # Default shape: ALLOW or FLAG, one JSON object.
    pv = dw.parse_verdict
    v, e = pv(ALLOW_JSON)
    check("parse_verdict: ALLOW", v == {"verdict": "ALLOW"} and e is None, (v, e))
    v, e = pv('Here you go: {"verdict": "FLAG", "why": "r"} thanks')
    check("parse_verdict: FLAG with why, prose around it", v == {"verdict": "FLAG", "why": "r"} and e is None, (v, e))
    for text, label in [("no json here", "no JSON"), ('{"verdict": "PERHAPS"}', "value outside ALLOW/FLAG"),
                        ("{not json}", "unparseable JSON")]:
        v, e = pv(text)
        check("parse_verdict: %s gives no verdict and an error" % label, v is None and bool(e), (v, e))


def case_parse_verdict_reads_a_places_reply():
    # The where-else judge's shape (PLACES): a list of {path, why}, a section optional. An empty list is the one clean empty reply.
    pv, shape = dw.parse_verdict, dw.PLACES
    v, e = pv('{"places": [{"path": "hooks/x.py", "section": 442, "why": "r"}]}', shape)
    check("parse_verdict places: a list with an integer section reads",
          v == {"places": [{"path": "hooks/x.py", "section": 442, "why": "r"}]} and e is None, (v, e))
    v, e = pv('{"places": [{"path": "hooks/x.py", "section": null, "why": "r"}]}', shape)
    check("parse_verdict places: a null section reads", v is not None and e is None, (v, e))
    v, e = pv('{"places": []}', shape)
    check("parse_verdict places: an empty list is a clean reply", v == {"places": []} and e is None, (v, e))


def case_parse_verdict_places_gives_an_error_for_every_other_reply():
    pv, shape = dw.parse_verdict, dw.PLACES
    for text, label in [("no json here", "prose with no JSON"),
                        ('{"places": [{"path": "hooks/x.py", "why": "r"', "a truncated reply"),
                        ("null", "null"),
                        ("{}", "an object with no places key"),
                        ('{"places": [{"path": 5, "why": "r"}]}', "an entry with a non-text path"),
                        ('{"places": [{"path": "hooks/x.py", "why": 7}]}', "an entry with a non-text why")]:
        v, e = pv(text, shape)
        check("parse_verdict places: %s gives no verdict and an error" % label, v is None and bool(e), (v, e))


def case_parse_verdict_honours_a_custom_shape():
    # reply_judge's shape: one key, ok true or false. A value outside it is an error, never a pass.
    shape = {"ok": (True, False)}
    v, e = dw.parse_verdict('{"ok": true}', shape)
    check("parse_verdict shape: ok true (positional shape)", v == {"ok": True} and e is None, (v, e))
    v, e = dw.parse_verdict('{"ok": false}', shape=shape)
    check("parse_verdict shape: ok false (keyword shape)", v == {"ok": False} and e is None, (v, e))
    v, e = dw.parse_verdict('{"ok": "maybe"}', shape)
    check("parse_verdict shape: a value outside the shape is an error", v is None and bool(e), (v, e))
    v, e = dw.parse_verdict(ALLOW_JSON, shape)
    check("parse_verdict shape: the default key is refused under a custom shape", v is None and bool(e), (v, e))


def case_parse_verdict_is_the_one_home():
    # invoke_model reads its reply through parse_verdict: the same reply text gives the same answer.
    shape = {"ok": (True, False)}
    with scratch_config("one_home"):
        for text in ['{"ok": true}', '{"verdict": "FLAG", "why": "r"}', "junk"]:
            got = _invoke_with(_envelope(text), shape=shape)
            want = dw.parse_verdict(text, shape)
            check("parse_verdict is the one home: invoke_model matches it for %r" % text[:24],
                  got == want, (got, want))


def case_parse_verdict_no_json_error_is_the_constant():
    # A reply with no JSON gives REPLY_UNREADABLE_ERROR and no part of the reply. A judge's words stay out of an error a
    # session reads, so the report's UNKNOWN line carries the code's sentence and nothing the judge wrote.
    reply = ("This is prose and not the verdict object the judge asked for. The first one hundred and twenty characters of it "
             "reach the report, and this tail must not. TAIL-MARK-7731")
    v, e = dw.parse_verdict(reply)
    check("parse_verdict no JSON: gives no verdict", v is None, v)
    check("parse_verdict no JSON: the error is the code-written unreadable-reply constant",
          e == dw.REPLY_UNREADABLE_ERROR, e)
    check("parse_verdict no JSON: the error holds none of the reply's leading words",
          isinstance(e, str) and reply[:20] not in e, e)
    check("parse_verdict no JSON: the error holds none of the reply's tail",
          isinstance(e, str) and "TAIL-MARK-7731" not in e, e)


def case_invoke_model_custom_shape_end_to_end():
    # invoke_model with reply_judge's shape, through a fake subprocess.
    shape = {"ok": (True, False)}
    with scratch_config("custom_shape"):
        got = _invoke_with(_envelope('{"ok": true}'), shape=shape)
        refused = _invoke_with(_envelope(ALLOW_JSON), shape=shape)
    check("invoke_model custom shape: ok true returns the verdict", got == ({"ok": True}, None), got)
    check("invoke_model custom shape: the default key is an error", refused[0] is None and bool(refused[1]), refused)


# --------------------------------------------------------------------------- the two-phase run
# A split-mode caller runs this file twice on the same Stop JSON: --emit-prompt, then --model-text or
# --model-error. These cases call main() in this process. A `claude` spawn is counted and
# answered with ALLOW, never run; git and every other spawn are real. Each case has its own
# scratch config, so the "already judged" cache never carries from one case to the next.

BAD_ARGV = [
    ["--emit-prompt", "x"], ["--model-text"], ["--model-error"], ["--model-text", "a", "b"],
    ["--emit-prompt", "--model-text", "x"], ["--model-error", "a", "b"], ["--foo"],
]


def run_case(case):
    """A missing seam is one FAIL line for its case, not a crash that hides the other cases."""
    try:
        case()
    except Exception as exc:
        check("%s: raised" % case.__name__, False, "%s: %s" % (type(exc).__name__, exc))


def _judged_hook(name):
    """A protected CLAUDE.md edit with no approval in chat, so run() reaches the model call."""
    repo = make_repo(name)
    write(os.path.join(repo, "CLAUDE.md"), "# Rules\n\nAlways X.\n")
    commit_all(repo)
    write(os.path.join(repo, "CLAUDE.md"), "# Rules\n\nAlways Y.\n")
    records = [human_record("edit claude.md", T0), assistant_record(text="Done.")]
    return {"transcript_path": write_transcript(repo, records), "cwd": repo, "session_id": "sess-" + name}


def _main_in_process(hook, argv):
    """Run main() here with argv and the hook on stdin. Return (stdout, claude_spawn_count)."""
    out = io.StringIO()
    spawns = []
    real_run = dw.subprocess.run

    def fake_run(argv_, *args, **kwargs):
        if _test_standin.program_named(argv_, "claude"):
            spawns.append(argv_)
            return _FakeCompletedProcess(0, json.dumps({"result": ALLOW_JSON}), "")
        return real_run(argv_, *args, **kwargs)

    saved_argv, saved_stdin = sys.argv, sys.stdin
    sys.argv = ["decision_watch.py"] + list(argv)
    sys.stdin = io.StringIO(json.dumps(hook))
    dw.subprocess.run = fake_run
    try:
        with contextlib.redirect_stdout(out):
            try:
                dw.main()
            except SystemExit:
                pass
    finally:
        dw.subprocess.run = real_run
        sys.argv, sys.stdin = saved_argv, saved_stdin
    return out.getvalue().strip(), len(spawns)


def _json_or_none(text):
    try:
        return json.loads(text)
    except Exception:
        return None


def _system_message(text):
    got = _json_or_none(text)
    return got.get("systemMessage", "") if isinstance(got, dict) else ""


def _run_script(hook, argv, cfg):
    """Run decision_watch.py the way a split-mode caller spawns it: python -I, the Stop JSON on stdin, and a
    PATH that holds git and no claude. A default-path model call fails fast there and never runs."""
    git = shutil.which("git")
    env = dict(os.environ, CLAUDE_CONFIG_DIR=cfg, PATH=os.path.dirname(git) if git else "")
    return subprocess.run(
        [sys.executable, "-I", MODULE_PATH] + list(argv),
        input=json.dumps(hook), capture_output=True, text=True, timeout=60, env=env,
    )


def case_argv_bad_combinations_fall_back_to_invoke_model():
    # Any argv that is not one well-formed flag falls back to the default model call, invoke_model.
    pick = dw._model_call_from_argv
    check("argv: no flags is invoke_model", pick([]) is dw.invoke_model)
    for argv in BAD_ARGV:
        check("argv %r falls back to invoke_model" % (argv,), pick(argv) is dw.invoke_model)


def case_bad_flag_runs_the_default_model_call():
    # A malformed flag run is the default path: one claude call, in-process.
    for i, argv in enumerate((["--model-text"], ["--foo"])):
        name = "argv_fallback_%d" % i
        with scratch_config(name):
            _, spawns = _main_in_process(_judged_hook(name), argv)
        check("argv %r: the default path calls claude once" % (argv,), spawns == 1, spawns)


def case_emit_prompt_prints_needs_model_and_calls_no_model():
    # --emit-prompt on a due model call prints {needs_model, prompt, model, key} and
    # spawns no model. It writes no cache, so a second run still asks.
    name = "emit_needs"
    # The mod row's model is read from a record this case writes, at a model that is neither the fallback (haiku) nor the live
    # row's (haiku), so a reader that printed the fallback fails the model check.
    import guard_agent_spawn
    row_model = "sonnet"
    pointer = _pointer_with_decision_watch_row(row_model, "high", key="decision watch mod")
    with scratch_config(name), mock.patch.object(guard_agent_spawn, "pointer_checkout", lambda: pointer):
        hook = _judged_hook(name)
        out1, spawns1 = _main_in_process(hook, ["--emit-prompt"])
        out2, _ = _main_in_process(hook, ["--emit-prompt"])
        captured = []

        def spy(prompt):
            captured.append(prompt)
            return None, "spy: not a verdict"

        dw.run(hook, model_call=spy)
    got = _json_or_none(out1)
    check("emit-prompt: no model subprocess", spawns1 == 0, spawns1)
    check("emit-prompt: prints exactly needs_model, prompt, model, key",
          isinstance(got, dict) and set(got) == {"needs_model", "prompt", "model", "key"}, out1[:200])
    check("emit-prompt: needs_model is true", isinstance(got, dict) and got.get("needs_model") is True, out1[:200])
    check("emit-prompt: model is the mod row's model from the record this case wrote",
          isinstance(got, dict) and got.get("model") == row_model, out1[:200])
    check("emit-prompt: prompt names the protected file",
          isinstance(got, dict) and "CLAUDE.md" in str(got.get("prompt")), out1[:200])
    check("emit-prompt: the prompt is the one run() would send",
          isinstance(got, dict) and bool(captured) and got.get("prompt") == captured[0], out1[:200])
    again = _json_or_none(out2)
    check("emit-prompt: a second run still asks for the model (phase 1 writes no cache)",
          isinstance(again, dict) and again.get("needs_model") is True, out2[:200])


def case_emit_prompt_is_silent_when_nothing_is_due():
    # A clean turn prints nothing, and never a needs_model.
    name = "emit_clean"
    with scratch_config(name):
        repo = make_repo(name)
        write(os.path.join(repo, "src", "app.py"), "print('hello')\n")
        commit_all(repo)
        write(os.path.join(repo, "src", "app.py"), "print('hello world')\n")
        path = write_transcript(repo, [human_record("say hello world instead", T0),
                                       assistant_record(text="Updated src/app.py.")])
        out, spawns = _main_in_process({"transcript_path": path, "cwd": repo, "session_id": "sess-" + name},
                                       ["--emit-prompt"])
    check("emit-prompt quiet: nothing printed", out == "", out[:200])
    check("emit-prompt quiet: no model subprocess", spawns == 0, spawns)


def case_emit_prompt_missing_transcript_never_asks_for_a_model():
    # A missing transcript is UNKNOWN, and the cheap path never asks for a model.
    name = "emit_missing"
    with scratch_config(name):
        hook = {"transcript_path": os.path.join(ROOT, "no-such-transcript.jsonl"), "cwd": ROOT,
                "session_id": "sess-" + name}
        out, spawns = _main_in_process(hook, ["--emit-prompt"])
    check("emit-prompt missing transcript: no needs_model", "needs_model" not in out, out[:200])
    check("emit-prompt missing transcript: reads as UNKNOWN",
          _system_message(out).startswith(dw.UNKNOWN_PREFIX), out[:200])
    check("emit-prompt missing transcript: no model subprocess", spawns == 0, spawns)


def case_model_text_flag_prints_flag_and_calls_no_model():
    # --model-text with a FLAG prints the FLAG message and spawns no model.
    name = "text_flag"
    with scratch_config(name):
        out, spawns = _main_in_process(_judged_hook(name),
                                       ["--model-text", '{"verdict": "FLAG", "why": "reversed silently"}'])
    msg = _system_message(out)
    check("model-text FLAG: no model subprocess", spawns == 0, spawns)
    check("model-text FLAG: prints the FLAG message", msg.startswith(dw.FLAG_PREFIX) and "reversed silently" in msg,
          out[:200])


def case_model_text_allow_is_silent_and_cached():
    # --model-text with an ALLOW prints nothing, spawns no model, and caches the
    # verdict: the next --emit-prompt on this session is silent too.
    name = "text_allow"
    with scratch_config(name):
        hook = _judged_hook(name)
        out, spawns = _main_in_process(hook, ["--model-text", ALLOW_JSON])
        again, spawns2 = _main_in_process(hook, ["--emit-prompt"])
    check("model-text ALLOW: prints nothing", out == "", out[:200])
    check("model-text ALLOW: no model subprocess", spawns == 0, spawns)
    check("model-text ALLOW: the verdict is cached, so the next Stop asks nothing",
          again == "" and spawns2 == 0, (again[:200], spawns2))


def case_model_text_without_a_verdict_is_unknown_never_a_pass():
    # A reply with no verdict reads as UNKNOWN, never as silence.
    for name, reply in [("text_unknown_prose", "The change looks fine to me."),
                        ("text_unknown_shape", '{"ok": true}')]:
        with scratch_config(name):
            out, spawns = _main_in_process(_judged_hook(name), ["--model-text", reply])
        check("model-text %s: reads as UNKNOWN" % name, _system_message(out).startswith(dw.UNKNOWN_PREFIX), out[:200])
        check("model-text %s: no model subprocess" % name, spawns == 0, spawns)


def case_model_error_is_unknown_cut_to_200_and_not_cached():
    # --model-error reads as UNKNOWN, keeps the first 200 characters of the error,
    # and is not cached: a later reply still judges.
    name = "model_error"
    with scratch_config(name):
        hook = _judged_hook(name)
        out, spawns = _main_in_process(hook, ["--model-error", "Z" * 300])
        later, _ = _main_in_process(hook, ["--model-text", '{"verdict": "FLAG", "why": "later"}'])
    msg = _system_message(out)
    check("model-error: reads as UNKNOWN", msg.startswith(dw.UNKNOWN_PREFIX), out[:200])
    check("model-error: no model subprocess", spawns == 0, spawns)
    check("model-error: message holds the first 200 characters", ("Z" * 200) in msg and ("Z" * 201) not in msg,
          len(msg))
    check("model-error: not cached, so a later reply still judges",
          _system_message(later).startswith(dw.FLAG_PREFIX), later[:200])


def case_emit_prompt_runs_with_dash_I_as_the_mod_spawns_it():
    # A split-mode caller spawns `python -I decision_watch.py --emit-prompt`. The file must
    # import under -I and print needs_model.
    name = "emit_dash_i"
    with scratch_config(name) as cfg:
        result = _run_script(_judged_hook(name), ["--emit-prompt"], cfg)
    got = _json_or_none(result.stdout.strip())
    check("-I emit-prompt: exit 0", result.returncode == 0, result.returncode)
    check("-I emit-prompt: prints needs_model",
          isinstance(got, dict) and got.get("needs_model") is True,
          (result.stdout[:200], result.stderr[-200:]))


def case_phase_one_prints_a_key_for_the_evidence_it_judged():
    # SAFETY HOLE 1: phase 1 prints a non-empty
    # "key" with the needs_model JSON, so phase 2 can be given back the evidence it judged.
    name = "key_printed"
    with scratch_config(name):
        out, spawns = _main_in_process(_judged_hook(name), ["--emit-prompt"])
    got = _json_or_none(out)
    key = got.get("key") if isinstance(got, dict) else None
    check("key: phase 1 prints needs_model with a non-empty key",
          isinstance(key, str) and key != "", out[:200])
    check("key: phase 1 calls no model", spawns == 0, spawns)


def case_phase_two_with_a_moved_key_reads_unknown_never_allow():
    # The evidence moves between the two phases: the protected file is edited after
    # phase 1 printed its key. Phase 2 gets that key back, so it reads UNKNOWN and never a silent
    # ALLOW on evidence that is no longer the evidence judged.
    name = "key_moved"
    with scratch_config(name):
        hook = _judged_hook(name)
        first, _ = _main_in_process(hook, ["--emit-prompt"])
        key = (_json_or_none(first) or {}).get("key") or "missing"
        write(os.path.join(hook["cwd"], "CLAUDE.md"), "# Rules\n\nAlways Z.\n")
        out, spawns = _main_in_process(hook, ["--model-text", ALLOW_JSON, "--key", key])
    check("key moved: never a silent ALLOW", out != "", out[:200])
    check("key moved: reads as UNKNOWN", _system_message(out).startswith(dw.UNKNOWN_PREFIX), out[:200])
    check("key moved: no model subprocess", spawns == 0, spawns)


def case_phase_two_with_the_same_key_stays_silent_on_allow():
    # Guard. An unchanged turn keeps its ALLOW silent: a rule that makes every keyed reply loud
    # would teach the reader to skip the watch.
    name = "key_same"
    with scratch_config(name):
        hook = _judged_hook(name)
        first, _ = _main_in_process(hook, ["--emit-prompt"])
        key = (_json_or_none(first) or {}).get("key") or "missing"
        out, spawns = _main_in_process(hook, ["--model-text", ALLOW_JSON, "--key", key])
    check("key same: ALLOW stays silent", out == "", out[:200])
    check("key same: no model subprocess", spawns == 0, spawns)


def case_default_path_still_calls_claude_without_a_flag():
    # With no flag the watch calls the model itself. With no claude on PATH
    # that call fails, and the answer is UNKNOWN, never needs_model.
    name = "default_subproc"
    with scratch_config(name) as cfg:
        result = _run_script(_judged_hook(name), [], cfg)
    got = _json_or_none(result.stdout.strip()) or {}
    check("default path: no needs_model without a flag", "needs_model" not in got, result.stdout[:200])
    check("default path: a missing model reads as UNKNOWN",
          _system_message(result.stdout).startswith(dw.UNKNOWN_PREFIX),
          (result.stdout[:200], result.stderr[-200:]))


# --------------------------------------------------------------------------- a verdict lost
# A reply handed in with --model-text or --model-error that the run never uses (the verdict is
# already recorded for this turn) must not read as silence. Silence after a reply is an ALLOW.

def case_model_text_after_a_cached_verdict_says_verdict_lost():
    # --model-text ALLOW records the verdict. A second reply on the same turn returns before the
    # model step. Printing nothing would read as a pass. It must read UNKNOWN.
    name = "text_lost"
    with scratch_config(name):
        hook = _judged_hook(name)
        first, _ = _main_in_process(hook, ["--model-text", ALLOW_JSON])
        out, spawns = _main_in_process(hook, ["--model-text", '{"verdict": "FLAG", "why": "late"}'])
    msg = _system_message(out)
    check("verdict lost: the first ALLOW prints nothing", first == "", first[:200])
    check("verdict lost: the second reply reads as UNKNOWN, verdict lost",
          msg.startswith(dw.UNKNOWN_PREFIX) and "verdict lost" in msg, out[:200])
    check("verdict lost: no model subprocess", spawns == 0, spawns)


def case_model_error_after_a_cached_verdict_is_not_silent():
    # The same early exit with --model-error must read UNKNOWN, not print nothing.
    name = "error_lost"
    with scratch_config(name):
        hook = _judged_hook(name)
        _main_in_process(hook, ["--model-text", ALLOW_JSON])
        out, spawns = _main_in_process(hook, ["--model-error", "boom"])
    check("model-error after a cached verdict: not silent, reads as UNKNOWN",
          _system_message(out).startswith(dw.UNKNOWN_PREFIX), out[:200])
    check("model-error after a cached verdict: no model subprocess", spawns == 0, spawns)


def case_split_output_carries_the_config_notice_apart_from_the_verdict():
    # Under a split flag (--emit-prompt), the script prints `verdict` (the judgment's
    # text alone) and `notices` (one string per kind of notice), besides the joined systemMessage.
    # A settings edit with no protected change is one notice and no verdict: `verdict` stays empty
    # and does not carry the notice text.
    name = "split_config_notice"
    repo = make_repo(name)
    write(os.path.join(repo, "src", "app.py"), "print('hello')\n")
    commit_all(repo)
    target = os.path.join(repo, ".claude", "settings.local.json")
    edit = {"type": "tool_use", "name": "Edit", "input": {"file_path": target}}
    records = [
        human_record("tune the project settings", T0),
        assistant_record(tool_use=edit),
        assistant_record(text="done"),
    ]
    hook = {"transcript_path": write_transcript(repo, records), "cwd": repo, "session_id": "sess-" + name}
    with scratch_config(name) as cfg:
        result = _run_script(hook, ["--emit-prompt"], cfg)
    got = _json_or_none(result.stdout.strip())
    got = got if isinstance(got, dict) else {}
    notices = got.get("notices")
    first = notices[0] if isinstance(notices, list) and notices and isinstance(notices[0], str) else ""
    check("split notices: exit 0", result.returncode == 0, result.returncode)
    check("split notices: one notice for the config edit",
          isinstance(notices, list) and len(notices) == 1, result.stdout[:300])
    check("split notices: the notice names the config file",
          "Config files changed this turn" in first and "settings.local.json" in first, first[:200])
    check("split notices: systemMessage still carries the joined text",
          "Config files changed" in str(got.get("systemMessage", "")), result.stdout[:300])
    check("split verdict: a separate field, empty when there is no judgment",
          got.get("verdict") == "", result.stdout[:300])
    check("split verdict: the notice text is not in the verdict",
          "Config files changed" not in str(got.get("verdict", "")), result.stdout[:300])


# --------------------------------------------------------------------------- dw-unread-dir (c)
# Under the split-mode env, python gets CLAUDE_CONFIG_DIR = the caller's state folder and no DW_REAL_CONFIG_DIR. The unread
# reader then falls back to the state folder, where guard.log is not, so the real folder's unread subject is lost.
# The fallback must print a line that names DW_REAL_CONFIG_DIR, on stdout or stderr, not stay silent.
# Guessed contract point: only the name DW_REAL_CONFIG_DIR is pinned, not the wording.
def _unread_line(when, text, sess, extra=None):
    """One subject-unread guard.log line in the shape the guard writes: five tab fields, then the session. `extra`
    adds a seventh field, for a case that proves the reader cut the fields past the subject."""
    fields = [when, "Bash", "noted", "subject-unread", text, sess] + ([extra] if extra is not None else [])
    return "\t".join(fields)


# Prints the local wall time of the instant in argv[1], in the child's own zone. A zone case checks it first, so a
# zone that never took cannot pass the subject checks.
ZONE_PROBE = ("import sys\n"
              "from datetime import datetime\n"
              "moment = datetime.fromisoformat(sys.argv[1].replace('Z', '+00:00'))\n"
              "print(moment.astimezone().isoformat(timespec='seconds'))\n")


def _unread_fallback_case(name, stamp, subject, label, early=None, turn=None, tz=None, local_turn=None):
    """The unread-subject notice from the real config folder, with DW_REAL_CONFIG_DIR unset and set. `stamp` is
    the guard.log time of the one line, in the form under test. `early`, when given, is (stamp, subject) of one
    more line from before the turn: it must stay out of the notices. `turn`, when given, is the pinned human
    stamp (ISO, Z); None puts the turn one minute before now. `tz`, when given, is a POSIX TZ string for both child
    runs, and `local_turn` is the wall time `turn` must read as in that zone. The child is checked to run in that
    zone first, so a zone that never took cannot pass the notice checks by accident."""
    repo = make_repo(name)
    write(os.path.join(repo, "src", "app.py"), "print('hello')\n")
    commit_all(repo)
    if turn is None:
        turn = (datetime.now(timezone.utc) - timedelta(seconds=60)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    records = [
        human_record("check the record folders", turn),
        assistant_record(text="done"),
    ]
    hook = {"transcript_path": write_transcript(repo, records), "cwd": repo, "session_id": "sess-" + name}
    # The real config folder holds one unread-subject line from this turn. The caller's state folder holds none.
    real = os.path.join(ROOT, name + "-real")
    os.makedirs(real, exist_ok=True)
    logged = [stamp] + ([early[0]] if early else [])
    texts = [subject] + ([early[1]] if early else [])
    write(os.path.join(real, "guard.log"), "".join(
        _unread_line(when, text, "sess-" + name) + "\n" for when, text in zip(logged, texts)))
    state = os.path.join(ROOT, name + "-state", "decision-watch-shadow")
    os.makedirs(state, exist_ok=True)
    env = dict(os.environ, CLAUDE_CONFIG_DIR=state)
    for key in list(env):
        if key.upper() == "DW_REAL_CONFIG_DIR":
            del env[key]
    if tz is not None:
        env["TZ"] = tz
        probe = subprocess.run([sys.executable, "-I", "-c", ZONE_PROBE, turn], capture_output=True, text=True,
                               timeout=60, env=env)
        check(label + ": scope: the child runs in the forced zone",
              probe.stdout.strip() == local_turn, (probe.stdout + probe.stderr)[:300])
    def emit(run_env):
        return subprocess.run(
            [sys.executable, "-I", MODULE_PATH, "--emit-prompt"],
            input=json.dumps(hook), capture_output=True, text=True, timeout=60, env=run_env,
        )

    result = emit(env)
    seen = result.stdout + result.stderr
    check(label + ": exit 0", result.returncode == 0, result.stderr[:300])
    check(label + ": a line names DW_REAL_CONFIG_DIR, so the fallback is not silent",
          "DW_REAL_CONFIG_DIR" in seen, seen[:300])
    # Control: with the real folder named, the same fixture shows the subject. So a red above is
    # the fallback, not a fixture that never produces the notice.
    control = emit(dict(env, DW_REAL_CONFIG_DIR=real))
    got = _json_or_none(control.stdout.strip())
    notices = got.get("notices") if isinstance(got, dict) else None
    shown = isinstance(notices, list) and any(subject in n for n in notices if isinstance(n, str))
    check(label + ": the in-turn line shows with DW_REAL_CONFIG_DIR set",
          shown, (control.stdout + control.stderr)[:300])
    if early:
        # Dropping the offset would move this line to the wrong side of the bound. It must stay out.
        leaked = isinstance(notices, list) and any(early[1] in n for n in notices if isinstance(n, str))
        check(label + ": a line from before the turn stays out",
              isinstance(notices, list) and not leaked, (control.stdout + control.stderr)[:300])


def case_unread_fallback_is_named_when_dw_real_config_dir_is_unset():
    # The offset-less shape of a line, which the reader must still parse.
    _unread_fallback_case("unread_fallback", datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
                          "UNREAD-SUBJECT-BETA-4", "unread fallback")


def case_unread_offset_line_is_collected_when_dw_real_config_dir_is_unset():
    # The shape guard_core.record() writes now: the time with its UTC offset. +05:00 is a literal, not this
    # machine's zone, so a reader that drops the offset reads the wrong instant on any clock.
    stamp = datetime.now(timezone(timedelta(hours=5))).isoformat(timespec="seconds")
    # The same instant shape, two hours before the turn, written as +05:00 wall time. Read with its offset it is
    # out of the turn. With the offset dropped its wall digits fall after the turn's bound, so it would be in.
    early = (datetime.now(timezone.utc) - timedelta(hours=2)).astimezone(timezone(timedelta(hours=5))).isoformat(timespec="seconds")
    _unread_fallback_case("unread_offset", stamp, "UNREAD-SUBJECT-GAMMA-5", "unread offset",
                          early=(early, "UNREAD-SUBJECT-EARLY-6"))


# --------------------------------------------------------------------------- dw-unread-dst (d)
# The repeated 01:00-02:00 hour of the US Central fall-back, whose wall-clock digits occur twice. The reader compares
# the turn bound and each guard.log line as instants, and these cases prove it across that hour. A reader that
# compared naive local times would put a line from the second 01:xx hour on the wrong side of the bound. Each zone
# is a POSIX TZ string: a tzdata name falls back to UTC silently where tzdata is missing, and then the case would
# pass with no zone at all.
DST_CST = "CST6CDT,M3.2.0,M11.1.0"  # CDT before the 07:00Z change, CST after
DST_TURN_FWD = "2026-11-01T06:45:00Z"  # 01:45 CDT, before the change
DST_TURN_REV = "2026-11-01T07:10:00Z"  # 01:10 CST, after the change
DST_LINE_FWD = "2026-11-01T01:30:00-06:00"  # 07:30Z: after both turn starts, so it is in the turn
DST_LINE_EARLY = "2026-11-01T01:50:00-05:00"  # 06:50Z: before the reverse turn start, in the repeated hour
DST_LINE_ANCHOR = "2026-11-01T03:00:00-06:00"  # 09:00Z: after both turn starts, so it is in both turns
LOCAL_FWD_CST, LOCAL_REV_CST = "2026-11-01T01:45:00-05:00", "2026-11-01T01:10:00-06:00"
LOCAL_FWD_UTC, LOCAL_REV_UTC = "2026-11-01T06:45:00+00:00", "2026-11-01T07:10:00+00:00"
FWD_SUBJ = "UNREAD-SUBJECT-DST-FWD"
ANCHOR_SUBJ = "UNREAD-SUBJECT-DST-ANCHOR"
EARLY_SUBJ = "UNREAD-SUBJECT-DST-EARLY"
_MISSING = object()


def _zone_unavailable(name):
    """True when this platform cannot force a zone: the case prints SKIP and is counted, never a PASS."""
    if os.name == "nt" or not hasattr(time, "tzset"):
        skip(name, "no time.tzset here, so the zone cannot be forced")
        return True
    return False


def _fallback_zone_run(name, turn, tz, lines):
    """`dw.collect_unread(turn)` in this process, with TZ forced and the reader's import made to fail, so
    decision_watch takes its fallback parser. Returns (the turn's wall time in the zone, the texts collected).
    TZ, the import and DW_REAL_CONFIG_DIR are put back in finally."""
    folder = os.path.join(ROOT, name + "-real")
    os.makedirs(folder, exist_ok=True)
    write(os.path.join(folder, "guard.log"), "".join(line + "\n" for line in lines))
    saved = {key: os.environ.get(key) for key in ("TZ", "DW_REAL_CONFIG_DIR")}
    saved_reader = sys.modules.get("guard_log_report", _MISSING)
    try:
        os.environ["TZ"] = tz
        os.environ["DW_REAL_CONFIG_DIR"] = folder
        sys.modules["guard_log_report"] = None  # the import now raises, so the fallback parser runs
        time.tzset()
        zone = datetime.fromisoformat(turn.replace("Z", "+00:00")).astimezone().isoformat(timespec="seconds")
        return zone, dw.collect_unread(turn)
    finally:
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        if saved_reader is _MISSING:
            sys.modules.pop("guard_log_report", None)
        else:
            sys.modules["guard_log_report"] = saved_reader
        time.tzset()


def _fallback_dst_case(name, label, turn, local_turn, tz, lines, want=None, unwanted=None):
    zone, texts = _fallback_zone_run(name, turn, tz, lines)
    # Scope first: the zone took, and the fallback ran, before any subject is judged. The fallback cuts the seventh
    # field, which only the reader would keep, so the anchor is in the texts as its bare subject.
    check(label + ": scope: the process runs in the forced zone", zone == local_turn, zone)
    check(label + ": scope: the fallback parser ran, so the seventh field is cut",
          ANCHOR_SUBJ in texts, repr(texts))
    if want is not None:
        check(label + ": the in-turn line is collected", want in texts, repr(texts))
    if unwanted is not None:
        check(label + ": a line from before the turn stays out", unwanted not in texts, repr(texts))


def case_unread_dst_forward_line_is_collected_under_cst():
    # 01:30 CST is 07:30Z, after the 06:45Z turn start. Read as naive local it is 01:30, below the bound 01:44:59.
    if _zone_unavailable("unread DST forward, CST"):
        return
    _unread_fallback_case("unread_dst_fwd_cst", DST_LINE_FWD, FWD_SUBJ, "unread DST forward, CST",
                          turn=DST_TURN_FWD, tz=DST_CST, local_turn=LOCAL_FWD_CST)


def case_unread_dst_reverse_line_stays_out_under_cst():
    # 01:50 CDT is 06:50Z, before the 07:10Z turn start. Read as naive local it is 01:50, above the bound 01:09:59.
    # The anchor after the turn shows first, so a reader that drops every line cannot pass the stays-out check.
    if _zone_unavailable("unread DST reverse, CST"):
        return
    _unread_fallback_case("unread_dst_rev_cst", DST_LINE_ANCHOR, ANCHOR_SUBJ, "unread DST reverse, CST",
                          early=(DST_LINE_EARLY, EARLY_SUBJ), turn=DST_TURN_REV, tz=DST_CST, local_turn=LOCAL_REV_CST)


def case_unread_dst_forward_line_is_collected_under_utc():
    # Control: the same stamps under UTC. Both instants compare in one zone, so the forward line is collected.
    if _zone_unavailable("unread DST forward, UTC control"):
        return
    _unread_fallback_case("unread_dst_fwd_utc", DST_LINE_FWD, FWD_SUBJ, "unread DST forward, UTC control",
                          turn=DST_TURN_FWD, tz="UTC", local_turn=LOCAL_FWD_UTC)


def case_unread_dst_reverse_line_stays_out_under_utc():
    # Control: the same stamps under UTC. The early line is before the turn, so it stays out.
    if _zone_unavailable("unread DST reverse, UTC control"):
        return
    _unread_fallback_case("unread_dst_rev_utc", DST_LINE_ANCHOR, ANCHOR_SUBJ, "unread DST reverse, UTC control",
                          early=(DST_LINE_EARLY, EARLY_SUBJ), turn=DST_TURN_REV, tz="UTC", local_turn=LOCAL_REV_UTC)


def case_unread_fallback_dst_forward_line_is_collected_under_cst():
    # The fallback parser alone: the reader's import is made to fail, and the same instants are read in CST.
    if _zone_unavailable("unread fallback DST forward, CST"):
        return
    _fallback_dst_case("unread_fb_dst_fwd_cst", "unread fallback DST forward, CST", DST_TURN_FWD, LOCAL_FWD_CST,
                       DST_CST,
                       [_unread_line(DST_LINE_ANCHOR, ANCHOR_SUBJ, "sess-fb-fwd-cst", extra="EXTRA"),
                        _unread_line(DST_LINE_FWD, FWD_SUBJ, "sess-fb-fwd-cst")],
                       want=FWD_SUBJ)


def case_unread_fallback_dst_reverse_line_stays_out_under_cst():
    if _zone_unavailable("unread fallback DST reverse, CST"):
        return
    _fallback_dst_case("unread_fb_dst_rev_cst", "unread fallback DST reverse, CST", DST_TURN_REV, LOCAL_REV_CST,
                       DST_CST,
                       [_unread_line(DST_LINE_ANCHOR, ANCHOR_SUBJ, "sess-fb-rev-cst", extra="EXTRA"),
                        _unread_line(DST_LINE_EARLY, EARLY_SUBJ, "sess-fb-rev-cst")],
                       unwanted=EARLY_SUBJ)


def case_unread_fallback_dst_forward_line_is_collected_under_utc():
    if _zone_unavailable("unread fallback DST forward, UTC control"):
        return
    _fallback_dst_case("unread_fb_dst_fwd_utc", "unread fallback DST forward, UTC control", DST_TURN_FWD,
                       LOCAL_FWD_UTC, "UTC",
                       [_unread_line(DST_LINE_ANCHOR, ANCHOR_SUBJ, "sess-fb-fwd-utc", extra="EXTRA"),
                        _unread_line(DST_LINE_FWD, FWD_SUBJ, "sess-fb-fwd-utc")],
                       want=FWD_SUBJ)


def case_unread_fallback_dst_reverse_line_stays_out_under_utc():
    if _zone_unavailable("unread fallback DST reverse, UTC control"):
        return
    _fallback_dst_case("unread_fb_dst_rev_utc", "unread fallback DST reverse, UTC control", DST_TURN_REV,
                       LOCAL_REV_UTC, "UTC",
                       [_unread_line(DST_LINE_ANCHOR, ANCHOR_SUBJ, "sess-fb-rev-utc", extra="EXTRA"),
                        _unread_line(DST_LINE_EARLY, EARLY_SUBJ, "sess-fb-rev-utc")],
                       unwanted=EARLY_SUBJ)


def case_unread_zone_less_line_reads_as_local_under_cst():
    # A zone-less line is the wall time the guard wrote, which is local time. In CST6CDT, 12:30 is 18:30Z, after the
    # 18:00Z turn start, so it is in the turn. Read as UTC it would be 12:30Z, before the turn start.
    if _zone_unavailable("unread zone-less, CST"):
        return
    _unread_fallback_case("unread_zoneless_cst", "2026-11-01T12:30:00", "UNREAD-SUBJECT-ZONELESS-CST",
                          "unread zone-less, CST", turn="2026-11-01T18:00:00Z", tz=DST_CST,
                          local_turn="2026-11-01T12:00:00-06:00")


# The cost of one invoke_model call: one `claude` child and no other, and one isolation temp root
# made and removed inside the call. Once per call, on success, timeout and start failure alike.
# A stub of _nowindow.run would count no child start, so each case starts the fake claude for real.

# The isolation folder _judge_isolation makes is named with this prefix. The sweep cases leave leftover folders under it.
JUDGE_FOLDER_PREFIX = "decision_watch_judge_"
# The synthetic clock's now: a fixed epoch, so no case reads the real time. Leftover folder ages are set against it.
FAKE_NOW = 1800000000.0


def judge_ages():
    """(old, young) leftover folder ages in seconds: old is past the command-hook-timeout row, young is well inside it."""
    row = limits.limit("command-hook-timeout")
    return 2 * row, row // 2


class CostTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = os.path.join(ROOT, "cost")  # a subfolder of this run's ROOT: the run removes ROOT, not this
        os.makedirs(cls.base, exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.base, ignore_errors=True)

    def setUp(self):
        # The isolation root is made under self.sub (tempfile.tempdir), so self.sub holds nothing
        # but what invoke_model leaves. The config is a scratch dir, never the machine's own.
        self.sub = tempfile.mkdtemp(dir=self.base)
        self.cfg = tempfile.mkdtemp(dir=self.base)
        prior = tempfile.tempdir
        tempfile.tempdir = self.sub
        self.addCleanup(setattr, tempfile, "tempdir", prior)
        env = mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": self.cfg})
        env.start()
        self.addCleanup(env.stop)

    def call(self):
        # One model call, with each child start counted at Popen. The claude child is the fake on PATH, so its start is real.
        with cost_probe.children() as log:
            result = dw.invoke_model("P")
        return result, log

    def assert_one_claude_and_clean(self, log):
        self.assertEqual(cost_probe.names(log.argvs), ["claude"],
                         "one model call starts exactly one child, the claude binary; got %r" % (log.argvs,))
        self.assertEqual(cost_probe.leftovers(self.sub), [],
                         "the isolation root is removed when the call ends; this is left behind")

    def test_a_reply_starts_one_claude_child_and_leaves_no_temp_folder(self):
        if sys.platform == "win32":
            self.skipTest("the fake claude is a POSIX launcher")
        count, restore = _fake_claude("cost_reply", record_cwd=True)
        self.addCleanup(restore)
        (verdict, error), log = self.call()
        self.assertIsNone(error, "a valid reply is no error")
        self.assertEqual(verdict, ALLOW)
        self.assert_one_claude_and_clean(log)
        with open(os.path.join(os.path.dirname(count), "cwd"), encoding="utf-8") as f:
            cwd = f.read()
        self.assertEqual(os.path.realpath(os.path.dirname(cwd)), os.path.realpath(self.sub),
                         "the isolation root is made under this case's folder; cwd is %r" % cwd)

    def test_a_timeout_starts_one_claude_child_and_leaves_no_temp_folder(self):
        if sys.platform == "win32":
            self.skipTest("the fake claude is a POSIX launcher")
        _count, restore = _fake_claude("cost_timeout")
        self.addCleanup(restore)
        # The claude child starts for real. Its wait ends as a timeout at once, so no clock runs here.
        real_communicate = subprocess.Popen.communicate

        def late_for_claude(proc, *args, **kwargs):
            if cost_probe.names([proc.args])[0] == "claude":
                raise subprocess.TimeoutExpired(["claude"], dw.MODEL_TIMEOUT)
            return real_communicate(proc, *args, **kwargs)

        with mock.patch.object(subprocess.Popen, "communicate", late_for_claude):
            (verdict, error), log = self.call()
        self.assertIsNone(verdict)
        self.assertTrue(error, "a timeout is an error, not a verdict")
        self.assert_one_claude_and_clean(log)

    def test_a_start_failure_starts_one_claude_attempt_and_leaves_no_temp_folder(self):
        nobin = os.path.join(self.cfg, "nobin")  # an empty folder: no claude on PATH, so the start fails
        os.makedirs(nobin)
        with mock.patch.dict(os.environ, {"PATH": nobin}):
            (verdict, error), log = self.call()
        self.assertIsNone(verdict)
        self.assertTrue(error, "a start failure is an error, not a verdict")
        self.assert_one_claude_and_clean(log)

    # The isolation sweep. A judge call the app kills never runs its `finally`, so its isolation folder, which holds a copy
    # of the login credential, stays in the temp root. The next call removes the leftover folders with the judge prefix
    # whose age is past the command-hook-timeout row. These cases stub the model call, so the only starts counted are the
    # sweep's own, and the clock is FAKE_NOW.

    def judge_leftover(self, name, age):
        folder = os.path.join(self.sub, name)
        cred = os.path.join(folder, "config", dw.CREDENTIALS_FILENAME)
        write(cred, '{"leftover": "credential"}')
        for path in (cred, os.path.dirname(cred), folder):  # the folders last: a write inside a folder moves its mtime
            os.utime(path, (FAKE_NOW - age, FAKE_NOW - age))
        return folder

    def invoke_on_fake_clock(self):
        """One judge call, its model call stubbed to an ALLOW reply, the clock at FAKE_NOW: (verdict, error, stub)."""
        reply = _FakeCompletedProcess(0, json.dumps({"result": json.dumps({"verdict": "ALLOW"})}), "")
        stub = cost_probe.StubRun(result=reply)
        with mock.patch.object(dw._nowindow, "run", stub), mock.patch("time.time", return_value=FAKE_NOW):
            verdict, error = dw.invoke_model("P")
        return verdict, error, stub

    def test_judge_sweep_removes_an_old_leftover_folder(self):
        old, _young = judge_ages()
        leftover = self.judge_leftover(JUDGE_FOLDER_PREFIX + "old", old)
        self.invoke_on_fake_clock()
        self.assertFalse(os.path.exists(leftover),
                         "an old leftover judge folder survives a later call: the sweep did not remove it")

    def test_judge_sweep_keeps_a_young_leftover_folder(self):
        _old, young = judge_ages()
        leftover = self.judge_leftover(JUDGE_FOLDER_PREFIX + "young", young)
        self.invoke_on_fake_clock()
        self.assertTrue(os.path.isdir(leftover),
                        "a young judge folder, which may be another session's live call, was removed")

    def test_judge_sweep_leaves_other_prefixes_alone(self):
        old, _young = judge_ages()
        other = self.judge_leftover("other_tool_old", old)
        self.invoke_on_fake_clock()
        self.assertTrue(os.path.isdir(other),
                        "an old folder without the judge prefix was removed: the sweep reaches past its own folders")

    def test_judge_sweep_survives_a_folder_it_cannot_remove(self):
        old, _young = judge_ages()
        locked = self.judge_leftover(JUDGE_FOLDER_PREFIX + "locked", old)
        stale = self.judge_leftover(JUDGE_FOLDER_PREFIX + "stale", old)
        real_rmtree = shutil.rmtree

        def refuse_locked(path, *args, **kwargs):
            if os.path.abspath(path) != os.path.abspath(locked):
                return real_rmtree(path, *args, **kwargs)
            if kwargs.get("ignore_errors"):
                return None  # a removal that fails quietly leaves the folder where it is
            raise PermissionError("held open by another process")

        with mock.patch.object(shutil, "rmtree", refuse_locked):
            verdict, error, _stub = self.invoke_on_fake_clock()
        self.assertEqual((verdict, error), ({"verdict": "ALLOW"}, None),
                         "a leftover folder that cannot be removed fails the judge: %r" % ((verdict, error),))
        self.assertFalse(os.path.exists(stale),
                         "after one leftover folder could not be removed, the next old one was not swept")

    def test_judge_sweep_starts_no_child_process(self):
        old, _young = judge_ages()
        self.judge_leftover(JUDGE_FOLDER_PREFIX + "old", old)
        with cost_probe.children() as log:
            _verdict, _error, stub = self.invoke_on_fake_clock()
        self.assertEqual(log.argvs, [], "the sweep starts a child process: %r" % (log.argvs,))
        self.assertEqual(len(stub.calls), 1,
                         "one judge call makes one model run through _nowindow; it made %d" % len(stub.calls))

    def test_judge_sweep_lists_the_temp_root_once(self):
        old, young = judge_ages()
        self.judge_leftover(JUDGE_FOLDER_PREFIX + "old", old)
        self.judge_leftover(JUDGE_FOLDER_PREFIX + "young", young)
        root = os.path.abspath(self.sub)
        listed = []

        def counted(real):
            def listing(path=".", *args, **kwargs):
                if isinstance(path, str) and os.path.abspath(path) == root:
                    listed.append(path)
                return real(path, *args, **kwargs)
            return listing

        with mock.patch.object(os, "listdir", counted(os.listdir)), mock.patch.object(os, "scandir", counted(os.scandir)):
            self.invoke_on_fake_clock()
        self.assertEqual(len(listed), 1,
                         "one judge call lists the temp root %d times; the sweep makes one listing" % len(listed))


# --------------------------------------------------------------------------- CLI failure text
# A failed `claude -p` call can exit with empty stderr, and its cause sits in stdout's JSON envelope: the `result` text and
# `api_error_status`. The reason names both. The secret scrub covers the text (case_token_t5_failure_error_omits_token).

CLI_CAUSE = "not scoped to a workspace"
CLI_RESULT = "API Error: This API key is not scoped to a workspace. Contact your admin."
CLI_STATUS = 400  # kept out of CLI_RESULT, so a reason that names it has read the envelope's own field


def _cli_envelope(result, status=CLI_STATUS, is_error=True):
    """The envelope `claude -p --output-format json` prints for a call that failed in the API."""
    return json.dumps({"type": "result", "is_error": is_error, "result": result, "api_error_status": status})


def case_cli_failure_names_its_result_text():
    with scratch_config("cli-exit1"):
        verdict, error = _run_invoke({}, returncode=1, stdout=_cli_envelope(CLI_RESULT))
    check("cli_exit1: no verdict", verdict is None, verdict)
    check("cli_exit1: the reason names the result text", CLI_CAUSE in (error or ""), error)
    check("cli_exit1: the reason names the api status", str(CLI_STATUS) in (error or ""), error)


def case_cli_is_error_envelope_on_exit_zero():
    # An envelope with is_error true is a failed call even at exit 0: its reason names the result text, and its result
    # is never read as a verdict.
    with scratch_config("cli-exit0"):
        failed = _run_invoke({}, returncode=0, stdout=_cli_envelope(CLI_RESULT))
        allowed = _run_invoke({}, returncode=0, stdout=_cli_envelope(ALLOW_JSON))
    check("cli_exit0: the reason names the result text", CLI_CAUSE in (failed[1] or ""), failed)
    check("cli_exit0: an is_error result that reads as ALLOW is no verdict", allowed[0] is None, allowed)


def case_cli_failure_reason_stays_sane_without_json():
    # The reason is one line that names the exit code. It holds none of stdout: a fix that copied stdout would show a
    # traceback here, or the reply's words when the envelope is not an error.
    trace = "Traceback (most recent call last):\n  File \"cli.py\", line 3, in main\nValueError: upstream closed\n"
    with scratch_config("cli-nonjson"):
        _verdict, error = _run_invoke({}, returncode=1, stdout=trace)
    check("cli_nonjson: the reason is one line", bool(error) and "\n" not in error, repr(error))
    check("cli_nonjson: the reason names exit code 1", "exited 1" in (error or ""), repr(error))
    check("cli_nonjson: the reason holds no traceback", "Traceback" not in (error or ""), repr(error))
    reply = "The diff drops the guard, so the hook should flag it."
    with scratch_config("cli-prose"):
        _verdict, error = _run_invoke({}, returncode=1, stdout=_cli_envelope(reply, is_error=False))
    check("cli_prose: the reason holds none of the reply's words", "should flag it" not in (error or ""), repr(error))


def case_cli_failure_names_its_cause_in_the_alert():
    # The shared alert (judge_alert) is the line every judge hook prints on a failed call. It keeps the judge and outcome
    # pair that test_judge_fail_alert reads, and names the cause too.
    repo = make_repo("cli_failure_alert")
    write(os.path.join(repo, "CLAUDE.md"), "# Rules\n\nAlways X.\n")
    commit_all(repo)
    write(os.path.join(repo, "CLAUDE.md"), "# Rules\n\nAlways Y.\n")
    path = write_transcript(repo, [human_record("edit claude.md", T0), assistant_record(text="Done.")])
    hook = {"transcript_path": path, "cwd": repo}
    cli = _cli_envelope(CLI_RESULT)
    real_run = dw._nowindow.run  # git reads go through it too: only the model call gets the failed envelope

    def model_only(argv, **kwargs):
        if "--output-format" not in argv:
            return real_run(argv, **kwargs)
        return _FakeCompletedProcess(1, cli, "")

    del dw.JUDGE_FAILURES[:]
    try:
        with scratch_config("cli-alert"), mock.patch.object(dw._nowindow, "run", model_only):
            message = dw.run(hook, model_call=dw.invoke_model)
        alert = dw.judge_alert()
        printed = dw.with_judge_alert({"systemMessage": message}).get("systemMessage", "")
    finally:
        del dw.JUDGE_FAILURES[:]
    check("cli_alert: the printed systemMessage names the judge and its outcome",
          dw.JUDGE_ALERT_HEAD in printed and "decision watch error" in printed, printed)
    check("cli_alert: the shared alert names the cause", CLI_CAUSE in alert, alert)


def main():
    case_flag_unapproved()
    case_flag_deleted_protected_file()
    case_why_field_is_sanitized()
    case_allow_approved()
    case_outbound_alone_no_disk_change()
    case_missing_transcript()
    case_ordinary_turn()
    case_last_human_reader_skips_a_peer_record()
    case_not_a_repo()
    case_model_failure()
    case_incident_cap_same_session()
    case_early_exit_before_transcript_read()
    case_allow_verdict_cached_until_the_file_changes()
    case_unknown_is_never_cached()
    case_protected_file_committed_this_turn_is_judged()
    case_cache_key_holds_the_repo_and_a_bounded_read()
    case_judge_isolation_copies_credentials()
    case_invoke_model_argv()
    case_invoke_model_timeout_is_error()
    case_judge_call_line_per_call_after_the_verdict()
    case_e1_model_output_is_read_as_utf8()
    case_e2e_key_route_reaches_a_real_caller()
    case_e2e_no_key_control_fails_open()
    case_token_t1_file_reaches_child_env()
    case_token_t3_parent_env_not_passed_through()
    case_token_t4_no_usable_token_file_is_no_token()
    case_token_t5_failure_error_omits_token()
    case_token_t5_prose_reply_error_is_the_constant()
    case_token_encodings_read_as_the_bare_token()
    case_token_t10_undecodable_file_is_an_error()
    case_cli_failure_names_its_result_text()
    case_cli_is_error_envelope_on_exit_zero()
    case_cli_failure_reason_stays_sane_without_json()
    case_cli_failure_names_its_cause_in_the_alert()
    case_hook_key_falls_through_on_a_limit_error()
    case_hook_key_other_failures_are_not_retried()
    case_hook_key_limit_phrases_fall_through()
    case_hook_key_all_fail_goes_on_to_the_fallback()
    case_hook_key_rejected_400_reaches_the_token()
    case_hook_key_reject_reason_is_in_the_error()
    case_plain_failure_keeps_its_stderr_text()
    case_main_ordinary_turn()
    case_main_prints_the_config_report()
    case_main_powershell_config_report()
    case_main_powershell_unrelated_write_names_no_config()
    case_main_missing_transcript()
    case_main_stop_hook_active_stays_quiet()
    case_every_session_send_reads_as_a_peer_message()

    for case in (
        case_invoke_model_long_prompt_reaches_child_whole,
        case_invoke_model_prompt_bytes_reach_child_exact,
        case_invoke_model_full_path_start_reaches_the_fake,
        case_main_full_path_judge_start_reaches_the_fake,
        case_invoke_model_return_shape_pinned,
        case_parse_verdict_default_shape,
        case_parse_verdict_honours_a_custom_shape,
        case_parse_verdict_is_the_one_home,
        case_parse_verdict_no_json_error_is_the_constant,
        case_invoke_model_custom_shape_end_to_end,
        case_argv_bad_combinations_fall_back_to_invoke_model,
        case_bad_flag_runs_the_default_model_call,
        case_emit_prompt_prints_needs_model_and_calls_no_model,
        case_emit_prompt_is_silent_when_nothing_is_due,
        case_emit_prompt_missing_transcript_never_asks_for_a_model,
        case_model_text_flag_prints_flag_and_calls_no_model,
        case_model_text_allow_is_silent_and_cached,
        case_model_text_without_a_verdict_is_unknown_never_a_pass,
        case_model_error_is_unknown_cut_to_200_and_not_cached,
        case_emit_prompt_runs_with_dash_I_as_the_mod_spawns_it,
        case_default_path_still_calls_claude_without_a_flag,
        case_model_text_after_a_cached_verdict_says_verdict_lost,
        case_model_error_after_a_cached_verdict_is_not_silent,
        case_phase_one_prints_a_key_for_the_evidence_it_judged,
        case_phase_two_with_a_moved_key_reads_unknown_never_allow,
        case_phase_two_with_the_same_key_stays_silent_on_allow,
        case_split_output_carries_the_config_notice_apart_from_the_verdict,
        case_unread_fallback_is_named_when_dw_real_config_dir_is_unset,
        case_unread_offset_line_is_collected_when_dw_real_config_dir_is_unset,
        case_unread_dst_forward_line_is_collected_under_cst,
        case_unread_dst_reverse_line_stays_out_under_cst,
        case_unread_dst_forward_line_is_collected_under_utc,
        case_unread_dst_reverse_line_stays_out_under_utc,
        case_unread_fallback_dst_forward_line_is_collected_under_cst,
        case_unread_fallback_dst_reverse_line_stays_out_under_cst,
        case_unread_fallback_dst_forward_line_is_collected_under_utc,
        case_unread_fallback_dst_reverse_line_stays_out_under_utc,
        case_unread_zone_less_line_reads_as_local_under_cst,
        case_parse_verdict_reads_a_places_reply,
        case_parse_verdict_places_gives_an_error_for_every_other_reply,
    ):
        run_case(case)
    if not cost_probe.run_class(CostTests):
        FAILED.append("CostTests")

    if FAILED:
        print("test_decision_watch FAIL: %d failing check(s)" % len(FAILED))
        return 1
    print("test_decision_watch PASS: all checks right, %d skipped" % len(SKIPPED))
    return 0


if __name__ == "__main__":
    sys.exit(main())
