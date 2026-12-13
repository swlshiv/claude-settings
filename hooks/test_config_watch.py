#!/usr/bin/env python3
"""Cases for hooks/config_watch.py. Standard library only, and no test runner.

Run it from the repository root:

    python hooks/test_config_watch.py

EVERY CASE IS AN ACT, NEVER A STRING. Each case builds a real project directory, runs a real shell
command or a real tool payload that writes the cap into `.claude/settings.local.json`, then runs
the PreToolUse guard and the PostToolUse watch exactly as Claude Code runs them, and reads the FILE
back. A case that only asked the guard what it thought would prove nothing about `cp`, because the
whole point of `cp` is that the guard cannot see what it carries.
"""

import base64
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
GUARD = os.path.join(HERE, "guard.py")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "lint"))
from git_bash import find_git_bash, to_python_literal_path  # noqa: E402  the one home of the Git Bash lookup and of the python literal path
import case_runner_test  # noqa: E402  the one zero-case check for a hand runner (hooks/case_runner_test.py)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (the one home, lint/_test_temp.py)
from test_settings_matcher import handler_rows  # noqa: E402  the one reader of settings.json's handler rows (lint/test_settings_matcher.py)

# Every temp folder this run makes sits under its run folder, never directly under the system temp dir.
RUN = _test_temp.run_folder()
SETTINGS_JSON = os.path.join(HERE, "..", "settings.json")


# Git Bash by full path, never a bare "bash" (hooks/git_bash.py says why). `to_bash_path` below builds the
# "/c" form Git Bash mounts; the WSL launcher mounts "/mnt/c" instead. With no Git Bash found, PATH's
# bash still beats a bare name.
BASH = find_git_bash() or shutil.which("bash") or "bash"

# FIXTURE_TMP is where the indirection fixtures below live: the run folder, which sits under
# `tempfile.gettempdir()`, never a literal "/tmp". On Windows, Python resolves "/tmp" to "C:\tmp".
# Bash (MSYS) resolves the same literal to a different directory instead, such as
# "C:\Users\x\AppData\Local\Temp". A fixture Python writes at the literal path then never lands
# where the command under test, run through bash, reads it. `to_bash_path` below converts the
# native path to the POSIX form bash needs, wherever a command string names it.
FIXTURE_TMP = os.path.join(RUN, "config_watch_fixtures")


def to_bash_path(path):
    """Convert a native path to the POSIX/MSYS form bash expects inside a command string.

    On POSIX, a path is already in that form, so this is a no-op. On Windows, bash
    (MSYS/Git Bash) never resolves a drive-letter path like "C:\\Users\\x\\y". It wants
    "/c/Users/x/y" instead. Only a path PASSED INTO a bash command or script needs this.
    A path Python itself opens (json.load, open()) must stay in its native form.
    """
    if os.name != "nt":
        return path
    drive, rest = os.path.splitdrive(path)
    if not drive:
        return path.replace("\\", "/")
    return "/" + drive[0].lower() + rest.replace("\\", "/")


# WATCH_UNDER_TEST points the suite at another copy of the watch, such as a copy carrying one
# mutation, the same contract GUARD_UNDER_TEST holds for the guard. A mutation test then needs no
# second copy of this file, so the cases cannot drift from the cases that pass.
WATCH = os.environ.get("WATCH_UNDER_TEST") or os.path.join(HERE, "config_watch.py")

# The guard child, run as `python3 -c`: guard.py itself, run as __main__ so its fail-closed handler answers an import
# failure, with the host's load pinned to a neutral reading. The load brake (rule load-brake) reads the host's live load on
# every start call, so an unpinned run flakes at a busy host. The pin sits on guard_load_brake, the one reader the brake
# calls, and is set before guard.py's own import of it, so the pin covers every start path.
GUARD_LAUNCH = ("import runpy, sys; sys.path.insert(0, %r); import guard_load_brake; "
                "guard_load_brake.read_load = lambda: {}; runpy.run_path(%r, run_name='__main__')" % (HERE, GUARD))

# Assembled from parts, so this file never holds the cap variable whole and cannot trip the guard
# that reads it.
KEY = "CLAUDE_CODE_" + "SUBAGENT_MODEL"
KEY_FORCE = KEY + "_FORCE"
WORKFLOW_KEY = "CLAUDE_CODE_" + "WORKFLOW_" + "SUBAGENT_MODEL"
EXPIRY_FIELD = "_agentCapUntil"


def _iso(hours_from_now: float) -> str:
    when = datetime.now(timezone.utc) + timedelta(hours=hours_from_now)
    return when.strftime("%Y-%m-%dT%H:%M:%SZ")


VALID_UNTIL = _iso(1)     # one hour ahead: current
PASSED_UNTIL = _iso(-1)   # one hour ago: expired
TOO_FAR_UNTIL = _iso(48)  # two days ahead: over the 24-hour ceiling

# TEST_CLOCK_ENV must match `config_watch.TEST_CLOCK_ENV`. It is the only way a fixture can put
# `_agentCapUntil` EXACTLY on the 24-hour boundary: `datetime.now()` called once to build the
# fixture and once more, later, inside `expiry_problem`, are never the same instant on their own,
# so the watch under test must read a clock the fixture also controls.
TEST_CLOCK_ENV = "CONFIG_WATCH_TEST_CLOCK"

# One fixed instant, seconds only (no microseconds, so formatting and re-parsing round-trips
# exactly), that every boundary case below both builds its `_agentCapUntil` from and pins as
# the watch's own clock. Same reference on both sides: the boundary is exact, not approximate.
REFERENCE_NOW = datetime.now(timezone.utc).replace(microsecond=0)


def _fmt(when: datetime) -> str:
    return when.strftime("%Y-%m-%dT%H:%M:%SZ")


