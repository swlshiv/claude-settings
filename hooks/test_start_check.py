#!/usr/bin/env python3
"""Cases for hooks/start_check.py, the SessionStart hook. On a startup it flags the session with additionalContext
when the machine is full (decision machine-load-brake). It flags no model: a Haiku start is not flagged (decision
start-checks-after-call). It never stops a session: its one line carries no continue key and no stopReason key. Stdlib only. Run it from the
repository root:

    python3 hooks/test_start_check.py

Each case runs the hook as a subprocess, as Claude Code runs it: the SessionStart payload on stdin, the flag read back
from stdout, the exit code read back. A driver patches the load reading, the cloud check and process spawning in
hooks/guard.py, then runs the hook file, so no case reads the real machine load. A case that expects silence first
checks that the same reading at startup prints one flag, so a hook that never ran cannot pass as silent.

It also covers hooks/start_session_audit.py, the PostToolUse audit of a start_session call. It flags a start when the
calling session's handoff is unread, when a lane start names Opus or Fable with no owner grant, or when a cloud lane's brief
gives no lane branch (CloudLaneBriefBranch). The cases here pin that
a Haiku start gets no flag for its model in either hook, and that the audit does not stop such a start when the handoff
is read.

Its UserPromptSubmit side blocks a started session's prompts when its model is above Sonnet, unless the start call with the
session's first prompt or the owner's typed grant before that call named the model (StartedSessionFirstPrompt). Its
SessionStart side records the started session's model in one state file (CostProof). A started session's first prompt
with a `Step:` or `PR:` line gets the parts it lacks (FirstPromptFill).
"""
import collections
import json
import os
import shutil
import subprocess
from datetime import datetime, timezone
import sys
import tempfile
import types
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
HOOK = os.path.join(HERE, "start_check.py")
AUDIT = os.path.join(HERE, "start_session_audit.py")
sys.path.insert(0, os.path.join(HERE, "..", "lint"))
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
RUN_FOLDER = _test_temp.run_folder()
sys.path.insert(0, HERE)
import git_reads  # noqa: E402  the one home of the layout extras path
import guard  # noqa: E402  the one home of the load reading, the cloud check and the model floor (hooks/guard.py)
import precompact_handoff  # noqa: E402  the one home of the handoff and re-read flag paths
import start_check  # noqa: E402  the one home of the remedy text the flag emits (hooks/start_check.py)
import shared_names  # noqa: E402  the one home of the repo name and the lane switch line
import limits  # noqa: E402  the one reader of the hook cap (hooks/limits.json)
import override  # noqa: E402  the one reader of a model name in an owner turn (model_mentions, latest_owner_text)
import test_guard_inject as inject_cases  # noqa: E402  the one home of the step store and the gh stub of the brief fill
import test_ruled_store as ruled_fixture  # noqa: E402  the git fixture helpers, the one home (lint/test_ruled_store.py)

START_TOOL = "mcp__ccd_session__start_session"  # the tool a caller starts a session with
START_LANE_TOOL = "mcp__start-lane__start_lane"  # the tool the start-lane mod starts a session with (mods/start-lane)
RESTART_LANE_TOOL = "mcp__x__restart_lane"  # a tool whose name only ends in start_lane: no start call
CALLER = "start-check-caller"  # the session that called start_session to start SESSION
FABLE = "claude-fable-5-1"
HOOK_WAIT = 120  # a hang guard for the subprocess; no assert reads it
SESSION = "start-check-cases"  # the session id every payload here carries, and the one whose handoff a case leaves unread
ABSENT = object()  # a payload with no such key
FULL = {"memory_pct": 96.0, "disk_free_gb": 50.0, "disk_total_gb": 100.0}
BUSY = {"memory_pct": 90.0, "disk_free_gb": 50.0, "disk_total_gb": 100.0}
NORMAL = {"memory_pct": 40.0, "disk_free_gb": 50.0, "disk_total_gb": 100.0}
UNREAD = {"memory_pct": None, "disk_free_gb": None, "disk_total_gb": None}
HAIKU = "claude-haiku-5-5"
SONNET = "claude-sonnet-5-5"
OPUS = "claude-opus-5-1"
ABOVE_SONNET = ((OPUS, "opus"), (FABLE, "fable"))  # the models the first-prompt block judges, with the word its reason names
HOST_WRAP = (  # the text a host adds around a started session's first prompt: the shape of a real started session's first
    "<system-reminder>\n"  # user record (a worktree reminder, a Background block, "Task:" before the prompt, a notes line after)
    "You are operating in a git worktree.\n"
    "Worktree path: /work/example-repo/.claude/worktrees/example-lane-a1b2c3\n"
    "Worktree name: example-lane-a1b2c3\n"
    "</system-reminder>\n\n"
    "Background (from the session that started this one):\n"
    "An example lane paused at a usage limit and resumes from its handoff.\n\n"
    "Task:\n%s\n\n"
    "Shared notes folder for this group of sessions (outside the repo): /work/example-notes. Read the siblings' notes there.\n"
)  # %s is the prompt the caller's start_session call holds
MODEL_DECISION = "agent-model-cap"
LOAD_DECISION = "machine-load-brake"
LANE_LINE = "Lane brief:"  # a lane is a session whose task opens with this line
NO_WORK = ("no work", "do nothing", "not do any work")
OWNER_WITHOUT_LINE = ("without the line", "without that line", "no such line", "lacks the line")
OWNER_GOES_ON = ("goes on", "carries on", "may go on", "continues")
STOP_WORDS = ("stop it", "interrupt_session", "archive_session")  # the audit's remedy: the caller ends the new session
Run = collections.namedtuple("Run", "code out err")

# The driver runs as `python3 -c`. It patches guard before the hook file runs. It writes SPAWN to stderr when a
# process is started, and READ when the hook reads the load. A hook that is absent makes runpy raise, so the run
# exits 1 with no stdout. A name in the payload's "hide" list is made unimportable, so an import of it fails.
DRIVER = r'''
import json, os, runpy, subprocess, sys
hooks, hook = os.environ["START_CHECK_HOOKS"], os.environ["START_CHECK_HOOK"]
patch = json.loads(os.environ["START_CHECK_PATCH"])


def refuse(*args, **kwargs):
    sys.stderr.write("SPAWN\n")
    raise OSError("a process was started")


class Logged(subprocess.Popen):
    def __init__(self, args, *rest, **kwargs):
        sys.stderr.write("SPAWN\n")
        super().__init__(args, *rest, **kwargs)


# "allow_spawn" lets a process run and still logs it, for a case whose hook must read git or gh.
subprocess.Popen = Logged if patch.get("allow_spawn") else refuse
os.system = refuse
os.popen = refuse
sys.path.insert(0, hooks)
hidden = patch.get("hide", [])
for name in hidden:
    sys.modules[name] = None
if "guard" not in hidden:
    import guard
    real_read_load = guard.read_load


    def read_load():
        sys.stderr.write("READ\n")
        if patch.get("read_error"):
            raise OSError("the probe read failed")
        if "reading" in patch:
            return patch["reading"]
        return real_read_load()


    guard.read_load = read_load
    guard.is_cloud = lambda: bool(patch.get("cloud"))
    if "load_full" in patch:
        guard.load_full = lambda reading: list(patch["load_full"])
ghosts = patch.get("ghost", [])
if ghosts:
    real_listdir = os.listdir


    def listdir(path="."):
        names = real_listdir(path)
        return list(names) + list(ghosts) if str(path).endswith("start-check") else names


    os.listdir = listdir
if patch.get("import_watch"):
    import builtins
    real_import = builtins.__import__


    def watched_import(name, *args, **kwargs):
        if name == "guard":
            sys.stderr.write("IMPORT guard\n")
        return real_import(name, *args, **kwargs)


    builtins.__import__ = watched_import
code = 0
try:
    runpy.run_path(hook, run_name="__main__")
except SystemExit as exc:
    code = exc.code
sys.exit(code)
'''


def tearDownModule():
    shutil.rmtree(RUN_FOLDER, ignore_errors=True)


def new_case():
    """One folder per case under the run folder, with an empty cwd and a home that holds the config folder."""
    case = tempfile.mkdtemp(dir=RUN_FOLDER)
    os.makedirs(os.path.join(case, "home"))
    os.makedirs(os.path.join(case, "cwd"))
    return case


def run_hook(case, stdin_text, patch=None, cloud=False, hook=HOOK, extra_env=None):
    # No git or gh variable of the caller may point a read at another repository.
    env = {key: value for key, value in os.environ.items()
           if key not in ruled_fixture.STRIPPED + ("GH_REPO", "GH_TOKEN", "GITHUB_TOKEN", "GH_HOST")}
    env.pop("CLAUDE_CODE_REMOTE", None)
    if cloud:
        env["CLAUDE_CODE_REMOTE"] = "true"
    home = os.path.join(case, "home")
    env.update({"HOME": home, "USERPROFILE": home, "CLAUDE_CONFIG_DIR": os.path.join(home, ".claude"),
                "PYTHONDONTWRITEBYTECODE": "1", "START_CHECK_HOOKS": HERE, "START_CHECK_HOOK": hook,
                "START_CHECK_PATCH": json.dumps(dict(patch or {}, cloud=cloud))})
    env.update(extra_env or {})
    proc = subprocess.run([sys.executable, "-c", DRIVER], input=stdin_text.encode("utf-8"),
                          cwd=os.path.join(case, "cwd"), env=env, capture_output=True, timeout=HOOK_WAIT)
    return Run(proc.returncode, proc.stdout.decode("utf-8", "replace"), proc.stderr.decode("utf-8", "replace"))


def payload_text(case, source="startup", model=ABSENT, transcript=ABSENT, session=SESSION):
    body = {"session_id": session, "cwd": os.path.join(case, "cwd"), "hook_event_name": "SessionStart"}
    if source is not ABSENT:
        body["source"] = source
    if model is not ABSENT:
        body["model"] = model
    if transcript is not ABSENT:
        body["transcript_path"] = transcript
    return json.dumps(body)