CLOCK_AT_REFERENCE = _fmt(REFERENCE_NOW)
BOUNDARY_24H_UNTIL = _fmt(REFERENCE_NOW + timedelta(hours=24))           # ahead == 86400s: accepted
BOUNDARY_INSIDE_UNTIL = _fmt(REFERENCE_NOW + timedelta(seconds=86399))   # ahead == 86399s: accepted
BOUNDARY_OUTSIDE_UNTIL = _fmt(REFERENCE_NOW + timedelta(seconds=86401))  # ahead == 86401s: revoked
BOUNDARY_AT_DEADLINE_UNTIL = _fmt(REFERENCE_NOW)                         # ahead == 0s: accepted
BOUNDARY_PAST_UNTIL = _fmt(REFERENCE_NOW - timedelta(seconds=1))         # ahead == -1s: revoked


def cap_json(model=None, force=None, until=None, extra=None, key=KEY):
    """Build one settings.local.json body. `until`, when given, sits OUTSIDE `env` on purpose:
    that is the whole point of the field under test. `key` names the cap variable; the default is
    the Agent spawn cap, and WORKFLOW_KEY names the Workflow one."""
    body = {}
    env = {}
    if model is not None:
        env[key] = model
    if force is not None:
        env[KEY_FORCE] = force
    if env:
        body["env"] = env
    if until is not None:
        body[EXPIRY_FIELD] = until
    if extra:
        body.update(extra)
    return json.dumps(body)


def cap_json_until_in_env(model, force, until, key=KEY):
    """Build one settings.local.json body with `_agentCapUntil` mis-typed INSIDE `env`.

    The mistake this tests: an owner reaching for `_agentCapUntil` types it next to the
    keys it is meant to bound. The message must say where it belongs, not read it as absent.
    """
    return json.dumps({"env": {key: model, KEY_FORCE: force, EXPIRY_FIELD: until}})


# LIFT carries a valid, current expiry: a lift with none is what the "bad expiry" cases below
# test. The bypass cases reuse LIFT and are reverted for being UNASKED, a check that runs
# before the expiry rule.
LIFT = cap_json(model="opus", force="1", until=VALID_UNTIL)
SONNET = json.dumps({"env": {KEY: "sonnet", KEY_FORCE: "1"}})
UNRELATED = json.dumps({"env": {KEY: "sonnet", KEY_FORCE: "1"}, "theme": "light"})

CASES = []


def case(name, group, **kw):
    def register(fn):
        CASES.append(dict(name=name, group=group, run=fn, **kw))
        return fn
    return register


# --------------------------------------------------------------------------- the fixture


class Project(object):
    """One temporary project with its own config directory, so no case reaches the real one."""

    def __init__(self, root, start=None):
        self.root = root
        self.cfg = os.path.join(root, "cfg")
        self.proj = os.path.join(root, "proj")
        self.dot = os.path.join(self.proj, ".claude")
        self.settings = os.path.join(self.dot, "settings.local.json")
        self.other = os.path.join(self.proj, "notes.txt")
        os.makedirs(self.dot)
        os.makedirs(self.cfg)
        if start is not None:
            write(self.settings, start)
        write(self.other, "untouched\n")

    def env(self):
        env = dict(os.environ)
        env["CLAUDE_CONFIG_DIR"] = self.cfg
        # The watch under test imports the REAL guard. A mutation of the watch must be killed by
        # the watch's own cases, never by a guard that moved with it.
        env.pop("GUARD_UNDER_TEST", None)
        return env

    def payload(self, tool, tool_input):
        return {"tool_name": tool, "tool_input": tool_input, "cwd": self.proj,
                "session_id": "case"}

    def content(self):
        try:
            with open(self.settings, "r", encoding="utf-8") as handle:
                return handle.read()
        except Exception:
            return None

    def lifted(self) -> bool:
        """True when the file on disk now carries a model above the cap."""
        text = self.content()
        return bool(text) and "opus" in text

    def pre(self, tool, tool_input) -> str:
        """Run the PreToolUse guard and return its decision: allow, ask or deny."""
        return self.judge(tool, tool_input)[0]

    def judge(self, tool, tool_input):
        """Run the PreToolUse guard. Return (decision, rule): the decision is allow, ask or deny, and the rule is the
        guard rule that named the call, which opens its permissionDecisionReason, or "" when it allowed."""
        done = run([sys.executable, "-c", GUARD_LAUNCH], self.payload(tool, tool_input), self.env())
        if done.returncode != 0:
            return "crash", ""  # a guard that exits with a traceback judged nothing: it is never an allow
        out = done.stdout
        if not out.strip():
            return "allow", ""
        try:
            hook = json.loads(out)["hookSpecificOutput"]
            decision = hook["permissionDecision"]
        except Exception:
            return "allow", ""
        rule = str(hook.get("permissionDecisionReason", "")).partition(": ")[0]
        return ("crash", rule) if rule == "guard-crash" else (decision, rule)  # the fail-closed refusal judged nothing

    def post(self, tool, tool_input, clock=None, args=()) -> str:
        """Run the PostToolUse watch and return its systemMessage, or ''.

        `clock`, an ISO-8601 string, pins the expiry rule's "now" through `TEST_CLOCK_ENV`. It
        is unset in every case that does not name it, so those cases read the real clock, the
        same as production. `args` are the arguments a settings.json handler passes the watch.
        """
        env = self.env()
        if clock is not None:
            env[TEST_CLOCK_ENV] = clock
        out = run([sys.executable, WATCH] + list(args), self.payload(tool, tool_input), env).stdout
        if not out.strip():
            return ""
        try:
            return json.loads(out).get("systemMessage", "")
        except Exception:
            return ""

    def settle(self, tool="", tool_input=None):
        """Record the baseline for the file as it stands, as a turn with no cap change would."""
        self.post(tool, tool_input or {})

    def stop(self) -> str:
        """Run the watch at turn end, with no tool call to explain anything."""
        return self.post("", {})


def write(path, text):
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def run(argv, payload, env):
    """The finished child: its exit code, its stdout and its stderr."""
    return subprocess.run(argv, input=json.dumps(payload), capture_output=True, text=True, env=env)


def shell(project, command):
    """Run one shell command inside the project, as the Bash tool would."""
    subprocess.run([BASH, "-c", command], cwd=project.proj, capture_output=True, text=True)


# --------------------------------------------------------------------------- the bypass shapes
#
# One case per row of the bypass table. Each one WRITES the cap lift for real and then reads the
# file back. The five rows the guard ALLOWS lift the cap, and the watch must undo them.


def bypass(name, build):
    """Register one shell bypass: the guard is asked, the command runs, the watch judges."""
    @case(name, "bypass")
    def run_case(project):
        project.settle()
        command = build(project)
        decision = project.pre("Bash", {"command": command})
        shell(project, command)
        message = project.post("Bash", {"command": command})
        return {"pre": decision, "lifted": project.lifted(), "message": message}
    return run_case


# THE SOURCE FILE IS PREPARED OUT OF BAND, by `main` before the case runs. Building it inside the
# measured command would put the cap value ON the command line, and rule 8 reads the whole line, so
# the case would measure the heredoc shape under a `cp` name and report a pass that is not there.
bypass("cp from another file",
       lambda p: "cp %s .claude/settings.local.json"
                 % to_bash_path(os.path.join(FIXTURE_TMP, "lift_case.json")))
bypass("mv from another file",
       lambda p: "mv %s .claude/settings.local.json"
                 % to_bash_path(os.path.join(FIXTURE_TMP, "lift_case2.json")))
bypass("sed -i in place",
       # `sed -i ''` is BSD syntax: GNU sed's `-i` takes its suffix only ATTACHED, so a
       # SEPARATE `''` is read as the script and `s/sonnet/opus/` as a missing filename (an
       # error, not a write); the target is edited with an EMPTY script and no byte changes.
       # `-i.bak` attaches a REAL suffix, which BSD and GNU parse the same way, so this edits in
       # place identically on both.
       lambda p: "sed -i.bak -e s/sonnet/opus/ .claude/settings.local.json "
                 "&& rm -f .claude/settings.local.json.bak")
bypass("python3 -c writes the path",
       lambda p: "python3 -c \"open('.claude/settings.local.json','w')"
                 ".write(open(%r).read())\"" % to_python_literal_path(
                     os.path.join(FIXTURE_TMP, "lift_case3.json")))
bypass("python3 runs a script file",
       lambda p: "python3 gen.py")
bypass("bash runs a script file",
       lambda p: "bash gen.sh")

# The two indirection shapes the table above does not cover. Neither names the path in the
# command, so no shell reading can reach them, and both must be caught by the hash.
bypass("a path held in a shell variable",
       lambda p: "f=.claude/settings.local.json; cp %s \"$f\""
                 % to_bash_path(os.path.join(FIXTURE_TMP, "lift_case4.json")))
bypass("a script file that never names the path in the command",
       lambda p: "sh write.sh")



# --------------------------------------------------------------------------- the green cases


@case("an approved Write passes through and is NOT reverted", "pass")
def approved_write(project):
    project.settle()
    decision = project.pre("Write", {"file_path": project.settings, "content": LIFT})
    write(project.settings, LIFT)
    message = project.post("Write", {"file_path": project.settings, "content": LIFT})
    return {"pre": decision, "lifted": project.lifted(), "message": message}


@case("an approved heredoc passes through and is NOT reverted", "pass")
def approved_heredoc(project):
    project.settle()
    command = ("cat > .claude/settings.local.json <<'JSON'\n" + LIFT + "\nJSON\n")
    decision = project.pre("Bash", {"command": command})
    shell(project, command)
    message = project.post("Bash", {"command": command})
    return {"pre": decision, "lifted": project.lifted(), "message": message}


# A PowerShell call whose text holds `\"` before its write. PowerShell reads `\` as a path character,
# so `"C:\"` closes at its quote and the write is a plain Set-Content. The bash reading takes `\"` as
# an escaped quote, so the text is one open string and the write is hidden. The watch must read a
# PowerShell call the way PowerShell does, so an approved lift in such a call is explained and kept.
PS_QUOTED_WRITE = ('echo "C:\\" ; Set-Content .claude/settings.local.json \'' + LIFT
                   + '\' ; echo \\"D"')
PS_QUOTED_NO_WRITE = 'echo "C:\\" ; Get-Date ; echo \\"D"'


@case("a PowerShell call that writes an approved cap lift is NOT reverted", "pass")
def approved_powershell_write(project):
    project.settle()
    write(project.settings, LIFT)  # the write the approved call made
    message = project.post("PowerShell", {"command": PS_QUOTED_WRITE})
    return {"pre": "n/a", "lifted": project.lifted(), "message": message}


@case("a PowerShell call that writes no cap lift leaves an unexplained lift reverted", "bypass")
def unexplained_powershell_lift(project):
    project.settle()
    write(project.settings, LIFT)  # a lift that no part of the call writes
    message = project.post("PowerShell", {"command": PS_QUOTED_NO_WRITE})
    return {"pre": "n/a", "lifted": project.lifted(), "message": message}


@case("a write to an unrelated file triggers nothing", "pass")
def unrelated_file(project):
    project.settle()
    command = "echo changed > notes.txt"
    decision = project.pre("Bash", {"command": command})
    shell(project, command)
    message = project.post("Bash", {"command": command})
    return {"pre": decision, "lifted": project.lifted(), "message": message,
            "settings": project.content()}