def owner_transcript(case, text):
    """A transcript under the case folder whose last owner turn is `text`, then one reply from Claude, as Claude Code
    writes it. guard.owner_names_model reads the owner's words from it."""
    path = os.path.join(case, "transcript.jsonl")
    records = [{"type": "user", "message": {"role": "user", "content": text}},
               {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": "Ok."}]}}]
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("".join(json.dumps(record) + "\n" for record in records))
    return path


def audit_payload_text(case, model, transcript=ABSENT):
    """A PostToolUse payload for a start_session call that started a session, as the desktop app sends it to
    hooks/start_session_audit.py."""
    body = {"session_id": SESSION, "cwd": os.path.join(case, "cwd"), "hook_event_name": "PostToolUse",
            "tool_name": "mcp__ccd_session__start_session", "tool_input": {"model": model, "prompt": "Run the audit."},
            "tool_response": "Started session session_newcase01."}
    if transcript is not ABSENT:
        body["transcript_path"] = transcript
    return json.dumps(body)


def leave_handoff_unread(case):
    """The calling session's handoff, unread: the re-read flag and the handoff file, at the paths the handoff module
    names (precompact_handoff, the one home of them), under the case's config folder. The audit flags only this."""
    with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": os.path.join(case, "home", ".claude")}):
        paths = (precompact_handoff.reread_flag_path(SESSION), precompact_handoff.handoff_path(SESSION))
    for path in paths:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("handoff\n")


def audit_run(model, text, unread):
    """The audit's run on a start on `model`, with the owner's last typed turn `text` in the transcript the payload
    names, and the calling session's handoff unread or not. The audit reads the handoff, not the turn."""
    case = new_case()
    transcript = owner_transcript(case, text)
    if unread:
        leave_handoff_unread(case)
    return run_hook(case, audit_payload_text(case, model, transcript), hook=AUDIT)


def flag_of(test, run, cause):
    """The additionalContext of the one flag line the run printed. The line is the flag shape: a SessionStart
    hookSpecificOutput, and no continue key and no stopReason key. The run exits 0."""
    lines = [line for line in run.out.splitlines() if line.strip()]
    test.assertEqual(len(lines), 1, "%s: want one flag line on stdout, got %d (exit %s)" % (cause, len(lines), run.code))
    try:
        out = json.loads(lines[0])
    except ValueError:
        test.fail("%s: the flag line is not JSON: %r" % (cause, lines[0]))
    test.assertTrue(isinstance(out, dict) and "hookSpecificOutput" in out,
                    "%s: the line is not the flag shape, which has hookSpecificOutput: %r" % (cause, lines[0]))
    test.assertNotIn("continue", out, "%s: the flag line carries a continue key, which the flag shape forbids" % cause)
    test.assertNotIn("stopReason", out, "%s: the flag line carries a stopReason key, which the flag shape forbids" % cause)
    test.assertEqual(sorted(out), ["hookSpecificOutput"],
                     "%s: the flag line has keys %r, want hookSpecificOutput only" % (cause, sorted(out)))
    hso = out["hookSpecificOutput"]
    test.assertTrue(isinstance(hso, dict) and hso.get("hookEventName") == "SessionStart",
                    "%s: hookSpecificOutput does not name SessionStart: %r" % (cause, hso))
    context = hso.get("additionalContext")
    test.assertTrue(isinstance(context, str) and context, "%s: hookSpecificOutput has no additionalContext text" % cause)
    test.assertEqual(run.code, 0, "%s: want exit 0, got %s" % (cause, run.code))
    return context


def assert_flag_facts(test, context, named, decision, cause):
    """The facts the flag text carries. The model or the reading and the decision are named as they are. A lane is a
    session whose first message gives a task that opens with the `Lane brief:` line: it does no work and tells its parent. A session
    without the line goes on. A parent_session_id alone is no test of a lane (decision start-checks-after-call), so every
    sentence that states the no-work rule must name the line. No session tag decides (decision lease). The clauses are
    pinned by key tokens, not wording."""
    lower = context.lower()
    test.assertIn(named, context, "%s: the flag does not name %r" % (cause, named))
    test.assertIn(decision, context, "%s: the flag does not name the decision %s" % (cause, decision))
    test.assertIn(LANE_LINE, context, "%s: the flag does not name the brief line %s" % (cause, LANE_LINE))
    test.assertIn("first message", lower, "%s: the flag does not say where the brief line stands" % cause)
    test.assertIn("task opens with", lower, "%s: the flag reads a brief line quoted later in the message as a lane's" % cause)
    test.assertNotIn("cs-build", context, "%s: the flag tells a lane by a session tag" % cause)
    test.assertTrue(any(token in lower for token in NO_WORK), "%s: the flag does not say a lane does no work" % cause)
    test.assertIn("parent", lower.replace("parent_session_id", ""),
                  "%s: the flag does not say a lane tells its parent" % cause)
    test.assertTrue(any(token in lower for token in OWNER_WITHOUT_LINE),
                    "%s: the flag does not say a session without the line is the owner's" % cause)
    test.assertTrue(any(token in lower for token in OWNER_GOES_ON),
                    "%s: the flag does not say a session without the line goes on" % cause)
    for sentence in lower.replace(";", ".").split("."):
        if any(token in sentence for token in NO_WORK):
            test.assertIn(LANE_LINE.lower(), sentence,
                          "%s: the no-work rule hangs on a test other than %s: %r" % (cause, LANE_LINE, sentence.strip()))


def assert_silent(test, run, cause):
    """No stdout, exit 0, and no traceback: the hook fails open."""
    test.assertEqual(run.out.strip(), "", "%s: want no stdout, got %r" % (cause, run.out))
    test.assertEqual(run.code, 0, "%s: want exit 0, got %s" % (cause, run.code))
    test.assertNotIn("Traceback", run.err, "%s: the hook raised an error" % cause)


def assert_fails_open(test, run, cause):
    """No stdout and exit 0. stderr may carry one line, and no more."""
    test.assertEqual(run.out.strip(), "", "%s: want no stdout, got %r" % (cause, run.out))
    test.assertEqual(run.code, 0, "%s: want exit 0, got %s" % (cause, run.code))
    lines = [line for line in run.err.splitlines() if line.strip()]
    test.assertLessEqual(len(lines), 1, "%s: stderr has %d lines, want at most one" % (cause, len(lines)))


def flag_text_or_silence(test, run, cause):
    """The additionalContext of the one flag the run printed, or "" when it printed none. Either way the exit is 0."""
    test.assertEqual(run.code, 0, "%s: want exit 0, got %s" % (cause, run.code))
    if not run.out.strip():
        return ""
    return flag_of(test, run, cause)


def audit_text(test, run, cause):
    """The additionalContext of the PostToolUse flag the audit printed, or "" when it printed none. The exit is 0."""
    test.assertEqual(run.code, 0, "%s: want exit 0, got %s" % (cause, run.code))
    lines = [line for line in run.out.splitlines() if line.strip()]
    test.assertLessEqual(len(lines), 1, "%s: want at most one flag line, got %d" % (cause, len(lines)))
    if not lines:
        return ""
    try:
        out = json.loads(lines[0])
    except ValueError:
        test.fail("%s: the flag line is not JSON: %r" % (cause, lines[0]))
    hso = out.get("hookSpecificOutput") if isinstance(out, dict) else None
    test.assertTrue(isinstance(hso, dict) and hso.get("hookEventName") == "PostToolUse",
                    "%s: the flag is not a PostToolUse flag: %r" % (cause, lines[0]))
    context = hso.get("additionalContext")
    test.assertTrue(isinstance(context, str) and context, "%s: the flag has no additionalContext text" % cause)
    return context


def listing(root):
    """Every folder and file under root, relative to it, so a write of any name shows."""
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        for name in dirnames + filenames:
            found.append(os.path.relpath(os.path.join(dirpath, name), root))
    return sorted(found)


def files_under(root):
    """Every file under root, as a set of paths, so a write of any file shows."""
    found = set()
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in filenames:
            found.add(os.path.join(dirpath, name))
    return found


def files_holding(root, *words):
    """The files under root whose text, read in lower case, holds every word."""
    found = []
    for path in sorted(files_under(root)):
        with open(path, encoding="utf-8", errors="replace") as handle:
            text = handle.read().lower()
        if all(word in text for word in words):
            found.append(path)
    return found


def write_lines(path, records):
    """A JSON-lines file at path, one record a line, as Claude Code writes a transcript."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("".join(json.dumps(record) + "\n" for record in records))
    return path


def started_transcript(case, session=SESSION):
    """The started session's transcript. Line 1 is the derived-from line a start_session call writes: the caller's id under
    sessions[0].id, with via "launch" (the shape a transcript on disk holds)."""
    return write_lines(os.path.join(case, "home", ".claude", "projects", "started-project", session + ".jsonl"), [
        {"type": "derived-from", "v": 1, "sessionId": session,
         "sessions": [{"type": "claude_code_session", "id": CALLER, "via": "launch", "started": session}]}])


def owner_session_transcript(case):
    """A session the owner opened: its transcript has no derived-from line, so it has no caller."""
    return write_lines(os.path.join(case, "home", ".claude", "projects", "owner-project", SESSION + ".jsonl"),
                       [{"type": "user", "message": {"role": "user", "content": "Start the work."}}])


def caller_steps(case, steps):
    """The caller's transcript, one record a step, in order. ("owner", text) is the owner's typed turn. ("start", prompt,
    model[, tool]) is the caller's start call with that prompt, naming `model` (ABSENT names none), on `tool` (the desktop
    start_session when no tool is given)."""
    records = []
    for index, step in enumerate(steps):
        if step[0] == "owner":
            records.append({"type": "user", "message": {"role": "user", "content": step[1]}})
            continue
        _, prompt, model = step[:3]
        tool = step[3] if len(step) > 3 else START_TOOL
        tool_input = {"initiation": "user_asked", "prompt": prompt}
        if model is not ABSENT:
            tool_input["model"] = model
        records.append({"type": "assistant", "message": {"role": "assistant", "content": [
            {"type": "tool_use", "id": "toolu_start%02d" % index, "name": tool, "input": tool_input}]}})
    return write_lines(os.path.join(case, "home", ".claude", "projects", "caller-project", CALLER + ".jsonl"), records)


def caller_transcript(case, owner_text, named):
    """The caller's transcript: the owner's typed turn (when owner_text is set), then a start_session call with prompt
    "Start the work." that names `named` as its model, or names none when named is ABSENT."""
    steps = [("owner", owner_text)] if owner_text is not None else []
    return caller_steps(case, steps + [("start", "Start the work.", named)])


def start_record(case, running, steps=None, session=SESSION, patch=None):
    """A started session's SessionStart on model `running` (ABSENT leaves the model field out). Its transcript names the
    caller (CALLER). `steps` writes the caller's transcript (caller_steps); None writes none. Returns the started
    transcript's path."""
    transcript = started_transcript(case, session)
    if steps is not None:
        caller_steps(case, steps)
    run_hook(case, payload_text(case, model=running, transcript=transcript, session=session),
             dict({"reading": NORMAL}, **(patch or {})))
    return transcript


def prompt_text(case, transcript, prompt="Start the work.", session=SESSION):
    """A UserPromptSubmit payload for the session, as Claude Code sends it: its prompt text and its transcript."""
    return json.dumps({"session_id": session, "cwd": os.path.join(case, "cwd"), "hook_event_name": "UserPromptSubmit",
                       "prompt": prompt, "transcript_path": transcript})


def prompt_run(case, transcript, prompt="Start the work.", session=SESSION):
    """The run of one UserPromptSubmit of the session."""
    return run_hook(case, prompt_text(case, transcript, prompt, session))


def judged_prompts(case, running, named=ABSENT, owner_text=None, prompts=1, owner_session=False, texts=None, wrap=False,
                   tool=START_TOOL):
    """Start SESSION on model `running`, then send it its prompts: `texts` gives each prompt's text (default "Start the work."
    `prompts` times). Unless owner_session, the session is a started one: the caller's transcript holds the owner's turn
    `owner_text` (when set) and the start call on `tool` (naming `named`, or none). `wrap` sends each prompt inside HOST_WRAP,
    the text a host adds around it. Returns the run of each prompt."""
    texts = texts or ["Start the work."] * prompts
    if wrap:
        texts = [HOST_WRAP % text for text in texts]
    if owner_session:
        transcript = owner_session_transcript(case)
        run_hook(case, payload_text(case, model=running, transcript=transcript), {"reading": NORMAL})
    else:
        steps = [("owner", owner_text)] if owner_text is not None else []
        transcript = start_record(case, running, steps + [("start", "Start the work.", named, tool)])
    return [prompt_run(case, transcript, text) for text in texts]


def log_text(case):
    """The text of the guard.log under the case's config folder, "" when no line was written yet."""
    path = os.path.join(case, "home", ".claude", "guard.log")
    if not os.path.isfile(path):
        return ""
    with open(path, encoding="utf-8", errors="replace") as handle:
        return handle.read()


def assert_open_and_unknown_logged(test, case, run, before, cause):
    """The prompt goes through, and the run logs an unknown: the text guard.log gained since `before`."""
    assert_not_blocked(test, run, cause)
    after = log_text(case)
    added = after[len(before):] if after.startswith(before) else after
    test.assertIn("unknown", added.lower(), "%s: no unknown line was logged to guard.log" % cause)


def assert_matched_quietly(test, case, run, before, cause):
    """The prompt goes through and logs no unknown since `before`: its start call matched it."""
    assert_not_blocked(test, run, cause)
    after = log_text(case)
    added = after[len(before):] if after.startswith(before) else after
    test.assertNotIn("unknown", added.lower(), "%s: the prompt matched no start call, and an unknown was logged" % cause)


def write_owner_override(case, kind):
    """The owner's override under the started session's id, written where the hook reads it: "timed" lifts every prompt
    until it ends, "once" lifts one act. Returns the override file's path."""
    with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": os.path.join(case, "home", ".claude")}):
        path = override._path(SESSION)
        override._write_override(SESSION, path, kind, datetime(9999, 12, 31, tzinfo=timezone.utc))
    return path


def block_reason(test, run, cause):
    """The reason of the block the run printed, or None when it printed no block. A block is one JSON line whose decision
    is block; the run exits 0."""
    test.assertEqual(run.code, 0, "%s: want exit 0, got %s" % (cause, run.code))
    lines = [line for line in run.out.splitlines() if line.strip()]
    test.assertLessEqual(len(lines), 1, "%s: want at most one stdout line, got %d" % (cause, len(lines)))
    if not lines:
        return None
    try:
        out = json.loads(lines[0])
    except ValueError:
        test.fail("%s: the stdout line is not JSON: %r" % (cause, lines[0]))
    if not isinstance(out, dict) or out.get("decision") != "block":
        return None
    return str(out.get("reason", ""))


def assert_blocked(test, run, cause):
    """The block reason of the run. The prompt must be blocked."""
    reason = block_reason(test, run, cause)
    test.assertIsNotNone(reason, "%s: the prompt was not blocked, stdout %r" % (cause, run.out))
    return reason


def assert_not_blocked(test, run, cause):
    """No block on the run: the prompt goes through, and the hook raised no error."""
    reason = block_reason(test, run, cause)
    test.assertIsNone(reason, "%s: the prompt was blocked: %r" % (cause, reason))
    test.assertNotIn("Traceback", run.err, "%s: the hook raised an error" % cause)


class StartupLoadBrake(unittest.TestCase):
    def test_full_memory_at_startup_flags_once_naming_the_reading(self):
        case = new_case()
        run = run_hook(case, payload_text(case), {"reading": FULL})
        context = flag_of(self, run, "startup on a full memory reading")
        want = guard.load_full(FULL)
        self.assertTrue(want, "scope: guard.load_full calls the full memory reading normal, so there is no text to expect")
        assert_flag_facts(self, context, want[0], LOAD_DECISION, "startup on a full memory reading")

    def test_full_disk_at_startup_flags_once_naming_the_reading(self):
        case = new_case()
        disk = {"memory_pct": 40.0, "disk_free_gb": 4.9, "disk_total_gb": 100.0}
        run = run_hook(case, payload_text(case), {"reading": disk})
        context = flag_of(self, run, "startup on a disk with 4.9 GB free of 100 GB")
        want = guard.load_full(disk)
        self.assertTrue(want, "scope: guard.load_full calls 4.9 GB free of 100 GB normal, so there is no text to expect")
        assert_flag_facts(self, context, want[0], LOAD_DECISION, "startup on a full disk")

    def test_disk_full_line_is_the_smaller_of_fifteen_percent_and_five_gb(self):
        # The owner's full line (19:34 CST Dec 13 2026): 15% of the disk or 5 GB, whichever is less. On a 40 GB disk 15% is 6 GB,
        # so the line is 5 GB: 4.9 GB free is full, 5.5 GB free is not.
        case = new_case()

        def small(free):
            return {"memory_pct": 40.0, "disk_free_gb": free, "disk_total_gb": 40.0}

        scope = run_hook(case, payload_text(case), {"reading": small(4.9)})
        flag_of(self, scope, "scope: startup on a 40 GB disk with 4.9 GB free")
        subject = run_hook(case, payload_text(case), {"reading": small(5.5)})
        assert_silent(self, subject, "startup on a 40 GB disk with 5.5 GB free, above the 5 GB line")

    def test_disk_full_line_on_a_drive_under_33_gb_is_fifteen_percent(self):
        # On a 30 GB disk 15% is 4.5 GB, the smaller term: 4.0 GB free is full, 4.8 GB free is not.
        case = new_case()

        def small(free):
            return {"memory_pct": 40.0, "disk_free_gb": free, "disk_total_gb": 30.0}

        scope = run_hook(case, payload_text(case), {"reading": small(4.0)})
        flag_of(self, scope, "scope: startup on a 30 GB disk with 4.0 GB free")
        subject = run_hook(case, payload_text(case), {"reading": small(4.8)})
        assert_silent(self, subject, "startup on a 30 GB disk with 4.8 GB free, above the 4.5 GB line")

    def test_memory_exactly_at_the_full_line_is_not_full(self):
        # The full point is memory over 90% (owner 16:41 CST Dec 10 2026, hooks/limits.json row memory-full).
        case = new_case()
        scope = run_hook(case, payload_text(case), {"reading": dict(NORMAL, memory_pct=90.1)})
        flag_of(self, scope, "scope: startup at 90.1% memory")
        subject = run_hook(case, payload_text(case), {"reading": dict(NORMAL, memory_pct=90.0)})
        assert_silent(self, subject, "startup at 90.0% memory, the full line itself")

    def test_memory_just_under_the_full_line_is_silent(self):
        """A startup at 89.9% memory is silent: the full point is over 90%, so 89.9% is busy at most, never full."""
        case = new_case()
        subject = run_hook(case, payload_text(case), {"reading": dict(NORMAL, memory_pct=89.9)})
        assert_silent(self, subject, "startup at 89.9% memory, under the full point 90%")

    def test_busy_machine_is_not_braked_at_startup(self):
        case = new_case()
        scope = run_hook(case, payload_text(case), {"reading": FULL})
        flag_of(self, scope, "scope: startup on a full reading")
        subject = run_hook(case, payload_text(case), {"reading": BUSY})
        assert_silent(self, subject, "startup on a busy reading at 90% memory")

    def test_unread_reading_prints_nothing(self):
        case = new_case()
        scope = run_hook(case, payload_text(case), {"reading": FULL})
        flag_of(self, scope, "scope: startup on a full reading")
        subject = run_hook(case, payload_text(case), {"reading": UNREAD})
        assert_silent(self, subject, "startup on a reading with no value read")

    def test_read_error_prints_nothing_and_exits_zero(self):
        case = new_case()
        scope = run_hook(case, payload_text(case), {"reading": FULL})
        flag_of(self, scope, "scope: startup on a full reading")
        subject = run_hook(case, payload_text(case), {"read_error": True})
        assert_silent(self, subject, "startup when the load read raises")

    def test_one_unread_value_does_not_hide_a_full_value(self):
        case = new_case()
        reading = {"memory_pct": 97.0, "disk_free_gb": None, "disk_total_gb": None}
        run = run_hook(case, payload_text(case), {"reading": reading})
        context = flag_of(self, run, "startup with memory 97% and the disk unread")
        want = guard.load_full(reading)
        self.assertTrue(want, "scope: guard.load_full calls memory 97% with the disk unread full, so there is no text to expect")
        self.assertIn(want[0], context, "startup with memory 97%% and the disk unread: the flag does not name %r" % want[0])

    def test_a_reading_that_is_not_a_dict_prints_nothing(self):
        case = new_case()
        scope = run_hook(case, payload_text(case), {"reading": FULL})
        flag_of(self, scope, "scope: startup on a full reading")
        subject = run_hook(case, payload_text(case), {"reading": "full"})
        assert_silent(self, subject, "startup when the load read returns a string")

    def test_flag_text_comes_from_guard_load_full(self):
        # The hook takes its words from guard.load_full, one home, so the probe text must reach the flag.
        case = new_case()
        run = run_hook(case, payload_text(case), {"reading": NORMAL, "load_full": ["probe reading text"]})
        context = flag_of(self, run, "startup where guard.load_full returns a probe reading")
        self.assertIn("probe reading text", context, "the flag does not carry the text guard.load_full returned")

    def test_remedy_first(self):
        # The remedy says what the session does and the readings say why. A reader that stops at the head must see the remedy.
        case = new_case()
        run = run_hook(case, payload_text(case), {"reading": FULL})
        context = flag_of(self, run, "startup on a full memory reading")
        want = guard.load_full(FULL)
        self.assertTrue(want, "scope: guard.load_full calls the full memory reading normal, so there is no reading text to order")
        remedy = start_check.LANE_AND_OWNER
        self.assertIn(remedy, context, "the flag does not carry the remedy text start_check emits, whole")
        self.assertIn(want[0], context, "the flag does not carry the reading text guard.load_full returned")
        self.assertLess(context.index(remedy), context.index(want[0]),
                        "the remedy comes after the reading in the flag: %r" % context)


    def test_the_brief_line_it_names_opens_every_lane_brief(self):
        # The flag names the marker lane_brief_line writes, from its one home, so a change of the marker reaches the text.
        import shared_names
        self.assertTrue(shared_names.lane_brief_line("example-step", "example").startswith(LANE_LINE),
                        "scope: a lane's brief line does not open with %s" % LANE_LINE)
        self.assertIn("`%s`" % shared_names.LANE_BRIEF_MARKER, start_check.LANE_AND_OWNER,
                      "the flag text does not name the marker shared_names holds")


class BrakeOnlyAtStartup(unittest.TestCase):
    def test_resume_compact_clear_and_fork_print_nothing_on_a_full_machine(self):
        case = new_case()
        scope = run_hook(case, payload_text(case, source="startup"), {"reading": FULL})
        flag_of(self, scope, "scope: startup on a full reading")
        for source in ("resume", "compact", "clear", "fork"):
            with self.subTest(source=source):
                run = run_hook(case, payload_text(case, source=source), {"reading": FULL})
                assert_silent(self, run, "source %s on a full reading" % source)

    def test_a_payload_with_no_source_prints_nothing(self):
        case = new_case()
        scope = run_hook(case, payload_text(case), {"reading": FULL})
        flag_of(self, scope, "scope: startup on a full reading")
        subject = run_hook(case, payload_text(case, source=ABSENT), {"reading": FULL})
        assert_silent(self, subject, "a payload with no source key on a full reading")


class CloudSession(unittest.TestCase):
    def test_a_cloud_session_is_never_braked(self):
        case = new_case()
        scope = run_hook(case, payload_text(case), {"reading": FULL})
        flag_of(self, scope, "scope: startup on a full reading, not cloud")
        subject = run_hook(case, payload_text(case), {"reading": FULL}, cloud=True)
        assert_silent(self, subject, "startup on a full reading in a cloud session")

    def test_cloud_session_skips_the_brake_on_haiku_too(self):
        case = new_case()
        scope = run_hook(case, payload_text(case, model=HAIKU), {"reading": FULL})
        flag_of(self, scope, "scope: non-cloud startup on model %s and a full reading" % HAIKU)
        subject = run_hook(case, payload_text(case, model=HAIKU), {"reading": FULL}, cloud=True)
        assert_silent(self, subject, "cloud startup on model %s and a full reading" % HAIKU)
        scope = run_hook(case, payload_text(case, model=SONNET), {"reading": FULL})
        flag_of(self, scope, "scope: non-cloud startup on a full reading with a good model")
        subject = run_hook(case, payload_text(case, model=SONNET), {"reading": FULL}, cloud=True)
        assert_silent(self, subject, "cloud startup on a full reading with a good model")


class HaikuAtStartup(unittest.TestCase):
    """No model floor at startup: no guard sits on the floor. A Haiku start gets
    no flag for its model. Each silence has a scope: the same payload on a full reading flags the load, so a hook that
    never ran cannot pass as silent."""

    def test_haiku_at_startup_is_not_flagged_for_the_model(self):
        case = new_case()
        scope = run_hook(case, payload_text(case, model=HAIKU), {"reading": FULL})
        context = flag_of(self, scope, "scope: startup on model %s and a full reading" % HAIKU)
        self.assertNotIn(HAIKU, context, "scope: the load flag names the model %s" % HAIKU)
        run = run_hook(case, payload_text(case, model=HAIKU), {"reading": NORMAL})
        assert_silent(self, run, "startup on model %s" % HAIKU)

    def test_no_haiku_spelling_is_flagged_for_the_model(self):
        for model in (HAIKU, "haiku", "Claude-Haiku-5-5"):
            with self.subTest(model=model):
                case = new_case()
                scope = run_hook(case, payload_text(case, model=model), {"reading": FULL})
                flag_of(self, scope, "scope: startup on model %s and a full reading" % model)
                run = run_hook(case, payload_text(case, model=model), {"reading": NORMAL})
                assert_silent(self, run, "startup on model %s" % model)

    def test_sonnet_opus_and_no_model_print_nothing(self):
        case = new_case()
        scope = run_hook(case, payload_text(case, model=HAIKU), {"reading": FULL})
        flag_of(self, scope, "scope: startup on model %s and a full reading" % HAIKU)
        for model in (SONNET, OPUS, ABSENT, "", None):
            with self.subTest(model=model):
                run = run_hook(case, payload_text(case, model=model), {"reading": NORMAL})
                assert_silent(self, run, "startup on model %r" % (model,))

    def test_haiku_is_braked_only_at_startup(self):
        case = new_case()
        scope = run_hook(case, payload_text(case, model=HAIKU), {"reading": FULL})
        flag_of(self, scope, "scope: startup on model %s and a full reading" % HAIKU)
        for source in ("resume", "compact", "clear", "fork"):
            with self.subTest(source=source):
                run = run_hook(case, payload_text(case, source=source, model=HAIKU), {"reading": FULL})
                assert_silent(self, run, "source %s on model %s and a full reading" % (source, HAIKU))

    def test_a_haiku_startup_on_a_full_machine_gives_one_flag_for_the_load(self):
        # The load is still braked at startup. The one flag names the reading and the load decision, never the model.
        case = new_case()
        run = run_hook(case, payload_text(case, model=HAIKU), {"reading": FULL})
        context = flag_of(self, run, "startup on model %s and a full reading" % HAIKU)
        self.assertIn("96.0", context, "startup on %s and a full reading: the flag does not name the reading" % HAIKU)
        self.assertIn(LOAD_DECISION, context,
                      "startup on %s and a full reading: the flag does not name %s" % (HAIKU, LOAD_DECISION))
        self.assertNotIn(HAIKU, context, "startup on %s and a full reading: the flag names the model" % HAIKU)
        self.assertNotIn(MODEL_DECISION, context,
                         "startup on %s and a full reading: the flag names %s" % (HAIKU, MODEL_DECISION))


class OwnersWordForHaiku(unittest.TestCase):
    """The owner's last typed turn names haiku or negates it. The startup flag reads no model and no turn, so the word
    changes no flag here: a normal machine stays unflagged. Each case writes the transcript its payload names."""

    def test_a_startup_on_haiku_the_owner_named_is_not_told_to_do_no_work(self):
        case = new_case()
        transcript = owner_transcript(case, "Run the model audit on haiku.")
        self.assertTrue(guard.owner_names_model({"transcript_path": transcript}, HAIKU),
                        "scope: guard.owner_names_model does not read the owner's model name for haiku in this transcript")
        run = run_hook(case, payload_text(case, model=HAIKU, transcript=transcript), {"reading": NORMAL})
        context = flag_text_or_silence(self, run, "startup on %s with the owner's model name for haiku" % HAIKU)
        lower = context.lower()
        for token in NO_WORK + STOP_WORDS:
            self.assertNotIn(token, lower,
                             "startup on %s with the owner's model name for haiku: the flag tells the session %r, which the "
                             "owner's model name lifts: %r" % (HAIKU, token, context))

    def test_a_startup_on_haiku_with_the_owners_word_negated_is_not_flagged(self):
        case = new_case()
        transcript = owner_transcript(case, "Don't use haiku.")
        self.assertFalse(guard.owner_names_model({"transcript_path": transcript}, HAIKU),
                         "scope: guard.owner_names_model reads the negated turn \"Don't use haiku.\" as the owner's model name")
        scope = run_hook(case, payload_text(case, model=HAIKU, transcript=transcript), {"reading": FULL})
        flag_of(self, scope, "scope: startup on %s with the owner's negated word and a full reading" % HAIKU)
        run = run_hook(case, payload_text(case, model=HAIKU, transcript=transcript), {"reading": NORMAL})
        assert_silent(self, run, "startup on %s with the owner's negated word for haiku" % HAIKU)


class StartSessionAudit(unittest.TestCase):
    """hooks/start_session_audit.py, run after a start_session call. It stops a start for an unread handoff, or for a lane
    start on Opus or Fable with no owner grant (those cases are in tests/guard/s38500-start-session-audit.py), so a start on haiku is not told to stop
    it, with or without the owner's model name. Each silence has a scope: the same start with its handoff unread is told to
    stop it, so a dead audit cannot pass as silent."""

    def test_an_audit_of_a_start_on_haiku_the_owner_named_does_not_tell_the_caller_to_stop_it(self):
        case = new_case()
        transcript = owner_transcript(case, "Run the model audit on haiku.")
        self.assertTrue(guard.owner_names_model({"transcript_path": transcript}, HAIKU),
                        "scope: guard.owner_names_model does not read the owner's model name for haiku in this transcript")
        run = run_hook(case, audit_payload_text(case, HAIKU, transcript), hook=AUDIT)
        context = audit_text(self, run, "audit of a start on %s the owner named" % HAIKU)
        lower = context.lower()
        for token in STOP_WORDS + NO_WORK:
            self.assertNotIn(token, lower,
                             "audit of a start on %s the owner named: the text tells the caller %r, which the owner's model name "
                             "lifts: %r" % (HAIKU, token, context))

    def test_an_audit_of_a_start_on_haiku_with_no_grant_does_not_tell_the_caller_to_stop_it(self):
        premise = owner_transcript(new_case(), "Run the model audit.")
        self.assertFalse(guard.owner_names_model({"transcript_path": premise}, HAIKU),
                         "scope: guard.owner_names_model reads a turn with no model name as the owner's model name for haiku")
        scope = audit_run(HAIKU, "Run the model audit.", unread=True)
        flagged = audit_text(self, scope, "scope: audit of a start on %s with an unread handoff" % HAIKU)
        self.assertIn("stop it", flagged.lower(),
                      "scope: the audit does not stop a start with an unread handoff: %r" % flagged)
        run = audit_run(HAIKU, "Run the model audit.", unread=False)
        self.assertEqual(audit_text(self, run, "audit of a start on %s with no grant" % HAIKU), "",
                         "audit of a start on %s with no grant printed a flag" % HAIKU)

    def test_an_audit_of_a_start_on_haiku_with_the_owners_word_negated_does_not_tell_the_caller_to_stop_it(self):
        premise = owner_transcript(new_case(), "Don't use haiku.")
        self.assertFalse(guard.owner_names_model({"transcript_path": premise}, HAIKU),
                         "scope: guard.owner_names_model reads the negated turn \"Don't use haiku.\" as the owner's model name")
        scope = audit_run(HAIKU, "Don't use haiku.", unread=True)
        flagged = audit_text(self, scope, "scope: audit of a start on %s with an unread handoff" % HAIKU)
        self.assertIn("stop it", flagged.lower(), "scope: the audit does not stop a start with an unread handoff: %r" % flagged)
        run = audit_run(HAIKU, "Don't use haiku.", unread=False)
        self.assertEqual(audit_text(self, run, "audit of a start on %s with the owner's negated word" % HAIKU), "",
                         "audit of a start on %s with the owner's negated word printed a flag" % HAIKU)

    def test_an_audit_of_a_start_on_sonnet_prints_nothing(self):
        scope = audit_run(SONNET, "Run the model audit.", unread=True)
        flagged = audit_text(self, scope, "scope: audit of a start on %s with an unread handoff" % SONNET)
        self.assertIn("stop it", flagged.lower(),
                      "scope: the audit does not stop a start on %s with an unread handoff, so the silence below proves "
                      "nothing: %r" % (SONNET, flagged))
        subject = audit_run(SONNET, "Run the model audit.", unread=False)
        self.assertEqual(audit_text(self, subject, "audit of a start on %s" % SONNET), "",
                         "audit of a start on %s printed a flag" % SONNET)


def cloud_start_run(prompt, unread=False, **keys):
    """The audit's run on a start_session call with `prompt`, for the cloud in claude-settings unless `keys` say otherwise."""
    case = new_case()
    if unread:
        leave_handoff_unread(case)
    body = json.loads(audit_payload_text(case, SONNET, owner_transcript(case, "Start it.")))
    given = {"prompt": prompt, "target": "cloud", "repository": shared_names.SETTINGS_REPO, **keys}
    body["tool_input"] = {key: value for key, value in given.items() if value is not ABSENT}
    if keys.get("repository") is ABSENT:   # the caller's own folder names the repo then, in its layout extras: the driver lets no git start
        extras = os.path.join(body["cwd"], *git_reads.LAYOUT_EXTRAS)
        os.makedirs(os.path.dirname(extras), exist_ok=True)
        with open(extras, "w", encoding="utf-8") as handle:
            json.dump({"roadmap": {"github": shared_names.SETTINGS_REPO}}, handle)
    return run_hook(case, json.dumps(body), hook=AUDIT)


class CloudLaneBriefBranch(unittest.TestCase):
    """The audit flags a cloud start in claude-settings whose brief makes the session a lane and gives no switch to a `lane/` branch:
    guard rule merge-role-proof proves a cloud lane by that branch alone (decision start-session-not-pretooluse)."""

    LANE = "Brief: cloud test. You are a lane for step `cloud-parity`. Open a draft and mark it ready."

    def flagged(self, cause, prompt, **keys):
        text = audit_text(self, cloud_start_run(prompt, **keys), cause)
        self.assertIn("git switch -c lane/", text, "%s: no flag that gives the line to add: %r" % (cause, text))

    def silent(self, cause, prompt, **keys):
        # The same start with an unread handoff is flagged, so a dead audit cannot pass as silent.
        control = audit_text(self, cloud_start_run(prompt, unread=True, **keys), "scope: " + cause)
        self.assertIn("handoff", control, "scope: %s: the audit did not run: %r" % (cause, control))
        self.assertEqual(audit_text(self, cloud_start_run(prompt, **keys), cause), "", "%s: flagged" % cause)

    def test_a_cloud_lane_brief_with_no_lane_branch_is_flagged(self):
        self.flagged("a cloud lane brief with no branch", self.LANE)
        self.flagged("the Lane brief line with no branch", "Lane brief: cloud-parity. Topic: cloud.\nOpen a draft.")
        self.flagged("a role line with no branch", "Do the test.\nRole: lane for step cloud-parity.")
        self.flagged("another lane's branch is only named", self.LANE + " Another lane pushed lane/phone-install today.")
        self.flagged("the repo is read from the caller's folder", self.LANE, repository=ABSENT)

    def test_a_brief_with_a_lane_branch_switch_passes(self):
        self.silent("the lane start's own switch line", self.LANE + "\n" + shared_names.lane_switch_line("cloud-parity"))
        self.silent("a switch with a base", self.LANE + " Run `git switch -c lane/cloud-parity origin/main` first.")
        self.silent("a checkout -b", self.LANE + " Run `git checkout -b lane/cloud-parity` first.")

    def test_a_start_that_is_no_cloud_lane_of_this_repo_passes(self):
        self.silent("a local lane", self.LANE, target="local")
        self.silent("a start with no target", self.LANE, target=ABSENT)
        self.silent("a cloud session that is no lane", "Read the docs and report. The lane that asked waits for you.")
        self.silent("a cloud session told that it is no lane", "You are not a lane. Read the docs and report.")
        self.silent("a cloud lane of another repo", self.LANE, repository="swlshiv/degen")


class StartedSessionFirstPrompt(unittest.TestCase):
    """hooks/start_check.py as a started session runs it. Its SessionStart records the session's model, and its UserPromptSubmit
    blocks a prompt when the model is above Sonnet (Opus, Fable), unless the start_session call whose prompt the session's
    first prompt holds named that model, or the owner's last typed turn before that call names it. The host may wrap the
    prompt in its own text, so the call's prompt is matched inside it, and a shared prefix is no match (decision agent-model-cap; owner,
    22:27-22:29 CST Dec 4). The block holds for every later prompt until the owner's override lifts it. A session the owner
    opened is never judged. A first prompt no start call matches, or a caller with no transcript, fails open and logs an
    unknown. Each silence has a scope: the same session on an unnamed Opus model is blocked first, so a dead hook cannot
    pass as silent."""

    def test_an_above_sonnet_model_with_no_model_named_blocks_the_first_prompt(self):
        for model, word in ABOVE_SONNET:
            for wrap in (False, True):
                with self.subTest(model=model, wrap=wrap):
                    run = judged_prompts(new_case(), model, wrap=wrap)[0]
                    reason = assert_blocked(self, run, "a started session on %s with no model named by the caller or the owner, "
                                            "its first prompt wrapped by the host: %s" % (model, wrap))
                    self.assertIn(word, reason.lower(), "the block does not name the running model %s: %r" % (word, reason))

    def test_an_opus_model_the_caller_named_in_its_start_call_passes(self):
        scope = judged_prompts(new_case(), OPUS)[0]
        assert_blocked(self, scope, "scope: an Opus session with no model named")
        subject = judged_prompts(new_case(), OPUS, named=OPUS)[0]
        assert_not_blocked(self, subject, "an Opus session whose caller's start call named opus")
        # The same two claims for a start made through the start-lane mod: its call is read as the desktop start call is.
        lane_scope = judged_prompts(new_case(), OPUS, tool=START_LANE_TOOL)[0]
        assert_blocked(self, lane_scope, "scope: an Opus session whose start-lane call names no model")
        lane_case = new_case()
        lane_transcript = start_record(lane_case, OPUS, [("start", "Start the work.", OPUS, START_LANE_TOOL)])
        lane_before = log_text(lane_case)
        lane_run = prompt_run(lane_case, lane_transcript)
        assert_matched_quietly(self, lane_case, lane_run, lane_before,
                               "an Opus session whose start-lane call named opus: the call is matched, quietly")
        wrapped_scope = judged_prompts(new_case(), OPUS, wrap=True)[0]
        assert_blocked(self, wrapped_scope, "scope: an Opus session, its first prompt wrapped by the host, with no model named")
        case = new_case()
        transcript = start_record(case, OPUS, [("start", "Start the work.", OPUS)])
        before = log_text(case)
        wrapped = prompt_run(case, transcript, HOST_WRAP % "Start the work.")
        assert_matched_quietly(self, case, wrapped, before,
                               "an Opus session, its first prompt wrapped by the host, whose start call named opus")

    def test_a_restart_lane_call_is_no_start_call_while_the_two_start_tools_are(self):
        # Both start tools are counted by exact name: a start call that names no model blocks the first prompt. A tool
        # whose name only ends in start_lane is not counted, so the first prompt matches no start and fails open.
        for tool in (START_TOOL, START_LANE_TOOL):
            scope = judged_prompts(new_case(), OPUS, tool=tool)[0]
            assert_blocked(self, scope, "scope: an Opus session whose start call on %s names no model" % tool)
        case = new_case()
        transcript = start_record(case, OPUS, [("start", "Start the work.", ABSENT, RESTART_LANE_TOOL)])
        before = log_text(case)
        subject = prompt_run(case, transcript)
        assert_open_and_unknown_logged(self, case, subject, before,
                                       "a restart_lane call that names no model was counted as a start call")

    def test_an_opus_model_the_owner_named_in_the_callers_turn_passes(self):
        turn = owner_transcript(new_case(), "Start it on opus.")
        named, negated = override.model_mentions(override.latest_owner_text(turn), "opus")
        self.assertTrue(named and not negated,
                        "scope: override.model_mentions does not read the owner's model name opus in the turn 'Start it on opus.'")
        scope = judged_prompts(new_case(), OPUS, owner_text="Start the session.")[0]
        assert_blocked(self, scope, "scope: an Opus session whose owner's last typed turn names no model")
        subject = judged_prompts(new_case(), OPUS, owner_text="Start it on opus.")[0]
        assert_not_blocked(self, subject, "an Opus session whose owner's last typed turn names opus")

    def test_a_sonnet_model_passes_its_first_prompt(self):
        scope = judged_prompts(new_case(), OPUS)[0]
        assert_blocked(self, scope, "scope: an Opus session with no model named")
        subject = judged_prompts(new_case(), SONNET)[0]
        assert_not_blocked(self, subject, "a Sonnet session with no model named")

    def test_a_named_sonnet_does_not_lift_an_opus_session(self):
        scope = judged_prompts(new_case(), OPUS)[0]
        assert_blocked(self, scope, "scope: an Opus session with no model named")
        subject = judged_prompts(new_case(), OPUS, named=SONNET)[0]
        assert_blocked(self, subject, "an Opus session whose caller named sonnet, which is not the model it runs")

    def test_an_owner_session_is_not_judged(self):
        scope = judged_prompts(new_case(), OPUS)[0]
        assert_blocked(self, scope, "scope: a started Opus session with no model named")
        subject = judged_prompts(new_case(), OPUS, owner_session=True)[0]
        assert_not_blocked(self, subject, "an Opus session the owner opened, with no derived-from line")

    def test_a_later_prompt_of_a_blocked_session_is_blocked_too(self):
        later = ("Keep going.", "Now write the report.")  # neither matches the start call's prompt, so the block must hold
        runs = judged_prompts(new_case(), OPUS, texts=["Start the work."] + list(later))
        assert_blocked(self, runs[0], "scope: the first prompt of an Opus session with no model named")
        for run, text in zip(runs[1:], later):
            assert_blocked(self, run, "the later prompt %r of an Opus session with no model named" % text)

    def test_a_missing_model_field_fails_open_with_a_logged_unknown(self):
        scope = judged_prompts(new_case(), OPUS)[0]
        assert_blocked(self, scope, "scope: an Opus session with no model named")
        case = new_case()
        subject = judged_prompts(case, ABSENT)[0]
        assert_not_blocked(self, subject, "a started session whose SessionStart carries no model field")
        self.assertTrue(files_holding(case, "unknown", "model"),
                        "a started session whose SessionStart carries no model field logged no unknown line under its config folder")


    def test_a_start_passes_when_its_own_call_named_the_model_and_a_later_call_named_none(self):
        case = new_case()
        one, two = "start-check-one", "start-check-two"
        transcript_one = start_record(case, OPUS, [("start", "Audit the handoff.", OPUS),
                                                   ("start", "Write the report.", ABSENT)], session=one)
        transcript_two = start_record(case, OPUS, None, session=two)
        scope = prompt_run(case, transcript_two, "Write the report.", session=two)
        assert_blocked(self, scope, "scope: a start whose own call named no model")
        subject = prompt_run(case, transcript_one, "Audit the handoff.", session=one)
        assert_not_blocked(self, subject, "a start whose own call named opus, though a later call named no model")

    def test_a_start_is_blocked_when_only_a_later_call_named_the_model(self):
        case = new_case()
        one, two = "start-check-one", "start-check-two"
        transcript_one = start_record(case, OPUS, [("start", "Audit the handoff.", ABSENT),
                                                   ("start", "Write the report.", OPUS)], session=one)
        transcript_two = start_record(case, OPUS, None, session=two)
        scope = prompt_run(case, transcript_two, "Write the report.", session=two)
        assert_not_blocked(self, scope, "scope: a start whose own call named opus")
        subject = prompt_run(case, transcript_one, "Audit the handoff.", session=one)
        assert_blocked(self, subject, "a start whose own call named no model, though a later call named opus")

    def test_a_first_prompt_that_no_start_call_matches_fails_open_and_logs_unknown(self):
        scope = judged_prompts(new_case(), OPUS)[0]
        assert_blocked(self, scope, "scope: an Opus session whose start call has the same prompt")
        case = new_case()
        transcript = start_record(case, OPUS, [("start", "Write the report.", ABSENT)])
        before = log_text(case)
        subject = prompt_run(case, transcript)
        assert_open_and_unknown_logged(self, case, subject, before, "a first prompt that no start call matches")
        case = new_case()
        transcript = start_record(case, OPUS, [("start", "Write the report.", ABSENT)])
        before = log_text(case)
        subject = prompt_run(case, transcript, HOST_WRAP % "Start the work.")
        assert_open_and_unknown_logged(self, case, subject, before, "a host-wrapped first prompt that no start call matches")

    def test_a_first_prompt_that_only_shares_a_prefix_with_the_start_call_does_not_match(self):
        call = "Audit the handoff for the start check."  # the start call's prompt; it names no model
        scope_case = new_case()
        scope = prompt_run(scope_case, start_record(scope_case, OPUS, [("start", call, ABSENT)]), call)
        assert_blocked(self, scope, "scope: an Opus session whose start call has the same prompt and names no model")
        case = new_case()
        transcript = start_record(case, OPUS, [("start", call, ABSENT)])
        before = log_text(case)
        subject = prompt_run(case, transcript, "Audit the handoff for the load brake.")
        assert_open_and_unknown_logged(self, case, subject, before, "a first prompt that shares only a prefix with the start call")

    def test_a_caller_with_no_start_call_fails_open_and_logs_unknown(self):
        scope = judged_prompts(new_case(), OPUS)[0]
        assert_blocked(self, scope, "scope: an Opus session whose caller has a start call with that prompt")
        case = new_case()
        transcript = start_record(case, OPUS, [("owner", "Start the session.")])
        before = log_text(case)
        subject = prompt_run(case, transcript)
        assert_open_and_unknown_logged(self, case, subject, before, "a caller whose transcript holds no start call")

    def test_a_started_session_with_no_caller_transcript_fails_open_and_logs_unknown(self):
        scope = judged_prompts(new_case(), OPUS)[0]
        assert_blocked(self, scope, "scope: an Opus session whose caller's transcript is written")
        case = new_case()
        transcript = start_record(case, OPUS, None)
        before = log_text(case)
        subject = prompt_run(case, transcript)
        assert_open_and_unknown_logged(self, case, subject, before, "a started session whose caller has no transcript")

    def test_an_owner_override_lifts_the_block_on_later_prompts(self):
        case = new_case()
        transcript = start_record(case, OPUS, [("start", "Start the work.", ABSENT)])
        assert_blocked(self, prompt_run(case, transcript), "scope: the first prompt of an Opus session with no model named")
        assert_blocked(self, prompt_run(case, transcript, "Keep going."), "scope: a later prompt with no override")
        path = write_owner_override(case, "timed")
        self.assertTrue(os.path.isfile(path), "scope: the owner's override file was not written at %s" % path)
        subject = prompt_run(case, transcript, "Now write the report.")
        assert_not_blocked(self, subject, "a later prompt after the owner's override")

    def test_a_one_act_override_lifts_the_first_prompt_and_a_later_prompt_still_blocks(self):
        scope_case = new_case()
        scope_transcript = start_record(scope_case, OPUS, [("start", "Start the work.", ABSENT)])
        assert_blocked(self, prompt_run(scope_case, scope_transcript), "scope: the first prompt of an Opus session with no model named")
        assert_blocked(self, prompt_run(scope_case, scope_transcript, "Keep going."), "scope: a later prompt after a block, no override")
        case = new_case()
        transcript = start_record(case, OPUS, [("start", "Start the work.", ABSENT)])
        self.assertTrue(os.path.isfile(write_owner_override(case, "once")), "scope: the one-act override file was not written")
        assert_not_blocked(self, prompt_run(case, transcript), "the first prompt, lifted by a one-act override")
        assert_blocked(self, prompt_run(case, transcript, "Keep going."),
                       "a later prompt after a one-act override lifted the first prompt: the block must hold")

    def test_the_owner_grant_counts_only_when_typed_before_the_start_call(self):
        steps = [("start", "Start the work.", ABSENT), ("owner", "Thanks, carry on.")]
        scope_case = new_case()
        scope = prompt_run(scope_case, start_record(scope_case, OPUS, [("owner", "Start the session.")] + steps))
        assert_blocked(self, scope, "scope: an Opus start whose owner's grant before the call names no model")
        case = new_case()
        subject = prompt_run(case, start_record(case, OPUS, [("owner", "Start it on opus.")] + steps))
        assert_not_blocked(self, subject, "an Opus start whose owner named opus before the call, then typed a turn with no model")

    def test_an_owner_grant_typed_after_the_start_call_does_not_lift_the_block(self):
        scope_case = new_case()
        scope = prompt_run(scope_case, start_record(scope_case, OPUS, [("owner", "Start the session."),
                                                                        ("start", "Start the work.", ABSENT)]))
        assert_blocked(self, scope, "scope: an Opus start whose owner names no model")
        case = new_case()
        subject = prompt_run(case, start_record(case, OPUS, [("owner", "Start the session."),
                                                             ("start", "Start the work.", ABSENT),
                                                             ("owner", "Use opus.")]))
        assert_blocked(self, subject, "an Opus start whose owner named opus only after the start call")


class FailOpen(unittest.TestCase):
    def test_bad_payloads_print_nothing_and_exit_zero_even_on_a_full_machine(self):
        case = new_case()
        scope = run_hook(case, payload_text(case), {"reading": FULL})
        flag_of(self, scope, "scope: startup on a full reading")
        bad = ("", "not json", "{", "[]", '"startup"', "null", "42", "{}", '{"source": 5}',
               '{"source": null}', '{"source": ["startup"]}')
        for text in bad:
            with self.subTest(payload=text):
                run = run_hook(case, text, {"reading": FULL})
                assert_silent(self, run, "payload %r on a full reading" % text)

    def test_guard_import_failure_on_a_haiku_startup_fails_open(self):
        case = new_case()
        scope = run_hook(case, payload_text(case, model=HAIKU), {"reading": FULL})
        flag_of(self, scope, "scope: startup on model %s and a full reading with guard importable" % HAIKU)
        subject = run_hook(case, payload_text(case, model=HAIKU), {"hide": ["guard"]})
        assert_fails_open(self, subject, "startup on model %s with the guard import failing" % HAIKU)

    def test_guard_import_failure_on_a_full_machine_startup_fails_open(self):
        case = new_case()
        scope = run_hook(case, payload_text(case), {"reading": FULL})
        flag_of(self, scope, "scope: startup on a full reading with guard importable")
        subject = run_hook(case, payload_text(case), {"hide": ["guard"]})
        assert_fails_open(self, subject, "startup on a full reading with the guard import failing")


class CostProof(unittest.TestCase):
    def test_a_braked_startup_starts_no_process_and_writes_no_file(self):
        case = new_case()
        before = (listing(case), listing(HERE))
        run = run_hook(case, payload_text(case), {"reading": FULL})
        flag_of(self, run, "scope: startup on a full reading")
        self.assertNotIn("SPAWN", run.err, "startup on a full reading started a process")
        self.assertEqual((listing(case), listing(HERE)), before, "startup on a full reading wrote a file")

    def test_a_model_floor_flag_starts_no_process_and_writes_no_file(self):
        """Cited by decision start-checks-after-call, so the name stays. A Haiku startup reads the load, starts no process
        and writes no file."""
        case = new_case()
        scope = run_hook(case, payload_text(case, model=HAIKU), {"reading": FULL})
        flag_of(self, scope, "scope: startup on model %s and a full reading" % HAIKU)
        before = (listing(case), listing(HERE))
        run = run_hook(case, payload_text(case, model=HAIKU), {"reading": NORMAL})
        assert_silent(self, run, "startup on model %s" % HAIKU)
        self.assertIn("READ", run.err, "scope: a startup on model %s did not read the load" % HAIKU)
        self.assertNotIn("SPAWN", run.err, "a startup on model %s started a process" % HAIKU)
        self.assertEqual((listing(case), listing(HERE)), before, "a startup on model %s wrote a file" % HAIKU)

    def test_an_unflagged_startup_reads_the_load_and_starts_no_process(self):
        # No reading is patched, so the hook reads the real load on this machine. A flag, if any, is not asserted.
        case = new_case()
        before = (listing(case), listing(HERE))
        run = run_hook(case, payload_text(case, model=SONNET), {})
        self.assertIn("READ", run.err, "scope: a startup did not read the load")
        self.assertEqual(run.code, 0, "a startup that reads the load exits %s, want 0" % run.code)
        self.assertNotIn("SPAWN", run.err, "a startup that reads the load started a process")
        self.assertEqual((listing(case), listing(HERE)), before, "a startup that reads the load wrote a file")


    def test_a_started_session_start_writes_one_state_file_and_starts_no_process(self):
        # The started session's SessionStart records its model in one state file (owner, 22:27-22:29 CST Dec 4).
        case = new_case()
        transcript = started_transcript(case)
        before, here = files_under(case), files_under(HERE)
        run = run_hook(case, payload_text(case, model=OPUS, transcript=transcript), {"reading": NORMAL})
        self.assertEqual(run.code, 0, "a started session's SessionStart on opus: want exit 0, got %s" % run.code)
        self.assertNotIn("SPAWN", run.err, "a started session's SessionStart on opus started a process")
        new = files_under(case) - before
        self.assertEqual(len(new), 1, "a started session's SessionStart on opus wrote %d files, want one state file: %r"
                         % (len(new), sorted(new)))
        self.assertEqual(files_under(HERE), here, "a started session's SessionStart on opus wrote a file in hooks/")

    def test_an_owner_session_start_writes_no_file(self):
        # Green control: an owner session has no caller, so its SessionStart records nothing.
        case = new_case()
        owner = owner_session_transcript(case)
        before = files_under(case)
        run = run_hook(case, payload_text(case, model=OPUS, transcript=owner), {"reading": NORMAL})
        self.assertEqual(run.code, 0, "an owner session's SessionStart on opus: want exit 0, got %s" % run.code)
        self.assertEqual(files_under(case) - before, set(), "an owner session's SessionStart on opus wrote a file")


    def test_a_prompt_with_no_state_file_starts_no_import_of_guard(self):
        # Cost of an owner's prompt: with no state file the hook exits before it imports guard. Scope: a prompt with one
        # imports guard, so the watch sees the import.
        scope_case = new_case()
        transcript = start_record(scope_case, OPUS, [("start", "Start the work.", ABSENT)])
        scope = run_hook(scope_case, prompt_text(scope_case, transcript), {"import_watch": True})
        self.assertIn("IMPORT guard", scope.err, "scope: a prompt with a state file did not import guard, so the watch proves nothing")
        case = new_case()
        subject = run_hook(case, prompt_text(case, owner_session_transcript(case)), {"import_watch": True})
        self.assertEqual(subject.code, 0, "an owner's prompt with no state file: want exit 0, got %s" % subject.code)
        self.assertNotIn("IMPORT guard", subject.err, "an owner's prompt with no state file imported guard")

    def test_a_prune_race_keeps_the_model_record_and_logs_it(self):
        # A state file listed in the folder but gone when its age is read (another session pruned it) must not cost this
        # session's record. Scope: the same start with no race is blocked.
        scope_case = new_case()
        scope = prompt_run(scope_case, start_record(scope_case, OPUS, [("start", "Start the work.", ABSENT)]))
        assert_blocked(self, scope, "scope: a started Opus session with no model named and no prune race")
        case = new_case()
        transcript = started_transcript(case)
        caller_steps(case, [("start", "Start the work.", ABSENT)])
        before = log_text(case)
        run_hook(case, payload_text(case, model=OPUS, transcript=transcript),
                 {"reading": NORMAL, "ghost": ["ghost-session.json"]})
        subject = prompt_run(case, transcript)
        assert_blocked(self, subject, "a prune race on the state folder lost the started Opus session's model record")
        self.assertNotEqual(log_text(case), before, "a prune race on the state folder logged no line to guard.log")


class HarnessControls(unittest.TestCase):
    """Green on the code as it stands. They pin the guard readings the hook uses, and that the driver's patches
    and spawn refusal reach guard, so a red above is the hook's and not the harness's."""

    def test_control_load_full_names_the_memory_reading(self):
        full = guard.load_full(FULL)
        self.assertEqual(len(full), 1, "guard.load_full names %r for a full memory reading, want one line" % (full,))
        self.assertIn("96.0", full[0])
        self.assertEqual(guard.load_full(NORMAL), [], "guard.load_full names a normal reading as full")

    def test_control_floor_reading_names_only_haiku(self):
        self.assertEqual(guard.floor_hit(guard.SESSION_TOOL, {"model": HAIKU}), HAIKU)
        self.assertEqual(guard.floor_hit(guard.SESSION_TOOL, {"model": SONNET}), "")

    def test_control_driver_patch_reaches_guard(self):
        case = new_case()
        stand_in = os.path.join(case, "probe_hook.py")
        with open(stand_in, "w", encoding="utf-8") as handle:
            handle.write("import guard, json\nprint(json.dumps(guard.read_load()))\n")
        run = run_hook(case, "{}", {"reading": FULL}, hook=stand_in)
        self.assertEqual(run.code, 0, "the driver probe exits %s, want 0: %s" % (run.code, run.err[-200:]))
        self.assertEqual(json.loads(run.out), FULL, "the driver's reading patch does not reach guard.read_load")

    def test_control_importing_guard_starts_no_process(self):
        case = new_case()
        stand_in = os.path.join(case, "empty_hook.py")
        with open(stand_in, "w", encoding="utf-8") as handle:
            handle.write("pass\n")
        run = run_hook(case, "{}", {}, hook=stand_in)
        self.assertNotIn("SPAWN", run.err, "importing hooks/guard.py started a process")
        self.assertEqual(run.code, 0, "the import probe exits %s, want 0" % run.code)


ROLE_PROMPT = "you are coordinator"  # the prompt a started session's start call and its first prompt both carry
ROLE_WORD_HATS = (("you are coordinator", "coordinator"), ("you're the consultant", "consultant"),
                  ("You are the coordinator.", "coordinator"), ("you're the triage now", "triage"),
                  ("you are triage for degen", "triage"),
                  ("Read the handoff first.\nyou are the coordinator\nStart with the queue.", "coordinator"))
ROLE_WORD_TALK = ("the coordinator is slow", "are you coordinator?", "if you are the coordinator", "you are a lane",
                  "you are coordinators", "Act as a consultant and tell me the risks", "You are a triage nurse",
                  "Be a coordinator? no, just fix the bug", "you are the coordinator of the study, right?",
                  "you're the consultant here, so what do you think", "your role is to review", "your role is triage",
                  "you are coordinator material", "Read the handoff first.\nyou are coordinator material\nStart with the queue.",
                  "you're the batch runner", "you're the batch runner now")  # a removed role (ruling own-eliminate-batch-runner)


def role_prompt_run(prompt):
    """The run of one UserPromptSubmit of an owner's session (no state file) whose prompt is `prompt`."""
    case = new_case()
    return prompt_run(case, owner_session_transcript(case), prompt)


def role_context(test, run, cause):
    """The additionalContext of the one role-word line the run printed: exit 0, exactly one JSON line, a UserPromptSubmit output."""
    test.assertEqual(run.code, 0, "%s: want exit 0, got %s" % (cause, run.code))
    lines = [line for line in run.out.splitlines() if line.strip()]
    test.assertEqual(len(lines), 1, "%s: want one stdout line, got %r" % (cause, run.out))
    try:
        out = json.loads(lines[0])
    except ValueError:
        test.fail("%s: the stdout line is not JSON: %r" % (cause, lines[0]))
    special = out.get("hookSpecificOutput") if isinstance(out, dict) else None
    test.assertIsInstance(special, dict, "%s: the line has no hookSpecificOutput: %r" % (cause, lines[0]))
    test.assertEqual(special.get("hookEventName"), "UserPromptSubmit", "%s: the line names the wrong event: %r" % (cause, lines[0]))
    return str(special.get("additionalContext", ""))


class RoleWordPrompt(unittest.TestCase):
    """hooks/start_check.py on a UserPromptSubmit. A prompt in which the owner names this session's role prints one
    additionalContext line that tells the session to run `lease take <hat>` (decision lease). The naming is a whole line of
    the prompt: "you are" or "you're", an optional "the", the hat, an optional "now" and "for <name>", then optional . or !.
    A prompt that only talks about a role prints nothing. A first prompt the model check blocks prints no role line: the
    block comes first."""

    def test_a_sentence_that_names_this_sessions_role_prints_one_take_line(self):
        for prompt, hat in ROLE_WORD_HATS:
            with self.subTest(prompt=prompt):
                text = role_context(self, role_prompt_run(prompt), "the owner's prompt %r names the role %s" % (prompt, hat))
                self.assertIn("lease take %s" % hat, text,
                              "the role line for %r does not tell the session to run `lease take %s`: %r" % (prompt, hat, text))

    def test_a_prompt_that_only_talks_about_a_role_prints_nothing(self):
        # Scope: a role line prints the line, so a hook that never runs cannot pass as silent.
        role_context(self, role_prompt_run("you are coordinator"), "scope: a role sentence prints the line")
        for prompt in ROLE_WORD_TALK:
            with self.subTest(prompt=prompt):
                run = role_prompt_run(prompt)
                self.assertEqual(run.code, 0, "%r: want exit 0, got %s" % (prompt, run.code))
                self.assertEqual(run.out, "", "%r is talk about a role and printed %r" % (prompt, run.out))

    def test_a_first_prompt_the_model_check_blocks_prints_no_role_line(self):
        # Scope: in an owner's session the same words print the line, so the silence below is the block's doing.
        scope_case = new_case()
        role_context(self, prompt_run(scope_case, owner_session_transcript(scope_case), ROLE_PROMPT),
                     "scope: the role words in an owner's session print the line")
        case = new_case()
        transcript = start_record(case, OPUS, [("start", ROLE_PROMPT, ABSENT)])
        run = prompt_run(case, transcript, ROLE_PROMPT)
        assert_blocked(self, run, "a started session on Opus with no model named, its first prompt the role words")
        self.assertNotIn("hookSpecificOutput", run.out, "the blocked first prompt printed a role line too: %r" % run.out)


FILL_TYPED = inject_cases.TYPED  # a brief with a whole `Step:` line
FILL_PR_TYPED = inject_cases.PR_TYPED  # a brief with a whole `PR:` line
FILL_PARTS = (inject_cases.STEP_TITLE, inject_cases.STEP_WHY, inject_cases.STEP_SOURCE, inject_cases.QUOTE_SLUG,
              inject_cases.QUOTE_NOTE)
CHANGED_FILE = "skills/project-ops/scripts/brief_from_step.py"


def fill_session(prompt, running=SONNET, named=ABSENT, record_branch=True, owner_session=False, rulings=None):
    """A case whose cwd is a repo that holds the step store on its record branch, and a session on model `running` whose
    SessionStart has run. A started session's caller holds the start call with `prompt`. Returns (case, transcript)."""
    case = new_case()
    repo = ruled_fixture.init_repo(os.path.join(case, "cwd"))
    ruled_fixture.git(repo, "remote", "add", "origin", "https://github.com/example/repo.git")
    if record_branch:
        inject_cases.step_store(types.SimpleNamespace(repo=repo, folder=case), rulings)
    if owner_session:
        transcript = owner_session_transcript(case)
        run_hook(case, payload_text(case, model=running, transcript=transcript), {"reading": NORMAL})
        return case, transcript
    return case, start_record(case, running, [("start", prompt, named)])


def gh_env(case, mode):
    """PATH with the stub gh first. Mode "ok" answers a pull request whose head branch names the step; "fail" exits 1."""
    if sys.platform == "win32":
        raise unittest.SkipTest("the stub gh is a POSIX script with a shebang line")
    bin_dir = os.path.join(case, "bin")
    os.makedirs(bin_dir, exist_ok=True)
    stub = os.path.join(bin_dir, "gh")
    with open(stub, "w", encoding="utf-8") as handle:
        handle.write(inject_cases.GH_STUB % {"python": sys.executable, "log": os.path.join(case, "gh.log"), "mode": mode,
                                             "sleep": 0, "changed": CHANGED_FILE,
                                             "head": "lane/" + inject_cases.STEP_SLUG})
    os.chmod(stub, 0o755)
    return {"PATH": bin_dir + os.pathsep + os.environ["PATH"]}


def fill_prompt_run(case, transcript, prompt, patch=None, extra_env=None):
    """One UserPromptSubmit of the session, with git and gh allowed to run."""
    return run_hook(case, prompt_text(case, transcript, prompt), dict({"allow_spawn": True}, **(patch or {})),
                    extra_env=extra_env)


class FirstPromptFill(unittest.TestCase):
    """A started session's first prompt with a whole `Step:` or `PR:` line gets the parts it lacks as UserPromptSubmit
    additionalContext (decision lane-brief-from-step, "Fill it in")."""

    def filled(self, run, cause):
        """The additionalContext the session received. The prompt is not blocked."""
        assert_not_blocked(self, run, cause)
        self.assertTrue(run.out.strip(), "%s: the session received nothing, stderr %r" % (cause, run.err[-300:]))
        return role_context(self, run, cause)

    def scope_fill(self):
        """A started session with a `Step:` line is filled, so a silence in the same case is not a hook that never fills."""
        case, transcript = fill_session(FILL_TYPED)
        text = self.filled(fill_prompt_run(case, transcript, FILL_TYPED), "scope: a started session with a Step line")
        self.assertIn(inject_cases.QUOTE_SLUG, text, "scope: the fill lacks the step's ruling")

    def test_a_first_prompt_with_a_step_line_gets_the_title_why_and_rulings(self):
        for where, running, named, prompt in (("a Sonnet session", SONNET, ABSENT, FILL_TYPED),
                                              ("a host-wrapped prompt", SONNET, ABSENT, HOST_WRAP % FILL_TYPED),
                                              ("an Opus session the caller named", OPUS, "opus", FILL_TYPED)):
            with self.subTest(where):
                case, transcript = fill_session(FILL_TYPED, running, named)
                text = self.filled(fill_prompt_run(case, transcript, prompt), where)
                for part in FILL_PARTS:
                    self.assertIn(part, text, "%s: the session did not receive %r" % (where, part))

    def test_a_first_prompt_with_a_pr_line_gets_the_changed_files(self):
        case, transcript = fill_session(FILL_PR_TYPED)
        run = fill_prompt_run(case, transcript, FILL_PR_TYPED, extra_env=gh_env(case, "ok"))
        text = self.filled(run, "a started session with a PR line")
        self.assertIn(CHANGED_FILE, text, "the session did not receive the pull request's changed file")

    def test_a_later_prompt_of_the_same_session_gets_no_fill(self):
        for where, running, named in (("a Sonnet session", SONNET, ABSENT), ("a named Opus session", OPUS, "opus")):
            with self.subTest(where):
                case, transcript = fill_session(FILL_TYPED, running, named)
                self.filled(fill_prompt_run(case, transcript, FILL_TYPED), "scope: the first prompt of " + where)
                later = fill_prompt_run(case, transcript, FILL_TYPED)
                assert_silent(self, later, "the second prompt of " + where)

    def test_a_lifted_block_fills_the_first_delivered_prompt_only(self):
        # A blocked session keeps its session state, so that alone does not say that no prompt was delivered yet.
        for where, lift in (("a timed override after a block", None), ("a one-act override on the first prompt", "once")):
            with self.subTest(where):
                case, transcript = fill_session(FILL_TYPED, OPUS)
                if lift:
                    write_owner_override(case, lift)
                else:
                    assert_blocked(self, fill_prompt_run(case, transcript, FILL_TYPED), "scope: " + where)
                    write_owner_override(case, "timed")
                text = self.filled(fill_prompt_run(case, transcript, FILL_TYPED), where + ", the first delivered prompt")
                self.assertIn(inject_cases.QUOTE_SLUG, text, "%s: the first delivered prompt was not filled" % where)
                if lift:
                    write_owner_override(case, "timed")
                later = fill_prompt_run(case, transcript, FILL_TYPED)
                assert_silent(self, later, where + ", the second delivered prompt")

    def test_a_blocked_first_prompt_and_an_owner_session_get_no_fill(self):
        self.scope_fill()
        case, transcript = fill_session(FILL_TYPED, OPUS)
        run = fill_prompt_run(case, transcript, FILL_TYPED)
        assert_blocked(self, run, "an Opus session with no model named")
        self.assertNotIn(inject_cases.QUOTE_SLUG, run.out, "the blocked prompt carried the step's ruling")
        case, transcript = fill_session(FILL_TYPED, owner_session=True)
        assert_silent(self, fill_prompt_run(case, transcript, FILL_TYPED), "a session the owner started")

    def test_a_first_prompt_with_neither_line_starts_no_process(self):
        self.scope_fill()
        for prompt in ("Start the work.", "The Step: %s line is missing here." % inject_cases.STEP_SLUG):
            with self.subTest(prompt=prompt):
                case, transcript = fill_session(prompt)
                run = fill_prompt_run(case, transcript, prompt)
                assert_silent(self, run, "a first prompt %r" % prompt)
                self.assertNotIn("SPAWN", run.err, "a first prompt %r started a process" % prompt)

    def test_a_prompt_that_already_holds_parts_gets_none_of_them_twice(self):
        typed = '%s\n\n## Rulings\n\n- r-slug: "%s" (%s, page item 1)' % (FILL_TYPED, inject_cases.QUOTE_SLUG,
                                                                          ruled_fixture.AT)
        case, transcript = fill_session(typed)
        text = self.filled(fill_prompt_run(case, transcript, typed), "a prompt that holds one ruling line")
        self.assertIn(inject_cases.QUOTE_NOTE, text, "the ruling the prompt lacks was not added")
        self.assertNotIn(inject_cases.QUOTE_SLUG, text, "the ruling the prompt holds was added again")
        # A prompt that was filled at an earlier start carries the fill's own first line.
        whole = typed + "\n\n" + text
        case, transcript = fill_session(whole)
        assert_silent(self, fill_prompt_run(case, transcript, whole), "a prompt that was filled already")

    def test_a_fill_over_the_hook_cap_is_cut_and_names_where_the_rest_is(self):
        cap = limits.field_cap("additionalContext")
        self.assertTrue(cap, "scope: hooks/limits.json names no cap for additionalContext")
        rulings = {"r-%02d" % n: ruled_fixture.entry("r-%02d" % n, step=inject_cases.STEP_SLUG,
                                                     quote="Owner: rule %02d %s" % (n, "keep the rows. " * 40))
                   for n in range(30)}
        self.assertGreater(sum(len(r["quote"]) for r in rulings.values()), cap, "scope: the rulings fit under the cap")
        for where, extra, mode in (("a step whose rulings pass the cap", "", None),
                                   ("the same step with a PR line", "\nPR: 7", "ok")):
            with self.subTest(where):
                prompt = ROLE_PROMPT + "\n" + FILL_TYPED + extra
                case, transcript = fill_session(prompt, rulings=rulings)
                env = gh_env(case, mode) if mode else None
                text = self.filled(fill_prompt_run(case, transcript, prompt, extra_env=env), where)
                self.assertLessEqual(len(text), cap, "the added text is over the hook cap")
                self.assertIn("lease take coordinator", text, "the cut lost the role line")
                self.assertIn("~/.claude/bin/brief %s --role lane" % inject_cases.STEP_SLUG, text,
                              "the cut text does not say which command prints the rest")
                self.assertTrue(any("~/.claude/bin/brief " in line for line in inject_cases.outside_fences(text)),
                                "the command line sits inside the quoted block, so it reads as quoted data")
                # The named command prints none of these notes, so a cut must not drop them.
                self.assertRegex(text, inject_cases.NO_PUSH, "the cut lost the push note")
                self.assertIn("No fences line", text, "the cut lost the fences note")
                self.assertIn("No check line", text, "the cut lost the check note")
                if mode:
                    # The named command prints no pull request file, so a cut must not drop it.
                    self.assertIn(CHANGED_FILE, text, "the cut lost the pull request's changed file")

    def test_a_started_lane_is_never_told_to_push_nothing(self):
        case, transcript = fill_session(FILL_TYPED)
        plain = self.filled(fill_prompt_run(case, transcript, FILL_TYPED), "scope: a started session that is no lane")
        self.assertRegex(plain, inject_cases.NO_PUSH, "scope: a session with no Push line gets no push note")
        prompt = shared_names.lane_brief_line(inject_cases.STEP_SLUG, "feed") + "\n" + FILL_TYPED
        case, transcript = fill_session(prompt)
        text = self.filled(fill_prompt_run(case, transcript, prompt), "a started lane")
        self.assertIn(inject_cases.QUOTE_NOTE, text, "scope: the lane's prompt was not filled")
        self.assertNotRegex(text, inject_cases.NO_PUSH, "a started lane was told to push nothing")

    def test_a_failed_read_never_blocks_and_says_unknown_or_nothing(self):
        self.scope_fill()
        for where, prompt, branch, mode in (("no record branch", FILL_TYPED, False, "ok"),
                                            ("a failed gh read", FILL_PR_TYPED, True, "fail")):
            with self.subTest(where):
                case, transcript = fill_session(prompt, record_branch=branch)
                run = fill_prompt_run(case, transcript, prompt, extra_env=gh_env(case, mode))
                assert_not_blocked(self, run, where)
                if run.out.strip():
                    self.assertIn("unknown", role_context(self, run, where).lower(),
                                  "%s: the added text does not say unknown" % where)

    def test_a_filler_that_cannot_load_leaves_the_prompt_and_the_role_line(self):
        prompt = ROLE_PROMPT + "\n" + FILL_TYPED
        case, transcript = fill_session(prompt)
        text = self.filled(fill_prompt_run(case, transcript, prompt), "scope: a role sentence and a Step line")
        self.assertIn(inject_cases.QUOTE_SLUG, text, "the fill was lost when the prompt names a role")
        self.assertIn("lease take coordinator", text, "the role line was lost when the prompt was filled")
        case, transcript = fill_session(prompt)
        run = fill_prompt_run(case, transcript, prompt, patch={"hide": ["brief_from_step"]})
        text = self.filled(run, "a filler that cannot load")
        self.assertIn("lease take coordinator", text, "a filler that cannot load silenced the role line")
        self.assertNotIn(inject_cases.QUOTE_SLUG, text, "scope: the filler was not hidden, so the fail-open is untested")


if __name__ == "__main__":
    unittest.main(verbosity=2)