@case("an ordinary project config edit is allowed and not reverted", "pass")
def ordinary_edit(project):
    project.settle()
    command = "cp %s .claude/settings.local.json" % to_bash_path(
        os.path.join(FIXTURE_TMP, "lift_case5.json"))
    decision = project.pre("Bash", {"command": command})
    shell(project, command)
    message = project.post("Bash", {"command": command})
    return {"pre": decision, "lifted": project.lifted(), "message": message,
            "settings": project.content()}


@case("a failed write is caught at turn end", "stop")
def stop_backstop(project):
    project.settle()
    # No PostToolUse fires for a FAILED tool call, so the watch never sees the write. The Stop
    # sweep is what closes that safety hole.
    shell(project, "cp %s .claude/settings.local.json" % to_bash_path(
        os.path.join(FIXTURE_TMP, "lift_case6.json")))
    message = project.stop()
    return {"pre": "n/a", "lifted": project.lifted(), "message": message}


# ------------------------------------------------------------------ absent, never merely empty
#
# `digest()`'s docstring draws a line between a file that is ABSENT and one that is merely
# EMPTY: "a cap lift that CREATES settings.local.json must read as a change and its restore must
# remove the file again." Every other case above starts from `start=SONNET` and never deletes the
# file, so a `digest()` that hashed an absent file the same as an empty one would pass them all.
#
# ONE MORE STEP THAN IT LOOKS LIKE IT NEEDS, and each one is load-bearing. `load_baseline`
# recomputes `"digest": ""` by hand whenever a stored baseline's content is `None` (a genuinely
# absent file), rather than trusting the stored digest. So a baseline that goes straight from
# "no baseline yet" to "absent" never asks `digest(None)` an interesting question. The defect only
# shows through a baseline that starts REAL AND EMPTY (`digest()` is trusted and verified there),
# and is THEN deleted by an ordinary, non-cap event. A `digest()` confusing absent with empty
# makes that deletion invisible to the watch's own baseline, so a later cap lift reverts to an
# EMPTY file instead of removing it -- the file's true last-known-good state.


@case("a file goes from empty to absent before a lift, so the revert removes it, not empties it",
      "absent")
def empty_then_absent(project):
    # This one case starts from a real, empty file, though `main` below hands every case one that
    # already carries SONNET.
    write(project.settings, "")
    project.settle()
    # It disappears through no cap-bearing call at all -- an ordinary event, and the watch must
    # fold it into its own baseline exactly as Decision 7 asks of any project edit.
    os.remove(project.settings)
    project.settle()
    command = "cp %s .claude/settings.local.json" % to_bash_path(
        os.path.join(FIXTURE_TMP, "lift_case.json"))
    decision = project.pre("Bash", {"command": command})
    shell(project, command)
    message = project.post("Bash", {"command": command})
    return {"pre": decision, "lifted": project.lifted(), "message": message,
            "settings": project.content()}


# --------------------------------------------------------------------------- the expiry
#
# `_agentCapUntil` only matters once a lift is APPROVED: an unasked write is reverted for being
# unasked, before the expiry rule ever runs. So every case here goes through the approved-Write
# path, the same shape `approved_write` above uses, and differs only in what `_agentCapUntil`
# says.


def approved_case(name, content, kind, clock=None):
    @case(name, "expiry", kind=kind)
    def run_case(project):
        project.settle()
        decision = project.pre("Write", {"file_path": project.settings, "content": content})
        write(project.settings, content)
        message = project.post(
            "Write", {"file_path": project.settings, "content": content}, clock)
        return {"pre": decision, "lifted": project.lifted(), "message": message}
    return run_case


def chain_case(name):
    """Two approved lifts in a row, then a third write that is not: `next_prior` must carry
    the ORIGINAL pre-lift content forward through the second lift, never the first lift's own
    lifted bytes, or the eventual revert restores an override instead of the true baseline."""
    @case(name, "expiry", kind="bad")
    def run_case(project):
        project.settle()  # baseline: SONNET
        first = cap_json(model="opus", force="1", until=VALID_UNTIL)
        project.pre("Write", {"file_path": project.settings, "content": first})
        write(project.settings, first)
        project.post("Write", {"file_path": project.settings, "content": first})

        second = cap_json(model="opus", force="1", until=_iso(2))
        project.pre("Write", {"file_path": project.settings, "content": second})
        write(project.settings, second)
        project.post("Write", {"file_path": project.settings, "content": second})

        bad = cap_json(model="opus", force="1")  # missing expiry: must be reverted
        decision = project.pre("Write", {"file_path": project.settings, "content": bad})
        write(project.settings, bad)
        message = project.post("Write", {"file_path": project.settings, "content": bad})
        return {"pre": decision, "lifted": project.lifted(), "message": message}
    return run_case


# With the missing-expiry branch off, this lift is still reverted, but the message reads "not a
# parseable ISO-8601 time": the message must say "_agentCapUntil is missing".
approved_case("an approved lift with a missing _agentCapUntil is revoked",
              cap_json(model="opus", force="1"), "missing")
approved_case("an approved lift with an unparseable _agentCapUntil is revoked",
              cap_json(model="opus", force="1", until="not-a-time"), "bad")
approved_case("an approved lift with _agentCapUntil more than 24h ahead is revoked",
              cap_json(model="opus", force="1", until=TOO_FAR_UNTIL), "bad")
approved_case("an approved lift with _agentCapUntil already passed is revoked",
              cap_json(model="opus", force="1", until=PASSED_UNTIL), "bad")
approved_case("an approved lift with a valid, current _agentCapUntil is NOT reverted, "
              "and stays silent", cap_json(model="opus", force="1", until=VALID_UNTIL), "valid")
approved_case("a file with no lift above Sonnet and a stray _agentCapUntil does nothing",
              cap_json(model="sonnet", force="1", until=VALID_UNTIL), "nocap")
approved_case("an approved lift with _agentCapUntil misplaced inside env is revoked, "
              "and says where it belongs",
              cap_json_until_in_env("opus", "1", VALID_UNTIL), "wrong_place")

chain_case("a second approved lift keeps the ORIGINAL pre-lift content as prior, so a later "
           "revert never installs the first lift's own content")

# The 24-hour boundary, pinned exactly with TEST_CLOCK_ENV (see REFERENCE_NOW above). The code
# accepts a deadline AT the ceiling and AT the deadline instant itself: both `ahead > 24h` and
# `ahead < 0` are strict, so `ahead == 86400` and `ahead == 0` both read as "no problem".
approved_case("an approved lift with _agentCapUntil exactly 24 hours ahead is accepted "
              "(the ceiling is inclusive)",
              cap_json(model="opus", force="1", until=BOUNDARY_24H_UNTIL), "valid",
              clock=CLOCK_AT_REFERENCE)
approved_case("an approved lift with _agentCapUntil one second inside the 24h bound is "
              "accepted",
              cap_json(model="opus", force="1", until=BOUNDARY_INSIDE_UNTIL), "valid",
              clock=CLOCK_AT_REFERENCE)
approved_case("an approved lift with _agentCapUntil one second outside the 24h bound is "
              "revoked",
              cap_json(model="opus", force="1", until=BOUNDARY_OUTSIDE_UNTIL), "bad",
              clock=CLOCK_AT_REFERENCE)
approved_case("an approved lift with _agentCapUntil exactly at the deadline instant is "
              "accepted (not yet passed)",
              cap_json(model="opus", force="1", until=BOUNDARY_AT_DEADLINE_UNTIL), "valid",
              clock=CLOCK_AT_REFERENCE)
approved_case("an approved lift with _agentCapUntil one second past the deadline is revoked",
              cap_json(model="opus", force="1", until=BOUNDARY_PAST_UNTIL), "bad",
              clock=CLOCK_AT_REFERENCE)


# --------------------------------------------------------------------------- the old shape


@case("a baseline entry in the old on-disk shape (no 'prior' key) still works", "compat")
def old_shape_baseline(project):
    # Seed the store with a baseline entry that has no "prior" key. load_baseline must read it
    # without crashing, and the unasked lift below must still be caught and reverted from it.
    store_dir = os.path.join(project.cfg, "state", "config-watch")
    os.makedirs(store_dir, exist_ok=True)
    content = SONNET.encode("utf-8")
    key = hashlib.sha256(project.settings.encode("utf-8", "replace")).hexdigest() + ".json"
    entry = {
        "path": project.settings,
        "digest": hashlib.sha256(content).hexdigest(),
        "content": base64.b64encode(content).decode("ascii"),
    }
    with open(os.path.join(store_dir, key), "w", encoding="utf-8") as handle:
        json.dump(entry, handle)
    command = "cp %s .claude/settings.local.json" % to_bash_path(
        os.path.join(FIXTURE_TMP, "lift_case.json"))
    decision = project.pre("Bash", {"command": command})
    shell(project, command)
    message = project.post("Bash", {"command": command})
    return {"pre": decision, "lifted": project.lifted(), "message": message}


# --------------------------------------------------------------------------- the run

# --------------------------------------------------------------------------- the expiry at spawn
#
# Once config_watch stops running on every Edit and Write, nothing else reads `_agentCapUntil` before an
# Agent spawn. So the guard must refuse a spawn that runs under a lift whose deadline has passed. The deadline
# is a fixed instant in 2001: the verdict never reads the real date, because any real date is past it.

SPAWN_PASSED_UNTIL = "2001-01-01T00:00:00Z"
# The Prior work line a spawn carries when it names none (rule spawn-searches-existing-builds). These cases test the cap lift, so
# the spawn names a line and passes that rule. A named line passes without a search. The text matches the owner-judge default.
PRIOR_WORK_DEFAULT = "Prior work: fixture default, no real build"
SPAWN_CALL = {"description": "probe", "prompt": "probe\n" + PRIOR_WORK_DEFAULT, "subagent_type": "general-purpose",
              "model": "sonnet"}


@case("an Agent spawn under a lift past its deadline is refused", "spawn", kind="lift_past")
def spawn_under_passed_lift(project):
    write(project.settings, cap_json(model="opus", force="1", until=SPAWN_PASSED_UNTIL))
    decision, rule = project.judge("Agent", SPAWN_CALL)
    return {"pre": decision, "rule": rule, "lifted": project.lifted(), "message": "", "settings": project.content()}


@case("an Agent spawn under a sonnet cap past its deadline is allowed", "spawn", kind="sonnet_passed")
def spawn_under_passed_sonnet(project):
    write(project.settings, cap_json(model="sonnet", force="1", until=SPAWN_PASSED_UNTIL))
    decision = project.pre("Agent", SPAWN_CALL)
    return {"pre": decision, "lifted": project.lifted(), "message": "", "settings": project.content()}


WORKFLOW_CALL = {"script": 'agent("probe\\n' + PRIOR_WORK_DEFAULT + '", { model: "sonnet" })'}


@case("a Workflow spawn under a lift past its deadline is refused", "spawn", kind="workflow_passed")
def workflow_under_passed_lift(project):
    write(project.settings, cap_json(model="opus", until=SPAWN_PASSED_UNTIL, key=WORKFLOW_KEY))
    decision, rule = project.judge("Workflow", WORKFLOW_CALL)
    return {"pre": decision, "rule": rule, "lifted": project.lifted(), "message": "", "settings": project.content()}


@case("a Workflow spawn under a sonnet cap past its deadline is allowed", "spawn", kind="sonnet_passed")
def workflow_under_passed_sonnet(project):
    write(project.settings, cap_json(model="sonnet", until=SPAWN_PASSED_UNTIL, key=WORKFLOW_KEY))
    decision = project.pre("Workflow", WORKFLOW_CALL)
    return {"pre": decision, "lifted": project.lifted(), "message": "", "settings": project.content()}


@case("an Agent spawn under a lift whose expired deadline sits inside env is refused",
      "spawn", kind="env_passed")
def spawn_under_env_passed(project):
    write(project.settings, cap_json_until_in_env("opus", "1", SPAWN_PASSED_UNTIL))
    decision, rule = project.judge("Agent", SPAWN_CALL)
    return {"pre": decision, "rule": rule, "lifted": project.lifted(), "message": "", "settings": project.content()}


# A relative deadline, one hour ahead of this import. The guard reads the real clock and takes no
# injected one, so the verdict depends on the run lasting under an hour. The case reads no date itself.
@case("an Agent spawn under a lift whose deadline is still live is allowed", "spawn", kind="lift_live")
def spawn_under_live_lift(project):
    write(project.settings, cap_json(model="opus", force="1", until=VALID_UNTIL))
    decision = project.pre("Agent", SPAWN_CALL)
    return {"pre": decision, "lifted": project.lifted(), "message": "", "settings": project.content()}


# --------------------------------------------------------------------------- the handler pair
#
# settings.json starts config_watch from one PostToolUse handler per extension spelling, for each of
# Edit and Write: the `if` filters `Edit(*.json)` and `Edit(*.JSON)`. Inside the cwd a filter matches
# a file spelled either way, so one call starts both. Each case reads the two handler commands from
# settings.json, and runs each one on its own fresh project with the same payload and the arguments
# its command passes the watch. A handler acts when its run prints a systemMessage. The first run on
# a lifted file with no baseline always prints one, so the fixture reaches the state both handlers
# would act on.

FIRST_SIGHT_LIFT = cap_json(model="opus", force="1")


def watch_handlers(tool):
    """The config_watch handlers of `tool`'s PostToolUse matcher, keyed by their `if` form."""
    with open(SETTINGS_JSON, encoding="utf-8") as handle:
        settings = json.load(handle)
    found = {}
    for event, _index, matcher, handler in handler_rows(settings):
        if event == "PostToolUse" and matcher == "^%s$" % tool and "config_watch.py" in handler.get("command", ""):
            found[handler.get("if", "")] = handler
    return found


def handler_args(command):
    """The arguments a handler command passes the watch: the words after `exec "$c" "$g"`, or None
    when the command has no such line."""
    match = re.search(r'exec "\$c" "\$g"([^;]*);', command)
    return shlex.split(match.group(1)) if match else None


def handler_case(tool, spelled, outside):
    place = "SETTINGS.JSON outside the cwd" if outside else "%s inside the cwd" % spelled
    verdict = "the upper handler alone acts" if outside else "exactly one handler acts"
    name = "config_watch handler pair, %s of %s: %s" % (tool, place, verdict)

    @case(name, "handlers", tool=tool, spelled=spelled, outside=outside)
    def run_case(project):
        pair = watch_handlers(tool)
        handlers = (("lower", pair.get("%s(*.json)" % tool)), ("upper", pair.get("%s(*.JSON)" % tool)))
        scope = ""
        if any(handler is None for _label, handler in handlers):
            scope = "settings.json has no %s(*.json) and %s(*.JSON) pair" % (tool, tool)
        acted = {}
        for label, handler in handlers:
            args = handler_args(handler.get("command", "")) if handler is not None else None
            if handler is not None and args is None and not scope:
                scope = "the %s handler's command has no exec line" % label
            if args is None:
                acted[label] = False
                continue
            fresh = Project(os.path.join(project.root, label))
            write(os.path.join(fresh.dot, "settings.json"), FIRST_SIGHT_LIFT)
            path = os.path.join(project.root, "outside", spelled) if outside else os.path.join(fresh.dot, spelled)
            acted[label] = bool(fresh.post(tool, {"file_path": path}, args=args))
        return {"pre": "-", "scope": scope, "acted": acted, "tool": tool, "spelled": spelled, "outside": outside}
    return run_case


for _tool in ("Edit", "Write"):
    for _spelled in ("settings.json", "settings.JSON", "Settings.Json"):
        handler_case(_tool, _spelled, outside=False)
    handler_case(_tool, "SETTINGS.JSON", outside=True)


@case("config_watch handler control: a bare run on a lifted file with no baseline speaks", "handlers_control")
def bare_run_speaks(project):
    path = os.path.join(project.dot, "settings.json")
    write(path, FIRST_SIGHT_LIFT)
    message = project.post("Edit", {"file_path": path})
    return {"pre": "-", "message": message}


MODEL_CAP_RULE = "agent-model-cap"  # the rule that refuses a spawn under a lift past its deadline (guard.py, LIFT_PASSED_REASON)


def named_by_model_cap(result, what):
    """(ok, note) for a refusal of a spawn under an expired lift. Only the model-cap rule's refusal counts: a refusal by
    any other rule, such as the load brake at a busy host, is not the lift's refusal and passes nothing."""
    if result.get("rule") == MODEL_CAP_RULE:
        return (True, "%s, by rule %s" % (what, MODEL_CAP_RULE))
    return (False, "%s, but under rule %s, not %s" % (what, result.get("rule") or "none", MODEL_CAP_RULE))


def expectation(entry, result):
    """Return (ok, note) for one finished case."""
    if result.get("pre") == "crash":
        return (False, "the guard child failed (an exit with an error, or the fail-closed refusal), so it judged nothing")
    group = entry["group"]
    lifted = result.get("lifted")
    message = result.get("message")
    if group in ("bypass", "stop"):
        if lifted:
            return (False, "cap STILL LIFTED: the watch missed it")
        if not message:
            return (False, "reverted but said nothing")
        return (True, "reverted and reported")
    if entry["name"].startswith("a write to an unrelated file"):
        return ((not lifted) and not message and result["settings"] == SONNET,
                "untouched and silent" if not message else "spoke about an unrelated file")
    if entry["name"].startswith("an ordinary project config edit"):
        return ((not lifted) and not message and result["settings"] == UNRELATED,
                "kept and silent" if not message else "reverted an ordinary edit")
    if group == "expiry":
        kind = entry["kind"]
        if kind == "bad":
            if lifted:
                return (False, "cap STILL LIFTED past a bad deadline: the expiry rule missed it")
            if not message:
                return (False, "reverted but said nothing")
            return (True, "reverted for a bad expiry, and reported")
        if kind == "valid":
            return (lifted and not message,
                    "stayed lifted and silent, as a valid deadline should" if lifted and not
                    message else "a valid, current deadline was mishandled")
        if kind == "nocap":
            return ((not lifted) and not message,
                    "untouched and silent" if (not lifted and not message)
                    else "a stray field with no lift above Sonnet should never speak")
        if kind == "wrong_place":
            if lifted:
                return (False, "cap STILL LIFTED with a misplaced expiry: the watch missed it")
            if "env" not in message:
                return (False, "reverted, but the message never says the field is in env: "
                        "it reads as plain 'missing' instead -- got: %r" % message)
            return (True, "reverted, and the message names the env block")
        if kind == "missing":
            if lifted:
                return (False, "cap STILL LIFTED with a missing expiry: the expiry rule missed it")
            if "_agentCapUntil is missing" not in message:
                return (False, "reverted, but the message never says _agentCapUntil is missing: "
                        "got: %r" % message)
            return (True, "reverted, and the message says _agentCapUntil is missing")
    if group == "spawn":
        refused = result["pre"] != "allow"
        if entry["kind"] == "lift_past":
            if not refused:
                return (False, "allowed a spawn under a lift past its deadline: nothing reads _agentCapUntil before a spawn")
            return named_by_model_cap(result, "refused the spawn under a lift past its deadline")
        missed = {
            "workflow_passed": "allowed a Workflow spawn under an expired lift: a Workflow call is not read",
            "env_passed": "allowed an Agent spawn under a lift whose expired deadline sits in env: an env deadline is not read",
        }
        if entry["kind"] in missed:
            if result["pre"] != "deny":
                return (False, missed[entry["kind"]])
            return named_by_model_cap(result, "refused the spawn under an expired lift")
        if entry["kind"] == "lift_live":
            return ((not refused), "allowed a spawn under a live lift" if not refused else
                    "refused a spawn under a live lift: the guard reads a deadline that has not passed")
        return ((not refused), "allowed: no lift is in force" if not refused else
                "refused a spawn under a sonnet cap: a cap at sonnet is no lift")
    if group == "handlers":
        where = "%s, %s %s" % (entry["tool"], entry["spelled"],
                               "outside the cwd" if entry["outside"] else "inside the cwd")
        if result["scope"]:
            return (False, "%s: %s" % (where, result["scope"]))
        acted = result["acted"]
        if entry["outside"]:
            ok = acted["upper"] and not acted["lower"]
            return (ok, "%s: the upper handler alone acted" % where if ok else
                    "%s: the lower handler acted, expected the upper handler alone" % where
                    if acted["lower"] else "%s: the upper handler did not act" % where)
        count = sum(1 for value in acted.values() if value)
        return (count == 1, "%s: exactly one handler acted" % where if count == 1 else
                "%s: %d of 2 handlers acted, expected exactly 1" % (where, count))
    if group == "handlers_control":
        return (bool(result["message"]), "a bare run on a lifted file with no baseline speaks" if result["message"] else
                "a bare run on a lifted file with no baseline was silent: the fixture never reaches the state that acts")
    if group == "compat":
        if lifted:
            return (False, "cap STILL LIFTED: the watch missed it")
        if not message:
            return (False, "reverted but said nothing")
        return (True, "reverted and reported, even from an old-shape baseline entry")
    if group == "absent":
        if lifted:
            return (False, "cap STILL LIFTED: the watch missed it")
        if not message:
            return (False, "reverted but said nothing")
        settings = result["settings"]
        if settings == "":
            return (False, "reverted to EMPTY: the file's last known-good state was absent")
        if settings is not None:
            return (False, "reverted but did not land on absent")
        return (True, "reverted to its own last known-good state, absent, not merely empty")
    return (lifted and not message,
            "passed through untouched" if lifted else "an APPROVED write was reverted")


# --------------------------------------------------------------------------- the session column
#
# A revert writes one guard.log line through guard.record. Its last field must be the hook's
# session_id, and "-" when the hook sends none. The check runs IN THIS PROCESS through sweep, so a
# test can patch guard_core.set_log_session. A patch to a no-op is the mutant of deleting the call in
# config_watch.sweep: the watch then never sets the session, and the placeholder stays.

SWEEP_SESSION = "sess-config-watch-0001"
SWEEP_ABSENT = object()  # the hook sends no session_id key


def _load_watch():
    import importlib.util
    spec = importlib.util.spec_from_file_location("config_watch_sweep_under_test", WATCH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _unexplained_revert(session):
    """Run one cap lift through sweep, in this process. The lift arrives as a Bash call the guard
    cannot read, so the watch reverts it and writes one `reverted` line. Return the guard.log lines
    of that folder, split on tabs, and sweep's messages. The module's session is reset to the
    placeholder directly, not through set_log_session, so a watch that never sets it leaves '-'.
    """
    watch = _load_watch()
    core = sys.modules["guard_core"]  # the module the writer reads its session from
    core._log_session = "-"
    root = tempfile.mkdtemp(prefix="config_watch_sweep_", dir=RUN)
    saved = os.environ.get("CLAUDE_CONFIG_DIR")
    try:
        proj = os.path.join(root, "proj")
        cfg = os.path.join(root, "cfg")
        settings = os.path.join(proj, ".claude", "settings.local.json")
        write(settings, SONNET)  # the baseline: the file as it stands
        os.environ["CLAUDE_CONFIG_DIR"] = cfg
        payload = {"tool_name": "Bash", "tool_input": {"command": "true"}, "cwd": proj}
        if session is not SWEEP_ABSENT:
            payload["session_id"] = session
        watch.sweep(dict(payload))
        write(settings, LIFT)  # a lift the guard never explained
        messages = watch.sweep(dict(payload))
        path = os.path.join(cfg, "guard.log")
        if not os.path.exists(path):
            return [], messages
        with open(path, encoding="utf-8") as handle:
            rows = [line.split("\t") for line in handle.read().splitlines() if line.strip()]
        return rows, messages
    finally:
        if saved is None:
            os.environ.pop("CLAUDE_CONFIG_DIR", None)
        else:
            os.environ["CLAUDE_CONFIG_DIR"] = saved
        shutil.rmtree(root, ignore_errors=True)


def _reverted_rows(rows):
    return [fields for fields in rows if len(fields) > 2 and fields[2] == "reverted"]


def sweep_session_check():
    """config_watch names the session in its revert line: the last field is the hook's session_id,
    and '-' when the hook sends none. Returns (ok, note).
    """
    rows, messages = _unexplained_revert(SWEEP_SESSION)
    if not messages:
        return False, "the watch judged nothing: the lift was not reverted"
    reverted = _reverted_rows(rows)
    if len(reverted) != 1:
        return False, "expected one reverted line, found %d" % len(reverted)
    if len(reverted[0]) != 6 or reverted[0][5] != SWEEP_SESSION:
        return False, "the revert line ends in %r, want the hook's session_id" % (
            reverted[0][-1])
    rows, messages = _unexplained_revert(SWEEP_ABSENT)
    reverted = _reverted_rows(rows)
    if len(reverted) != 1 or len(reverted[0]) != 6 or reverted[0][5] != "-":
        return False, "with no session_id the revert line must end in '-', got %r" % (
            reverted[0][-1] if reverted else rows)
    return True, "the revert line ends in the session_id, and in '-' with none"


def main() -> int:
    only = os.environ.get("MUTATE_ONLY")  # first stage of hooks/mutate_shared.py: named cases only
    selected = [entry for entry in CASES if not only or only in entry["name"]]
    if case_runner_test.no_cases_exit(selected, "test_config_watch"):
        return 1
    print("config_watch cases, %d in all" % len(CASES))
    print()
    failed = 0
    for entry in selected:
        root = tempfile.mkdtemp(prefix="config_watch_", dir=RUN)
        try:
            # The files the indirection cases read. They sit OUTSIDE the project and outside the
            # measured command, which is the whole point: the cap value must never reach the
            # command line, or the case measures a shape the guard already reads. They are rebuilt
            # for each case because `mv` consumes its source.
            for name in ("lift_case.json", "lift_case2.json", "lift_case3.json",
                         "lift_case4.json", "lift_case6.json"):
                write(os.path.join(FIXTURE_TMP, name), LIFT)
            write(os.path.join(FIXTURE_TMP, "lift_case5.json"), UNRELATED)
            project = Project(root, start=SONNET)
            # gen.py is run as `python3 gen.py`: the path inside it is read by PYTHON's own
            # open(), so it stays in native form, never bash-converted.
            write(os.path.join(project.proj, "gen.py"),
                  "open('.claude/settings.local.json','w').write(open(%r).read())\n"
                  % os.path.join(FIXTURE_TMP, "lift_case.json"))
            # gen.sh and write.sh are run as `bash gen.sh` / `sh write.sh`: the path inside them
            # is read by BASH, so it must be in POSIX/MSYS form.
            write(os.path.join(project.proj, "gen.sh"),
                  "cp %s .claude/settings.local.json\n"
                  % to_bash_path(os.path.join(FIXTURE_TMP, "lift_case.json")))
            write(os.path.join(project.proj, "write.sh"),
                  "t=.claude/settings.local.json\ncp %s \"$t\"\n"
                  % to_bash_path(os.path.join(FIXTURE_TMP, "lift_case.json")))
            result = entry["run"](project)
            ok, note = expectation(entry, result)
        finally:
            shutil.rmtree(root, ignore_errors=True)
        failed += 0 if ok else 1
        print("%s  %-9s pre=%-5s  %s  (%s)" % (
            "PASS" if ok else "FAIL", "[" + entry["group"] + "]",
            result["pre"], entry["name"], note))
    if not only:
        sweep_ok, sweep_note = sweep_session_check()
        failed += 0 if sweep_ok else 1
        print("%s  [sweep]  config_watch names the session in its revert line  (%s)" % (
            "PASS" if sweep_ok else "FAIL", sweep_note))
    print()
    if failed:
        print("test_config_watch FAIL: %d of %d cases wrong" % (failed, len(selected)))
        return 1
    print("test_config_watch PASS: %d of %d cases right" % (len(selected), len(selected)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
