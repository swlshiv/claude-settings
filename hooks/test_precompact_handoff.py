#!/usr/bin/env python3
"""Cases for hooks/swlshiv_precompaction.py. Standard library only, and no test runner.

Run it from the repository root:

    python hooks/test_precompact_handoff.py

Spec: decisions/precompact-handoff.md: no `claude -p` child, no second login. PreCompact
writes a digest file and a state file. Reorient prints a message naming the prompt file and the
digest, and never spawns anything.

Each case gets its own temp root: a real git repo (the hook's `cwd`, and its own top
level), a `CLAUDE_CONFIG_DIR`, and a `bin` dir on PATH holding a fake `claude` (the same
extension-less-plus-`.cmd`-shim trick `put_shim` uses in merge/test_merge.py, needed because
Windows `shutil.which` never matches an extension-less script). The fake only records that
it ran -- this spec never calls it, so any record at all is the defect.
"""
import ast
import collections
import datetime
import importlib.util
import builtins
import contextlib
import io
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(HERE)
MODULE = os.environ.get("PRECOMPACT_HANDOFF_UNDER_TEST") or os.path.join(
    HERE, "swlshiv_precompaction.py")
sys.path.insert(0, os.path.join(REPO_ROOT, "lint"))
import _test_git  # noqa: E402  test-run signing opt-out (lint/_test_git.py)
import layout  # noqa: E402  the one home of the record branch's name (lint/layout.py)
sys.path.insert(1, HERE)
sys.path.insert(2, os.path.join(REPO_ROOT, "testing"))
if os.environ.get("PRECOMPACT_HANDOFF_UNDER_TEST"):
    sys.path.insert(0, os.path.dirname(os.path.abspath(MODULE)))  # a mutant copy: its sibling modules load from it
from case_runner_test import named_cases  # noqa: E402  the one MUTATE_ONLY filter (hooks/case_runner_test.py)
import lease_fixture  # noqa: E402  the lease record texts, one home (testing/lease_fixture.py)
import own_session  # noqa: E402  the one reader of the lease rows (hooks/own_session.py)
import limits  # noqa: E402  the app's own hook limit (hooks/limits.py)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
import _transcript  # noqa: E402  the one home of the send tools (lint/_transcript.py)
RUN_FOLDER = _test_temp.run_folder()

FAILED = []


def check(name, condition, detail=""):
    if condition:
        print("PASS: %s" % name)
    else:
        FAILED.append(name)
        print("FAIL: %s  %s" % (name, detail))


def put(path, text):
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def put_shim(path, text):
    """Write an extension-less fake program and make it runnable from PATH.

    Copied in spirit from merge/test_merge.py's `put_shim`: on Windows, PATH resolution
    only matches a PATHEXT extension, never an extension-less script, so a matching
    `<name>.cmd` beside it re-dispatches through this same Python.
    """
    put(path, text)
    os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR)
    if os.name == "nt":
        put(path + ".cmd", '@"%s" "%%~dp0%s" %%*\n' % (sys.executable, os.path.basename(path)))


# The fake just proves it ran. This spec calls no model at all, so a record file existing
# is itself the failure -- there is nothing to script.
FAKE_CLAUDE = (
    "import json, os, sys\n"
    "HERE = os.path.dirname(os.path.abspath(__file__))\n"
    "with open(os.path.join(HERE, 'fake_claude_record.json'), 'w', encoding='utf-8') as f:\n"
    "    json.dump({'argv': sys.argv[1:]}, f)\n"
    "sys.exit(0)\n"
)


def _git(cwd, *args, env=None):
    return subprocess.run(["git", "-C", cwd] + list(args), capture_output=True, text=True, check=True, env=env)


def make_repo(root):
    os.makedirs(root, exist_ok=True)
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "t@example.com")
    _git(root, "config", "user.name", "t")
    put(os.path.join(root, "README.md"), "x\n")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "init")
    return root


def transcript_line(kind, blocks, timestamp="2026-10-03T10:00:00Z"):
    return json.dumps({"type": kind, "message": {"content": blocks}, "timestamp": timestamp})


def write_transcript(path, lines):
    put(path, "\n".join(lines) + "\n")


def flat_values(obj):
    """Yield every string found anywhere in a JSON-shaped value, so a case can look for a
    path without pinning the key that carries it."""
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            for s in flat_values(v):
                yield s
    elif isinstance(obj, list):
        for v in obj:
            for s in flat_values(v):
                yield s


def state_names_path(state, target):
    """True when some value in `state` is the same file as `target` (normalized, so a
    trailing slash or a different separator does not matter)."""
    if state is None:
        return False
    want = os.path.normcase(os.path.normpath(target))
    for s in flat_values(state):
        try:
            if os.path.normcase(os.path.normpath(s)) == want:
                return True
        except Exception:
            continue
    return False


# Stands in for the claude process: runs the hook as its child, passing only the hook's own argument.
FORK_PARENT = "import subprocess,sys; sys.exit(subprocess.run([sys.executable,sys.argv[1],'--reorient']).returncode)"
# The hook reads its parent's flags with `ps`, which Windows lacks: a Windows fork has an unknown parent.
READS_PARENT = os.name != "nt"


class Case(object):
    """One temp root with its own repo, config dir and fake `claude` on PATH."""

    def __init__(self, name, extra_env=None):
        self.root = tempfile.mkdtemp(prefix="precompact_%s_" % name, dir=RUN_FOLDER)
        self.extra_env = dict(extra_env or {})
        self.repo = make_repo(os.path.join(self.root, "repo"))
        self.cfg = os.path.join(self.root, "cfg")
        os.makedirs(self.cfg, exist_ok=True)
        self.bin = os.path.join(self.root, "bin")
        os.makedirs(self.bin, exist_ok=True)
        put_shim(os.path.join(self.bin, "claude"), FAKE_CLAUDE)
        self.session_id = "sess-%s" % name

    def claude_was_called(self):
        return os.path.isfile(os.path.join(self.bin, "fake_claude_record.json"))

    def env(self):
        env = dict(os.environ)
        # Each case sets its own window and flags. This run's shell may set the remote knobs (a
        # cloud session sets CLAUDE_CODE_REMOTE and CLAUDE_AUTOCOMPACT_PCT_OVERRIDE), and
        # CLAUDE_CODE_ENTRYPOINT picks the flag table's column, so none of them leaks in.
        # CLAUDE_CODE_REMOTE_SESSION_ID is the cloud session's own id (cse_<x>): a case that needs it sets
        # it through extra_env, so no other case inherits the run's own id.
        for name in ("CLAUDE_CODE_AUTO_COMPACT_WINDOW", "CLAUDE_CODE_REMOTE",
                     "CLAUDE_AUTOCOMPACT_PCT_OVERRIDE", "CLAUDE_CODE_ENTRYPOINT",
                     "CLAUDE_CODE_REMOTE_SESSION_ID", "CLAUDE_CODE_SESSION_ID"):
            env.pop(name, None)
        env["CLAUDE_CONFIG_DIR"] = self.cfg
        env["PATH"] = self.bin + os.pathsep + env.get("PATH", "")
        env.update(self.extra_env)
        return env

    def run(self, args, payload, parent=None):
        """`parent` starts the hook under a process that carries the fork flags, as Claude Code's does."""
        cmd = [sys.executable, MODULE] + args
        if parent:
            cmd = [sys.executable, "-c", FORK_PARENT, MODULE] + args + [
                "--resume", parent, "--fork-session", "--session-id", payload["session_id"]]
        return subprocess.run(cmd, input=json.dumps(payload),
                               capture_output=True, text=True, env=self.env(), cwd=self.repo)

    def run_precompact(self, transcript_path):
        payload = {"session_id": self.session_id, "transcript_path": transcript_path,
                   "cwd": self.repo, "hook_event_name": "PreCompact"}
        return self.run([], payload)

    def reorient_payload(self, **extra):
        payload = {"session_id": self.session_id, "hook_event_name": "SessionStart",
                   "source": "compact", "cwd": self.repo}
        payload.update(extra)
        return payload

    def run_reorient(self):
        return self.run(["--reorient"], self.reorient_payload())

    def digest_path(self):
        return os.path.join(self.cfg, "state", "handoff", "%s.digest.md" % self.session_id)

    def state_path(self):
        return os.path.join(self.cfg, "state", "handoff", "%s.json" % self.session_id)

    def nudge_path(self):
        return os.path.join(self.cfg, "state", "handoff", "%s.nudge.json" % self.session_id)

    def prompt_path(self):
        return os.path.join(self.cfg, "hooks", "precompact_handoff_prompt.md")

    def handoff_path(self):
        return os.path.join(self.cfg, "handoffs", "%s.md" % self.session_id)

    def set_flags(self, features):
        """Write <config dir>/.claude.json with the cached feature flags summary_fraction reads."""
        put(os.path.join(self.cfg, ".claude.json"),
            json.dumps({"cachedGrowthBookFeatures": features}))

    def read_state(self):
        path = self.state_path()
        if not os.path.isfile(path):
            return None
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    def read_digest(self):
        path = self.digest_path()
        if not os.path.isfile(path):
            return None
        with open(path, "r", encoding="utf-8") as f:
            return f.read()

    def cleanup(self):
        shutil.rmtree(self.root, ignore_errors=True)


# --------------------------------------------------------------------------- PreCompact
# An agent's compaction fires PreCompact with the PARENT's session_id and transcript_path, plus
# agent_id and agent_type. Such a run must leave the parent's digest and state alone.

PARENT_STATE_TIME = "2000-01-01T00:00:00+00:00"  # fixed: any rewrite of the state shows, no clock read


def read_text(path):
    if not os.path.isfile(path):
        return None
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def short(text, n=200):
    return repr((text or "")[:n])


def run_precompact_as(c, tpath, agent_id):
    # copy-of: hooks/test_checks_never_raise.py: the hook payload's keys come from Claude Code, outside this repo
    payload = {"session_id": c.session_id, "transcript_path": tpath, "cwd": c.repo,
               "hook_event_name": "PreCompact", "agent_id": agent_id, "agent_type": "probe:agent"}
    return c.run([], payload)


def run_precompact_from_agent_file(c, tpath):
    """A PreCompact run with no agent_id, whose transcript is an agent's own file under a subagents/ folder. The payload
    names the parent's session, as a compaction inside an agent does; from_agent reads the folder segment alone."""
    sub = os.path.join(os.path.dirname(tpath), "subagents", "agent-a7c133e7ebe87e487.jsonl")
    put(sub, transcript_line("user", [{"type": "text", "text": "AGENTFILEMARK"}]) + "\n")
    payload = {"session_id": c.session_id, "transcript_path": sub, "cwd": c.repo, "hook_event_name": "PreCompact"}
    return c.run([], payload)


def run_after_parent_compaction(c, tpath, grown_text, run):
    """Pin the parent's state time, grow the parent's transcript, then `run()` a PreCompact run.
    Returns (proc, (digest, state) text before, (digest, state) text after)."""
    state = c.read_state() or {}
    state["time"] = PARENT_STATE_TIME
    put(c.state_path(), json.dumps(state))
    before = (c.read_digest(), read_text(c.state_path()))
    with open(tpath, "a", encoding="utf-8") as f:
        f.write(transcript_line("user", [{"type": "text", "text": grown_text}]) + "\n")
    proc = run()
    after = (c.read_digest(), read_text(c.state_path()))
    return proc, before, after


def agent_rows(c, tpath):
    """Rows of the agent skip on the parent's files. An agent's PreCompact writes neither the digest nor
    the state, whether its payload carries an agent_id or only its own transcript under subagents/.
    An empty agent_id is no agent, so it still writes."""
    proc, before, after = run_after_parent_compaction(c, tpath, "AGENTROWMARK",
                                                      lambda: run_precompact_as(c, tpath, "a7c133e7ebe87e487"))
    check("agent: PreCompact with an agent_id exits 0", proc.returncode == 0,
          "returncode=%r stderr=%r" % (proc.returncode, proc.stderr[-300:]))
    check("agent: an agent's PreCompact leaves the parent's digest file as it was",
          after[0] == before[0], "digest now: %s" % short(after[0]))
    check("agent: an agent's PreCompact leaves the parent's state file as it was",
          after[1] == before[1], "state now: %s" % short(after[1]))

    proc, before, after = run_after_parent_compaction(c, tpath, "AGENTFILEROWMARK",
                                                      lambda: run_precompact_from_agent_file(c, tpath))
    check("agent file: a PreCompact with no agent_id and a transcript under subagents/ exits 0", proc.returncode == 0,
          "returncode=%r stderr=%r" % (proc.returncode, proc.stderr[-300:]))
    check("agent file: that PreCompact leaves the parent's digest file as it was",
          after[0] == before[0], "digest now: %s" % short(after[0]))
    check("agent file: that PreCompact leaves the parent's state file as it was",
          after[1] == before[1], "state now: %s" % short(after[1]))

    proc, before, after = run_after_parent_compaction(c, tpath, "EMPTYAGENTROWMARK",
                                                      lambda: run_precompact_as(c, tpath, ""))
    check("no agent: an empty agent_id still writes the digest",
          after[0] is not None and "EMPTYAGENTROWMARK" in after[0],
          "digest now: %s" % short(after[0]))
    check("no agent: an empty agent_id still writes the state",
          after[1] is not None and after[1] != before[1], "state now: %s" % short(after[1]))


# --------------------------------------------------------------------------- dropped lines
# From the second compaction on, PreCompact stores the handoff's text and the lines the rewrite dropped since the
# compaction before, in the state file: state["dropped"] holds one item per dropped line, and an item's strings
# name the line and its section. The shape is read loosely (strings, or objects holding strings), and whitespace
# is folded, so a case reads what an item says, not how it is keyed.

ASK_PHRASE = "options as rows, recency fold"
ASK_LINE = "- `lane:card-wording-shrink` (approved 14:00 CST, not started): " + ASK_PHRASE
KEEP_PHRASE = "`lane:keep-me` stays in the handoff"
KEEP_LINE = "- " + KEEP_PHRASE
SECTION = "Work in flight"


def folded(text):
    return " ".join((text or "").split())


def section_text(lines):
    """A handoff whose one section holds `lines`, each on a line of its own."""
    return "# Handoff\n\n## %s\n" % SECTION + "".join(line + "\n" for line in lines)


def dropped_of(state):
    """The state's dropped list as one folded string per item, or None when the state holds no list."""
    if not isinstance(state, dict) or not isinstance(state.get("dropped"), list):
        return None
    return [folded(" ".join(flat_values(item))) for item in state["dropped"]]


def drops(state, phrase, section=SECTION):
    """True when one dropped item holds `phrase` and names `section`, whitespace folded."""
    return any(folded(phrase) in item and section in item for item in (dropped_of(state) or []))


def tree_bytes(root):
    """Every file under `root`: {absolute path: bytes}."""
    out = {}
    for dp, _, names in os.walk(root):
        for name in names:
            path = os.path.join(dp, name)
            with open(path, "rb") as f:
                out[path] = f.read()
    return out


def changed_paths(before, after):
    """The paths that the run made or changed: `before` maps a path to its bytes, a missing path to None."""
    return sorted(p for p in after if before.get(p) != after[p])


def dropped_transcript(c):
    tpath = os.path.join(c.root, "transcript.jsonl")
    write_transcript(tpath, [transcript_line("user", [{"type": "text", "text": "hello"}])])
    return tpath


def compact_twice(c, tpath, first, second):
    """PreCompact with the handoff at `first`, then with the handoff rewritten to `second` and PreCompact again.
    Returns the two runs, the state after the second run, and the config dir's bytes before and after the second run.
    The snapshot is taken after the rewrite, so the rewrite itself is not in the changes."""
    put(c.handoff_path(), first)
    p1 = c.run_precompact(tpath)
    put(c.handoff_path(), second)
    before = tree_bytes(c.cfg)
    p2 = c.run_precompact(tpath)
    return p1, p2, c.read_state(), before, tree_bytes(c.cfg)


def check_cut_between_compactions():
    """A line the rewrite cuts is stored under its section. The second compaction writes the digest, the state file and
    the extract the brief names, and no other file: the drop list is one state field, and the extract is the one new
    file (decision precompact-handoff, item 16)."""
    c = Case("cut")
    try:
        tpath = dropped_transcript(c)
        p1, p2, state, before, after = compact_twice(
            c, tpath, section_text([ASK_LINE, KEEP_LINE]), section_text([KEEP_LINE]))
        check("cut: the second PreCompact exits 0", p2.returncode == 0,
              "returncode=%r stderr=%r" % (p2.returncode, p2.stderr[-300:]))
        check("cut: the second PreCompact stores the cut line under its section", drops(state, ASK_PHRASE),
              "dropped: %r" % dropped_of(state))
        extract = extract_named(c.run(["--audit-brief"], {"session_id": c.session_id, "transcript_path": tpath,
                                                          "cwd": c.repo, "hook_event_name": "PreCompact"}).stdout)
        added = [p for p in after if p not in before]
        check("cut: the second PreCompact writes the extract file the brief names",
              extract is not None and os.path.abspath(extract) in [os.path.abspath(p) for p in added],
              "the brief names %r; new files: %r" % (extract, [os.path.relpath(p, c.cfg) for p in added]))
        allowed = {c.digest_path(), c.state_path()} | ({os.path.abspath(extract)} if extract else set())
        written = changed_paths(before, after)
        check("cut: the second PreCompact changes only the digest, the state file and the extract",
              set(os.path.abspath(p) for p in written) <= allowed,
              "changed files: %r" % [os.path.relpath(p, c.cfg) for p in written])
    finally:
        c.cleanup()


def case_precompact_writes_digest_and_state():
    """The digest and the state file, and the dropped list: a line cut between two compactions is stored under its
    section, and the second compaction writes no file but those two and the extract the brief names."""
    c = Case("basic")
    try:
        old_block = "OLDBLOCK" + ("A" * 40000)
        new_block = "NEWBLOCK" + ("B" * 40000)
        lines = [
            transcript_line("user", [{"type": "text", "text": old_block}]),
            transcript_line("assistant",
                            [{"type": "thinking", "thinking": "THINKINGMARKER" + "T" * 500}]),
            transcript_line("assistant",
                            [{"type": "tool_use", "name": "Bash", "input": {"command": "ls"}}]),
            transcript_line("user",
                            [{"type": "tool_result", "content": "TOOLRESULTMARKER" + "R" * 500}]),
            transcript_line("assistant", [{"type": "text", "text": new_block}]),
        ]
        tpath = os.path.join(c.root, "transcript.jsonl")
        write_transcript(tpath, lines)
        proc = c.run_precompact(tpath)

        check("basic: hook never exits 2", proc.returncode != 2,
              "returncode=%r" % proc.returncode)
        check("basic: hook exits 0", proc.returncode == 0,
              "returncode=%r stderr=%r" % (proc.returncode, proc.stderr[-300:]))
        out = (proc.stdout or "").lower()
        check("basic: no block decision printed",
              '"block"' not in out and '"deny"' not in out, "stdout: %r" % proc.stdout)
        check("basic: never calls claude -- this spec has no child",
              not c.claude_was_called(), "the fake claude ran at least once")

        digest = c.read_digest()
        check("basic: digest file written", digest is not None,
              "no digest file at %s" % c.digest_path())
        if digest is not None:
            check("basic: newest user/assistant text kept", "NEWBLOCK" in digest,
                  "the most recent text never reached the digest")
            check("basic: oldest text cut by the 60,000-char cap", "OLDBLOCK" not in digest,
                  "text past the cap still reached the digest")
            check("basic: tool_result content dropped", "TOOLRESULTMARKER" not in digest,
                  "a tool_result block reached the digest")
            check("basic: thinking content dropped", "THINKINGMARKER" not in digest,
                  "a thinking block reached the digest")
            kept_filler = sum(1 for ch in digest if ch in "AB")
            check("basic: kept text is near the 60,000-char cap, not the full ~80,000",
                  kept_filler <= 60000 + 1000,
                  "kept %d filler chars, want roughly <= 60,000" % kept_filler)

        state = c.read_state()
        check("basic: state file written", state is not None,
              "no state file at %s" % c.state_path())
        if state is not None:
            check("basic: state ok=true", state.get("ok") is True, "state: %r" % state)
            check("basic: state has a time", bool(state.get("time")), "state: %r" % state)
            check("basic: state names the digest path",
                  state_names_path(state, c.digest_path()), "state: %r" % state)
            check("basic: state names the repo top level",
                  state_names_path(state, c.repo), "state: %r" % state)
        agent_rows(c, tpath)
        check_cut_between_compactions()
    finally:
        c.cleanup()


def case_repeated_precompact_keeps_dropped():
    """A repeated compaction on the same text keeps the dropped list: the line a rewrite cut stays reported while the
    handoff reads the same. A later rewrite that changes other text keeps each dropped line the handoff still lacks,
    and drops a line only when the handoff holds it again. Once an audit has replied, a later compaction no longer lists
    the line, since the audit has read it. Without a stored list, no line is reported."""
    c = Case("repeat")
    try:
        tpath = dropped_transcript(c)
        p1, p2, state, _, _ = compact_twice(c, tpath, section_text([ASK_LINE, KEEP_LINE]), section_text([KEEP_LINE]))
        check("repeat: the second PreCompact stores the cut line under its section", drops(state, ASK_PHRASE),
              "dropped: %r" % dropped_of(state))
        c.run_precompact(tpath)
        state3 = c.read_state()
        check("repeat: a repeated PreCompact on the same text still stores the cut line", drops(state3, ASK_PHRASE),
              "dropped after the repeat: %r" % dropped_of(state3))
        # A rewrite that changes other text and still lacks the cut line keeps it: the list holds each line the handoff
        # still lacks, not only the lines that the last rewrite cut.
        other = "- `lane:other-work` (in progress): a line the later rewrite adds"
        put(c.handoff_path(), section_text([KEEP_LINE, other]))
        c.run_precompact(tpath)
        state4 = c.read_state()
        check("repeat: a later rewrite that still lacks the cut line keeps it reported", drops(state4, ASK_PHRASE),
              "dropped after the later rewrite: %r" % dropped_of(state4))
        # The same handoff, once an audit has replied: the reply is the only change from state4's run.
        add_audit_reply(tpath, "DONE\n- `lane:gone-earlier` merged\n")
        c.run_precompact(tpath)
        state4_replied = c.read_state()
        check("repeat: after an audit replied, a later PreCompact on the same handoff no longer lists the cut line",
              not drops(state4_replied, ASK_PHRASE), "dropped after the reply: %r" % dropped_of(state4_replied))
        put(c.handoff_path(), section_text([ASK_LINE, KEEP_LINE, other]))
        c.run_precompact(tpath)
        state5 = c.read_state()
        check("repeat: a handoff that holds the cut line again no longer reports it", not drops(state5, ASK_PHRASE),
              "dropped: %r" % dropped_of(state5))
    finally:
        c.cleanup()


def case_first_compaction_writes_no_dropped():
    """A first compaction has no stored text to compare with, so the text comparison writes no dropped list. With no cut
    recorded (no handoff write removed a line), it writes none. This is the control. A removal before the first
    compaction is reported: case_cut_before_first_compaction_is_dropped in test_handoff_wave2.py drives the guard for it.
    A pin of main's behaviour: its mutant (a dropped list on the first state) turns this check red."""
    c = Case("first")
    try:
        tpath = dropped_transcript(c)
        put(c.handoff_path(), section_text([ASK_LINE, KEEP_LINE]))
        proc = c.run_precompact(tpath)
        state = c.read_state()
        check("first: the first PreCompact exits 0", proc.returncode == 0,
              "returncode=%r stderr=%r" % (proc.returncode, proc.stderr[-300:]))
        check("first: the first PreCompact writes a state file that is ok", state is not None and state.get("ok") is True,
              "state: %r" % state)
        check("first: a first PreCompact with no recorded cut writes no dropped list",
              state is not None and "dropped" not in state, "dropped: %r" % dropped_of(state))
    finally:
        c.cleanup()


def case_whitespace_only_change_is_not_dropped():
    """A line that changes only in its spacing is the same line: it is not reported dropped, while a line the rewrite
    cut is. Without a stored list, no line is reported."""
    c = Case("space")
    try:
        tpath = dropped_transcript(c)
        spaced = "- `lane:spacing`  has   extra    spaces"
        p1, p2, state, _, _ = compact_twice(
            c, tpath, section_text([spaced, ASK_LINE]), section_text(["- `lane:spacing` has extra spaces"]))
        check("space: the second PreCompact stores the cut line under its section", drops(state, ASK_PHRASE),
              "dropped: %r" % dropped_of(state))
        check("space: a line that changes only in its spacing is not stored as dropped",
              not drops(state, "`lane:spacing` has extra spaces"), "dropped: %r" % dropped_of(state))
    finally:
        c.cleanup()


# The incident, trimmed: the 21:25 CST Dec 11 handoff held the ask under its section, and the 22:03 rewrite reworded
# that lane's line and dropped the ask. The reworded line is new text, so the old line is reported dropped.
INCIDENT_FIRST = section_text([ASK_LINE])
INCIDENT_SECOND = section_text(["- `lane:card-wording-shrink` (approved 14:00 CST, not started; the reply clamp "
                                "\"Show more\" needs a designer first): refuter said revise."])


def case_incident_trimmed_ask_is_dropped():
    """The incident, trimmed to the ask line and the lane line that replaced it. Without a stored list, no line is reported."""
    c = Case("incident")
    try:
        tpath = dropped_transcript(c)
        p1, p2, state, _, _ = compact_twice(c, tpath, INCIDENT_FIRST, INCIDENT_SECOND)
        check("incident: the reworded rewrite stores the dropped ask line under its section", drops(state, ASK_PHRASE),
              "dropped: %r" % dropped_of(state))
    finally:
        c.cleanup()


def case_rewrite_to_empty_section_drops_every_line():
    """Empty state: a rewrite that leaves its section empty drops every line the section held."""
    c = Case("empty")
    try:
        tpath = dropped_transcript(c)
        p1, p2, state, _, _ = compact_twice(c, tpath, section_text([ASK_LINE, KEEP_LINE]), section_text([]))
        check("empty: the dropped ask line is stored under its section", drops(state, ASK_PHRASE),
              "dropped: %r" % dropped_of(state))
        check("empty: the dropped keep line is stored under its section", drops(state, KEEP_PHRASE),
              "dropped: %r" % dropped_of(state))
    finally:
        c.cleanup()


def case_full_size_rewrite_drops_only_the_cut_line():
    """Full size: a handoff near the 10,000-token cap (about 34 KB) with one line cut. The cut line is stored, and no
    other line is."""
    filler = ["- `lane:filler-%03d` %s" % (i, "x" * 100) for i in range(280)]
    c = Case("full")
    try:
        tpath = dropped_transcript(c)
        first = section_text(filler + [ASK_LINE])
        check("full: the first handoff is about 34 KB", 30000 <= len(first.encode("utf-8")) <= 40000,
              "bytes: %d" % len(first.encode("utf-8")))
        p1, p2, state, _, _ = compact_twice(c, tpath, first, section_text(filler))
        check("full: the cut line at full size is stored under its section", drops(state, ASK_PHRASE),
              "dropped items: %d" % len(dropped_of(state) or []))
        check("full: no other line is stored as dropped",
              not any("lane:filler-" in item for item in (dropped_of(state) or [])),
              "dropped items: %d" % len(dropped_of(state) or []))
    finally:
        c.cleanup()


def restamp_premises(text):
    """HANDOFF_WITH_PREMISES with P1's Checked stamp re-dated and P2 removed."""
    out = []
    for line in text.splitlines(True):
        if line.startswith("- P2 "):
            continue
        if line.startswith("- P1 "):
            line = line.replace("Checked 2026-10-21.", "Re-checked 2026-12-12.")
        out.append(line)
    return "".join(out)


def case_restamped_premise_is_not_dropped():
    """A premise whose only change is its Checked stamp is not dropped, and a premise the rewrite removes is. The stamp
    is cut before the diff (strip_premise_checks). Without a stored list, no line is reported."""
    c = Case("restamp")
    try:
        tpath = dropped_transcript(c)
        p1, p2, state, _, _ = compact_twice(c, tpath, HANDOFF_WITH_PREMISES, restamp_premises(HANDOFF_WITH_PREMISES))
        check("restamp: the removed premise P2 is stored under its section",
              drops(state, "The guard denies only a Haiku model below the floor.", "Working premises"),
              "dropped: %r" % dropped_of(state))
        check("restamp: the re-dated premise P1 is not stored as dropped",
              not drops(state, "An audit Explore may run Opus.", "Working premises"), "dropped: %r" % dropped_of(state))
    finally:
        c.cleanup()


def case_unreadable_handoff_carries_dropped_forward():
    """A compaction that cannot read the handoff, or finds none, carries the stored text and the dropped list forward,
    so the next readable compaction still compares with the last readable text. The unreadable handoff is a directory
    at its path: the read fails, and the path's mtime still reads. A missing handoff is the same, and it reports no
    line of the kept text as dropped."""
    c = Case("unreadable")
    try:
        tpath = dropped_transcript(c)
        p1, p2, state, _, _ = compact_twice(c, tpath, section_text([ASK_LINE, KEEP_LINE]), section_text([KEEP_LINE]))
        check("unreadable: the readable second compaction stores the cut line", drops(state, ASK_PHRASE),
              "dropped: %r" % dropped_of(state))
        os.remove(c.handoff_path())
        os.makedirs(c.handoff_path())
        p3 = c.run_precompact(tpath)
        state3 = c.read_state()
        check("unreadable: the compaction that cannot read the handoff exits 0", p3.returncode == 0,
              "returncode=%r stderr=%r" % (p3.returncode, p3.stderr[-300:]))
        check("unreadable: that compaction keeps the dropped ask line", drops(state3, ASK_PHRASE),
              "dropped: %r" % dropped_of(state3))
        os.rmdir(c.handoff_path())
        p4 = c.run_precompact(tpath)
        state4 = c.read_state()
        check("missing: the compaction that finds no handoff exits 0", p4.returncode == 0,
              "returncode=%r stderr=%r" % (p4.returncode, p4.stderr[-300:]))
        check("missing: that compaction keeps the dropped ask line", drops(state4, ASK_PHRASE),
              "dropped: %r" % dropped_of(state4))
        check("missing: that compaction reports no line of the kept text as dropped", not drops(state4, KEEP_PHRASE),
              "dropped: %r" % dropped_of(state4))
        check("missing: that compaction keeps the stored text", state4 is not None and state4.get("text") == section_text([KEEP_LINE]),
              "text: %r" % (state4 or {}).get("text"))
        put(c.handoff_path(), section_text([]))
        c.run_precompact(tpath)
        state5 = c.read_state()
        check("unreadable: the next readable compaction still compares with the last readable text",
              drops(state5, KEEP_PHRASE), "dropped: %r" % dropped_of(state5))
    finally:
        c.cleanup()


def case_precompact_error_is_ok_false():
    c = Case("error")
    try:
        missing_transcript = os.path.join(c.root, "does_not_exist.jsonl")
        proc = c.run_precompact(missing_transcript)
        check("error: hook never exits 2", proc.returncode != 2,
              "returncode=%r" % proc.returncode)
        check("error: hook exits 0", proc.returncode == 0,
              "returncode=%r stderr=%r" % (proc.returncode, proc.stderr[-300:]))
        out = (proc.stdout or "").lower()
        check("error: no block decision printed",
              '"block"' not in out and '"deny"' not in out, "stdout: %r" % proc.stdout)
        check("error: never calls claude", not c.claude_was_called(),
              "the fake claude ran at least once")
        state = c.read_state()
        check("error: state written", state is not None, "no state file")
        if state is not None:
            check("error: state ok=false", state.get("ok") is False, "state: %r" % state)
    finally:
        c.cleanup()


# --------------------------------------------------------------------------- reorient


def case_reorient_ok_names_prompt_and_digest():
    c = Case("reorient_ok")
    try:
        lines = [transcript_line("user", [{"type": "text", "text": "hello"}])]
        tpath = os.path.join(c.root, "transcript.jsonl")
        write_transcript(tpath, lines)
        c.run_precompact(tpath)  # a real, passing PreCompact run: no field names to guess

        proc = c.run_reorient()
        out = proc.stdout or ""
        check("reorient-ok: exits 0", proc.returncode == 0,
              "returncode=%r stderr=%r" % (proc.returncode, proc.stderr[-300:]))
        check("reorient-ok: names the prompt file", c.prompt_path() in out, "stdout: %r" % out)
        check("reorient-ok: names the digest path", c.digest_path() in out, "stdout: %r" % out)
        check("reorient-ok: names the per-session handoff path", c.handoff_path() in out,
              "stdout: %r" % out)

        # An agent's SessionStart (source compact) carries its own agent_id and the parent's session_id and
        # transcript_path. Only agent_id tells it apart, so it gets no compaction order: no prompt, no handoff path.
        agent = c.reorient_payload(transcript_path=tpath, agent_id="a7c133e7ebe87e487", agent_type="probe:agent")
        proc = c.run(["--reorient"], agent)
        out = proc.stdout or ""
        check("reorient-agent: an agent's SessionStart (compact) names no prompt file", c.prompt_path() not in out,
              "stdout: %r" % out[:300])
        check("reorient-agent: an agent's SessionStart (compact) names no per-session handoff path",
              c.handoff_path() not in out, "stdout: %r" % out[:300])
    finally:
        c.cleanup()


def held_lines(proc):
    """The "you hold" lines a reorient printed."""
    return [line.strip() for line in (proc.stdout or "").splitlines() if "you hold `" in line]


held_line = lease_fixture.held_line


def make_origin(c):
    """A bare repo as the case checkout's origin, where a compaction reads the hat records."""
    bare = os.path.join(c.root, "origin.git")
    os.makedirs(bare)
    _git(bare, "init", "-q", "--bare")
    _git(bare, "config", "user.email", "t@example.com")
    _git(bare, "config", "user.name", "t")
    _git(c.repo, "remote", "add", "origin", bare)
    return bare


def put_origin_lease(bare, hat, text):
    """The hat's lease branch on the origin `bare`, holding the record `text`. The checkout gets no tracking ref."""
    sha = _git(bare, "commit-tree", lease_fixture.EMPTY_TREE, "-m", text).stdout.strip()
    _git(bare, "update-ref", "refs/heads/lease/" + hat, sha)


def lease_command(c, *args):
    """hooks/lease.py as the session runs it, on the case checkout's origin."""
    proc = subprocess.run([sys.executable, os.path.join(HERE, "lease.py")] + list(args) + ["--repo-dir", c.repo],
                          capture_output=True, text=True, env=c.env(), cwd=c.repo)
    return proc.returncode, proc.stdout + proc.stderr


def tracked_record(c, hat):
    """The record the checkout's tracking ref of the hat holds, or "" when it has no such ref."""
    proc = subprocess.run(["git", "-C", c.repo, "log", "-1", "--format=%B", lease_fixture.lease_ref(hat)],
                          capture_output=True, text=True)
    return proc.stdout if proc.returncode == 0 else ""


def case_reorient_tells_a_hat_holder_to_take_again():
    """After a compaction, a session that holds a hat lease on origin reads one line that says to take it again, whether
    or not a digest was written. A session that holds none reads none, and so does one whose origin cannot be read."""
    for hat in ("coordinator", "triage", "consultant"):
        c = Case("held_%s" % hat)
        try:
            other = "triage" if hat != "triage" else "coordinator"
            bare = make_origin(c)
            put_origin_lease(bare, hat, lease_fixture.lease_text(hat, c.session_id))
            put_origin_lease(bare, other, lease_fixture.lease_text(other, "sess-other-holder"))
            proc = c.run_reorient()  # no state file: the digest-missing message
            check("held hat (%s, no digest): one take line for it" % hat,
                  held_lines(proc) == [held_line(hat)] and proc.returncode == 0, "stdout: %r" % (proc.stdout or "")[-300:])
            tpath = os.path.join(c.root, "transcript.jsonl")
            write_transcript(tpath, [transcript_line("user", [{"type": "text", "text": "hello"}])])
            c.run_precompact(tpath)
            proc = c.run_reorient()
            check("held hat (%s, digest): one take line for it" % hat,
                  c.digest_path() in proc.stdout and held_lines(proc) == [held_line(hat)],
                  "stdout: %r" % (proc.stdout or "")[-300:])
        finally:
            c.cleanup()
    for name, label, text in (
            ("held_other", "another session holds it", lease_fixture.lease_text("coordinator", "sess-other-holder")),
            ("held_released", "the lease was given back", lease_fixture.released_text("coordinator")),
            ("held_none", "no lease", None)):
        c = Case(name)
        try:
            bare = make_origin(c)
            if text:
                put_origin_lease(bare, "coordinator", text)
            proc = c.run_reorient()
            check("held hat (%s): no take line" % label,
                  held_lines(proc) == [] and c.prompt_path() in proc.stdout, "stdout: %r" % (proc.stdout or "")[-300:])
        finally:
            c.cleanup()
    c = Case("held_real")
    try:
        make_origin(c)
        code, out = lease_command(c, "take", "coordinator", "--holder", c.session_id)
        _git(c.repo, "update-ref", "-d", lease_fixture.lease_ref("coordinator"))  # a missing ref, built by hand
        check("held hat (real take): scope: the take landed and the checkout has no tracking ref",
              code == 0 and tracked_record(c, "coordinator") == "", "take: %d %r" % (code, out[:300]))
        proc = c.run_reorient()
        check("held hat (real take): one take line though no ref was fetched",
              held_lines(proc) == [held_line("coordinator")], "stdout: %r" % (proc.stdout or "")[-300:])
        _git(c.repo, "fetch", "-q", "origin", "refs/heads/lease/coordinator:" + lease_fixture.lease_ref("coordinator"))
        held = _git(c.repo, "rev-parse", lease_fixture.lease_ref("coordinator")).stdout.strip()
        code, out = lease_command(c, "give", "coordinator", "--holder", c.session_id)
        _git(c.repo, "update-ref", lease_fixture.lease_ref("coordinator"), held)  # a stale ref, built by hand
        check("held hat (given back): scope: the give landed and the tracking ref still names the holder",
              code == 0 and "holder: " + c.session_id in tracked_record(c, "coordinator"), "give: %d %r" % (code, out[:300]))
        proc = c.run_reorient()
        check("held hat (given back, stale tracking ref): no take line",
              held_lines(proc) == [] and c.prompt_path() in proc.stdout, "stdout: %r" % (proc.stdout or "")[-300:])
    finally:
        c.cleanup()
    c = Case("held_unreadable")
    try:
        bare = make_origin(c)
        put_lease(c, "coordinator", lease_fixture.lease_text("coordinator", c.session_id))  # a fetched ref that names it
        _git(c.repo, "remote", "set-url", "origin", bare + "-gone")
        check("held hat (unreadable origin): scope: the stale tracking ref names the holder",
              "holder: " + c.session_id in tracked_record(c, "coordinator"), "no tracking record")
        proc = c.run_reorient()
        check("held hat (unreadable origin): no take line, and the reorient message still prints",
              held_lines(proc) == [] and proc.returncode == 0 and c.prompt_path() in proc.stdout,
              "stdout: %r stderr: %r" % (proc.stdout, proc.stderr[-300:]))
    finally:
        c.cleanup()


def git_starts(c, source):
    """(the finished reorient, Counter of the git subcommands it started) for a SessionStart of this `source`."""
    wrapper = os.path.join(c.root, "audit.py")
    log = os.path.join(c.root, "audit.log")
    put(wrapper, AUDIT_WRAPPER)
    put(log, "")
    env = dict(c.env(), OWNER_WAITS_AUDIT_LOG=log)
    proc = subprocess.run([sys.executable, wrapper, MODULE, "--reorient"],
                          input=json.dumps(c.reorient_payload(source=source)),
                          capture_output=True, text=True, env=env, cwd=c.repo)
    starts = collections.Counter()
    for line in read_text(log).splitlines():
        event, _, argv = line.partition(" ")
        if event != "subprocess.Popen":
            continue
        argv = ast.literal_eval(argv)
        if os.path.basename(argv[0]).split(".")[0] == "git":
            rest = argv[1:]
            while rest[:1] in (["-C"], ["-c"]):
                rest = rest[2:]
            starts[rest[0]] += 1
    return proc, starts


def case_reorient_held_hat_git_starts():
    """What a compaction adds in git starts over the same reorient of another source, per decision lease: one ls-remote,
    then one fetch and one log for each hat whose lease ref origin holds (git 2.41 or newer); a failed read adds at most one
    `git remote`."""
    hats = ("coordinator", "triage", "consultant")
    full = dict({hat: lease_fixture.lease_text(hat, "sess-other-holder") for hat in hats},
                coordinator=lease_fixture.lease_text("coordinator", "sess-held_starts_full"))
    for name, label, leases, unreadable, want in (
            ("held_starts_full", "a ref for each of the three hats", full, False, {"ls-remote": 1, "fetch": 3, "log": 3}),
            ("held_starts_one", "one ref", {"coordinator": lease_fixture.lease_text("coordinator", "sess-held_starts_one")},
             False, {"ls-remote": 1, "fetch": 1, "log": 1}),
            ("held_starts_none", "no ref", {}, False, {"ls-remote": 1}),
            ("held_starts_failed", "a failed read", {}, True, {"ls-remote": 1})):
        c = Case(name)
        try:
            bare = make_origin(c)
            for hat, text in leases.items():
                put_origin_lease(bare, hat, text)
            if unreadable:
                _git(c.repo, "remote", "set-url", "origin", bare + "-gone")
            c.run_reorient()  # the first run may do one-time work
            _, plain = git_starts(c, "resume")
            proc, compact = git_starts(c, "compact")
            want_lines = [held_line("coordinator")] if leases else []
            check("held hat git starts (%s): scope: the counted runs" % label,
                  held_lines(proc) == want_lines and c.prompt_path() in proc.stdout,
                  "stdout: %r" % (proc.stdout or "")[-300:])
            added, dropped = dict(compact - plain), dict(plain - compact)
            if unreadable and added.get("remote") == 1:  # decision lease bounds it from above
                del added["remote"]
            check("held hat git starts (%s): a compaction adds %r" % (label, want),
                  added == want and not dropped, "added: %r dropped: %r" % (added, dropped))
        finally:
            c.cleanup()


def case_reorient_no_state_says_digest_missing():
    c = Case("reorient_missing")
    try:
        proc = c.run_reorient()  # no PreCompact run first: no state file at all
        out = proc.stdout or ""
        check("reorient-missing: exits 0", proc.returncode == 0,
              "returncode=%r stderr=%r" % (proc.returncode, proc.stderr[-300:]))
        check("reorient-missing: says the digest is missing", "missing" in out.lower(),
              "stdout: %r" % out)
        check("reorient-missing: still names the prompt file", c.prompt_path() in out,
              "stdout: %r" % out)
        check("reorient-missing: still names the per-session handoff path",
              c.handoff_path() in out, "stdout: %r" % out)
    finally:
        c.cleanup()


def case_reorient_failed_state_says_digest_missing():
    c = Case("reorient_failed")
    try:
        missing_transcript = os.path.join(c.root, "does_not_exist.jsonl")
        c.run_precompact(missing_transcript)  # a real, failing PreCompact run: ok=false

        proc = c.run_reorient()
        out = proc.stdout or ""
        check("reorient-failed: exits 0", proc.returncode == 0,
              "returncode=%r stderr=%r" % (proc.returncode, proc.stderr[-300:]))
        check("reorient-failed: says the digest is missing", "missing" in out.lower(),
              "stdout: %r" % out)
        check("reorient-failed: still names the prompt file", c.prompt_path() in out,
              "stdout: %r" % out)
    finally:
        c.cleanup()


# --------------------------------------------------------------------------- settings.json


def case_settings_json():
    path = os.path.join(REPO_ROOT, "settings.json")
    with open(path, "r", encoding="utf-8") as f:
        settings = json.load(f)
    check("settings: autoCompactWindow is 675000",
          settings.get("autoCompactWindow") == 675000, "settings: %r" % settings)
    env = settings.get("env", {})
    # The owner's trigger percent (decision precompact-handoff, rule 1).
    check("settings: CLAUDE_AUTOCOMPACT_PCT_OVERRIDE is \"85\"",
          env.get("CLAUDE_AUTOCOMPACT_PCT_OVERRIDE") == "85",
          "CLAUDE_AUTOCOMPACT_PCT_OVERRIDE: %r" % env.get("CLAUDE_AUTOCOMPACT_PCT_OVERRIDE"))

    hooks = settings.get("hooks", {})

    def entries(event):
        out = []
        for group in hooks.get(event, []):
            for h in group.get("hooks", []):
                out.append((group.get("matcher"), h))
        return out

    precompact = entries("PreCompact")
    # Not pinning a timeout value here: the design does its work inline, with no model call to
    # budget for, so any timeout number is fine.
    found = [h for (_, h) in precompact if "swlshiv_precompaction.py" in h.get("command", "")]
    check("settings: a PreCompact hook runs swlshiv_precompaction.py",
          bool(found), "PreCompact hooks: %r" % precompact)

    session_start = entries("SessionStart")
    found2 = [(m, h) for (m, h) in session_start
              if m == "compact" and "swlshiv_precompaction.py" in h.get("command", "")
              and "--reorient" in h.get("command", "")]
    check("settings: a SessionStart hook, matcher 'compact', runs it with --reorient",
          bool(found2), "SessionStart hooks: %r" % session_start)


def case_settings_window_reader_reads_675k():
    """The hook's own window reader, run on the repo's real settings.json, returns 675,000. The pin
    above only reads the value; this case fails when the reader would ignore it."""
    with Env(CLAUDE_CONFIG_DIR=REPO_ROOT, CLAUDE_CODE_AUTO_COMPACT_WINDOW=None):
        got, err = call_under_test("window_limit")
    expect_value("settings: window_limit reads 675,000 from the repo's settings.json",
                 got, err, 675000)


# --------------------------------------------------------------------------- Stop --nudge
# On Stop, `--nudge` blocks once per checkpoint: 200k, then the top, compact_threshold - 50k.

def usage_line(inp, cc=0, cr=0, model=None):
    msg = {"content": [{"type": "text", "text": "hi"}],
           "usage": {"input_tokens": inp, "cache_creation_input_tokens": cc,
                     "cache_read_input_tokens": cr, "output_tokens": 5}}
    if model is not None:
        msg["model"] = model
    return json.dumps({"type": "assistant", "timestamp": "2026-10-07T10:00:00Z", "message": msg})


NUDGE_OVERHEAD = 1000  # the first-turn entry the helper prepends: messages = last - this


def nudge(c, size, active=False, lines=None, seed=None, overhead=NUDGE_OVERHEAD, model=None,
          extra=None, via=None):
    """Run --nudge once. A first-turn entry of `overhead` tokens comes first, so the hook
    reads messages = `size` (default: last entry = size + overhead, split across the three
    input counters). With explicit `lines`, they follow the overhead entry. overhead=None
    prepends nothing. model, when set, names the model of the default entry. extra adds keys
    to the payload (an agent_id, for one); via runs the hook some way other than c.run."""
    tp = os.path.join(c.root, "t.jsonl")
    if lines is None:
        lines = [usage_line(size + (overhead or 0) - 60000 - 30000, 30000, 60000, model=model)]
    if overhead is not None:
        lines = [usage_line(overhead)] + lines
    write_transcript(tp, lines)
    if seed is not None:
        put(c.nudge_path(), json.dumps({"bucket": seed}))
    payload = {"session_id": c.session_id, "transcript_path": tp,
               "hook_event_name": "Stop", "stop_hook_active": active}
    payload.update(extra or {})
    return (via or c.run)(["--nudge"], payload)


def stored_bucket(c):
    try:
        with open(c.nudge_path(), "r", encoding="utf-8") as f:
            return json.load(f).get("bucket")
    except Exception:
        return None


def is_block(c, proc):
    try:
        obj = json.loads(proc.stdout)
    except Exception:
        return False
    r = obj.get("reason", "")
    return (obj.get("decision") == "block" and c.handoff_path() in r
            and "precompact_handoff_prompt.md" in r)


def case_nudge():
    """The nudge's bucket walk: a new checkpoint blocks once, a Stop between two checkpoints is silent, and a compaction
    resets the stored bucket."""
    Case.nudge_path = lambda self: os.path.join(
        self.cfg, "state", "handoff", "%s.nudge.json" % self.session_id)
    c = Case("nudge")
    try:
        p = nudge(c, 150000)
        check("nudge: 150k is silent and exits 0", p.returncode == 0 and not p.stdout.strip(),
              "rc=%r out=%r" % (p.returncode, p.stdout))
        check("nudge: 150k stores bucket -1", stored_bucket(c) == -1, "got %r" % stored_bucket(c))

        p = nudge(c, 210000)
        check("nudge: 210k first time blocks, names handoff path and prompt file",
              p.returncode == 0 and is_block(c, p), "rc=%r out=%r" % (p.returncode, p.stdout))
        check("nudge: 210k stores bucket 0", stored_bucket(c) == 0, "got %r" % stored_bucket(c))

        p = nudge(c, 330000)
        check("nudge: 330k after 210k is silent (below the top checkpoint)",
              p.returncode == 0 and not p.stdout.strip(), "out=%r" % p.stdout)
        check("nudge: 330k keeps bucket 0", stored_bucket(c) == 0, "got %r" % stored_bucket(c))

        p = nudge(c, 360000)
        check("nudge: 360k blocks at the top checkpoint", is_block(c, p), "out=%r" % p.stdout)
        check("nudge: 360k stores bucket 1", stored_bucket(c) == 1, "got %r" % stored_bucket(c))

        p = nudge(c, 455000)
        check("nudge: 455k after the top is silent (no checkpoint above it)",
              p.returncode == 0 and not p.stdout.strip(), "out=%r" % p.stdout)
        check("nudge: 455k keeps bucket 1", stored_bucket(c) == 1, "got %r" % stored_bucket(c))

        p = nudge(c, 120000)
        check("nudge: 120k after 455k (compaction) is silent",
              p.returncode == 0 and not p.stdout.strip(), "out=%r" % p.stdout)
        check("nudge: compaction resets stored bucket to -1", stored_bucket(c) == -1,
              "got %r" % stored_bucket(c))

        p = nudge(c, 210000)
        check("nudge: 210k blocks again after reset", is_block(c, p), "out=%r" % p.stdout)
    finally:
        c.cleanup()


def case_nudge_exact_boundary():
    c = Case("nudgeb")
    try:
        p = nudge(c, 199999)
        check("nudge: 199,999 is silent", not p.stdout.strip(), "out=%r" % p.stdout)
        p = nudge(c, 200000)
        check("nudge: exactly 200,000 blocks (bucket 0)", is_block(c, p), "out=%r" % p.stdout)
    finally:
        c.cleanup()


def case_nudge_uses_last_assistant_entry_and_sums_cache():
    c = Case("nudgel")
    try:
        lines = [usage_line(500000), usage_line(1000, 120000, 130000)]  # last = 251000
        p = nudge(c, 0, lines=lines)
        check("nudge: size is input+cache_creation+cache_read of the LAST assistant entry",
              is_block(c, p) and stored_bucket(c) == 0,
              "out=%r bucket=%r" % (p.stdout, stored_bucket(c)))
    finally:
        c.cleanup()


def case_nudge_stop_hook_active():
    c = Case("nudgea")
    try:
        p = nudge(c, 410000, active=True)
        check("nudge: stop_hook_active is silent", p.returncode == 0 and not p.stdout.strip(),
              "out=%r" % p.stdout)
        check("nudge: stop_hook_active changes nothing", not os.path.exists(c.nudge_path()),
              "state file written")
    finally:
        c.cleanup()


def case_nudge_failures_are_silent():
    c = Case("nudgef")
    try:
        p = nudge(c, 0, overhead=None,
                  lines=[transcript_line("assistant", [{"type": "text", "text": "x"}])])
        check("nudge: no usage is silent, exit 0",
              p.returncode == 0 and not p.stdout.strip(), "rc=%r out=%r" % (p.returncode, p.stdout))
        p = c.run(["--nudge"], {"session_id": c.session_id,
                                "transcript_path": os.path.join(c.root, "missing.jsonl"),
                                "stop_hook_active": False})
        check("nudge: unreadable transcript is silent, exit 0",
              p.returncode == 0 and not p.stdout.strip(), "rc=%r out=%r" % (p.returncode, p.stdout))
        put(c.nudge_path(), "{not json")
        p = nudge(c, 260000)
        check("nudge: corrupt state never exits 2", p.returncode == 0, "rc=%r" % p.returncode)
    finally:
        c.cleanup()


def set_limit(c, limit):
    put(os.path.join(c.cfg, "settings.json"), json.dumps({"autoCompactWindow": limit}))


def case_nudge_limit_checkpoints():
    Case.nudge_path = lambda self: os.path.join(
        self.cfg, "state", "handoff", "%s.nudge.json" % self.session_id)
    # default limit 500k (no settings.json): checkpoints 200k, then the top at 334k total
    c = Case("nlim5")
    try:
        nudge(c, 210000)
        p = nudge(c, 340000)
        check("limit: 340k blocks at the top checkpoint after 210k fired (500k limit)",
              is_block(c, p), "out=%r" % p.stdout)
        check("limit: 340k stores bucket 1", stored_bucket(c) == 1, "got %r" % stored_bucket(c))
        p = nudge(c, 460000)
        check("limit: 460k after the top is silent", p.returncode == 0 and not p.stdout.strip(),
              "out=%r" % p.stdout)
    finally:
        c.cleanup()
    c = Case("nlimexp")
    try:
        set_limit(c, 500000)
        nudge(c, 210000)
        p = nudge(c, 340000)
        check("limit: explicit 500k setting behaves like the default", is_block(c, p),
              "out=%r" % p.stdout)
    finally:
        c.cleanup()
    # unreadable settings: default 500k
    c = Case("nlimbad")
    try:
        put(os.path.join(c.cfg, "settings.json"), "{not json")
        nudge(c, 210000)
        p = nudge(c, 340000)
        check("limit: unreadable settings falls back to 500k", is_block(c, p),
              "out=%r" % p.stdout)
    finally:
        c.cleanup()
    # limit 800k: threshold 624k, so checkpoints 200k, 350k, then the top at 574k total
    c = Case("nlim8")
    try:
        set_limit(c, 800000)
        nudge(c, 410000)
        p = nudge(c, 455000)
        check("limit 800k: 455k silent after 410k fired (next is the top, 574k)",
              p.returncode == 0 and not p.stdout.strip(), "out=%r" % p.stdout)
        p = nudge(c, 755000)
        check("limit 800k: 755k blocks", is_block(c, p), "out=%r" % p.stdout)
        check("limit 800k: 755k stores bucket 2", stored_bucket(c) == 2,
              "got %r" % stored_bucket(c))
    finally:
        c.cleanup()
    # limit 200k: threshold 144k, top 94k total, the only checkpoint
    c = Case("nlim2")
    try:
        set_limit(c, 200000)
        p = nudge(c, 160000)
        check("limit 200k: 160k blocks", is_block(c, p), "out=%r" % p.stdout)
        check("limit 200k: 160k stores bucket 0", stored_bucket(c) == 0, "got %r" % stored_bucket(c))
    finally:
        c.cleanup()


def case_nudge_reads_messages_not_total():
    Case.nudge_path = lambda self: os.path.join(
        self.cfg, "state", "handoff", "%s.nudge.json" % self.session_id)
    # room <= 0 keeps margin 50k: room -16k puts the top below zero, so any message count blocks.
    c = Case("nmsg1")
    try:
        set_limit(c, 200000)
        big = usage_line(160000)
        p = nudge(c, 0, overhead=None, lines=[big])
        check("messages: a 160k first turn alone is silent at limit 200k (messages 0)",
              p.returncode == 0 and not p.stdout.strip(), "out=%r" % p.stdout)
        p = nudge(c, 0, overhead=None, lines=[big, usage_line(160000)])
        check("messages: a second entry equal to the first (messages 0) is silent",
              p.returncode == 0 and not p.stdout.strip(), "out=%r" % p.stdout)
        p = nudge(c, 0, overhead=None, lines=[big, usage_line(175000)])
        check("messages: 15k messages after a 160k overhead blocks (room is short)",
              is_block(c, p), "out=%r" % p.stdout)
    finally:
        c.cleanup()
    # limit 500k, overhead 85k: first checkpoint at messages 200k = total 285k
    c = Case("nmsg2")
    try:
        first = usage_line(85000)
        p = nudge(c, 0, overhead=None, lines=[first, usage_line(284999)])
        check("messages: total 284,999 (messages 199,999) is silent at 85k overhead",
              p.returncode == 0 and not p.stdout.strip(), "out=%r" % p.stdout)
        # item 2 (75k drop): checkpoints(299000) = [249k]; the 200k floor is 49k under it, dropped.
        p = nudge(c, 0, overhead=None, lines=[first, usage_line(285000)])
        check("messages: total 285,000 (messages 200,000) is silent: the 200k floor is dropped",
              p.returncode == 0 and not p.stdout.strip() and stored_bucket(c) == -1,
              "out=%r bucket=%r" % (p.stdout, stored_bucket(c)))
        p = nudge(c, 0, overhead=None, lines=[first, usage_line(333999)])
        check("messages: total 333,999 is silent at bucket -1 (the one checkpoint is total 334k)",
              p.returncode == 0 and not p.stdout.strip() and stored_bucket(c) == -1,
              "out=%r bucket=%r" % (p.stdout, stored_bucket(c)))
        p = nudge(c, 0, overhead=None, lines=[first, usage_line(334000)])
        check("messages: total 334,000 blocks at the one checkpoint (bucket 0)",
              is_block(c, p) and stored_bucket(c) == 0,
              "out=%r bucket=%r" % (p.stdout, stored_bucket(c)))
        try:
            reason = json.loads(p.stdout).get("reason", "")
        except Exception:
            reason = ""
        check("messages: the text names the total and the messages",
              "Context is about 334k tokens, messages about 249k." in reason,
              "reason: %r" % reason)
        check("messages: the text cites decision precompact-handoff",
              "decision precompact-handoff" in reason, "reason: %r" % reason)
    finally:
        c.cleanup()


def case_nudge_transcript_that_starts_before_a_compaction():
    """A transcript can start with an entry from just before a compaction (seen: 555,949 tokens
    first, 119,846 after; decision precompact-handoff, item 2). That entry is no first turn: read as one, it left messages at 0, and no
    checkpoint fired again."""
    Case.nudge_path = lambda self: os.path.join(
        self.cfg, "state", "handoff", "%s.nudge.json" % self.session_id)
    c = Case("nmoved")
    try:
        set_limit(c, 675000)
        old, first = usage_line(555949), usage_line(119846)
        p = nudge(c, 0, overhead=None, lines=[old, first])
        check("old first entry: the first turn after the compaction is silent (messages 0)",
              p.returncode == 0 and not p.stdout.strip() and stored_bucket(c) == -1,
              "out=%r bucket=%r" % (p.stdout, stored_bucket(c)))
        p = nudge(c, 0, overhead=None, lines=[old, first, usage_line(319845)])
        check("old first entry: messages 199,999 is silent",
              p.returncode == 0 and not p.stdout.strip(), "out=%r" % p.stdout)
        p = nudge(c, 0, overhead=None, lines=[old, first, usage_line(319846)])
        check("old first entry: messages 200,000 blocks at the first checkpoint",
              is_block(c, p) and stored_bucket(c) == 0, "out=%r bucket=%r" % (p.stdout, stored_bucket(c)))
    finally:
        c.cleanup()


def case_nudge_close_checkpoint_dropped_and_bogus_first_entry():
    Case.nudge_path = lambda self: os.path.join(
        self.cfg, "state", "handoff", "%s.nudge.json" % self.session_id)
    # 700k, overhead 90k: threshold 544k, room 454k, top 404k. A 350k checkpoint would sit 54k
    # below it, so it is dropped. At 500k no 350k step fits under the top, so the drop needs 700k.
    c = Case("nmsg3")
    try:
        set_limit(c, 700000)
        first = usage_line(90000)
        blocks = []
        for total in (290000, 430000, 440000, 494000):
            p = nudge(c, 0, overhead=None, lines=[first, usage_line(total)])
            blocks.append((total, is_block(c, p)))
        check("close checkpoint: one nudge between total 430k and 494k, none at 440k",
              blocks == [(290000, True), (430000, False), (440000, False), (494000, True)],
              "got %r" % blocks)
    finally:
        c.cleanup()
    # a bogus first entry is not the overhead
    for tag, bad in (("sidechain", entry(20000, side=True)),
                     ("synthetic", entry(20000, model="<synthetic>")),
                     ("zero usage", entry(0))):
        c = Case("nmsg4")
        try:
            p = nudge(c, 0, overhead=None, lines=[bad, usage_line(1000), usage_line(201000)])
            check("bogus first entry (%s) is not overhead: messages 200k blocks" % tag,
                  is_block(c, p), "out=%r" % p.stdout)
        finally:
            c.cleanup()


def entry(inp, model="claude-sonnet-5-5", side=False):
    obj = json.loads(usage_line(inp))
    obj["message"]["model"] = model
    if side:
        obj["isSidechain"] = True
    return json.dumps(obj)


def case_nudge_ignores_bogus_last_entries():
    Case.nudge_path = lambda self: os.path.join(
        self.cfg, "state", "handoff", "%s.nudge.json" % self.session_id)
    real = entry(250000)
    for tag, bad in (("synthetic zero-usage", entry(0, model="<synthetic>")),
                     ("non-synthetic zero-usage", entry(0)),
                     ("sidechain 20k", entry(20000, side=True))):
        c = Case("nbog")
        try:
            p = nudge(c, 0, lines=[real])
            check("bogus: 250k blocks (%s)" % tag, is_block(c, p), "out=%r" % p.stdout)
            p = nudge(c, 0, lines=[real, bad])
            check("bogus: last entry %s is silent" % tag,
                  p.returncode == 0 and not p.stdout.strip(), "out=%r" % p.stdout)
            check("bogus: last entry %s leaves bucket 0" % tag, stored_bucket(c) == 0,
                  "got %r" % stored_bucket(c))
            p = nudge(c, 0, lines=[real, bad, real])
            check("bogus: 250k again after %s is silent" % tag,
                  p.returncode == 0 and not p.stdout.strip(), "out=%r" % p.stdout)
        finally:
            c.cleanup()


def case_nudge_settings():
    with open(os.path.join(REPO_ROOT, "settings.json"), "r", encoding="utf-8") as f:
        stop = json.load(f).get("hooks", {}).get("Stop", [])
    cmds = [h.get("command", "") for g in stop for h in g.get("hooks", [])]
    check("settings: a Stop hook runs swlshiv_precompaction.py with --nudge",
          any("swlshiv_precompaction.py" in x and "--nudge" in x for x in cmds), "Stop: %r" % cmds)


# --------------------------------------------------------------------------- compact threshold
# Claude Code compacts at compact_threshold(limit) = min(E - round(E * f), E - 13k), with
# E = limit - 20k and f = summary_fraction(limit), read from the flag file (default 0.2). The
# nudge's top checkpoint sits 50k below it, so the nudge comes before compaction. Under test: the
# module's compact_threshold. Loaded by path, so a missing name fails its checks instead of the run.


def under_test():
    spec = importlib.util.spec_from_file_location("precompact_handoff_under_test", MODULE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def case_compact_threshold():
    """The flag file holds the fraction 0.2, so these are the values from before the flag."""
    c = Case("cthr")
    try:
        c.set_flags(fraction_flags(0.2))
        for limit, want in ((500000, 384000), (200000, 144000)):
            got, err = threshold_at(c, limit)
            expect_value("threshold: compact_threshold(%d) is %d" % (limit, want), got, err, want)
    finally:
        c.cleanup()


def case_nudge_top_checkpoint_at_threshold():
    """500k window: the top checkpoint is threshold - 50k = 334k total. With a 30k overhead
    that is 304k messages, so the 340k case below blocks at the top bucket and nothing above
    it fires."""
    Case.nudge_path = lambda self: os.path.join(
        self.cfg, "state", "handoff", "%s.nudge.json" % self.session_id)
    first = usage_line(30000)
    c = Case("ntop1")
    try:
        p = nudge(c, 0, overhead=None, lines=[first, usage_line(340000)])
        check("top: a 340k transcript (30k overhead) blocks at the top bucket",
              is_block(c, p) and stored_bucket(c) == 1,
              "out=%r bucket=%r" % (p.stdout, stored_bucket(c)))
        p = nudge(c, 0, overhead=None, lines=[first, usage_line(445000)])
        check("top: 445k after 340k is not a new block (top bucket already reached)",
              p.returncode == 0 and not p.stdout.strip() and stored_bucket(c) == 1,
              "out=%r bucket=%r" % (p.stdout, stored_bucket(c)))
    finally:
        c.cleanup()
    c = Case("ntop2")
    try:
        p = nudge(c, 0, overhead=None, lines=[first, usage_line(240000)])
        check("top: 240k blocks at bucket 0 before the top",
              is_block(c, p) and stored_bucket(c) == 0,
              "out=%r bucket=%r" % (p.stdout, stored_bucket(c)))
        p = nudge(c, 0, overhead=None, lines=[first, usage_line(333999)])
        check("top: 333,999 is below the top checkpoint (silent, bucket 0)",
              p.returncode == 0 and not p.stdout.strip() and stored_bucket(c) == 0,
              "out=%r bucket=%r" % (p.stdout, stored_bucket(c)))
        p = nudge(c, 0, overhead=None, lines=[first, usage_line(334000)])
        check("top: 334,000 (threshold - 50k) reaches the top bucket",
              is_block(c, p) and stored_bucket(c) == 1,
              "out=%r bucket=%r" % (p.stdout, stored_bucket(c)))
    finally:
        c.cleanup()


def case_checkpoint_ladder():
    """checkpoints(room) on its own. The 200k floor goes when a step sits under 75k below the top
    (item 2 of precompact-handoff), and the top sits margin = min(50k, room/2) under the room."""
    for room, want in (
            (299000, [249000]),  # item 2 (75k drop): the 200k floor is 49k under the top
            (384000, [200000, 334000]),  # item 2: the floor is 134k under the top, so it stays
            (44000, [22000]),  # margin = min(50k, room/2): room 44k, top 22k
            (100000, [50000])):  # margin = min(50k, room/2): room 100k, the 50k cap
        try:
            got = under_test().checkpoints(room)
        except Exception as e:
            got = "%s: %s" % (type(e).__name__, e)
        check("ladder: checkpoints(%d) is %r" % (room, want), got == want, "got %r" % (got,))


def case_nudge_small_room_margin():
    """100k window, 20k overhead: room 44k, so the one checkpoint is margin = min(50k, room/2) =
    22k. The sizes are the last entry's total, so messages are 23k and 10k. size is unused when
    lines is given."""
    c = Case("nsmall43")
    try:
        set_limit(c, 100000)
        p = nudge(c, 0, overhead=20000, lines=[usage_line(43000)])
        check("small room: total 43k (messages 23k) blocks at the 22k top",
              is_block(c, p) and stored_bucket(c) == 0,
              "out=%r bucket=%r" % (p.stdout, stored_bucket(c)))
    finally:
        c.cleanup()
    c = Case("nsmall30")
    try:
        set_limit(c, 100000)
        p = nudge(c, 0, overhead=20000, lines=[usage_line(30000)])
        check("small room: total 30k (messages 10k) is silent below the 22k top",
              p.returncode == 0 and not p.stdout.strip(), "out=%r" % p.stdout)
    finally:
        c.cleanup()


# --------------------------------------------------------------------------- window tiers
# The nudge's window, highest first: env CLAUDE_CODE_AUTO_COMPACT_WINDOW, then
# modelSettings.<model>.autoCompactWindow, then top-level autoCompactWindow, then 500k. A bad
# value falls to the next tier. Model names are fake. 160k messages blocks only at a 200k window.

A_MODEL = "test-model-a"
B_MODEL = "test-model-b"
WINDOW_ENV = "CLAUDE_CODE_AUTO_COMPACT_WINDOW"


def ms(k, v, top=500000):
    return {"autoCompactWindow": top, "modelSettings": {k: {"autoCompactWindow": v}}}


# (name, settings.json as an object or raw text, extra env, transcript model, blocks?)
WINDOW_ROWS = [
    ("env wins over both settings tiers", ms(A_MODEL, 500000), {WINDOW_ENV: "200000"},
     A_MODEL, True),
    ("env wins with unreadable settings", "{bad", {WINDOW_ENV: "200000"}, A_MODEL, True),
    ("modelSettings exact key wins over top-level", ms(A_MODEL, 200000), None, A_MODEL, True),
    ("modelSettings exact key wins over an earlier [1m] key",
     {"autoCompactWindow": 500000, "modelSettings": {
         A_MODEL + "[1m]": {"autoCompactWindow": 900000},
         A_MODEL: {"autoCompactWindow": 200000}}}, None, A_MODEL, True),
    ("modelSettings matches a dated model", ms(A_MODEL, 200000), None,
     A_MODEL + "-20260101", True),
    ("modelSettings matches a [1m] model", ms(A_MODEL, 200000), None, A_MODEL + "[1m]", True),
    ("modelSettings [1m] key matches plain model", ms(A_MODEL + "[1m]", 200000), None,
     A_MODEL, True),
    ("modelSettings for another model is ignored", ms(B_MODEL, 200000), None, A_MODEL, False),
    ("modelSettings key is not a prefix match", ms("test-model", 200000), None, A_MODEL, False),
    ("modelSettings key longer than the model is ignored", ms(A_MODEL, 200000), None,
     "test-model", False),
    ("top-level fallback", ms(B_MODEL, 900000, top=200000), None, A_MODEL, True),
    ("bad env 'abc' falls to modelSettings", ms(A_MODEL, 200000), {WINDOW_ENV: "abc"},
     A_MODEL, True),
    ("bad env '0' falls through", {"autoCompactWindow": 500000}, {WINDOW_ENV: "0"},
     A_MODEL, False),
    ("bad env '-5' falls through", {"autoCompactWindow": 500000}, {WINDOW_ENV: "-5"},
     A_MODEL, False),
    ("bad modelSettings value true falls to top-level", ms(A_MODEL, True, top=600000), None,
     A_MODEL, False),
    ("bad modelSettings value '1' falls to top-level", ms(A_MODEL, "1", top=600000), None,
     A_MODEL, False),
    ("modelSettings entry not a dict falls to top-level",
     {"autoCompactWindow": 200000, "modelSettings": {A_MODEL: 5}}, None, A_MODEL, True),
    ("modelSettings not a dict falls to top-level",
     {"autoCompactWindow": 200000, "modelSettings": []}, None, A_MODEL, True),
    ("bad top-level falls to default 500k", {"autoCompactWindow": 0}, None, A_MODEL, False),
    ("settings not an object falls to default", "[1]", None, A_MODEL, False),
    ("no model in transcript uses top-level", ms(B_MODEL, 900000, top=200000), None, None, True),
    # F2: the env var takes a k/m suffix.
    ("F2: env '200k' is a 200k window", {"autoCompactWindow": 500000}, {WINDOW_ENV: "200k"},
     A_MODEL, True),
    # W: a settings.json string is ignored, so the 500k default applies and 160k does not block.
    ("W: top-level '200K' string is ignored, 500k applies", {"autoCompactWindow": "200K"}, None,
     A_MODEL, False),
]


def case_window_tiers_table():
    for name, settings, env, model, want in WINDOW_ROWS:
        c = Case("window", extra_env=env)
        try:
            put(os.path.join(c.cfg, "settings.json"),
                settings if isinstance(settings, str) else json.dumps(settings))
            p = nudge(c, 160000, model=model)  # 160k messages: blocks only at a 200k window
            check("window: " + name, is_block(c, p) == want,
                  "want block=%r, out=%r" % (want, p.stdout))
        finally:
            c.cleanup()


def case_window_tier_follows_transcript_model():
    """End to end through --nudge: the window is the one for the model of the last counted
    entry. A sidechain entry after it, on another model, is not counted."""
    c = Case("window_e2e")
    try:
        put(os.path.join(c.cfg, "settings.json"), json.dumps(
            {"autoCompactWindow": 500000,
             "modelSettings": {A_MODEL: {"autoCompactWindow": 200000},
                               B_MODEL: {"autoCompactWindow": 900000}}}))
        lines = [usage_line(1000, model=B_MODEL), usage_line(161000, model=A_MODEL),
                 entry(20000, model=B_MODEL, side=True)]
        p = nudge(c, 0, overhead=None, lines=lines)
        check("window e2e: the last counted entry's model picks the 200k window, so it blocks",
              is_block(c, p), "out=%r" % p.stdout)
    finally:
        c.cleanup()


# F2, W: the env var takes the CLI's suffix forms (200k, 1m, 1.5m, any case). W: the env value is
# clamped to 100,000..1,000,000, so 1.5m is 1,000,000.
WINDOW_FORMS = (("200k", 200000), ("1m", 1000000), ("1.5m", 1000000),
                ("200K", 200000), ("1M", 1000000), ("1.5M", 1000000))


def window_at(c, env_value=None, settings=None, model=None):
    """window_limit(model) with the case's config dir. settings.json holds `settings` when it is
    not None, else is absent. As (value, error)."""
    path = os.path.join(c.cfg, "settings.json")
    if os.path.isfile(path):
        os.remove(path)
    if settings is not None:
        put(path, json.dumps(settings))
    with Env(CLAUDE_CONFIG_DIR=c.cfg, CLAUDE_CODE_AUTO_COMPACT_WINDOW=env_value):
        return call_under_test("window_limit", model)


def case_window_limit_suffix_forms():
    """F2, W: each suffix form gives its token count in the env var, clamped at 1,000,000. A
    settings.json string is ignored, so it falls to the 500k default. A value that is not a
    number and not a suffix form ('abc') still falls to the next tier."""
    c = Case("wsuffix")
    try:
        for text, want in WINDOW_FORMS:
            got, err = window_at(c, env_value=text)
            expect_value("window: env %r is %d" % (text, want), got, err, want)
        # W: settings strings do not count, so each suffix form falls to the default.
        for text, _ in WINDOW_FORMS:
            got, err = window_at(c, settings={"autoCompactWindow": text})
            expect_value("window: top-level autoCompactWindow %r is ignored, 500,000" % text,
                         got, err, 500000)
        # W: a modelSettings string is ignored too.
        got, err = window_at(c, model=A_MODEL,
                             settings={"modelSettings": {A_MODEL: {"autoCompactWindow": "1.5m"}}})
        expect_value("window: modelSettings autoCompactWindow '1.5m' is ignored, 500,000",
                     got, err, 500000)
        # W: the top-level fallback is an int now, since a settings string is ignored.
        got, err = window_at(c, env_value="abc", settings={"autoCompactWindow": 200000})
        expect_value("window: env 'abc' falls to top-level 200,000", got, err, 200000)
        got, err = window_at(c, settings={"autoCompactWindow": "abc"})
        expect_value("window: top-level 'abc' falls to the 500k default", got, err, 500000)
    finally:
        c.cleanup()


# W (round-2 finding, Claude Code 2.1.316): only the env var takes a k/m suffix, and its value is
# clamped to 100,000..1,000,000. settings.json counts only ints in that range. A string, or an int
# outside it, falls to the next tier.
WINDOW_VALUE_ROWS = (
    # (name, env value, settings.json object, want)
    ("env '1.5m' clamps to 1,000,000", "1.5m", None, 1000000),
    ("env '2m' clamps to 1,000,000", "2m", None, 1000000),
    ("env '200' clamps to 100,000", "200", None, 100000),
    ("env '200k' is 200,000", "200k", None, 200000),
    ("env '500K' is 500,000", "500K", None, 500000),
    ("settings '1m' is ignored, 500,000", None, {"autoCompactWindow": "1m"}, 500000),
    ("settings 2,000,000 is ignored, 500,000", None, {"autoCompactWindow": 2000000}, 500000),
    ("settings 50,000 is ignored, 500,000", None, {"autoCompactWindow": 50000}, 500000),
    ("settings 300,000 is 300,000", None, {"autoCompactWindow": 300000}, 300000),
)


def case_window_value_rows():
    """W: window_limit's value for each row, with the env var and settings.json as given."""
    c = Case("wvalue")
    try:
        for name, env_value, settings, want in WINDOW_VALUE_ROWS:
            got, err = window_at(c, env_value=env_value, settings=settings)
            expect_value("W: window " + name, got, err, want)
    finally:
        c.cleanup()


def case_handoff_path_not_frozen():
    """Judge the path by guard's own rule 7 probe, `is_frozen`, with cfg as the config dir."""
    sys.path.insert(0, HERE)
    import guard
    c = Case("frozen")
    old = os.environ.get("CLAUDE_CONFIG_DIR")
    os.environ["CLAUDE_CONFIG_DIR"] = c.cfg  # same lookup as guard.config_dir()
    try:
        old_path = os.path.join(c.cfg, "state", "handoff", "%s.handoff.md" % c.session_id)
        check("frozen-probe: guard calls the old state/handoff path frozen",
              guard.is_frozen(old_path, c.repo) is True)
        m = re.search(r"Your handoff is (.+?\.md)\.", c.run_reorient().stdout or "")
        emitted = m.group(1) if m else ""
        check("handoff-path: the path the hook emits is not frozen (a session can write it)",
              bool(emitted) and guard.is_frozen(emitted, c.repo) is False,
              "emitted: %r" % emitted)
    finally:
        if old is None:
            os.environ.pop("CLAUDE_CONFIG_DIR", None)
        else:
            os.environ["CLAUDE_CONFIG_DIR"] = old
        c.cleanup()


def case_handoffs_dir_is_made():
    """A fresh cfg has no handoffs dir. Each run that names the path must make it."""
    def has_dir(c):
        return os.path.isdir(os.path.dirname(c.handoff_path()))

    c = Case("hdir_reo")
    try:
        c.run_reorient()
        check("handoffs-dir: --reorient without a prior PreCompact makes it", has_dir(c))
    finally:
        c.cleanup()
    c = Case("hdir_reo2")
    try:
        tp = os.path.join(c.root, "transcript.jsonl")
        write_transcript(tp, [transcript_line("user", [{"type": "text", "text": "hello"}])])
        c.run_precompact(tp)
        shutil.rmtree(os.path.dirname(c.handoff_path()), ignore_errors=True)
        c.run_reorient()
        check("handoffs-dir: --reorient after a PreCompact makes it", has_dir(c))
    finally:
        c.cleanup()
    c = Case("hdir_nudge")
    try:
        p = nudge(c, 260000)
        check("handoffs-dir: a blocking --nudge makes it", is_block(c, p) and has_dir(c),
              "block=%r out=%r" % (is_block(c, p), p.stdout))
    finally:
        c.cleanup()
    c = Case("hdir_pre")
    try:
        tp = os.path.join(c.root, "transcript.jsonl")
        write_transcript(tp, [transcript_line("user", [{"type": "text", "text": "hello"}])])
        c.run_precompact(tp)
        check("handoffs-dir: PreCompact makes it", has_dir(c))
    finally:
        c.cleanup()


def case_handoffs_dir_keeps_other_sessions():
    """Another session's handoff stays untouched by reorient, a blocking nudge and PreCompact."""
    c = Case("hdir_keep")
    try:
        other = os.path.join(c.cfg, "handoffs", "other-session.md")
        put(other, "OTHER SESSION HANDOFF")
        tp = os.path.join(c.root, "transcript.jsonl")
        write_transcript(tp, [transcript_line("user", [{"type": "text", "text": "hello"}])])
        c.run_reorient()
        nudge(c, 260000)
        c.run_precompact(tp)
        try:
            with open(other, "r", encoding="utf-8") as f:
                got = f.read()
        except OSError:
            got = None
        check("handoffs-dir: another session's handoff file is kept, content unchanged",
              got == "OTHER SESSION HANDOFF", "got %r" % got)
    finally:
        c.cleanup()


# --------------------------------------------------------------------------- premises
# Spec to build: a handoff holds a `## Working premises` section, one line per premise:
#   - P<n> [<kind>] <statement> Source: <where>. Checked <date or never>.
# The kinds are ruling, measured, read, notes and assumed. After a compaction the reorient
# message lists every premise id except a `ruling`. After /clear or a fork it lists every id.

PREMISE_KIND_NAMES = {"ruling", "measured", "read", "notes", "assumed"}
HANDOFF_WITH_PREMISES = (
    "# Handoff\n\n## Goal\nFix the handoff. Source: owner 2026-10-21.\n\n"
    "## Working premises\n"
    "- P1 [ruling] An audit Explore may run Opus. Source: owner 2026-10-21, "
    "decisions/agent-model-cap.md. Checked 2026-10-21.\n"
    "- P2 [read] The guard denies only a Haiku model below the floor. Source: "
    "hooks/guard.py:1577 at 73ed71a7. Checked 2026-10-21.\n"
    "- P3 [measured] test_handoff_wave2 passes on this branch. Source: verdict run "
    "2026-10-21 14:02 CDT, at 9f1c2ab. Checked 2026-10-21.\n"
    "- P4 [notes] Lane A of c13 merged the config_watch fast exit. Source: roadmap c13 "
    "note. Checked never.\n"
    "- P5 [assumed] Agent hooks accept a full model id. Source: none. Checked never.\n\n"
    "## Next steps\n- Go on.\n")
# HANDOFF_WITH_PREMISES with each premise line's `Checked` stamp cut, as a handoff copy holds it
# (strip_premise_checks, decision precompact-handoff, item 19). Literal, so the expectation does not
# rest on the function under test.
HANDOFF_PREMISES_CUT = (
    "# Handoff\n\n## Goal\nFix the handoff. Source: owner 2026-10-21.\n\n"
    "## Working premises\n"
    "- P1 [ruling] An audit Explore may run Opus. Source: owner 2026-10-21, "
    "decisions/agent-model-cap.md.\n"
    "- P2 [read] The guard denies only a Haiku model below the floor. Source: "
    "hooks/guard.py:1577 at 73ed71a7.\n"
    "- P3 [measured] test_handoff_wave2 passes on this branch. Source: verdict run "
    "2026-10-21 14:02 CDT, at 9f1c2ab.\n"
    "- P4 [notes] Lane A of c13 merged the config_watch fast exit. Source: roadmap c13 "
    "note.\n"
    "- P5 [assumed] Agent hooks accept a full model id. Source: none.\n\n"
    "## Next steps\n- Go on.\n")
NO_SECTION_MESSAGE = "no working premises section"
NOTES_SENTENCE = "facts in the compaction summary are notes until checked"


def ids_in(text):
    return set(re.findall(r"\bP\d+\b", text or ""))


def squash(text):
    return " ".join((text or "").lower().split())


def step_body(prompt_text, number):
    """The text of one numbered step of the prompt file, heading excluded; None when absent."""
    m = re.search(r"^## %d\.[^\n]*\n(.*?)(?=^## \d+\.|\Z)" % number, prompt_text, re.M | re.S)
    return m.group(1) if m else None


def case_prompt_lists_working_premises():
    with open(os.path.join(HERE, "precompact_handoff_prompt.md"), "r", encoding="utf-8") as f:
        text = f.read()
    step4 = step_body(text, 4) or ""
    low = step4.lower()
    check("prompt: step 4 still exists", bool(step4.strip()), "no '## 4.' step")
    pos = {k: low.find(k) for k in ("no home yet", "goal", "working premises", "where things stand")}
    check("prompt: step 4 names Goal and Working premises",
          pos["goal"] >= 0 and pos["working premises"] >= 0, "positions: %r" % pos)
    check("prompt: Goal and Working premises come second, after NO HOME YET and before "
          "Where things stand",
          0 <= pos["no home yet"] < pos["goal"] < pos["working premises"]
          < pos["where things stand"], "positions: %r" % pos)
    heads = re.findall(r"^## \d+\.[^\n]*check premises[^\n]*\n(.*?)(?=^## |\Z)", text,
                       re.M | re.S | re.I)
    check("prompt: a numbered step 'Check premises' exists", len(heads) == 1,
          "found %d" % len(heads))
    body = heads[0].lower() if heads else ""
    check("prompt: Check premises says a premise is a statement, weak or stale ones are "
          "checked first, then the line is rewritten",
          "statement" in body and ("weak" in body or "stale" in body) and "rewrite" in body,
          "body: %r" % body[:200])


LIST_HOME_WANTS = (
    ("the word 'list'", r"\blists?\b"),
    ("'copy' or 'copies'", r"\b(?:copy|copies)\b"),
    ("a negation: 'never', 'not' or \"don't\"", r"\b(?:never|not|don['’]t)\b"),
    ("a home: 'page', 'roadmap' or 'git ref'", r"\b(?:pages?|roadmaps?|git refs?)\b"),
)


def window_missing(step_text, wants, span=2):
    """The wants the closest window of step_text lacks; empty when one window holds them all.

    A window is up to `span` sentences or bullets in a row. All wants must sit in one window,
    so words spread over the step (a "never" far from any list) cannot satisfy it.
    """
    # A bullet marker after a sentence end splits twice, which leaves an empty unit: drop it,
    # or it would sit between two neighbours and break their window.
    units = [squash(u) for u in re.split(r"(?<=[.!?])\s+|^\s*[-*]\s+", step_text, flags=re.M)]
    units = [u for u in units if u]
    windows = [" ".join(units[i:i + k]) for k in range(1, span + 1) for i in range(len(units) - k + 1)]
    best = [label for label, _ in wants]
    for window in windows:
        miss = [label for label, rx in wants if not re.search(rx, window)]
        if len(miss) < len(best):
            best = miss
    return best


def case_prompt_step5_names_checked_stamp():
    """Step 5 names the rule that refuses a restamp of a premise without evidence (decision precompact-handoff,
    item 10; roadmap step handoff-checked-stamp), so a session reading step 5 knows the write will be checked."""
    step5 = step_body(prompt_source(), 5) or ""
    check("prompt step 5: names the handoff-checked-stamp rule",
          "handoff-checked-stamp" in step5, "step 5 holds %d characters and no rule name" % len(step5))


def list_home_missing(step_text):
    return window_missing(step_text, LIST_HOME_WANTS)


def case_prompt_names_list_home_not_copy():
    # Step 4 must say to name where a list lives and never to copy it: a copy goes stale.
    with open(os.path.join(HERE, "precompact_handoff_prompt.md"), "r", encoding="utf-8") as f:
        text = f.read()
    step4 = step_body(text, 4) or ""
    check("prompt: step 4 still exists (list-home check)", bool(step4.strip()), "no '## 4.' step")
    missing = list_home_missing(step4)
    check("prompt: a sentence or bullet of step 4, with the sentence after it, says to name "
          "where a list lives (a page, a roadmap ref or a git ref) and never to copy the list",
          not missing,
          "no window of step 4 holds all four; the closest lacks: %s" % "; ".join(missing))


def write_compaction(c):
    tp = os.path.join(c.root, "transcript.jsonl")
    write_transcript(tp, [transcript_line("user", [{"type": "text", "text": "hello"}])])
    c.run_precompact(tp)


def case_reorient_lists_weak_premises():
    for tag, with_digest in (("digest ok", True), ("digest missing", False)):
        c = Case("weak_" + tag.split()[1])
        try:
            if with_digest:
                write_compaction(c)
            put(c.handoff_path(), HANDOFF_WITH_PREMISES)
            proc = c.run_reorient()
            out = proc.stdout or ""
            ids = ids_in(out)
            check("weak premises (%s): exits 0" % tag, proc.returncode == 0,
                  "rc=%r err=%r" % (proc.returncode, proc.stderr[-200:]))
            check("weak premises (%s): lists P2 read, P3 measured, P4 notes, P5 assumed" % tag,
                  {"P2", "P3", "P4", "P5"} <= ids, "listed: %r" % sorted(ids))
            check("weak premises (%s): does not list the ruling P1" % tag, "P1" not in ids,
                  "listed: %r" % sorted(ids))
            check("weak premises (%s): says summary facts are notes until checked" % tag,
                  NOTES_SENTENCE in squash(out), "stdout: %r" % out[-300:])
            check("weak premises (%s): calls no model" % tag, not c.claude_was_called())
        finally:
            c.cleanup()


def case_reorient_premise_lines_survive_odd_text():
    """The parser reads text, not code, but a premise line holds comment openers, a lone quote
    and a wrapped backtick span. The line after it must still be listed."""
    odd = ("## Working premises\n"
           "- P6 [notes] Docs say: don't use // or /* here (see # note), a lone \" quote, and "
           "a `span\n  that wraps` over two lines. Source: https://example.com/a//b. "
           "Checked never.\n"
           "- P7 [assumed] After the odd line. Source: none. Checked never.\n")
    c = Case("odd")
    try:
        put(c.handoff_path(), odd)
        out = c.run_reorient().stdout or ""
        check("odd text: lists P6 and the P7 that follows it", {"P6", "P7"} <= ids_in(out),
              "listed: %r" % sorted(ids_in(out)))
    finally:
        c.cleanup()


def case_reorient_flags_missing_premises():
    cases = (
        ("no section", "# Handoff\n\n## Next steps\n- Go on.\n", True),
        ("section with no premise line", "## Working premises\nNothing here yet.\n", True),
        ("section with premises (twin)", HANDOFF_WITH_PREMISES, False),
    )
    for i, (tag, text, want_warning) in enumerate(cases):
        for with_digest in (True, False):
            c = Case("miss%d%d" % (i, with_digest))
            label = "%s, %s" % (tag, "digest ok" if with_digest else "digest missing")
            try:
                if with_digest:
                    write_compaction(c)
                put(c.handoff_path(), text)
                proc = c.run_reorient()
                low = squash(proc.stdout)
                check("missing premises (%s): exits 0" % label, proc.returncode == 0,
                      "rc=%r err=%r" % (proc.returncode, proc.stderr[-200:]))
                if want_warning:
                    check("missing premises (%s): says the handoff has no Working premises "
                          "section and to add it per step 4" % label,
                          NO_SECTION_MESSAGE in low and "step 4" in low,
                          "stdout: %r" % low[-300:])
                else:
                    check("missing premises (%s): no warning" % label,
                          NO_SECTION_MESSAGE not in low, "stdout: %r" % low[-300:])
                check("missing premises (%s): says summary facts are notes until checked" % label,
                      NOTES_SENTENCE in low, "stdout: %r" % low[-300:])
            finally:
                c.cleanup()


# --------------------------------------------------------------------------- reorient: plan pointers
# A `plan:<slug>` pointer names plans/<slug>.md on the repo's record branch (lint/layout.py record_branch: the extras
# key, else roadmap), read from the clone's own ref origin/<record branch>, with no checkout. The pointer's description
# is the handoff line's words beside it; the plan's title is its first heading line. The wave-2 plan cases import these
# names and helpers, so the pointer's form has one home.
PLAN_FOLDER = "plans"
PLAN_SLUG = "restart-reread"
PLAN_PATH = "%s/%s.md" % (PLAN_FOLDER, PLAN_SLUG)
PLAN_POINTER = "plan:" + PLAN_SLUG
PLAN_DESC = "Restart the reread slice after a compaction"
PLAN_TITLE = "Restart reread plan"
PLAN_LINE = "- `%s` %s." % (PLAN_POINTER, PLAN_DESC)
THREE_PLANS = (("alpha-plan", "Alpha plan description words", "Alpha plan title"),
               ("beta-plan", "Beta plan description words", "Beta plan title"),
               ("gamma-plan", "Gamma plan description words", "Gamma plan title"))


def plan_text(title=PLAN_TITLE):
    """The text of a plan whose first line is the heading `title`."""
    return "# %s\n\nSteps the plan holds.\n" % title


def record_name(root):
    """The record branch's name for the repo at `root`: lint/layout.py record_branch, the one home that reads it."""
    return layout.record_branch(root)


def record_ref(root):
    """The clone's own ref for its record branch. A fixture writes it; no remote is named or fetched."""
    return "refs/remotes/origin/" + record_name(root)


def commit_record(root, changes, ref):
    """A commit on `ref` made from the ref's tree with `changes` applied: {path: text} sets a file, {path: None} removes
    it. Built in a temporary index under the run folder, so no checkout moves. Returns the new commit."""
    index = os.path.join(tempfile.mkdtemp(dir=RUN_FOLDER), "index")
    env = _test_git.apply(dict(os.environ, GIT_INDEX_FILE=index, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com",
                               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com"))

    def git(*args, text_in=None):
        return subprocess.run(["git", "-C", root] + list(args), input=text_in, capture_output=True, text=True,
                              env=env, check=True).stdout.strip()

    parent = subprocess.run(["git", "-C", root, "rev-parse", "--verify", "-q", ref], capture_output=True, text=True,
                            env=env).stdout.strip()
    if parent:
        git("read-tree", ref)
    for path, text in changes.items():
        if text is None:
            git("update-index", "--force-remove", "--", path)
        else:
            blob = git("hash-object", "-w", "--stdin", text_in=text)
            git("update-index", "--add", "--cacheinfo", "100644,%s,%s" % (blob, path))
    tree = git("write-tree")
    commit = git("commit-tree", tree, *(["-p", parent] if parent else []), "-m", "record")
    git("update-ref", ref, commit)
    return commit


def put_record_plan(root, slug=PLAN_SLUG, title=PLAN_TITLE, folder=PLAN_FOLDER):
    """The plan on the record branch of the repo at `root`, at <folder>/<slug>.md. A root with no .git gets one.
    Returns the plan's text."""
    if not os.path.isdir(os.path.join(root, ".git")):
        subprocess.run(["git", "init", "-q"], cwd=root, check=True, env=_test_git.apply(dict(os.environ)))
    text = plan_text(title)
    commit_record(root, {"%s/%s.md" % (folder, slug): text}, record_ref(root))
    return text


def check_out_plan(root):
    """A checked-out copy of PLAN_PATH under `root`, with the record's text. A Read of the copy stamps the plan as read."""
    put(os.path.join(root, PLAN_PATH), plan_text())


def plan_handoff(*lines):
    """HANDOFF_WITH_PREMISES, with each of `lines` under a Work in flight section."""
    return HANDOFF_WITH_PREMISES + "\n## Work in flight\n" + "".join(line + "\n" for line in lines)


def run_plan_reorient(c, handoff_text, broken_git=False):
    """A PreCompact run, the handoff text on disk, then --reorient. Returns the reorient process. broken_git points GIT_DIR
    at a folder that is no repo, so each git call the reorient makes fails; PreCompact runs before it, with git intact."""
    write_compaction(c)
    put(c.handoff_path(), handoff_text)
    if broken_git:
        c.extra_env["GIT_DIR"] = os.path.join(c.root, "no-git-dir")
    return c.run_reorient()


def case_reorient_prints_plan_description_and_title():
    """A plan pointer whose plan is on disk: reorient prints the pointer's description and the plan's title line, exits 0,
    and refuses nothing."""
    c = Case("plan_print")
    try:
        put_record_plan(c.repo)
        proc = run_plan_reorient(c, plan_handoff(PLAN_LINE))
        out = proc.stdout or ""
        check("plan print: exits 0", proc.returncode == 0,
              "rc=%r err=%r" % (proc.returncode, (proc.stderr or "")[-200:]))
        check("plan print: prints the pointer's description", PLAN_DESC in out, "stdout: %r" % out[-300:])
        check("plan print: prints the plan's title line", PLAN_TITLE in out, "stdout: %r" % out[-300:])
        check("plan print: prints no not-found line", "not found" not in out, "stdout: %r" % out[-300:])
        check("plan print: refuses nothing", '"decision"' not in out, "stdout: %r" % out[-300:])
    finally:
        c.cleanup()


def case_reorient_missing_plan_prints_not_found():
    """A plan pointer whose plan is not on disk: reorient prints `not found: <pointer>` and exits 0."""
    c = Case("plan_missing")
    try:
        proc = run_plan_reorient(c, plan_handoff(PLAN_LINE))
        out = proc.stdout or ""
        check("missing plan: exits 0", proc.returncode == 0,
              "rc=%r err=%r" % (proc.returncode, (proc.stderr or "")[-200:]))
        check("missing plan: prints not found: <pointer>", ("not found: " + PLAN_POINTER) in out,
              "stdout: %r" % out[-300:])
        check("missing plan: refuses nothing", '"decision"' not in out, "stdout: %r" % out[-300:])
    finally:
        c.cleanup()


def case_reorient_moved_plan_prints_not_found():
    """The plan moved out of plans/ into plans/restart/ on the record branch: the pointer names a plan that is not there, so reorient
    prints not found and not the moved plan's title."""
    c = Case("plan_moved")
    try:
        put_record_plan(c.repo, folder=PLAN_FOLDER + "/restart")
        proc = run_plan_reorient(c, plan_handoff(PLAN_LINE))
        out = proc.stdout or ""
        check("moved plan: exits 0", proc.returncode == 0,
              "rc=%r err=%r" % (proc.returncode, (proc.stderr or "")[-200:]))
        check("moved plan: prints not found: <pointer>", ("not found: " + PLAN_POINTER) in out,
              "stdout: %r" % out[-300:])
        check("moved plan: prints no title line", PLAN_TITLE not in out, "stdout: %r" % out[-300:])
    finally:
        c.cleanup()


def case_reorient_failed_git_read_prints_unknown():
    """A plan pointer whose plan is on the record branch, but git cannot read the branch: reorient prints `unknown` on the
    pointer's line and no `not found`, since the plan may well be there. The healthy-git twin is
    case_reorient_prints_plan_description_and_title."""
    c = Case("plan_git_fails")
    try:
        put_record_plan(c.repo)
        proc = run_plan_reorient(c, plan_handoff(PLAN_LINE), broken_git=True)
        out = proc.stdout or ""
        check("failed git read: exits 0", proc.returncode == 0,
              "rc=%r err=%r" % (proc.returncode, (proc.stderr or "")[-200:]))
        pointer_lines = [line for line in out.splitlines() if PLAN_POINTER in line]
        check("failed git read: the pointer's line says unknown",
              any("unknown" in line for line in pointer_lines), "stdout: %r" % out[-300:])
        check("failed git read: no line says not found", "not found" not in out, "stdout: %r" % out[-300:])
    finally:
        c.cleanup()


def case_reorient_prints_each_plan_pointer():
    """Three pointers, two plans on disk and one not: each plan on disk prints its own description and title, and the
    missing one prints not found once. Each pointer's words are distinct, so a printed line matches its pointer."""
    c = Case("plan_three")
    try:
        for slug, _desc, title in THREE_PLANS[:2]:
            put_record_plan(c.repo, slug=slug, title=title)
        lines = ["- `plan:%s` %s." % (slug, desc) for slug, desc, _title in THREE_PLANS]
        proc = run_plan_reorient(c, plan_handoff(*lines))
        out = proc.stdout or ""
        check("three plan pointers: exits 0", proc.returncode == 0,
              "rc=%r err=%r" % (proc.returncode, (proc.stderr or "")[-200:]))
        for slug, desc, title in THREE_PLANS[:2]:
            check("three plan pointers: %s prints its description and its title" % slug,
                  desc in out and title in out, "stdout: %r" % out[-400:])
        check("three plan pointers: gamma-plan is named not found", "not found: plan:gamma-plan" in out,
              "stdout: %r" % out[-400:])
        check("three plan pointers: one not-found line only", out.count("not found:") == 1,
              "count=%d" % out.count("not found:"))
    finally:
        c.cleanup()


def case_reorient_without_plan_pointer_prints_no_plan_line():
    """GREEN control: a handoff with no plan pointer prints no not-found line, and exits 0."""
    c = Case("plan_none")
    try:
        proc = run_plan_reorient(c, plan_handoff())
        out = proc.stdout or ""
        check("no plan pointer: exits 0", proc.returncode == 0,
              "rc=%r err=%r" % (proc.returncode, (proc.stderr or "")[-200:]))
        check("no plan pointer: prints no not-found line", "not found" not in out, "stdout: %r" % out[-300:])
    finally:
        c.cleanup()


def _not_utf8(data):
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return True
    return False


UNREADABLE_WORDS = re.compile(r"unreadable|not readable|could not (?:be )?read|cannot be read|"
                              r"can't (?:be )?read|unable to read")


def case_reorient_survives_undecodable_handoff():
    """A handoff with one byte that is not UTF-8 (a cut write, a paste from another code page)
    must not silence the reorient message: it is the only thing that sends the session back to
    its handoff. The premises read as none or unreadable (or are read past the bad byte); the
    rest of the message stays whole. Three paths: compaction with and without a digest, and a
    fork (which lists every premise, and copies the named handoff to the session's own path: its
    premise stamps cut, then one Inherited line, decision precompact-handoff, item 19)."""
    base = HANDOFF_WITH_PREMISES.encode("utf-8")
    cut = HANDOFF_PREMISES_CUT.encode("utf-8")
    variants = (
        ("stray 0xff in the Goal", base.replace(b"Fix the handoff.", b"Fix the \xff handoff."),
         cut.replace(b"Fix the handoff.", b"Fix the \xff handoff.")),
        ("cut multi-byte char in a premise line",
         base.replace(b"passes on this branch.", b"passes on this branch \xe2\x82."),
         cut.replace(b"passes on this branch.", b"passes on this branch \xe2\x82.")),
    )
    for vi, (vtag, data, want) in enumerate(variants):
        check("undecodable (%s): the test bytes are not UTF-8" % vtag,
              data != base and _not_utf8(data))
        check("undecodable (%s): the cut expectation keeps the bad byte and no Checked stamp"
              % vtag, _not_utf8(want) and b"Checked" not in want)
        for mi, mode in enumerate(("compaction, digest ok", "compaction, digest missing", "fork")):
            label = "%s, %s" % (vtag, mode)
            if mode == "fork" and not READS_PARENT:
                continue
            c = Case("badbyte%d%d" % (vi, mi))
            try:
                if mode == "fork":
                    other = "sess-other"
                    old = os.path.join(c.cfg, "handoffs", other + ".md")
                    os.makedirs(os.path.dirname(old), exist_ok=True)
                    with open(old, "wb") as f:
                        f.write(data)
                    proc = c.run(["--reorient"], {"session_id": c.session_id, "source": "fork",
                                                  "hook_event_name": "SessionStart",
                                                  "cwd": c.repo}, parent=other)
                else:
                    if mode.endswith("digest ok"):
                        write_compaction(c)
                    os.makedirs(os.path.dirname(c.handoff_path()), exist_ok=True)
                    with open(c.handoff_path(), "wb") as f:
                        f.write(data)
                    proc = c.run_reorient()
                out = proc.stdout or ""
                low = squash(out)
                why = "rc=%r stdout=%r stderr=%r" % (proc.returncode, out[-200:],
                                                     proc.stderr[-200:])
                check("undecodable (%s): exits 0" % label, proc.returncode == 0, why)
                check("undecodable (%s): the reorient message still prints, with the prompt "
                      "file and the session's own handoff path" % label,
                      c.prompt_path() in out and c.handoff_path() in out, why)
                if mode == "fork":
                    copy = read_bytes(c.handoff_path())
                    tail = "copy tail=%r" % ((copy or b"")[-200:],)
                    check("undecodable (%s): the session's own handoff is a copy of the named one "
                          "with its premise stamps cut" % label,
                          copy is not None and copy.startswith(want), tail)
                    after = (copy or b"")[len(want):].lstrip(b"\n")
                    check("undecodable (%s): the copy then holds one Inherited line" % label,
                          after.startswith(b"Inherited ")
                          and (copy or b"").count(b"Inherited ") == 1, tail)
                    check("undecodable (%s): names the handoff to read" % label, old in out, why)
                else:
                    check("undecodable (%s): says summary facts are notes until checked" % label,
                          NOTES_SENTENCE in low, why)
                    if mode.endswith("digest ok"):
                        check("undecodable (%s): names the digest path" % label,
                              c.digest_path() in out, why)
                check("undecodable (%s): premises read as none, unreadable, or past the bad "
                      "byte" % label,
                      NO_SECTION_MESSAGE in low or bool(UNREADABLE_WORDS.search(low))
                      or {"P2", "P3", "P4", "P5"} <= ids_in(out), why)
            finally:
                c.cleanup()


# --------------------------------------------------------------------------- handoff-inherit
# A session that continues an earlier session's work starts from a copy of that session's
# handoff (decision precompact-handoff, item 19). The bin command and the SessionStart reorient
# after /clear or a fork share one helper, so these cases pin the copy from both ends.

INHERIT_BIN = os.path.join(REPO_ROOT, "bin", "handoff-inherit")
INHERIT_NOW = "2026-12-06T10:00:00-06:00"  # a synthetic hook clock (LOCAL_TIME_NOW)
INHERIT_CHECKED_AT = b"2026-12-06 10:00 CST"  # the time that clock gives, in Central time
OLD_BYTES = "Goal\n- ship the € report\nLast step: wrote the plan.\n".encode("utf-8")
OLD_MTIME_NS = 1700000000 * 1000000000  # a fixed past mtime for the old handoff, in ns: never the real clock


def read_bytes(path):
    """The file's bytes, or None when it is missing (a dangling link reads as missing)."""
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError:
        return None


def handoff_file(c, session_id):
    return os.path.join(c.cfg, "handoffs", "%s.md" % session_id)


def inherit_cli(c, args, env_update=None):
    """Run bin/handoff-inherit in this case's config dir, on the synthetic clock."""
    env = c.env()
    env["LOCAL_TIME_NOW"] = INHERIT_NOW
    env.update(env_update or {})
    return subprocess.run([sys.executable, INHERIT_BIN] + list(args), capture_output=True,
                          text=True, env=env, cwd=c.repo)


def is_old_plus_line(copy, old_bytes, old_id, new_id):
    """True when `copy` is `old_bytes` whole, then exactly one Inherited line: it names the
    synthetic clock and both ids, and ends with a newline."""
    if copy is None or not copy.startswith(old_bytes):
        return False
    line = copy[len(old_bytes):].lstrip(b"\n")
    return (line.startswith(b"Inherited " + INHERIT_CHECKED_AT + b": ") and line.endswith(b"\n")
            and line.count(b"\n") == 1
            and ("session %s." % old_id).encode("utf-8") in line
            and ("Session %s owns" % new_id).encode("utf-8") in line)


def case_reorient_copies_the_named_handoff():
    """After /clear or a fork the reorient copies the named handoff to this session's own path, bytes
    whole, then one Inherited line. clear: the SessionEnd pointer names the old session. fork: no
    pointer and no folder guess; the parent named by the fork flags. The fork
    row is a pin: its red is a mutant of the named-handoff lookup (review F5, a fork copy is made)."""
    for mode in ("clear", "fork") if READS_PARENT else ("clear",):
        c = Case("copy" + mode, extra_env={"LOCAL_TIME_NOW": INHERIT_NOW})
        try:
            old_id = "sess-%s-old" % mode
            put_bytes(handoff_file(c, old_id), OLD_BYTES)
            if mode == "clear":
                put(os.path.join(c.cfg, "state", "handoff", "pointers", old_id + ".json"),
                    json.dumps({"session_id": old_id, "cwd": c.repo}))
            proc = c.run(["--reorient"], {"session_id": c.session_id, "source": mode,
                                          "hook_event_name": "SessionStart", "cwd": c.repo},
                         parent=old_id if mode == "fork" else None)
            why = "rc=%r stdout=%r stderr=%r" % (proc.returncode, (proc.stdout or "")[-200:],
                                                 (proc.stderr or "")[-200:])
            check("%s: the reorient exits 0" % mode, proc.returncode == 0, why)
            check("%s: the session's own handoff is a copy of the named one, bytes whole, then one "
                  "Inherited line naming both ids" % mode,
                  is_old_plus_line(read_bytes(handoff_file(c, c.session_id)), OLD_BYTES, old_id,
                                   c.session_id), why)
        finally:
            c.cleanup()


def case_reorient_prints_the_copy_command_when_it_cannot_copy():
    """When the reorient cannot copy the named handoff it still exits 0, and prints the command that
    copies it by hand, naming the old id (review F5). Two rows: with no session id, the command reads
    the id from the env, and writes nothing at the empty id's path; with this session's own handoff
    already at its path, the copy is refused and that file keeps its bytes."""
    for label, session_id, own in (("no session id", "", None),
                                   ("own handoff already exists", None, b"the session's own handoff\n")):
        c = Case("cannot" + ("noid" if session_id == "" else "own"))
        try:
            sid = c.session_id if session_id is None else session_id
            old_id = "sess-cannot-old"
            put_bytes(handoff_file(c, old_id), OLD_BYTES)
            put(os.path.join(c.cfg, "state", "handoff", old_id + ".dir"), c.repo)
            if own is not None:
                put_bytes(handoff_file(c, sid), own)
            proc = c.run(["--reorient"], {"session_id": sid, "source": "clear",
                                          "hook_event_name": "SessionStart", "cwd": c.repo})
            out = proc.stdout or ""
            why = "rc=%r stdout=%r stderr=%r" % (proc.returncode, out[-200:],
                                                 (proc.stderr or "")[-200:])
            command = "%s %s" % (os.path.join(c.cfg, "bin", "handoff-inherit"), old_id)
            check("%s: the reorient exits 0" % label, proc.returncode == 0, why)
            check("%s: the reorient prints the copy command for the old id" % label,
                  command in out, why)
            if own is None:
                check("%s: no handoff is written at the empty id's path" % label,
                      not os.path.lexists(handoff_file(c, "")), why)
            else:
                check("%s: the own handoff keeps its bytes" % label,
                      read_bytes(handoff_file(c, sid)) == own, why)
        finally:
            c.cleanup()


def case_handoff_inherit_copies_bytes_and_adds_the_line():
    """The command copies the old handoff whole, a full-size one and an empty one, and adds one
    Inherited line; with one argument the new id is env CLAUDE_CODE_SESSION_ID. The old file keeps
    its bytes and its mtime. The copy takes the old mtime, so its digest span starts where the old
    one's does (review F3)."""
    c = Case("inhcopy", extra_env={"LOCAL_TIME_NOW": INHERIT_NOW})
    try:
        full = OLD_BYTES * 2000  # a full-size handoff, about 100 KB
        old_id, new_id = "sess-inh-old", "sess-inh-new"
        put_bytes(handoff_file(c, old_id), full)
        os.utime(handoff_file(c, old_id), ns=(OLD_MTIME_NS, OLD_MTIME_NS))
        proc = inherit_cli(c, [old_id, new_id])
        why = "rc=%r stderr=%r" % (proc.returncode, (proc.stderr or "")[-200:])
        check("handoff-inherit: a full-size handoff copies with exit 0", proc.returncode == 0, why)
        check("handoff-inherit: the copy is the full-size bytes whole, then one Inherited line "
              "naming both ids", is_old_plus_line(read_bytes(handoff_file(c, new_id)), full,
                                                  old_id, new_id), why)
        check("handoff-inherit: the old handoff keeps its bytes",
              read_bytes(handoff_file(c, old_id)) == full, why)
        check("handoff-inherit: the old handoff keeps its mtime",
              os.stat(handoff_file(c, old_id)).st_mtime_ns == OLD_MTIME_NS, why)
        copy_ns = os.stat(handoff_file(c, new_id)).st_mtime_ns if os.path.isfile(handoff_file(c, new_id)) else None
        check("handoff-inherit: the copy takes the old handoff's mtime, so its digest span starts "
              "where the old one's does", copy_ns == OLD_MTIME_NS,
              "copy mtime_ns=%r, old mtime_ns=%r" % (copy_ns, OLD_MTIME_NS))
        empty_old, empty_new = "sess-inh-empty", "sess-inh-empty-new"
        put_bytes(handoff_file(c, empty_old), b"")
        proc = inherit_cli(c, [empty_old, empty_new])
        check("handoff-inherit: an empty handoff copies with exit 0", proc.returncode == 0,
              "rc=%r stderr=%r" % (proc.returncode, (proc.stderr or "")[-200:]))
        check("handoff-inherit: an empty handoff's copy is the Inherited line alone",
              is_old_plus_line(read_bytes(handoff_file(c, empty_new)), b"", empty_old, empty_new),
              "copy=%r" % read_bytes(handoff_file(c, empty_new)))
        proc = inherit_cli(c, [old_id], {"CLAUDE_CODE_SESSION_ID": "sess-inh-env"})
        check("handoff-inherit: with one id, the new id is env CLAUDE_CODE_SESSION_ID",
              proc.returncode == 0 and is_old_plus_line(read_bytes(handoff_file(c, "sess-inh-env")),
                                                       full, old_id, "sess-inh-env"),
              "rc=%r stderr=%r" % (proc.returncode, (proc.stderr or "")[-200:]))
    finally:
        c.cleanup()


def case_handoff_inherit_refuses_an_existing_file():
    """An entry already at the new path is refused, exit 1, with the reason on stderr. Neither
    file changes."""
    c = Case("inhexists", extra_env={"LOCAL_TIME_NOW": INHERIT_NOW})
    try:
        old_id, new_id = "sess-ex-old", "sess-ex-new"
        mine = b"MINE: this session's own handoff, written before the copy\n"
        put_bytes(handoff_file(c, old_id), OLD_BYTES)
        put_bytes(handoff_file(c, new_id), mine)
        proc = inherit_cli(c, [old_id, new_id])
        why = "rc=%r stderr=%r" % (proc.returncode, (proc.stderr or "")[-200:])
        check("handoff-inherit: an existing file at the new path is refused with exit 1",
              proc.returncode == 1, why)
        check("handoff-inherit: the refusal names the existing file on stderr",
              "already exists" in (proc.stderr or ""), why)
        check("handoff-inherit: the existing file at the new path keeps its bytes",
              read_bytes(handoff_file(c, new_id)) == mine, why)
    finally:
        c.cleanup()


def case_handoff_inherit_refuses_a_dangling_link():
    """A dangling link at the new path is refused, exit 1: the link stays, and the copy never
    lands at the link's target (a write through the link would create it)."""
    c = Case("inhdangle", extra_env={"LOCAL_TIME_NOW": INHERIT_NOW})
    try:
        old_id, new_id = "sess-dl-old", "sess-dl-new"
        target = os.path.join(c.root, "not-yet.md")
        put_bytes(handoff_file(c, old_id), OLD_BYTES)
        os.makedirs(os.path.dirname(handoff_file(c, new_id)), exist_ok=True)
        try:
            os.symlink(target, handoff_file(c, new_id))
        except (OSError, NotImplementedError) as e:
            print("SKIP: handoff-inherit dangling link: this platform cannot make a symlink (%s)" % e)
            return
        proc = inherit_cli(c, [old_id, new_id])
        why = "rc=%r stderr=%r" % (proc.returncode, (proc.stderr or "")[-200:])
        check("handoff-inherit: a dangling link at the new path is refused with exit 1",
              proc.returncode == 1, why)
        check("handoff-inherit: the dangling link is left as it is",
              os.path.islink(handoff_file(c, new_id)), why)
        check("handoff-inherit: nothing is written at the link's target",
              not os.path.lexists(target), why)
    finally:
        c.cleanup()


def case_handoff_inherit_refuses_a_missing_old_handoff():
    """A missing old handoff is refused, exit 1, naming the session; nothing is written."""
    c = Case("inhmissing", extra_env={"LOCAL_TIME_NOW": INHERIT_NOW})
    try:
        old_id, new_id = "sess-miss-old", "sess-miss-new"
        proc = inherit_cli(c, [old_id, new_id])
        why = "rc=%r stderr=%r" % (proc.returncode, (proc.stderr or "")[-200:])
        check("handoff-inherit: a missing old handoff is refused with exit 1",
              proc.returncode == 1, why)
        check("handoff-inherit: the refusal names the missing handoff's session on stderr",
              ("no handoff for session %s" % old_id) in (proc.stderr or ""), why)
        check("handoff-inherit: no file is written at the new path",
              not os.path.lexists(handoff_file(c, new_id)), why)
    finally:
        c.cleanup()


def case_handoff_inherit_refuses_a_bad_id():
    """A session id with a path part is refused, exit 1, and nothing lands outside handoffs/."""
    c = Case("inhbadid", extra_env={"LOCAL_TIME_NOW": INHERIT_NOW})
    try:
        old_id, bad_id = "sess-bad-old", "../escape"
        put_bytes(handoff_file(c, old_id), OLD_BYTES)
        proc = inherit_cli(c, [old_id, bad_id])
        why = "rc=%r stderr=%r" % (proc.returncode, (proc.stderr or "")[-200:])
        check("handoff-inherit: a bad session id is refused with exit 1", proc.returncode == 1, why)
        check("handoff-inherit: the refusal names the id rule on stderr",
              "letters, digits" in (proc.stderr or ""), why)
        check("handoff-inherit: nothing is written outside the handoffs folder",
              not os.path.lexists(os.path.join(c.cfg, "escape.md")), why)
    finally:
        c.cleanup()


def case_handoff_inherit_refuses_equal_ids():
    """The same id for the old and the new session is refused, exit 1: the file is the session's own."""
    c = Case("inhsame", extra_env={"LOCAL_TIME_NOW": INHERIT_NOW})
    try:
        same = "sess-same"
        put_bytes(handoff_file(c, same), OLD_BYTES)
        proc = inherit_cli(c, [same, same])
        why = "rc=%r stderr=%r" % (proc.returncode, (proc.stderr or "")[-200:])
        check("handoff-inherit: equal ids are refused with exit 1", proc.returncode == 1, why)
        check("handoff-inherit: the refusal says the ids are the same", "the same" in (proc.stderr or ""), why)
        check("handoff-inherit: the handoff keeps its bytes", read_bytes(handoff_file(c, same)) == OLD_BYTES, why)
    finally:
        c.cleanup()


def case_handoff_inherit_copy_drops_checked_dates():
    """The copy carries no old `Checked` stamp (decision precompact-handoff, item 19; review F1). The
    guard judges a Write against the file on disk as its `before` (hooks/guard_handoff.py). A copy that
    keeps the old stamps lets a rewrite that keeps the same dates pass with no read, where an empty
    before-file needs P2 and P3. Seam: precompact_handoff.stamp_changes, with the premises name read
    from the repo's own prompt file."""
    mod = under_test()
    names = mod._marker_names(os.path.join(REPO_ROOT, "hooks", "precompact_handoff_prompt.md"))
    name = mod.premises_section(names)
    baseline = [pid for pid, _tokens in mod.stamp_changes("", HANDOFF_WITH_PREMISES, name)]  # glossary-ok: calls the existing stamp_changes
    check("copy stamps: the scope is the stamped premises: the prompt's premises name is read, and an "
          "empty before-file needs exactly P2 and P3",
          bool(name) and baseline == ["P2", "P3"], "name=%r baseline=%r" % (name, baseline))
    if not (name and baseline == ["P2", "P3"]):
        return
    c = Case("inhstamp", extra_env={"LOCAL_TIME_NOW": INHERIT_NOW})
    try:
        old_id, new_id = "sess-stamp-old", "sess-stamp-new"
        put_bytes(handoff_file(c, old_id), HANDOFF_WITH_PREMISES.encode("utf-8"))
        proc = inherit_cli(c, [old_id, new_id])
        why = "rc=%r stderr=%r" % (proc.returncode, (proc.stderr or "")[-200:])
        check("copy stamps: handoff-inherit copies the stamped handoff with exit 0",
              proc.returncode == 0, why)
        copy = read_bytes(handoff_file(c, new_id)) or b""
        # The guard's `before` is the copy as it stands on disk. The rewrite keeps the old dates.
        got = [pid for pid, _tokens in mod.stamp_changes(copy.decode("utf-8", "replace"),  # glossary-ok: calls the existing stamp_changes
                                                         HANDOFF_WITH_PREMISES, name)]
        check("copy stamps: a rewrite of the copy that keeps its Checked dates needs the reads an "
              "empty before-file needs (P2, P3): the copy holds no old stamp",
              got == baseline,
              "rewrite needs %r, empty before-file needs %r: the copy carries the old stamps"
              % (got, baseline))
    finally:
        c.cleanup()


def case_nudge_points_at_step4():
    Case.nudge_path = lambda self: os.path.join(
        self.cfg, "state", "handoff", "%s.nudge.json" % self.session_id)
    c = Case("nudge4")
    try:
        p = nudge(c, 260000)
        check("nudge step 4: still blocks, naming the handoff and the prompt file",
              is_block(c, p), "out=%r" % p.stdout)
        try:
            reason = json.loads(p.stdout).get("reason", "")
        except Exception:
            reason = ""
        low = squash(reason)
        check("nudge step 4: the reason names step 4", "step 4" in low, "reason: %r" % reason)
        copied = [s for s in ("no home yet", "where things stand", "rulings with their homes",
                              "work in flight", "files and commands") if s in low]
        check("nudge step 4: the reason copies no part of the section list (step 4 is its "
              "one home)", not copied, "copied: %r" % copied)
    finally:
        c.cleanup()


KIND_ROW = re.compile(r"^\|\s*`([a-z]+)`\s*\|", re.M)


def case_premise_kinds_one_home():
    """The kinds the parser accepts are the kinds the record lists: one home, no copy.
    Parser seam: precompact_handoff.PREMISE_KINDS (any iterable of the kind names).
    Record: decisions/premise-format.md, one table row per kind, the kind in backticks in
    the first cell. Exactly one decision may carry that table."""
    homes = {}
    ddir = os.path.join(REPO_ROOT, "docs", "decisions")
    for name in sorted(os.listdir(ddir)):
        if name.endswith(".md"):
            with open(os.path.join(ddir, name), "r", encoding="utf-8") as f:
                kinds = KIND_ROW.findall(f.read())
            if "assumed" in kinds:
                homes[name] = set(kinds)
    check("kinds home: decisions/premise-format.md lists the kinds, and no other decision does",
          list(homes) == ["premise-format.md"], "decisions with a kinds table: %r" % list(homes))
    record = homes.get("premise-format.md", set())
    check("kinds home: the record lists at least ruling, measured, read, notes, assumed",
          PREMISE_KIND_NAMES <= record, "record kinds: %r" % sorted(record))
    code = None
    try:
        spec = importlib.util.spec_from_file_location("precompact_handoff_under_test", MODULE)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        code = set(getattr(mod, "PREMISE_KINDS"))
    except Exception as e:
        print("kinds home: no usable PREMISE_KINDS in the module: %r" % e)
    check("kinds home: the parser's PREMISE_KINDS exists and is not empty", bool(code),
          "got %r" % code)
    check("kinds home: PREMISE_KINDS equals the record's kinds", bool(code) and code == record,
          "code %r, record %r" % (sorted(code or []), sorted(record)))
    with open(os.path.join(HERE, "precompact_handoff_prompt.md"), "r", encoding="utf-8") as f:
        prompt = f.read()
    shown = {k for k in PREMISE_KIND_NAMES
             if re.search(r"\[[^\]\n]*\b%s\b[^\]\n]*\]" % k, prompt)}
    check("kinds home: the prompt shows each kind in brackets, so a session writes a kind the "
          "parser accepts", shown == PREMISE_KIND_NAMES, "shown: %r" % sorted(shown))


# The record's cheap check for a stale premise: the git commands backticked on its `Cheap check:` line, and the clause
# that says when the check is unknown.
CHEAP_CHECK_LINE = re.compile(r"^[^\n]*Cheap check:[^\n]*$", re.M)
BACKTICKED = re.compile(r"`([^`\n]+)`")
UNKNOWN_CLAUSE = re.compile(r"exits non-zero, or origin/main is missing, the check is unknown, never fresh\.")


def case_premise_cheap_check_reads_origin_main():
    """decision premise-format: a `read` or `measured` premise goes stale when its files change on origin/main or in this
    checkout. The record's cheap check is two git log commands, one ending at origin/main and one at HEAD, and the check
    is unknown when either exits non-zero or origin/main is missing. Outcome: each command, run as the record writes it
    with the cited commit and a path, prints the change it watches for: origin/main's change in the first, this
    checkout's own commit in the second. Control: a command prints nothing for a path it does not watch, and the
    origin/main command prints nothing for a change only this checkout made. With origin/main missing, the origin/main
    command exits non-zero."""
    with open(os.path.join(REPO_ROOT, "docs", "decisions", "premise-format.md"), "r", encoding="utf-8") as f:
        found = CHEAP_CHECK_LINE.search(f.read())
    line = " ".join(found.group(0).split()) if found else ""
    check("premise cheap check unknown: the record says a non-zero exit or a missing origin/main makes the check "
          "unknown, never fresh", UNKNOWN_CLAUSE.search(line) is not None, "record line: %r" % line)
    tail = line[line.index("Cheap check:"):] if found else ""
    commands = [shlex.split(c) for c in BACKTICKED.findall(tail)]
    by_end = {}
    for argv in commands:
        for part in argv:
            if ".." in part:
                by_end[part.split("..", 1)[1]] = argv
    wired = (len(commands) == 2 and all(argv[:2] == ["git", "log"] for argv in commands)
             and set(by_end) == {"origin/main", "HEAD"})
    check("premise cheap check: the record writes two git log commands, one ending at origin/main and one at HEAD",
          wired, "the record's cheap check commands: %r" % [" ".join(argv) for argv in commands])
    if not wired:
        return
    origin_cmd, head_cmd = by_end["origin/main"], by_end["HEAD"]
    root = tempfile.mkdtemp(prefix="premise-stale-", dir=RUN_FOLDER)
    origin = os.path.join(root, "origin.git")
    work = os.path.join(root, "work")
    other = os.path.join(root, "other")
    _git(root, "init", "-q", "--bare", "-b", "main", "origin.git")
    make_repo(work)
    _git(work, "branch", "-M", "main")
    _git(work, "remote", "add", "origin", origin)
    put(os.path.join(work, "f.txt"), "one\n")
    put(os.path.join(work, "g.txt"), "never changes\n")
    _git(work, "add", "-A")
    _git(work, "commit", "-q", "-m", "two files")
    _git(work, "push", "-q", "origin", "main")
    cited = _git(work, "rev-parse", "HEAD").stdout.strip()
    _git(root, "clone", "-q", origin, other)
    _git(other, "config", "user.email", "t@example.com")
    _git(other, "config", "user.name", "t")
    put(os.path.join(other, "f.txt"), "two\n")
    _git(other, "commit", "-q", "-am", "f changes at origin")
    _git(other, "push", "-q", "origin", "HEAD:main")
    _git(work, "fetch", "-q", "origin")
    moved = _git(work, "rev-parse", "origin/main").stdout.strip()
    head = _git(work, "rev-parse", "HEAD").stdout.strip()
    check("premise cheap check scope: the checkout's HEAD is the cited commit and origin/main moved past it",
          head == cited and moved != cited, "HEAD %s, cited %s, origin/main %s" % (head[:7], cited[:7], moved[:7]))

    def run_cheap(argv_template, path):
        """The record's command with its <commit> and <path> filled in, run in the checkout: the completed process."""
        argv = [part.replace("<commit>", cited).replace("<path>", path) for part in argv_template]
        return subprocess.run(argv, cwd=work, capture_output=True, text=True, timeout=60)

    changed = run_cheap(origin_cmd, "f.txt")
    check("premise cheap check: run as the record writes it, the origin/main command prints the change that "
          "origin/main made after the cited commit", changed.returncode == 0 and changed.stdout.strip() != "",
          "it printed %r for f.txt, which origin/main changed" % changed.stdout.strip())
    unchanged = run_cheap(origin_cmd, "g.txt")
    check("premise cheap check control: the origin/main command prints nothing for g.txt, which never changed",
          unchanged.returncode == 0 and unchanged.stdout.strip() == "",
          "it printed %r for g.txt" % unchanged.stdout.strip())

    put(os.path.join(work, "h.txt"), "local\n")
    _git(work, "add", "-A")
    _git(work, "commit", "-q", "-m", "h changes in this checkout only")
    local_head = _git(work, "rev-parse", "HEAD").stdout.strip()
    still_moved = _git(work, "rev-parse", "origin/main").stdout.strip()
    check("premise cheap check scope: this checkout's own commit moved HEAD past the cited commit, and origin/main "
          "did not move", local_head != cited and still_moved == moved,
          "HEAD %s, origin/main %s, moved %s" % (local_head[:7], still_moved[:7], moved[:7]))
    at_origin = run_cheap(origin_cmd, "h.txt")
    check("premise cheap check control: the origin/main command prints nothing for h.txt, which only this checkout "
          "changed", at_origin.returncode == 0 and at_origin.stdout.strip() == "",
          "it printed %r for h.txt" % at_origin.stdout.strip())
    own = run_cheap(head_cmd, "h.txt")
    check("premise cheap check: run as the record writes it, the HEAD command prints the change this checkout made "
          "after the cited commit", own.returncode == 0 and own.stdout.strip() != "",
          "it printed %r for h.txt, which this checkout changed" % own.stdout.strip())

    _git(work, "update-ref", "-d", "refs/remotes/origin/main")
    gone = subprocess.run(["git", "-C", work, "rev-parse", "--verify", "-q", "refs/remotes/origin/main"],
                          capture_output=True, text=True, timeout=60)
    check("premise cheap check unknown scope: origin/main is missing from the checkout", gone.returncode != 0,
          "rev-parse still resolves it to %r" % gone.stdout.strip())
    missing = run_cheap(origin_cmd, "f.txt")
    check("premise cheap check unknown: with origin/main missing, the origin/main command exits non-zero, so the "
          "check is unknown and never reads as clean", missing.returncode != 0,
          "it exited %d and printed %r for f.txt" % (missing.returncode, missing.stdout.strip()))


# Runs `--reorient` in a child where precompact_handoff.PREMISE_KINDS is replaced by argv[2]
# before main() runs, so a test can change the constant without touching the file.
PATCHED_REORIENT = (
    "import importlib.util, json, os, sys\n"
    "sys.path.insert(0, os.path.dirname(sys.argv[1]))\n"
    "spec = importlib.util.spec_from_file_location('precompact_handoff_patched', sys.argv[1])\n"
    "mod = importlib.util.module_from_spec(spec)\n"
    "spec.loader.exec_module(mod)\n"
    "if len(sys.argv) > 2:\n"
    "    mod.PREMISE_KINDS = tuple(json.loads(sys.argv[2]))\n"
    "sys.argv = [sys.argv[1], '--reorient']\n"
    "sys.exit(mod.main())\n")


def premises_listed(c, kinds_of_lines, patched_kinds=None):
    """Write a handoff with one premise per entry of kinds_of_lines (P1, P2, ...; None writes
    no [kind] at all), run the compaction reorient, and return (ids it lists, the process).
    patched_kinds replaces PREMISE_KINDS in the child; None leaves the module's own."""
    text = "## Working premises\n" + "".join(
        "- P%d%s A statement. Source: none. Checked never.\n"
        % (i, "" if k is None else " [%s]" % k) for i, k in enumerate(kinds_of_lines, 1))
    put(c.handoff_path(), text)
    args = [sys.executable, "-c", PATCHED_REORIENT, MODULE]
    if patched_kinds is not None:
        args.append(json.dumps(list(patched_kinds)))
    payload = {"session_id": c.session_id, "hook_event_name": "SessionStart",
               "source": "compact", "cwd": c.repo}
    proc = subprocess.run(args, input=json.dumps(payload), capture_output=True, text=True,
                          env=c.env(), cwd=c.repo)
    return ids_in(proc.stdout), proc


def case_premise_strength_comes_from_kinds():
    """The parser's strong/weak split comes from PREMISE_KINDS, not from a kind named in code.
    Seam (the record says the kinds run strongest first): at reorient time the first entry of
    precompact_handoff.PREMISE_KINDS is the one kind a compaction reorient leaves out of its
    list; every other entry, and every kind outside the constant, is listed. The constant is
    read at call time, so a test can replace it."""
    mod_kinds = None
    try:
        spec = importlib.util.spec_from_file_location("precompact_handoff_kinds", MODULE)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod_kinds = tuple(mod.PREMISE_KINDS)
    except Exception as e:
        print("strength: no usable PREMISE_KINDS in the module: %r" % e)
    check("strength: PREMISE_KINDS lists the strongest kind first, `ruling`, as the record does",
          bool(mod_kinds) and mod_kinds[0] == "ruling", "got %r" % (mod_kinds,))
    if not mod_kinds:
        return
    c = Case("strength")
    try:
        # Every kind in the constant is classified, and a kind outside it is weak: a kind the
        # record does not list, an empty [], and no brackets at all.
        outside = ["final", "", None]
        probe = list(mod_kinds) + outside
        listed, proc = premises_listed(c, probe)
        want = {"P%d" % i for i in range(2, len(probe) + 1)}
        check("strength: the first kind of PREMISE_KINDS is the only one left out; the rest of "
              "the constant, an unknown kind, an empty [] and no kind are all listed",
              listed == want, "listed %r, want %r, stderr %r"
              % (sorted(listed), sorted(want), proc.stderr[-200:]))
        # Rename the strongest kind in the constant: the new name is now left out, and the old
        # name, now outside the constant, is listed. A literal "ruling" in the parser fails this.
        renamed = ("decree",) + mod_kinds[1:]
        listed, proc = premises_listed(c, ["decree", "ruling", mod_kinds[1]], renamed)
        check("strength: with PREMISE_KINDS = decree first, a [decree] premise is left out and "
              "a [ruling] premise is listed (the strong kind is read from the constant, not "
              "named in the parser)",
              listed == {"P2", "P3"}, "listed %r, want ['P2', 'P3'], stderr %r"
              % (sorted(listed), proc.stderr[-200:]))
    finally:
        c.cleanup()


# --------------------------------------------------------------------------- summary fraction
# summary_fraction(limit) reads Claude Code's cached flags from <config dir>/.claude.json, or from
# ~/.claude.json when CLAUDE_CONFIG_DIR is unset (key cachedGrowthBookFeatures). Order: the
# tengu_amber_moleskin table (the entry for str(limit), else "default"; "sdk" when the entrypoint
# starts with "sdk", else "repl"; any out-of-range or non-dict entry makes the table malformed),
# then the scalar tengu_amber_rokovoko, then 0.2. Case.set_flags writes the file.


def fraction_flags(f):
    """A flag table that gives every window and entrypoint the same fraction f."""
    return {"tengu_amber_moleskin": {"default": {"repl": f, "sdk": f}}}


class Env(object):
    """Set os.environ names for one block, then put each back. None unsets a name."""

    def __init__(self, **values):
        self.values = values
        self.saved = {}

    def __enter__(self):
        for name, value in self.values.items():
            self.saved[name] = os.environ.get(name)
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = str(value)
        return self

    def __exit__(self, *exc):
        for name, old in self.saved.items():
            if old is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = old
        return False


def call_under_test(name, *args, **kwargs):
    """(value, None), or (None, "Type: message") when the module's function raises or is missing.
    A missing name fails its checks and never stops the rest of the run."""
    try:
        return getattr(under_test(), name)(*args, **kwargs), None
    except Exception as e:
        return None, "%s: %s" % (type(e).__name__, e)


def expect_value(name, got, err, want):
    check(name, err is None and got == want, err or "got %r, want %r" % (got, want))


def fraction_at(c, limit, entrypoint=None):
    """summary_fraction(limit) with the case's config dir, as (value, error)."""
    with Env(CLAUDE_CONFIG_DIR=c.cfg, CLAUDE_CODE_ENTRYPOINT=entrypoint):
        return call_under_test("summary_fraction", limit)


def case_summary_fraction_table():
    c = Case("sftab")
    try:
        c.set_flags(fraction_flags(0.15))
        got, err = fraction_at(c, 500000)
        expect_value("summary: table default 0.15 applies to 500k", got, err, 0.15)
        got, err = fraction_at(c, 200000)
        expect_value("summary: table default 0.15 applies to 200k", got, err, 0.15)
    finally:
        c.cleanup()


def case_summary_fraction_exact_key_beats_default():
    c = Case("sfkey")
    try:
        c.set_flags({"tengu_amber_moleskin": {
            "500000": {"repl": 0.08, "sdk": 0.08}, "default": {"repl": 0.15, "sdk": 0.15}}})
        got, err = fraction_at(c, 500000)
        expect_value("summary: exact key \"500000\" (0.08) beats default (0.15)", got, err, 0.08)
        got, err = fraction_at(c, 200000)
        expect_value("summary: 200k has no key, so default 0.15 applies", got, err, 0.15)
    finally:
        c.cleanup()


def case_summary_fraction_sdk_or_repl():
    c = Case("sfsdk")
    try:
        c.set_flags({"tengu_amber_moleskin": {"default": {"repl": 0.15, "sdk": 0.05}}})
        for tag, entry, want in (("unset", None, 0.15), ("cli", "cli", 0.15),
                                 ("remote", "remote", 0.15), ("sdk-ts", "sdk-ts", 0.05)):
            got, err = fraction_at(c, 500000, entrypoint=entry)
            expect_value("summary: entrypoint %s picks %s" % (tag, want), got, err, want)
    finally:
        c.cleanup()


def case_summary_fraction_falls_to_scalar():
    """A malformed table, or one with no entry for this window, falls to the scalar 0.1."""
    c = Case("sfbad")
    try:
        rows = (
            ("the table has an out-of-range fraction (1.2)",
             {"tengu_amber_moleskin": {"default": {"repl": 1.2, "sdk": 0.15}},
              "tengu_amber_rokovoko": 0.1}),
            ("the table has a non-dict entry",
             {"tengu_amber_moleskin": {"500000": 0.08,
                                       "default": {"repl": 0.15, "sdk": 0.15}},
              "tengu_amber_rokovoko": 0.1}),
            ("an entry under another window is out of range (the whole table is malformed)",
             {"tengu_amber_moleskin": {"200000": {"repl": -0.1, "sdk": 0.1},
                                       "default": {"repl": 0.15, "sdk": 0.15}},
              "tengu_amber_rokovoko": 0.1}),
            ("the table has no entry for 500k and no default",
             {"tengu_amber_moleskin": {"200000": {"repl": 0.08, "sdk": 0.08}},
              "tengu_amber_rokovoko": 0.1}),
        )
        for tag, features in rows:
            c.set_flags(features)
            got, err = fraction_at(c, 500000)
            expect_value("summary: %s, so the scalar 0.1 applies" % tag, got, err, 0.1)
    finally:
        c.cleanup()


def case_summary_fraction_defaults():
    """The scalar must be in 0 <= f < 1; anything else, a missing file or a bad file gives 0.2."""
    c = Case("sfdef")
    try:
        rows = (
            ("scalar 0.0 is in range", {"tengu_amber_rokovoko": 0.0}, 0.0),
            ("scalar 1.5 is out of range", {"tengu_amber_rokovoko": 1.5}, 0.2),
            ("scalar 1.0 is out of range", {"tengu_amber_rokovoko": 1.0}, 0.2),
            ("no flag named", {"other_flag": 1}, 0.2),
        )
        for tag, features, want in rows:
            c.set_flags(features)
            got, err = fraction_at(c, 500000)
            expect_value("summary: %s" % tag, got, err, want)
        put(os.path.join(c.cfg, ".claude.json"), "{not json")
        got, err = fraction_at(c, 500000)
        expect_value("summary: an unreadable file gives 0.2", got, err, 0.2)
        os.remove(os.path.join(c.cfg, ".claude.json"))
        got, err = fraction_at(c, 500000)
        expect_value("summary: a missing file gives 0.2", got, err, 0.2)
    finally:
        c.cleanup()


def case_summary_fraction_reads_config_dir_file():
    c = Case("sfloc")
    try:
        home = os.path.join(c.root, "home")
        put(os.path.join(home, ".claude.json"),
            json.dumps({"cachedGrowthBookFeatures": {"tengu_amber_rokovoko": 0.07}}))
        c.set_flags({"tengu_amber_rokovoko": 0.09})
        with Env(CLAUDE_CONFIG_DIR=c.cfg, HOME=home, USERPROFILE=home):
            got, err = call_under_test("summary_fraction", 500000)
        expect_value("summary: CLAUDE_CONFIG_DIR's .claude.json is read, not the home one",
                     got, err, 0.09)
        with Env(CLAUDE_CONFIG_DIR=None, HOME=home, USERPROFILE=home):
            got, err = call_under_test("summary_fraction", 500000)
        expect_value("summary: with no CLAUDE_CONFIG_DIR, ~/.claude.json is read",
                     got, err, 0.07)
    finally:
        c.cleanup()


# --------------------------------------------------------------------------- compact threshold
# compact_threshold(500k) with the flag fraction: 0.2 gives 384,000, 0.08 gives 441,600.
# F1: CLAUDE_AUTOCOMPACT_PCT_OVERRIDE = p applies to every window, remote or not, so the second
# term is min(floor(E * p / 100), E - 13k), where E = limit - 20k, for 0 < p <= 100.


def threshold_at(c, limit, remote=None, pct=None):
    """compact_threshold(limit) with the case's config dir and remote knobs, as (value, error)."""
    with Env(CLAUDE_CONFIG_DIR=c.cfg, CLAUDE_CODE_ENTRYPOINT=None,
             CLAUDE_CODE_REMOTE=remote, CLAUDE_AUTOCOMPACT_PCT_OVERRIDE=pct):
        return call_under_test("compact_threshold", limit)


def case_compact_threshold_reads_flag_and_remote():
    c = Case("cthf")
    try:
        for f, want in ((0.2, 384000), (0.08, 441600), (0.15, 408000), (0.0, 467000)):
            c.set_flags(fraction_flags(f))
            got, err = threshold_at(c, 500000)
            expect_value("threshold: 500k with fraction %s is %d" % (f, want), got, err, want)

        c.set_flags(fraction_flags(0.2))
        got, err = threshold_at(c, 200000, remote="1", pct="80")
        expect_value("threshold: 200k remote pct 80, fraction 0.2 is 144,000", got, err, 144000)
        # F1: the percent override has no remote gate and no 200k gate, so PCT 80 applies at 500k.
        c.set_flags(fraction_flags(0.08))
        got, err = threshold_at(c, 500000, pct="80")
        expect_value("threshold: 500k PCT 80, fraction 0.08 is 384,000 (no remote gate)",
                     got, err, 384000)

        c.set_flags(fraction_flags(0.01))
        got, err = threshold_at(c, 200000)
        expect_value("threshold: 200k no remote pct 80, fraction 0.01 is 167,000", got, err, 167000)
        # F1: PCT 80 without CLAUDE_CODE_REMOTE is applied, so 200k is 144,000, not 167,000.
        got, err = threshold_at(c, 200000, pct="80")
        expect_value("threshold: 200k pct 80 without CLAUDE_CODE_REMOTE is applied",
                     got, err, 144000)
        got, err = threshold_at(c, 200000, remote="1", pct="80")
        expect_value("threshold: 200k remote pct 80, fraction 0.01 is 144,000 (override lower)",
                     got, err, 144000)
        for pct in ("0", "-5", "abc"):
            got, err = threshold_at(c, 200000, remote="1", pct=pct)
            expect_value("threshold: 200k remote, pct %s is not 0 < p <= 100, so ignored" % pct,
                         got, err, 167000)
    finally:
        c.cleanup()


def case_compact_threshold_pct_override_every_window():
    """F1: the percent override applies in every session and window, with no remote gate. An
    unset, unparsable or out-of-range value (0, 150, abc) is ignored."""
    c = Case("cthpct")
    try:
        c.set_flags(fraction_flags(0.2))
        got, err = threshold_at(c, 500000, pct="50")
        expect_value("threshold: PCT 50, no remote, 500k, fraction 0.2 is 240,000",
                     got, err, 240000)
        c.set_flags(fraction_flags(0.08))
        got, err = threshold_at(c, 500000)
        expect_value("threshold: PCT unset, 500k, fraction 0.08 is 441,600", got, err, 441600)
        for pct in ("abc", "0", "150"):
            got, err = threshold_at(c, 500000, pct=pct)
            expect_value("threshold: 500k, PCT %s is not 0 < p <= 100, so ignored" % pct,
                         got, err, 441600)
        # P (round-2 finding): the value parses like JS parseFloat, so the leading 80 counts.
        got, err = threshold_at(c, 500000, pct="80%")
        expect_value("threshold: 500k, PCT '80%' parses as 80, so 384,000", got, err, 384000)
    finally:
        c.cleanup()


# --------------------------------------------------------------------------- nudge with the flag
# The nudge reads the same threshold. Flag fraction 0.08 on 500k, overhead 30k: threshold
# 441,600, room 411,600, top at messages 361,600 = total 391,600.


def case_nudge_reads_summary_flag():
    c = Case("nflag")
    try:
        c.set_flags(fraction_flags(0.08))
        first = usage_line(30000)
        p = nudge(c, 0, overhead=None, lines=[first, usage_line(230000)])
        check("flag nudge: total 230k (200k messages) blocks at the first checkpoint",
              is_block(c, p) and stored_bucket(c) == 0,
              "out=%r bucket=%r" % (p.stdout, stored_bucket(c)))
        p = nudge(c, 0, overhead=None, lines=[first, usage_line(340000)])
        check("flag nudge: total 340k is silent (the 0.2 top of 334k no longer applies)",
              p.returncode == 0 and not p.stdout.strip() and stored_bucket(c) == 0,
              "out=%r bucket=%r" % (p.stdout, stored_bucket(c)))
        p = nudge(c, 0, overhead=None, lines=[first, usage_line(391599)])
        check("flag nudge: total 391,599 is silent (one under the top, 391,600)",
              p.returncode == 0 and not p.stdout.strip() and stored_bucket(c) == 0,
              "out=%r bucket=%r" % (p.stdout, stored_bucket(c)))
        p = nudge(c, 0, overhead=None, lines=[first, usage_line(392000)])
        check("flag nudge: total 392,000 blocks at the top bucket",
              is_block(c, p) and stored_bucket(c) == 1,
              "out=%r bucket=%r" % (p.stdout, stored_bucket(c)))
        p = nudge(c, 0, overhead=None, lines=[first, usage_line(455000)])
        check("flag nudge: 455k after the top is silent", p.returncode == 0
              and not p.stdout.strip() and stored_bucket(c) == 1,
              "out=%r bucket=%r" % (p.stdout, stored_bucket(c)))
    finally:
        c.cleanup()


# --------------------------------------------------------------------------- digest since handoff
# PreCompact's digest runs from the last handoff rewrite (the handoff file's mtime, in epoch
# seconds) when that file exists, capped at DIGEST_SINCE_CAP characters. A "## Refused acts"
# section then lists the refused tool results after that point. Without a handoff, the digest is
# the last DIGEST_CAP (60,000) characters, as before.

SINCE_ISO = "2026-10-03T10:00:00Z"  # the handoff's mtime in these cases
BEFORE_ISO = "2026-10-03T09:00:00Z"
AFTER_ISO = "2026-10-03T11:00:00Z"


def epoch(iso):
    """Epoch seconds of a UTC time written like 2026-10-03T10:00:00Z."""
    when = datetime.datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ")
    return when.replace(tzinfo=datetime.timezone.utc).timestamp()


def text_entry(text, ts):
    return transcript_line("user", [{"type": "text", "text": text}], timestamp=ts)


def tool_result(content, ts, is_error=True, tool_use_id="tu-1"):
    """A user entry holding one tool_result. is_error None leaves the key out."""
    block = {"type": "tool_result", "tool_use_id": tool_use_id, "content": content}
    if is_error is not None:
        block["is_error"] = is_error
    return transcript_line("user", [block], timestamp=ts)


def filler(marker, n):
    """A string of exactly n characters that starts with marker."""
    return (marker + " " + "x" * n)[:n]


def digest_at(c, lines, since=None):
    """build_digest over these transcript lines, as (digest, error)."""
    tp = os.path.join(c.root, "digest-transcript.jsonl")
    write_transcript(tp, lines)
    if since is None:
        return call_under_test("build_digest", tp)
    return call_under_test("build_digest", tp, since=since)


def refused_lines(digest):
    """The lines under "## Refused acts", blank lines dropped. [] when there is no such section."""
    if digest is None or "## Refused acts" not in digest:
        return []
    return [ln for ln in digest.split("## Refused acts", 1)[1].splitlines() if ln.strip()]


def case_digest_since_keeps_text_after_handoff():
    c = Case("dgsince")
    try:
        since = epoch(SINCE_ISO)
        lines = [text_entry("BEFOREMARK earlier work", BEFORE_ISO),
                 text_entry("AFTERMARK later work", AFTER_ISO)]
        d, err = digest_at(c, lines, since)
        check("digest since: text before the handoff is dropped",
              d is not None and "BEFOREMARK" not in d, err or "digest: %r" % (d,))
        check("digest since: text after the handoff is kept",
              d is not None and "AFTERMARK" in d, err or "digest: %r" % (d,))

        # 90,000 characters after the handoff: past the 60,000 cap, so all of it stays.
        lines = [text_entry(filler("FIRSTNEW", 30000), AFTER_ISO),
                 text_entry(filler("MIDNEW", 30000), AFTER_ISO),
                 text_entry(filler("LASTNEW", 30000), AFTER_ISO)]
        d, err = digest_at(c, lines, since)
        check("digest since: 90k after the handoff is kept whole, past the 60k cap",
              d is not None and all(m in d for m in ("FIRSTNEW", "MIDNEW", "LASTNEW"))
              and len(d) >= 90000, err or "len=%r" % (len(d) if d is not None else None))
        d, err = digest_at(c, lines)
        check("digest without a handoff: only the last 60,000 characters",
              d is not None and len(d) <= 60000 and "FIRSTNEW" not in d and "LASTNEW" in d,
              err or "len=%r" % (len(d) if d is not None else None))

        # 250,000 characters after the handoff: the 200,000 cap keeps the newest.
        lines = [text_entry(filler("OLDEST200", 50000), AFTER_ISO)]
        lines += [text_entry(filler("MID%d" % i, 50000), AFTER_ISO) for i in range(3)]
        lines += [text_entry(filler("NEWEST200", 50000), AFTER_ISO)]
        d, err = digest_at(c, lines, since)
        check("digest since: capped at 200,000 characters, the newest kept",
              d is not None and len(d) <= 200000 and "NEWEST200" in d and "OLDEST200" not in d,
              err or "len=%r" % (len(d) if d is not None else None))
        try:
            cap = under_test().DIGEST_SINCE_CAP
        except Exception as e:
            cap = "%s: %s" % (type(e).__name__, e)
        check("digest since: DIGEST_SINCE_CAP is 200000", cap == 200000, "got %r" % (cap,))

        # Millisecond timestamps, as Claude Code writes them, compare as times.
        lines = [text_entry("EARLYMILLI before the handoff", "2026-10-03T09:59:59.900Z"),
                 text_entry("LATEMILLI after the handoff", "2026-10-03T10:00:00.500Z")]
        d, err = digest_at(c, lines, since)
        check("digest since: millisecond timestamps compare as times",
              d is not None and "LATEMILLI" in d and "EARLYMILLI" not in d,
              err or "digest: %r" % (d,))
    finally:
        c.cleanup()


def case_digest_lists_refused_acts_after_handoff():
    c = Case("dgref")
    try:
        since = epoch(SINCE_ISO)
        lines = [tool_result("PreToolUse:Bash hook error: [guard] denied: REFUSEDMARK1 blocked "
                             "by the merge guard", AFTER_ISO),
                 tool_result([{"type": "text", "text": "Refused: REFUSEDMARK2 push to main"}],
                             AFTER_ISO),
                 tool_result("REFUSEDSTALE, before the handoff: denied", BEFORE_ISO)]
        d, err = digest_at(c, lines, since)
        listed = refused_lines(d)
        check("refused: a PreToolUse hook error after the handoff is listed",
              any("REFUSEDMARK1" in ln for ln in listed), err or "section: %r" % (listed,))
        check("refused: a list-form tool_result with 'Refused' is listed",
              any("REFUSEDMARK2" in ln for ln in listed), err or "section: %r" % (listed,))
        check("refused: a refusal before the handoff is not listed",
              d is not None and "REFUSEDSTALE" not in d, err or "digest: %r" % (d,))
        check("refused: the newest refusal is listed last",
              bool(listed) and "REFUSEDMARK2" in listed[-1], "section: %r" % (listed,))

        d, err = digest_at(c, lines[:1])
        check("refused: with no handoff, a refusal in the transcript is still listed",
              any("REFUSEDMARK1" in ln for ln in refused_lines(d)), err or "digest: %r" % (d,))
    finally:
        c.cleanup()


def case_digest_plain_errors_are_not_refusals():
    c = Case("dgplain")
    try:
        since = epoch(SINCE_ISO)
        lines = [tool_result("Exit code 1\nPLAINERRMARK tests failed", AFTER_ISO),
                 tool_result("permission denied: PLAINDENIEDMARK", AFTER_ISO, is_error=None),
                 text_entry("some text after the handoff", AFTER_ISO)]
        d, err = digest_at(c, lines, since)
        check("refused: a plain is_error 'Exit code 1' is not listed, and no section is written",
              d is not None and "## Refused acts" not in d, err or "digest: %r" % (d,))
    finally:
        c.cleanup()


# F5, R: only the listed refusal shapes make a failed tool result a refusal; the rest are not.
# R (round-2 finding): the four rows after the first three are refusal shapes too.
REFUSAL_ROWS = (
    ("PreToolUse:Bash hook error: [guard] blocked", True),
    ("The user doesn't want to proceed with this tool use. The tool use was rejected", True),
    ("Permission to use Bash has been denied", True),
    ("Permission to use Read with .env has been denied.", True),
    ("Permission for this action has been denied. Reason: x", True),
    ("The tool call was denied by the Claude Code auto mode classifier.", True),
    ("This agent is isolated in the worktree X, but the command runs elsewhere. "
     "Refusing to run it", True),
    ("Permission to read .env has been denied.", True),
    ("Permission to edit ~/.claude/settings.json has been denied.", True),
    ("Permission for this tool use was denied: it requires interactive approval", True),
    ("Permission for this command was denied by a built-in Claude Code safety check", True),
    ("Permission to read /home/user/My Docs/x.txt has been denied.", True),
    ("Error: connect ECONNREFUSED 127.0.0.1", False),
    ("bash: /x: Permission denied", False),
    ("Nobody refused it", False),
    ("Exit code 1", False),
)


def case_digest_refusal_shapes():
    """F5: each row's text, alone in its own transcript, is the one listed line when the row says
    so, and no refused-acts section at all when it does not."""
    c = Case("dgshape")
    try:
        since = epoch(SINCE_ISO)
        for text, want in REFUSAL_ROWS:
            d, err = digest_at(c, [tool_result(text, AFTER_ISO)], since)
            listed = refused_lines(d)
            ok = listed == [text] if want else "## Refused acts" not in (d or "")
            check("refused shape: %r is %s" % (text, "listed" if want else "not listed"),
                  ok, err or "section: %r" % (listed,))
    finally:
        c.cleanup()


def case_digest_refused_line_limits():
    c = Case("dgline")
    try:
        since = epoch(SINCE_ISO)
        long_first = "denied: REFUSEDLONG " + "y" * 300
        d, err = digest_at(c, [tool_result(long_first + "\nSECONDLINEMARK", AFTER_ISO)], since)
        longs = [ln for ln in refused_lines(d) if "REFUSEDLONG" in ln]
        check("refused: only the first line of a refusal is listed",
              d is not None and "SECONDLINEMARK" not in d and len(longs) == 1,
              err or "section: %r" % (refused_lines(d),))
        check("refused: the listed line is at most 200 characters",
              len(longs) == 1 and len(longs[0]) <= 200,
              "lengths: %r" % ([len(ln) for ln in longs],))

        many = [tool_result("denied: REFUSEDNUM%02d" % i, AFTER_ISO) for i in range(60)]
        d, err = digest_at(c, many, since)
        listed = refused_lines(d)
        check("refused: at most 50 lines are listed", 0 < len(listed) <= 50,
              err or "listed %d" % len(listed))
        check("refused: the newest refusal is kept, last", bool(listed)
              and "REFUSEDNUM59" in listed[-1], err or "last: %r" % (listed[-1:],))
    finally:
        c.cleanup()


def case_precompact_digest_starts_at_handoff():
    """PreCompact passes the handoff's mtime as `since`: text before it drops, after it stays."""
    c = Case("pcsince")
    try:
        put(c.handoff_path(), "# handoff\n")
        mtime = epoch(SINCE_ISO)
        os.utime(c.handoff_path(), (mtime, mtime))
        tpath = os.path.join(c.root, "transcript.jsonl")
        write_transcript(tpath, [
            text_entry("OLDPCMARK earlier work", BEFORE_ISO),
            text_entry("NEWPCMARK later work", AFTER_ISO),
            tool_result("PreToolUse:Bash hook error: [guard] denied: PCREFUSEDMARK force push",
                        AFTER_ISO),
        ])
        proc = c.run_precompact(tpath)
        digest = c.read_digest()
        check("pre-handoff: PreCompact exits 0", proc.returncode == 0,
              "returncode=%r stderr=%r" % (proc.returncode, proc.stderr[-300:]))
        check("pre-handoff: the digest keeps text after the handoff mtime",
              digest is not None and "NEWPCMARK" in digest, "digest: %r" % (digest,))
        check("pre-handoff: the digest drops text before the handoff mtime",
              digest is not None and "OLDPCMARK" not in digest, "digest: %r" % (digest,))
        check("pre-handoff: the digest lists the refused act",
              any("PCREFUSEDMARK" in ln for ln in refused_lines(digest)),
              "section: %r" % (refused_lines(digest),))
    finally:
        c.cleanup()


def case_precompact_digest_without_handoff():
    c = Case("pcnone")
    try:
        tpath = os.path.join(c.root, "transcript.jsonl")
        write_transcript(tpath, [text_entry("OLDPCMARK earlier work", BEFORE_ISO),
                                 text_entry("NEWPCMARK later work", AFTER_ISO)])
        proc = c.run_precompact(tpath)
        digest = c.read_digest()
        check("no handoff: PreCompact exits 0", proc.returncode == 0,
              "returncode=%r" % proc.returncode)
        check("no handoff: the digest keeps the earlier text too",
              digest is not None and "OLDPCMARK" in digest and "NEWPCMARK" in digest,
              "digest: %r" % (digest,))
    finally:
        c.cleanup()


# --------------------------------------------------------------------------- handoff sections
# A handoff holds six sections. Step 4 of the prompt names them once, in a marker line, and the code
# reads that marker at run time; no code copies the list. The Stop cases below build handoffs from
# these bodies, so a case states only what it removes.
SECTION_NAMES = ("Goal", "Working premises", "Where things stand", "Work in flight", "Next steps",
                 "Files and commands")
SECTION_BODIES = {
    "Goal": "Ship the handoff section check (owner message, 2026-11-08).\n",
    "Working premises": "- P1 [ruling] Six sections are required. Source: owner, 2026-11-08. Checked 2026-11-08.\n",
    "Where things stand": "Branch hsk-tests at 2ac382cc6. No pull request.\n",
    "Work in flight": "Nothing in flight.\n",
    "Next steps": "The builder adds the check.\n",
    "Files and commands": "hooks/guard.py and hooks/precompact_handoff.py.\n",
}
MARKER_LINE = re.compile(r"<!--\s*handoff-sections:\s*(.*?)\s*-->")
MTIME_1 = 1800000000   # fixed handoff mtimes: a case sets them, and never waits for the clock
MTIME_2 = MTIME_1 + 3600


def handoff_text(omit=()):
    """A handoff holding every section but those in `omit`, each under its own `## ` heading."""
    parts = ["# Handoff\n\n"]
    for name in SECTION_NAMES:
        if name not in omit:
            parts.append("## %s\n%s\n" % (name, SECTION_BODIES[name]))
    return "".join(parts)


def names_in(text):
    """The section names a text holds, in any case, as whole phrases."""
    return {n for n in SECTION_NAMES if re.search(r"\b%s\b" % re.escape(n), text or "", re.I)}


def prompt_source():
    with open(os.path.join(HERE, "precompact_handoff_prompt.md"), "r", encoding="utf-8") as f:
        return f.read()


def install_prompt(c, text):
    """The installed prompt, which the code reads: the config folder's copy, not the repo's."""
    put(c.prompt_path(), text)


def block_reason(proc):
    """The reason of the block a Stop run printed; None when it printed no block."""
    try:
        obj = json.loads(proc.stdout or "")
    except ValueError:
        return None
    if not isinstance(obj, dict) or obj.get("decision") != "block":
        return None
    return obj.get("reason", "")


def nudge_at(c, text, mtime, active=False):
    """Write the handoff as `text` leaves it, set its mtime, then run one Stop. The messages sit below
    the first checkpoint, so only the section check can block."""
    put(c.handoff_path(), text)
    os.utime(c.handoff_path(), (mtime, mtime))
    return nudge(c, NUDGE_OVERHEAD, active=active, lines=[])


def case_prompt_marker_names_the_sections():
    text = prompt_source()
    found = MARKER_LINE.findall(text)
    step4 = step_body(text, 4) or ""
    check("sections marker: the prompt holds one handoff-sections marker, in step 4",
          len(found) == 1 and MARKER_LINE.search(step4) is not None,
          "markers: %d, in step 4: %s" % (len(found), MARKER_LINE.search(step4) is not None))
    names = [n.strip() for n in found[0].split("|")] if found else []
    check("sections marker: it names the six sections, each once",
          sorted(names) == sorted(SECTION_NAMES), "names: %r" % names)


def case_step4_bullets_lead_with_the_marker_names():
    """Each section name on the marker leads a bullet of step 4, so the list the prompt shows reads as the list the
    guard enforces. The lead is the name itself, followed by a mark or a space, at the start of a bullet. A bullet's
    wrapped lines are indented, so they are no bullet of their own."""
    text = prompt_source()
    step4 = step_body(text, 4) or ""
    found = MARKER_LINE.findall(text)
    names = [n.strip() for n in found[0].split("|") if n.strip()] if found else []
    bullets = [b.strip() for b in re.findall(r"^- (.*)$", step4, re.M)]
    check("step 4 leads: scope: step 4 holds the marker, and at least one bullet per marker name",
          bool(names) and MARKER_LINE.search(step4) is not None and len(bullets) >= len(names),
          "names: %r, bullets: %d" % (names, len(bullets)))
    for name in names:
        lead = re.compile(r"^%s(?!\w)" % re.escape(name), re.I)
        check("step 4 leads: a bullet of step 4 leads with %r" % name,
              any(lead.match(b) for b in bullets),
              "no bullet leads with it; the bullets begin: %r" % [b[:32] for b in bullets])


def case_code_holds_no_section_names():
    """The six names live in the prompt's marker and nowhere in the code, so no copy can go stale. Python's
    own tokenizer reads the module: a name in a comment is no copy, and a name in a string or a docstring is.
    The scan must reach the module's last token before it may assert on what it found."""
    import io
    import tokenize
    with open(MODULE, "r", encoding="utf-8") as f:
        source = f.read()
    patterns = [(n, re.compile(r"\b%s\b" % r"\s+".join(re.escape(w) for w in n.split()), re.I))
                for n in SECTION_NAMES]
    hits = []
    reached_end = False
    for tok in tokenize.generate_tokens(io.StringIO(source).readline):
        if tok.type == tokenize.ENDMARKER:
            reached_end = True
        if tok.type == tokenize.COMMENT:
            continue
        for name, rx in patterns:
            if rx.search(tok.string):
                hits.append("%s at line %d" % (name, tok.start[0]))
    check("sections in code: the scan reached the end of the module", reached_end,
          "the tokenizer stopped early")
    check("sections in code: no section name in the module outside comments",
          not hits, "hits: %s" % "; ".join(hits))


def case_nudge_flags_a_damaged_handoff_once_per_mtime():
    c = Case("nudge_sections")
    try:
        install_prompt(c, prompt_source())
        omitted = ("Work in flight", "Next steps", "Files and commands")
        damaged = handoff_text(omit=omitted)
        first = nudge_at(c, damaged, MTIME_1)
        with open(c.handoff_path(), "r", encoding="utf-8") as f:
            on_disk = f.read()
        check("sections nudge: scope: the handoff on disk is the damaged one", on_disk == damaged,
              "on disk: %r" % on_disk[:120])
        reason = block_reason(first)
        check("sections nudge: a Stop after a damaging write blocks",
              reason is not None, "stdout: %r" % first.stdout[:200])
        check("sections nudge: the block names the three missing sections and no other",
              names_in(reason) == set(omitted), "named: %r" % sorted(names_in(reason)))

        again = nudge_at(c, damaged, MTIME_1)
        check("sections nudge: the same handoff mtime is silent on the next Stop",
              not (again.stdout or "").strip(), "stdout: %r" % again.stdout[:200])

        newer = handoff_text(omit=("Next steps",))
        third = nudge_at(c, newer, MTIME_2)
        reason3 = block_reason(third)
        check("sections nudge: a new damaging mtime blocks again",
              reason3 is not None, "stdout: %r" % third.stdout[:200])
        check("sections nudge: the second block names Next steps only",
              names_in(reason3) == {"Next steps"}, "named: %r" % sorted(names_in(reason3)))
    finally:
        c.cleanup()


def case_nudge_sections_quiet_when_complete_absent_or_active():
    damaged = handoff_text(omit=("Next steps",))
    variants = (
        ("a damaged handoff, not active: the control", damaged, False, True),
        ("a complete handoff", handoff_text(), False, False),
        ("no handoff file at all", None, False, False),
        ("a damaged handoff with stop_hook_active", damaged, True, False),
    )
    for label, text, active, want_block in variants:
        c = Case("nudge_quiet")
        try:
            install_prompt(c, prompt_source())
            if text is None:
                check("sections nudge (%s): scope: no handoff file" % label,
                      not os.path.exists(c.handoff_path()), "a file exists")
                proc = nudge(c, NUDGE_OVERHEAD, active=active, lines=[])
            else:
                proc = nudge_at(c, text, MTIME_1, active=active)
            blocked = block_reason(proc) is not None
            check("sections nudge (%s): %s" % (label, "blocks" if want_block else "is silent"),
                  blocked == want_block, "stdout: %r" % proc.stdout[:200])
        finally:
            c.cleanup()


def numbered_text(omit=()):
    """A handoff whose headings carry the prompt's step numbers: `## 1. Goal`, and `# 5. Next steps` at H1."""
    parts = ["# Handoff\n\n"]
    for number, name in enumerate(SECTION_NAMES, 1):
        if name not in omit:
            level = "#" if name == "Next steps" else "##"
            parts.append("%s %d. %s\n%s\n" % (level, number, name, SECTION_BODIES[name]))
    return "".join(parts)


def case_nudge_sections_count_numbered_headings():
    """A heading numbered like the prompt's steps holds its section. A `N)` heading does not: the prompt numbers its
    steps with `N.` only, and the premises reader reads unnumbered headings, so the readers would part on it."""
    variants = (
        ("every heading numbered N., one at H1", numbered_text(), set()),
        ("the N. headings, with Next steps gone", numbered_text(omit=("Next steps",)), {"Next steps"}),
        ("a 3) heading for Where things stand, the rest unnumbered",
         handoff_text().replace("## Where things stand\n", "## 3) Where things stand\n"), {"Where things stand"}),
    )
    for label, text, want in variants:
        c = Case("nudge_numbered")
        try:
            install_prompt(c, prompt_source())
            proc = nudge_at(c, text, MTIME_1)
            reason = block_reason(proc)
            named = names_in(reason) if reason is not None else set()
            check("sections nudge (%s): %s" % (label, "blocks, naming %s" % ", ".join(sorted(want)) if want
                                                else "is silent"),
                  named == want and (reason is not None) == bool(want),
                  "stdout: %r, named: %r" % (proc.stdout[:200], sorted(named)))
        finally:
            c.cleanup()


def case_one_reader_for_the_premises_section():
    """Both readers of the prompt's marker agree on the premises section. With no installed prompt file,
    required_sections() falls back to the prompt beside the module, and premises_section() names the premises entry of
    that same list. The control installs the prompt: there the two agree, and the premises name is one of the required
    names."""
    repo_copy = os.path.join(os.path.dirname(os.path.abspath(MODULE)), "precompact_handoff_prompt.md")
    c = Case("reader")
    try:
        check("one reader: scope: the repo's prompt copy beside the module is there", os.path.isfile(repo_copy),
              "no file at %s" % repo_copy)
        check("one reader: scope: the config folder holds no installed prompt", not os.path.exists(c.prompt_path()),
              "a prompt exists at %s" % c.prompt_path())
        with Env(CLAUDE_CONFIG_DIR=c.cfg):
            req, err = call_under_test("required_sections")
            prem, perr = call_under_test("premises_section")
        expected = next((n for n in (req or []) if "premises" in n.lower()), None)
        check("one reader: with no installed prompt, premises_section() names what required_sections() lists",
              err is None and perr is None and prem == expected,
              "required_sections() = %r, premises_section() = %r" % (req, prem))

        install_prompt(c, prompt_source())
        with Env(CLAUDE_CONFIG_DIR=c.cfg):
            req2, err2 = call_under_test("required_sections")
            prem2, perr2 = call_under_test("premises_section")
        expected2 = next((n for n in (req2 or []) if "premises" in n.lower()), None)
        check("one reader: control: with the installed prompt, the premises name is listed and matches",
              err2 is None and perr2 is None and expected2 is not None and prem2 == expected2,
              "required_sections() = %r, premises_section() = %r" % (req2, prem2))
    finally:
        c.cleanup()


def put_bytes(path, data):
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def case_nudge_sections_fail_open_on_bad_prompt():
    damaged = handoff_text(omit=("Next steps",))
    text = prompt_source()
    c = Case("nudge_control")
    try:
        install_prompt(c, text)
        control = nudge_at(c, damaged, MTIME_1)
        check("sections fail open: control: the intact prompt blocks the damaged handoff",
              block_reason(control) is not None, "stdout: %r" % control.stdout[:200])
    finally:
        c.cleanup()

    def dir_prompt(c):
        os.makedirs(c.prompt_path(), exist_ok=True)

    def bytes_prompt(c):
        put_bytes(c.prompt_path(), b"\xff\xfe" + text.encode("utf-8"))

    bad = (
        ("the prompt has no marker line", lambda c: install_prompt(c, MARKER_LINE.sub("", text))),
        ("the prompt path is a directory", dir_prompt),
        ("the prompt is not UTF-8", bytes_prompt),
    )
    for label, install in bad:
        c = Case("nudge_bad")
        try:
            install(c)
            proc = nudge_at(c, damaged, MTIME_1)
            check("sections fail open (%s): exit 0" % label, proc.returncode == 0,
                  "rc=%r stderr=%r" % (proc.returncode, proc.stderr[-200:]))
            check("sections fail open (%s): no block" % label, block_reason(proc) is None,
                  "stdout: %r" % proc.stdout[:200])
        finally:
            c.cleanup()


def case_nudge_sections_flags_an_empty_handoff():
    c = Case("nudge_empty")
    try:
        install_prompt(c, prompt_source())
        proc = nudge_at(c, "", MTIME_1)
        reason = block_reason(proc)
        check("sections nudge (empty): an empty handoff blocks", reason is not None,
              "stdout: %r" % proc.stdout[:200])
        check("sections nudge (empty): the block names all six sections",
              names_in(reason) == set(SECTION_NAMES), "named: %r" % sorted(names_in(reason)))
    finally:
        c.cleanup()


# --------------------------------------------------------------------------- the run


def case_prompt_names_audit_agent():
    with open(os.path.join(HERE, "precompact_handoff_prompt.md"), "r", encoding="utf-8") as f:
        prompt = " ".join(f.read().split())
    for name, needle in (
            ("the compaction trigger, not a Stop checkpoint",
             "After a compaction, also send one Explore agent"),
            ("the audit agent on the first model of its row",
             "on the first model of the `Explore that audits or judges meaning` row"),
            ("no earlier marker reads from the start", "with no earlier marker, from the start"),
            ("the transcript's path", "<session_id>.jsonl"),
            ("a marker is a compact_boundary record, never quoted text",
             "A marker is a `compact_boundary` system record"),
            ("the Audit: marker on the brief's first line", "first line is `Audit:`"),
            ("reads from the previous continuation marker", "This session is being continued"),
            ("the missing list", "MISSING"), ("the stale list", "STALE"), ("the done list", "DONE"),
            ("no line limit on the three lists", "with no line limit"),
            ("the handoff is rewritten whole from the report", "rewrite the handoff whole")):
        check("audit step: the prompt names " + name, needle in prompt, "missing %r" % needle)


# --------------------------------------------------------------------------- owner waits
# Decision precompact-handoff, item 17. A coordinator's handoff keeps every item
# waiting on the owner in this session under OWNER_HEADING. The Stop nudge blocks once when that
# heading is missing, or when a refused act has no later success and the section does not name
# it. Each case runs the hook as a subprocess, the way the Stop hook runs it.

OWNER_HEADING = "## Waiting on the owner in this session"
OWNER_TITLE = "Waiting on the owner in this session"
COORD_TAG = "cs-build:coordinator"
LANE_TAG = "cs-build:lane"
REFUSED_CMD = "gh pr merge 2046 --squash"
REFUSED_TEXT = "PreToolUse:Bash hook error: [guard] blocked: a merge needs the owner's yes"
OWNER_TS = "2026-11-08T10:00:00Z"
OWNER_PROMPT_WANTS = (
    ("one line per item", r"\bone line\b"),
    ("the owner", r"\bowner\b"),
    ("a page item named by its number", r"\bnumber\b"),
    ("none when empty", r"\bnone\b"),
)
# The audit hook logs each process start the hook makes, to the file named by OWNER_WAITS_AUDIT_LOG.
AUDIT_WRAPPER = "\n".join([
    "import os, runpy, sys",
    "log = os.environ['OWNER_WAITS_AUDIT_LOG']",
    "def audit(event, args):",
    "    if event.startswith(('subprocess.', 'os.exec', 'os.spawn', 'os.posix_spawn', 'os.fork', 'os.system')):",
    "        # Windows hands the Popen event one command-line string; POSIX hands a list.",
    "        argv = args[1].split() if event == 'subprocess.Popen' and isinstance(args[1], str) else args[1]",
    "        with open(log, 'a', encoding='utf-8') as f:",
    "            f.write(event + (' ' + repr(list(argv)) if event == 'subprocess.Popen' else '') + '\\n')",
    "sys.addaudithook(audit)",
    "sys.path.insert(0, os.path.dirname(os.path.abspath(sys.argv[1])))",
    "sys.argv = sys.argv[1:]",
    "runpy.run_path(sys.argv[0], run_name='__main__')",
]) + "\n"


def as_coordinator(c, sid=None):
    """Make the session a coordinator: lease/coordinator in the case checkout names it (or sid, the record id it is known
    by). Returns no transcript lines, so a caller adds its own after it."""
    put_lease(c, "coordinator", lease_fixture.lease_text("coordinator", sid or c.session_id))
    return []


def tag_record(c, tags, sid=None):
    """A get_session result for the own session (or for sid, the record id it is known by), carrying these tags."""
    record_id = sid or c.session_id
    body = json.dumps({"ccr": {"id": record_id, "tags": tags}})
    call = {"type": "tool_use", "id": "tu-get", "name": "mcp__claude-code-remote__get_session",
            "input": {"session_id": record_id}}
    return [transcript_line("assistant", [call], timestamp=OWNER_TS),
            transcript_line("user", [{"type": "tool_result", "tool_use_id": "tu-get", "content": body}],
                            timestamp=OWNER_TS)]


def tagged_by_call(c, add, sid=None):
    """A set_session_tags call that adds these tags to sid (the own session by default)."""
    call = {"type": "tool_use", "id": "tu-set", "name": "mcp__claude-code-remote__set_session_tags",
            "input": {"session_ids": [sid or c.session_id], "add": add}}
    return [transcript_line("assistant", [call], timestamp=OWNER_TS),
            transcript_line("user", [{"type": "tool_result", "tool_use_id": "tu-set", "content": "ok"}],
                            timestamp=OWNER_TS)]


def bash_call(tu, command, description=None):
    inp = {"command": command}
    if description is not None:
        inp["description"] = description
    call = {"type": "tool_use", "id": tu, "name": "Bash", "input": inp}
    return transcript_line("assistant", [call], timestamp=OWNER_TS)


def refused_act(tu, command, description=None):
    """A Bash call and the hook's refusal of it, with no answer after it."""
    return [bash_call(tu, command, description), tool_result(REFUSED_TEXT, OWNER_TS, tool_use_id=tu)]


def coord_refusal(c, command=REFUSED_CMD):
    """A coordinator's transcript with one unanswered refused Bash call of this command."""
    return as_coordinator(c) + refused_act("tu-r", command)


def owner_handoff(section, rest=None):
    """A complete handoff (handoff_text, every section but Next steps) with the owner section before
    Next steps, so only the owner check can block it. section None leaves the heading out."""
    lines = [handoff_text(omit=("Next steps",)).rstrip("\n"), ""]
    if section is not None:
        lines += [OWNER_HEADING, section, ""]
    lines += ["## Next steps", rest or "- Check the batch once the owner answers.", ""]
    return "\n".join(lines)


def stop_reason(proc):
    """The reason of a Stop block, or None when the Stop did not block. Empty or non-JSON output is no block."""
    try:
        obj = json.loads(proc.stdout or "")
    except ValueError:
        return None
    if isinstance(obj, dict) and obj.get("decision") == "block":
        return str(obj.get("reason", ""))
    return None


def owner_stop(c, lines, handoff, active=False, extra=None, via=None):
    """One Stop with this transcript, its payload `cwd` the case checkout. handoff None writes no handoff."""
    if handoff is not None:
        put(c.handoff_path(), handoff)
    return nudge(c, 0, active=active, lines=lines, extra=dict({"cwd": c.repo}, **(extra or {})), via=via)


def coordinator_scope(make_lines):
    """The scope, asserted before each subject: a coordinator's Stop blocks on a handoff with no
    heading. The subject checks read the hook through this scope, so it is checked first."""
    c = Case("ow_scope")
    try:
        blocked = stop_reason(owner_stop(c, make_lines(c), handoff=owner_handoff(None))) is not None
        check("owner waits scope: a coordinator's Stop blocks on a handoff with no heading", blocked,
              "no block: the subject checks after this read an unread scope")
    finally:
        c.cleanup()


def config_state(cfg):
    """Every file under the config dir, as {relative path: bytes}."""
    state = {}
    for root, _dirs, files in os.walk(cfg):
        for name in files:
            path = os.path.join(root, name)
            with open(path, "rb") as f:
                state[os.path.relpath(path, cfg)] = f.read()
    return state


def run_audited(c, args, payload):
    """Case.run, with an audit hook in the interpreter that logs each process start the hook makes."""
    env = c.env()
    env["OWNER_WAITS_AUDIT_LOG"] = os.path.join(c.root, "audit.log")
    return subprocess.run([sys.executable, "-c", AUDIT_WRAPPER, MODULE] + list(args),
                          input=json.dumps(payload), capture_output=True, text=True, env=env, cwd=c.repo)


def audit_events(c):
    """The process starts the hook logged for this case, as event names."""
    path = os.path.join(c.root, "audit.log")
    if not os.path.isfile(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        return [ln.strip() for ln in f if ln.strip()]


def case_prompt_owner_waits_section():
    with open(os.path.join(HERE, "precompact_handoff_prompt.md"), "r", encoding="utf-8") as f:
        text = f.read()
    step4 = step_body(text, 4) or ""
    check("prompt owner waits: step 4 still exists", bool(step4.strip()), "no '## 4.' step")
    pos_head = step4.find(OWNER_HEADING)
    pos_rulings = step4.lower().find("rulings with no home yet")
    check("prompt owner waits: step 4 names the section %r" % OWNER_HEADING, pos_head >= 0,
          "no heading in step 4")
    check("prompt owner waits: the section comes after the Rulings with NO HOME YET bullet",
          pos_rulings >= 0 and pos_head > pos_rulings,
          "heading at %d, rulings bullet at %d" % (pos_head, pos_rulings))
    missing = window_missing(step4, OWNER_PROMPT_WANTS, span=3)
    check("prompt owner waits: three sentences or bullets of step 4 say one line per thing the owner "
          "clears, a page item by its number, and none when empty", not missing,
          "closest window lacks: %s" % "; ".join(missing))


def case_owner_waits_heading_missing_blocks():
    c = Case("ow_heading")
    try:
        proc = owner_stop(c, as_coordinator(c), handoff=owner_handoff(None))
        reason = stop_reason(proc)
        check("owner waits heading: exits 0", proc.returncode == 0, "rc=%r" % proc.returncode)
        check("owner waits heading: a coordinator's Stop blocks when the handoff lacks %r" % OWNER_HEADING,
              reason is not None, "stdout: %r" % (proc.stdout or "")[:200])
        low = squash(reason)
        check("owner waits heading: the block names the heading and step 4",
              OWNER_TITLE.lower() in low and "step 4" in low, "reason: %r" % reason)
    finally:
        c.cleanup()


def case_owner_waits_refused_act_blocks():
    coordinator_scope(coord_refusal)
    c = Case("ow_refused")
    try:
        proc = owner_stop(c, coord_refusal(c), handoff=owner_handoff(
            "- Page item 219: owner allow-once for an open prompt.",
            rest="- After the owner's yes, run `%s`." % REFUSED_CMD))
        reason = stop_reason(proc)
        check("owner waits refused act: exits 0", proc.returncode == 0, "rc=%r" % proc.returncode)
        check("owner waits refused act: the coordinator's Stop blocks when the section does not name the "
              "refused act (a Next steps line outside the section names it)",
              reason is not None, "stdout: %r" % (proc.stdout or "")[:200])
        check("owner waits refused act: the block names the refused act",
              reason is not None and (REFUSED_CMD in reason or "Bash" in reason), "reason: %r" % reason)
    finally:
        c.cleanup()


def case_owner_waits_none_with_refusal_blocks():
    coordinator_scope(coord_refusal)
    for count in (1, 60):  # one refused act, then a full transcript of sixty
        c = Case("ow_none_%d" % count)
        try:
            lines = as_coordinator(c)
            for i in range(count):
                lines += refused_act("tu-%d" % i, "echo step-%02d" % i)
            reason = stop_reason(owner_stop(c, lines, handoff=owner_handoff("none")))
            check("owner waits none (%d refused): section none with an unanswered refusal blocks" % count,
                  reason is not None, "reason: %r" % reason)
            named = [i for i in range(count) if ("echo step-%02d" % i) in (reason or "")]
            check("owner waits none (%d refused): the block names one of the refused acts" % count,
                  bool(named), "reason: %r" % (reason or "")[:200])
        finally:
            c.cleanup()


def case_owner_waits_other_call_does_not_clear_refusal():
    coordinator_scope(coord_refusal)
    c = Case("ow_other_call")
    try:
        lines = coord_refusal(c) + [bash_call("tu-ok", "echo ok"),
                                    tool_result("ok", OWNER_TS, is_error=False, tool_use_id="tu-ok")]
        reason = stop_reason(owner_stop(c, lines, handoff=owner_handoff("none")))
        check("owner waits other call: a later success of another command does not clear the refused act",
              reason is not None and (REFUSED_CMD in reason or "Bash" in reason), "reason: %r" % reason)
    finally:
        c.cleanup()


def case_owner_waits_cleared_by_later_success():
    coordinator_scope(coord_refusal)
    c = Case("ow_cleared")
    try:
        lines = coord_refusal(c) + [bash_call("tu-ok", REFUSED_CMD),
                                    tool_result("merged", OWNER_TS, is_error=False, tool_use_id="tu-ok")]
        reason = stop_reason(owner_stop(c, lines, handoff=owner_handoff("none")))
        check("owner waits cleared: a refused act that a later identical call completed does not block",
              reason is None, "reason: %r" % reason)
    finally:
        c.cleanup()
    c = Case("ow_clean")
    try:
        reason = stop_reason(owner_stop(c, as_coordinator(c), handoff=owner_handoff("none")))
        check("owner waits none, nothing refused: section none with no unanswered refusal does not block",
              reason is None, "reason: %r" % reason)
    finally:
        c.cleanup()


def case_owner_waits_plain_error_is_not_refusal():
    coordinator_scope(coord_refusal)
    c = Case("ow_plain_error")
    try:
        lines = as_coordinator(c) + [bash_call("tu-e", "ls /nope"),
                                                  tool_result("Exit code 2", OWNER_TS, tool_use_id="tu-e")]
        reason = stop_reason(owner_stop(c, lines, handoff=owner_handoff("none")))
        check("owner waits plain error: a failed call that no hook or permission refused is not an "
              "omitted act", reason is None, "reason: %r" % reason)
    finally:
        c.cleanup()


def case_owner_waits_named_section_passes():
    coordinator_scope(coord_refusal)
    c = Case("ow_named")
    try:
        items = ["- Page item %d: owner allow-once, still open." % i for i in range(1, 16)]
        section = "\n".join(items + ["- Gate: `%s` waits for the owner's yes." % REFUSED_CMD])
        proc = owner_stop(c, coord_refusal(c), handoff=owner_handoff(section))
        check("owner waits named: a 16-line section that names the refused act on its last line passes",
              stop_reason(proc) is None and proc.returncode == 0, "reason: %r" % stop_reason(proc))
    finally:
        c.cleanup()


def case_owner_waits_blocks_once_per_stop():
    c = Case("ow_once")
    try:
        lines = coord_refusal(c)
        first = owner_stop(c, lines, handoff=owner_handoff(None))
        check("owner waits once: the first Stop blocks", stop_reason(first) is not None,
              "stdout: %r" % (first.stdout or "")[:200])
        again = owner_stop(c, lines, handoff=owner_handoff(None), active=True)
        check("owner waits once: a Stop with stop_hook_active set exits quietly",
              stop_reason(again) is None and again.returncode == 0, "stdout: %r" % (again.stdout or "")[:200])
    finally:
        c.cleanup()


def case_owner_waits_agent_payload_stays_quiet():
    main_case = Case("ow_agent_main")
    try:
        blocked = stop_reason(owner_stop(main_case, coord_refusal(main_case), handoff=owner_handoff(None)))
        check("owner waits agent: a session's own Stop with this transcript blocks (the scope)",
              blocked is not None, "reason: %r" % blocked)
    finally:
        main_case.cleanup()
    c = Case("ow_agent")
    try:
        proc = owner_stop(c, coord_refusal(c), handoff=owner_handoff(None), extra={"agent_id": "a1b2c3"})
        check("owner waits agent: a Stop whose payload has an agent_id exits quietly",
              stop_reason(proc) is None and proc.returncode == 0, "stdout: %r" % (proc.stdout or "")[:200])
    finally:
        c.cleanup()


def case_owner_waits_non_coordinator_stays_quiet():
    for name, label, make in (
            ("ow_lane", "lane tag", lambda c: tag_record(c, [LANE_TAG]) + refused_act("tu-r", REFUSED_CMD)),
            ("ow_tag_record", "coordinator tag in its get_session record, no lease",
             lambda c: tag_record(c, [COORD_TAG]) + refused_act("tu-r", REFUSED_CMD)),
            ("ow_tag_set", "coordinator tag added by set_session_tags, no lease",
             lambda c: tagged_by_call(c, [COORD_TAG]) + refused_act("tu-r", REFUSED_CMD)),
            ("ow_untagged", "no tag", lambda c: refused_act("tu-r", REFUSED_CMD)),
            ("ow_tag_elsewhere", "tag set on another session",
             lambda c: tagged_by_call(c, [COORD_TAG], sid="sess-other") + refused_act("tu-r", REFUSED_CMD))):
        c = Case(name)
        try:
            proc = owner_stop(c, make(c), handoff=owner_handoff(None))
            check("owner waits non-coordinator (%s): a Stop with no heading stays quiet" % label,
                  stop_reason(proc) is None and proc.returncode == 0, "stdout: %r" % (proc.stdout or "")[:200])
        finally:
            c.cleanup()


def put_lease(c, hat, text):
    """The tracking ref of the hat's lease in this case's checkout, holding the lease record `text` (lease_fixture)."""
    sha = _git(c.repo, "commit-tree", lease_fixture.EMPTY_TREE, "-m", text).stdout.strip()
    _git(c.repo, "update-ref", lease_fixture.lease_ref(hat), sha)


def case_owner_waits_lease_holder_is_coordinator():
    """A session that holds lease/coordinator is a coordinator, whatever tag it carries. The transcript holds one refused
    act, so the handoff with no heading blocks only when the lease is read. The controls beside it stay quiet: another
    holder, a released lease, another hat, and a checkout whose refs cannot be read."""
    coordinator_scope(coord_refusal)
    for name, label, hat, text, want_block, live, tags in (
            ("ow_lease_self", "held by this session", "coordinator",
             lease_fixture.lease_text("coordinator", "sess-ow_lease_self"), True, True, None),
            ("ow_lease_lane_tag", "held by this session, which carries the lane tag", "coordinator",
             lease_fixture.lease_text("coordinator", "sess-ow_lease_lane_tag"), True, True, [LANE_TAG]),
            ("ow_lease_other", "held by another session", "coordinator",
             lease_fixture.lease_text("coordinator", "sess-other-holder"), False, True, None),
            ("ow_lease_released", "released", "coordinator", lease_fixture.released_text("coordinator"), False, False, None),
            ("ow_lease_triage", "lease/triage held by this session, not coordinator", "triage",
             lease_fixture.lease_text("triage", "sess-ow_lease_triage"), False, True, None)):
        c = Case(name)
        try:
            put_lease(c, hat, text)
            rows = own_session._lease_rows(c.repo, ("coordinator", "triage"))
            check("owner waits lease (%s): scope: the fixture's lease ref reads" % label,
                  rows is not None and bool(rows) == live, "rows: %r" % (rows,))
            lines = (tag_record(c, tags) if tags else []) + refused_act("tu-r", REFUSED_CMD)
            reason = stop_reason(owner_stop(c, lines, handoff=owner_handoff(None)))
            check("owner waits lease (%s): a Stop with no heading %s" % (
                label, "blocks" if want_block else "stays quiet"),
                  (reason is not None) == want_block, "reason: %r" % reason)
        finally:
            c.cleanup()
    c = Case("ow_lease_unreadable")
    try:
        put_lease(c, "coordinator", lease_fixture.lease_text("coordinator", c.session_id))
        put(os.path.join(c.repo, ".git", "HEAD"), "not a ref\n")
        check("owner waits lease (unreadable): scope: the checkout's lease refs cannot be read",
              own_session._lease_rows(c.repo, ("coordinator",)) is None, "the refs read")
        proc = owner_stop(c, refused_act("tu-r", REFUSED_CMD), handoff=owner_handoff(None), extra={"cwd": c.repo})
        check("owner waits lease (unreadable): a failed lease read stays quiet and exits 0",
              stop_reason(proc) is None and proc.returncode == 0, "stdout: %r" % (proc.stdout or "")[:200])
    finally:
        c.cleanup()


def case_owner_waits_lease_command_moves_the_coordinator_verdict():
    """A coordinator hat taken or given back mid-session with the real command changes the Stop verdict at once, with no
    session start between: only the tracking ref the command keeps."""
    coordinator_scope(coord_refusal)
    c = Case("ow_lease_cmd")
    try:
        make_origin(c)

        def stop():
            return stop_reason(owner_stop(c, refused_act("tu-r", REFUSED_CMD), handoff=owner_handoff(None),
                                          extra={"cwd": c.repo}))

        check("owner waits lease command: scope: a Stop before the take stays quiet", stop() is None, "it blocked")
        code, out = lease_command(c, "take", "coordinator", "--holder", c.session_id)
        check("owner waits lease command: scope: the take landed", code == 0, "take: %d %r" % (code, out[:300]))
        check("owner waits lease command: a Stop right after the take blocks on a handoff with no heading",
              stop() is not None, "no block: the take left no tracking ref that names the holder")
        _git(c.repo, "fetch", "-q", "origin", "+refs/heads/lease/coordinator:" + lease_fixture.lease_ref("coordinator"))
        check("owner waits lease command: scope: with a fetched ref the holder's Stop blocks", stop() is not None, "no block")
        code, out = lease_command(c, "give", "back", "coordinator", "--holder", c.session_id)
        check("owner waits lease command: scope: the give back landed", code == 0, "give: %d %r" % (code, out[:300]))
        check("owner waits lease command: a Stop right after the give back stays quiet",
              stop() is None, "blocked: the tracking ref still names the holder")
    finally:
        c.cleanup()


def case_owner_waits_lease_rows_read_from_a_copy_with_no_bin():
    """An installed guard loads its modules from a folder with no bin/ beside it (hooks/guard.d/<id>/), and the guard reads
    the lease rows there, so the read may need no file outside the copy."""
    c = Case("ow_lease_copy")
    try:
        put_lease(c, "coordinator", lease_fixture.lease_text("coordinator", c.session_id))
        flat = os.path.join(tempfile.mkdtemp(dir=RUN_FOLDER), "hooks")
        os.makedirs(flat)
        for name in os.listdir(HERE):
            if name.endswith(".py"):
                shutil.copy(os.path.join(HERE, name), flat)
        child = ("import sys; sys.path.insert(0, %r); import own_session\n"
                 "rows = own_session._lease_rows(%r, ('coordinator',))\n"
                 "print('None' if rows is None else len(rows))\n"
                 "print(own_session.lease_held_by(%r, 'coordinator', (%r,)))\n" % (flat, c.repo, c.repo, c.session_id))
        done = subprocess.run([sys.executable, "-c", child], capture_output=True, text=True)
        check("owner waits lease (copy with no bin/): the lease row and its holder read",
              done.stdout.split() == ["1", "True"], "stdout: %r stderr: %r" % (done.stdout, done.stderr[-400:]))
    finally:
        c.cleanup()


def case_owner_waits_lease_read_cost_of_a_plain_stop():
    """A Stop with a handoff and a payload `cwd` reads the coordinator lease even when the transcript is no coordinator's: that
    read is one local `git for-each-ref` of the lease refs, no network, no file. A payload with no `cwd` starts none."""
    coordinator_scope(coord_refusal)
    for name, label, cwd_given in (("ow_lease_cost_cwd", "with a cwd", True), ("ow_lease_cost_nocwd", "with no cwd", False)):
        c = Case(name)
        try:
            put_lease(c, "coordinator", lease_fixture.lease_text("coordinator", "sess-other-holder"))
            put(c.handoff_path(), owner_handoff(None))
            put(c.nudge_path(), json.dumps({"bucket": -1}))
            before = config_state(c.cfg)
            extra = {"cwd": c.repo} if cwd_given else None
            proc = nudge(c, 0, lines=refused_act("tu-r", REFUSED_CMD), extra=extra,
                         via=lambda args, payload: run_audited(c, args, payload))
            check("owner waits lease cost (%s): scope: the plain Stop exits 0 and stays quiet" % label,
                  proc.returncode == 0 and stop_reason(proc) is None, "stdout: %r" % (proc.stdout or "")[:200])
            after = config_state(c.cfg)
            # The session's `.dir` record of the payload cwd is the nudge's own write, not the lease read's.
            changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k) and not k.endswith(".dir"))
            check("owner waits lease cost (%s): the lease read writes no file in the config dir" % label, not changed,
                  "changed: %r" % changed)
            started = audit_events(c)
            if cwd_given:
                check("owner waits lease cost (%s): the run starts exactly one process" % label,
                      len(started) == 1, "started: %r" % started)
                check("owner waits lease cost (%s): each process is a local git for-each-ref, no network read" % label,
                      bool(started) and all("'git'" in e and "'for-each-ref'" in e
                                            and not any(w in e for w in ("'ls-remote'", "'fetch'")) for e in started),
                      "started: %r" % started)
            else:
                check("owner waits lease cost (%s): the run starts no process" % label, not started,
                      "started: %r" % started)
        finally:
            c.cleanup()


def case_owner_waits_no_handoff_stays_quiet():
    coordinator_scope(coord_refusal)
    c = Case("ow_no_handoff")
    try:
        proc = owner_stop(c, coord_refusal(c), handoff=None)
        check("owner waits no handoff: a coordinator's Stop with no handoff file exits 0 and does not block",
              stop_reason(proc) is None and proc.returncode == 0, "stdout: %r" % (proc.stdout or "")[:200])
    finally:
        c.cleanup()


def case_owner_waits_fails_open():
    coordinator_scope(coord_refusal)
    c = Case("ow_open_transcript")
    try:
        as_coordinator(c)
        put(c.handoff_path(), owner_handoff(None))
        payload = {"session_id": c.session_id, "transcript_path": os.path.join(c.root, "missing.jsonl"),
                   "hook_event_name": "Stop", "stop_hook_active": False, "cwd": c.repo}
        proc = c.run(["--nudge"], payload)
        check("owner waits fails open: an unreadable transcript exits 0 and does not block",
              proc.returncode == 0 and stop_reason(proc) is None,
              "rc=%r stdout=%r" % (proc.returncode, (proc.stdout or "")[:200]))
    finally:
        c.cleanup()
    c = Case("ow_open_handoff")
    try:
        os.makedirs(os.path.dirname(c.handoff_path()), exist_ok=True)
        with open(c.handoff_path(), "wb") as f:
            f.write(b"## Goal\n\xff\xfe not UTF-8\n")
        proc = nudge(c, 0, lines=coord_refusal(c), extra={"cwd": c.repo})
        check("owner waits fails open: an undecodable handoff exits 0 and does not block",
              proc.returncode == 0 and stop_reason(proc) is None,
              "rc=%r stdout=%r" % (proc.returncode, (proc.stdout or "")[:200]))
    finally:
        c.cleanup()


def case_owner_waits_writes_no_file_and_starts_one_git_read():
    coordinator_scope(coord_refusal)
    c = Case("ow_cost")
    try:
        put(c.handoff_path(), owner_handoff(None))
        # The nudge bookkeeping every Stop rewrites with the same bytes: a run that changes nothing
        # else leaves the config dir exactly as it was.
        put(c.nudge_path(), json.dumps({"bucket": -1}))
        before = config_state(c.cfg)
        proc = nudge(c, 0, lines=coord_refusal(c), extra={"cwd": c.repo},
                     via=lambda args, payload: run_audited(c, args, payload))
        check("owner waits cost: the coordinator's Stop blocks on this run",
              stop_reason(proc) is not None, "stdout: %r" % (proc.stdout or "")[:200])
        after = config_state(c.cfg)
        # The session's `.dir` record of the payload cwd is the nudge's own write.
        changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k) and not k.endswith(".dir"))
        check("owner waits cost: the run changes no file in the config dir", not changed,
              "changed: %r" % changed)
        started = audit_events(c)
        check("owner waits cost: the run starts one process, the local git read of the lease refs",
              len(started) == 1 and "'git'" in started[0] and "'for-each-ref'" in started[0], "started: %r" % started)
    finally:
        c.cleanup()


# --- owner waits: cloud record id, act-keyed answers, scan cost, fenced sections ------------------
# A cloud session names itself three ways: the Stop payload by UUID, its env by cse_<x>, and a lease
# record by session_<x>. The hook must match the lease holder in that form.
REMOTE_PAYLOAD_ID = "5f2b8c1e-3d4a-4b6e-9c7f-0a1b2c3d4e5f"
REMOTE_CSE = "cse_Hq3vN8rT"
REMOTE_SESSION = "session_Hq3vN8rT"
OTHER_SESSION = "session_Zp7kLw2b"
MERGE_PR12 = "gh pr merge 12"
COST_PAIRS = 1000  # a plain transcript of 2000 lines: Bash calls and their successful results
FENCED_SECTION = "\n".join([
    "- Page item 219: owner allow-once for an open prompt.",
    "```bash",
    "# merge after the owner's yes",
    "echo waiting",
    "```",
    "- Gate: `%s` waits for the owner's yes." % REFUSED_CMD,
])
UNFENCED_SECTION = "\n".join([
    "- Page item 219: owner allow-once for an open prompt.",
    "# merge after the owner's yes",
    "echo waiting",
    "- Gate: `%s` waits for the owner's yes." % REFUSED_CMD,
])


def cloud_case(name):
    """A Case for a cloud session: the Stop payload names it by UUID, and the env names it cse_<x>."""
    c = Case(name, extra_env={"CLAUDE_CODE_REMOTE_SESSION_ID": REMOTE_CSE})
    c.session_id = REMOTE_PAYLOAD_ID
    return c


def case_owner_waits_cloud_record_id_blocks():
    coordinator_scope(coord_refusal)
    c = cloud_case("ow_cloud_get")
    try:
        proc = owner_stop(c, as_coordinator(c, sid=REMOTE_SESSION), handoff=owner_handoff(None))
        reason = stop_reason(proc)
        check("owner waits cloud id (lease): a cloud coordinator whose lease names session_<x> blocks when "
              "its handoff lacks the heading", reason is not None and proc.returncode == 0,
              "rc=%r stdout: %r" % (proc.returncode, (proc.stdout or "")[:200]))
    finally:
        c.cleanup()


def case_owner_waits_cloud_other_record_stays_quiet():
    coordinator_scope(coord_refusal)
    c = cloud_case("ow_cloud_other")
    try:
        reason = stop_reason(owner_stop(c, as_coordinator(c, sid=OTHER_SESSION),
                                        handoff=owner_handoff(None)))
        check("owner waits cloud id (other holder): a coordinator lease held by another session does not make "
              "this cloud session a coordinator", reason is None, "reason: %r" % reason)
    finally:
        c.cleanup()


def case_owner_waits_answer_key_is_the_act():
    coordinator_scope(coord_refusal)
    c = Case("ow_answer_key")
    try:
        lines = as_coordinator(c) + refused_act("tu-r", MERGE_PR12, description="Merge PR 12") + [
            bash_call("tu-ok", MERGE_PR12, description="Merge pull request 12 now"),
            tool_result("merged", OWNER_TS, is_error=False, tool_use_id="tu-ok")]
        reason = stop_reason(owner_stop(c, lines, handoff=owner_handoff("none")))
        check("owner waits answer key: a refused act that a later success of the same command answers does not "
              "block, though the two descriptions differ", reason is None, "reason: %r" % reason)
    finally:
        c.cleanup()
    c = Case("ow_answer_other")
    try:
        lines = as_coordinator(c) + refused_act("tu-r", MERGE_PR12, description="Merge PR 12") + [
            bash_call("tu-ok", "gh pr merge 13", description="Merge PR 12"),
            tool_result("merged", OWNER_TS, is_error=False, tool_use_id="tu-ok")]
        reason = stop_reason(owner_stop(c, lines, handoff=owner_handoff("none")))
        check("owner waits answer key control: a success of another command with the same description does not "
              "answer the refused act", reason is not None and MERGE_PR12 in reason, "reason: %r" % reason)
    finally:
        c.cleanup()


def plain_lines(pairs):
    """Bash calls and their successful results. No role tag text anywhere."""
    lines = []
    for i in range(pairs):
        tu = "tu-p%d" % i
        lines.append(bash_call(tu, "echo step-%04d" % i))
        lines.append(tool_result("step-%04d done" % i, OWNER_TS, is_error=False, tool_use_id=tu))
    return lines


def gap_with_decodes(c, lines):
    """owner_waits_gap over these transcript lines, in-process, as (reason, error, JSON decodes it made, opens of the
    transcript). Every json.loads reaches JSONDecoder.raw_decode, so counting there sees a parse in any module."""
    tp = os.path.join(c.root, "cost-transcript.jsonl")
    write_transcript(tp, lines)
    decodes = [0]
    original = json.decoder.JSONDecoder.raw_decode

    def counting(self, s, idx=0):
        decodes[0] += 1
        return original(self, s, idx)

    opens = [0]
    real_open = builtins.open

    def counting_open(file, *args, **kwargs):
        opens[0] += file == tp
        return real_open(file, *args, **kwargs)

    json.decoder.JSONDecoder.raw_decode = counting
    builtins.open = counting_open
    try:
        with Env(CLAUDE_CONFIG_DIR=c.cfg, CLAUDE_CODE_REMOTE_SESSION_ID=None):
            reason, err = call_under_test("owner_waits_gap", {"session_id": c.session_id, "transcript_path": tp,
                                                              "cwd": c.repo})
    finally:
        builtins.open = real_open
        json.decoder.JSONDecoder.raw_decode = original
    return reason, err, decodes[0], opens[0]


def case_owner_waits_cost_skips_plain_transcripts():
    coordinator_scope(coord_refusal)
    c = Case("ow_cost_parse")
    try:
        # A handoff must exist, or the hook returns before it reads the transcript at all.
        put(c.handoff_path(), owner_handoff(None))
        plain = plain_lines(COST_PAIRS)
        reason, err, decodes, opens = gap_with_decodes(c, plain)
        check("owner waits cost (parse): the owner waits check runs without error on a plain transcript",
              err is None, "error: %r" % err)
        check("owner waits cost (parse): a session with no coordinator lease gets no reason",
              not reason, "reason: %r" % reason)
        check("owner waits cost (parse): a session with no coordinator lease reads no transcript "
              "(%d opens, %d decodes)" % (opens, decodes), opens == 0, "%d opens of the transcript" % opens)
        coord_reason, coord_err, _, _ = gap_with_decodes(c, as_coordinator(c) + plain)
        check("owner waits cost (parse): a coordinator's transcript of the same size still blocks when the "
              "handoff lacks the heading", coord_err is None and bool(coord_reason),
              "error: %r reason: %r" % (coord_err, coord_reason))
    finally:
        c.cleanup()


def case_owner_waits_fenced_comment_keeps_section():
    coordinator_scope(coord_refusal)
    c = Case("ow_fenced")
    try:
        proc = owner_stop(c, coord_refusal(c), handoff=owner_handoff(FENCED_SECTION))
        reason = stop_reason(proc)
        check("owner waits fence: a '# comment' line inside a fenced block does not end the section, so the "
              "refused act named after the block is named", reason is None and proc.returncode == 0,
              "rc=%r reason: %r" % (proc.returncode, reason))
    finally:
        c.cleanup()
    c = Case("ow_unfenced")
    try:
        proc = owner_stop(c, coord_refusal(c), handoff=owner_handoff(UNFENCED_SECTION))
        reason = stop_reason(proc)
        check("owner waits fence control: the same comment line outside a fence still ends the section, so the "
              "act named after it blocks", reason is not None, "reason: %r" % reason)
    finally:
        c.cleanup()


# --- owner waits: act names and odd transcript lines ----------------------------------------------
# The handoff check names a refused act by the whole first line of its command. Two commands that
# share their first 60 characters must each be named, or one name would cover both.
SAME_HEAD = "cd /home/user/claude-settings/.claude/worktrees/agent-release-candidate && npm publish"
PUBLISH_A = SAME_HEAD + " a"
PUBLISH_B = SAME_HEAD + " b --force"
ONLY_A_SECTION = "- Gate: `%s` waits for the owner's yes." % PUBLISH_A
ONLY_B_SECTION = "- Gate: `%s` waits for the owner's yes." % PUBLISH_B
ODD_MESSAGE_LINE = json.dumps({"type": "system", "message": "hello"})


def two_refusals(c):
    """A coordinator's transcript with two unanswered refusals of commands that share their first 60 characters."""
    return as_coordinator(c) + refused_act("tu-a", PUBLISH_A) + refused_act("tu-b", PUBLISH_B)


def case_owner_waits_same_head_acts():
    coordinator_scope(two_refusals)
    check("owner waits same head (data): the two refused commands differ and share their first 60 characters",
          PUBLISH_A != PUBLISH_B and PUBLISH_A[:60] == PUBLISH_B[:60],
          "A: %r B: %r" % (PUBLISH_A, PUBLISH_B))
    c = Case("ow_head_only_a")
    try:
        reason = stop_reason(owner_stop(c, two_refusals(c), handoff=owner_handoff(ONLY_A_SECTION)))
        check("owner waits same head (names A only): a section that names only the first refused command does "
              "not cover the second, so the Stop blocks", reason is not None, "reason: %r" % reason)
    finally:
        c.cleanup()
    c = Case("ow_head_only_b")
    try:
        reason = stop_reason(owner_stop(c, two_refusals(c), handoff=owner_handoff(ONLY_B_SECTION)))
        check("owner waits same head (names B only): a section that names only the second refused command does "
              "not cover the first, so the Stop blocks", reason is not None, "reason: %r" % reason)
    finally:
        c.cleanup()
    c = Case("ow_head_both")
    try:
        proc = owner_stop(c, two_refusals(c), handoff=owner_handoff("\n".join([ONLY_A_SECTION, ONLY_B_SECTION])))
        check("owner waits same head (names both): a section that names both refused commands passes",
              stop_reason(proc) is None and proc.returncode == 0,
              "rc=%r reason: %r" % (proc.returncode, stop_reason(proc)))
    finally:
        c.cleanup()
    c = Case("ow_head_labels")
    try:
        reason = stop_reason(owner_stop(c, two_refusals(c), handoff=owner_handoff("none")))
        check("owner waits same head (blocks): a section of 'none' with two refusals blocks",
              reason is not None, "reason: %r" % reason)
        labels = re.findall(r"Bash `([^`]*)`", reason or "")
        check("owner waits same head (labels): the block labels the two refused commands with distinct text",
              len(labels) == 2 and labels[0] != labels[1], "labels: %r" % labels)
    finally:
        c.cleanup()


def case_owner_waits_odd_message_line_still_blocks():
    coordinator_scope(coord_refusal)
    c = Case("ow_odd_message")
    try:
        lines = as_coordinator(c) + [ODD_MESSAGE_LINE] + refused_act("tu-r", REFUSED_CMD)
        proc = owner_stop(c, lines, handoff=owner_handoff("none"))
        reason = stop_reason(proc)
        check("owner waits odd line: a transcript line whose message is a string does not switch the check off, "
              "so a coordinator's unnamed refusal after it blocks", reason is not None,
              "reason: %r stderr: %r" % (reason, (proc.stderr or "")[-200:]))
    finally:
        c.cleanup()


# --- owner waits: a name that is text inside another name ---------------------------------------
# The handoff check looks for each refused act's identifier as text in the section. The plain push is
# text inside the force push, so a section that names only the force push must still leave the plain
# push unnamed.
PUSH_PLAIN = "git push"
PUSH_FORCE = "git push --force origin main"
PUSH_PLAIN_LINE = "- Gate: `%s` waits for the owner's yes." % PUSH_PLAIN
PUSH_FORCE_LINE = "- Gate: `%s` waits for the owner's yes." % PUSH_FORCE


def two_pushes(c):
    """A coordinator's transcript with two unanswered refusals: a command, and a longer command that holds it as text."""
    return as_coordinator(c) + refused_act("tu-push", PUSH_PLAIN) + refused_act("tu-force", PUSH_FORCE)


def case_owner_waits_substring_act_blocks():
    coordinator_scope(two_pushes)
    check("owner waits substring (data): the first refused command is text inside the second",
          PUSH_FORCE.startswith(PUSH_PLAIN) and PUSH_PLAIN != PUSH_FORCE,
          "plain: %r force: %r" % (PUSH_PLAIN, PUSH_FORCE))
    c = Case("ow_substring_only_force")
    try:
        reason = stop_reason(owner_stop(c, two_pushes(c), handoff=owner_handoff(PUSH_FORCE_LINE)))
        check("owner waits substring: a section that names only `%s` does not name the refused `%s`, which "
              "it holds as text, so the Stop blocks on the plain push" % (PUSH_FORCE, PUSH_PLAIN),
              reason is not None and "Bash `%s`" % PUSH_PLAIN in reason and "Bash `%s`" % PUSH_FORCE not in reason,
              "reason: %r" % reason)
    finally:
        c.cleanup()
    c = Case("ow_substring_both")
    try:
        proc = owner_stop(c, two_pushes(c), handoff=owner_handoff("\n".join([PUSH_PLAIN_LINE, PUSH_FORCE_LINE])))
        check("owner waits substring (control): a section that names both refused commands passes",
              stop_reason(proc) is None and proc.returncode == 0,
              "rc=%r reason: %r" % (proc.returncode, stop_reason(proc)))
    finally:
        c.cleanup()


# --- owner waits: a command alone on its line -----------------------------------------------------
# A section line that holds only the refused command, with no backticks, names it: the whole line,
# with its list marker removed, is one entry. The same words as prose name no act, since the line is
# not the command.
PROSE_PUSH_LINE = "- git push waits for the owner's yes"


def case_owner_waits_alone_on_line_names_act():
    coordinator_scope(coord_refusal)
    for label, section in (("no marker", REFUSED_CMD), ("list marker", "- " + REFUSED_CMD)):
        c = Case("ow_alone_" + label.replace(" ", "_"))
        try:
            proc = owner_stop(c, coord_refusal(c), handoff=owner_handoff(section))
            check("owner waits alone on its line (%s): a section line that holds only the refused command names "
                  "it, so the Stop passes" % label,
                  stop_reason(proc) is None and proc.returncode == 0,
                  "rc=%r reason: %r" % (proc.returncode, stop_reason(proc)))
        finally:
            c.cleanup()


def case_owner_waits_prose_line_names_no_act():
    coordinator_scope(lambda c: coord_refusal(c, PUSH_PLAIN))
    c = Case("ow_prose_line")
    try:
        proc = owner_stop(c, coord_refusal(c, PUSH_PLAIN), handoff=owner_handoff(PROSE_PUSH_LINE))
        reason = stop_reason(proc)
        check("owner waits prose line (control): a section line of prose that holds `git push` as text does not "
              "name it, so the Stop blocks on the plain push",
              reason is not None and "Bash `%s`" % PUSH_PLAIN in reason,
              "rc=%r reason: %r" % (proc.returncode, reason))
    finally:
        c.cleanup()


# --------------------------------------------------------------------------- goal order
# Decision precompact-handoff, item 18. At a Stop the handoff's `## Goal` cites `#NNN` PRs in order. The
# hook prints one `systemMessage` line naming the first cited PR that is open and has no `--lane-lint <N>`
# process on this machine. It says nothing while a background command or agent runs, for an agent's own
# call, and for any read that fails. An OPEN or UNKNOWN read is reused for 300 s, a MERGED or CLOSED one
# for good. Each case runs the real hook as a subprocess, with a `gh` and a `ps` on PATH that answer from
# one fixture file and log each call, with time.time() fixed by GOAL_TEST_NOW, and with ci_wake.gh logging the
# timeout each read is given (GOAL_TEST_GH_LOG), so no case reads the real clock and none sleeps. The cases need a POSIX `ps`, so they do not run on Windows.
GOAL_NOW = 1800000000.0
GOAL_TTL = 300  # the TTL the decision names, not read from the code under test
GOAL_WINDOW = limits.limit("hook-read-silence-seconds")  # the silence window each gh read stops on; no total
GOAL_PS_BOUND = 5.0  # the seconds `ps` keeps: the hang stop reads `ps` itself, so it cannot stop a stuck one
GOAL_FOREVER = 10 * 365 * 24 * 3600  # an age no TTL reaches
GOAL_DEFAULT = "Merge in order: #101, then #102, then #103 (owner, 2026-11-22).\n"
GOAL_OPEN = {101: "open", 102: "open", 103: "open"}
GOAL_LINT_101 = "python3 /home/u/.claude/bin/merge --lane-lint 101"
# The head branch and sha each of the three default PRs has, with no two sharing a ref or a 7-digit sha prefix.
GOAL_HEADS = {101: ("lane-101", "a1b2c3d" + "0" * 33), 102: ("lane-102", "b2c3d4e" + "0" * 33),
              103: ("lane-103", "c3d4e5f" + "0" * 33)}
# The hook runs under this wrapper, which fixes time.time() and gives time.monotonic() a synthetic clock: it
# starts at 0 and moves only when a read costs time. A gh read costs fixture["read_costs"][i] seconds (the last
# cost repeats) and the `ps` fixture["ps_cost"]. A read longer than the timeout it was given ends at the timeout
# and fails as a timeout does. A read given `hang=` has no timeout: its cost never cuts it. When the clock reaches fixture["kill_at"], the hook is dead, as the harness kills a
# Stop hook at its timeout: no output, exit 137. Each read logs its kind, its start and its timeout; the first
# read also logs the nudge state file as it stood then (GOAL_TEST_STATE).
CLOCK_WRAPPER = "\n".join([
    "import json, os, runpy, subprocess, sys, threading, time",
    "NOW = float(os.environ['GOAL_TEST_NOW'])",
    "time.time = lambda: NOW",
    "sys.path.insert(0, os.path.dirname(os.path.abspath(sys.argv[1])))",
    "import ci_wake",
    "with open(os.environ['GOAL_FIXTURE'], encoding='utf-8') as f:",
    "    fx = json.load(f)",
    "clock = [0.0]",
    "time.monotonic = lambda: clock[0]",
    "log = os.environ['GOAL_TEST_GH_LOG']",
    "seen = {'gh': 0, 'first': False}",
    "def note(line):",
    "    with open(log, 'a', encoding='utf-8') as f:",
    "        f.write(line + '\\n')",
    "def begin(kind, timeout, hang=None):",
    "    if not seen['first']:",
    "        seen['first'] = True",
    "        try:",
    "            with open(os.environ['GOAL_TEST_STATE'], encoding='utf-8') as f:",
    "                note('state ' + f.read().replace('\\n', ' '))",
    "        except OSError:",
    "            note('state -')",
    "    note('%s %r %r %r' % (kind, clock[0], timeout, hang))",
    "def end(cost, timeout):",
    "    clock[0] += min(cost, timeout)",
    "    if clock[0] >= fx['kill_at']:",
    "        os._exit(137)",
    "    return cost > timeout",
    "real_gh = ci_wake.gh",
    "def gh(args, cwd, timeout=ci_wake.READ_TIMEOUT, hang=None):",
    "    if hang is not None:",
    "        timeout = None",
    "    begin('gh', timeout, hang)",
    "    out = real_gh(args, cwd, timeout) if hang is None else real_gh(args, cwd, hang=hang)",
    "    costs = fx.get('read_costs') or [0]",
    "    cost = costs[min(seen['gh'], len(costs) - 1)]",
    "    seen['gh'] += 1",
    "    if end(cost, float('inf') if timeout is None else timeout):",
    "        raise ci_wake.Unknown('gh %s timed out' % ' '.join(args[:2]))",
    "    return out",
    "ci_wake.gh = gh",
    "real_run = subprocess.run",
    "def run(cmd, *a, **kw):",
    "    if not (isinstance(cmd, list) and cmd[:2] == ['ps', '-axo']):",
    "        return real_run(cmd, *a, **kw)",
    "    begin('ps', kw.get('timeout'), kw.get('hang'))",
    "    out = real_run(cmd, *a, **kw)",
    "    if end(fx.get('ps_cost', 0), kw['timeout']):",
    "        raise subprocess.TimeoutExpired(cmd, kw['timeout'])",
    "    return out",
    "subprocess.run = run",
    "sys.argv = sys.argv[1:]",
    "runpy.run_path(sys.argv[0], run_name='__main__')",
]) + "\n"
# One body, two launchers (`gh` and `ps`). It reads the fixture named by GOAL_FIXTURE, logs the call, and answers:
# `ps` prints fixture["ps"] (exit 1 for ps_fail); `gh api .../pulls/N` prints a REST pull for fixture["prs"][N]
# (open, closed, merged) with the head fixture["heads"][N] = [ref, sha], and exits 1 for "fail" or a number the
# fixture does not hold. For "gone" it answers as gh does for a number no pull request has: HTTP 404.
GOAL_SHIM = "\n".join([
    "import json, os, re, sys",
    "fx = json.load(open(os.environ['GOAL_FIXTURE'], encoding='utf-8'))",
    "tool = os.path.basename(sys.argv[0])",
    "with open(fx['log'], 'a', encoding='utf-8') as f:",
    "    f.write(tool + ' ' + ' '.join(sys.argv[1:]) + '\\n')",
    "if tool == 'ps':",
    "    if fx.get('ps_fail'):",
    "        sys.exit(1)",
    "    print('\\n'.join(fx.get('ps', [])))",
    "    sys.exit(0)",
    "if fx.get('gh_fail'):",
    "    sys.stderr.write('gh: HTTP 500\\n')",
    "    sys.exit(1)",
    "if any('repos/%s/' % r in a for r in fx.get('hidden', []) for a in sys.argv[1:]):",
    "    print('{\"message\": \"Not Found\"}')",
    "    sys.stderr.write('gh: Not Found (HTTP 404)\\n')",
    "    sys.exit(1)",
    "def pull(number, state):",
    "    ref, sha = fx.get('heads', {}).get(number, ['lane', 'a' * 40])",
    "    return {'number': int(number), 'state': 'open' if state in ('open', 'draft') else 'closed',",
    "            'merged': state == 'merged', 'draft': state == 'draft', 'head': {'ref': ref, 'sha': sha},",
    "            'html_url': 'https://github.com/o/r/pull/' + number}",
    "if any(re.search(r'/pulls(\\?|$)', a) for a in sys.argv[1:]):",
    "    json.dump([pull(n, s) for n, s in fx['prs'].items() if s in ('open', 'draft')], sys.stdout)",
    "    sys.exit(0)",
    "number = sys.argv[-1].rsplit('/', 1)[-1]",
    "state = fx['prs'].get(number)",
    "if state in (None, 'fail'):",
    "    sys.stderr.write('gh: HTTP 500\\n')",
    "    sys.exit(1)",
    "if state == 'gone':",
    "    print('{\"message\": \"Not Found\"}')",
    "    sys.stderr.write('gh: Not Found (HTTP 404)\\n')",
    "    sys.exit(1)",
    "json.dump(pull(number, state), sys.stdout)",
]) + "\n"


def goal_handoff(goal, omit=()):
    """handoff_text with this body under `## Goal`."""
    return handoff_text(omit=omit).replace(SECTION_BODIES["Goal"], goal.rstrip("\n") + "\n", 1)


def goal_case(name):
    """A Case whose PATH holds a `gh` and a `ps` that read one fixture and log each call."""
    c = Case(name)
    c.fixture = os.path.join(c.root, "goal_fixture.json")
    c.calls = os.path.join(c.root, "goal_calls.log")
    c.timeouts = os.path.join(c.root, "goal_timeouts.log")
    c.extra_env["GOAL_FIXTURE"] = c.fixture
    for tool in ("gh", "ps"):
        put_shim(os.path.join(c.bin, tool), "#!%s\n%s" % (sys.executable, GOAL_SHIM))
    return c


def goal_calls(c, tool=None, needle=""):
    """How many logged calls there are: of this tool (gh, ps) when named, and holding this text."""
    if not os.path.isfile(c.calls):
        return 0
    with open(c.calls, "r", encoding="utf-8") as f:
        return sum(1 for ln in f if (tool is None or ln.startswith(tool + " ")) and needle in ln)


def nudge_hook_timeout():
    """The seconds the harness gives the Stop hook that runs `--nudge` before it kills it: its settings.json timeout,
    or the app's own command-hook limit when the entry sets none. None when settings.json holds no such hook."""
    with open(os.path.join(REPO_ROOT, "settings.json"), "r", encoding="utf-8") as f:
        stop = json.load(f).get("hooks", {}).get("Stop", [])
    found = [h.get("timeout") or limits.limit(limits.COMMAND_HOOK_ROW) for g in stop for h in g.get("hooks", [])
             if "swlshiv_precompaction.py" in h.get("command", "") and "--nudge" in h.get("command", "")]
    return found[0] if found else None


def goal_stop(c, prs, ps=(), handoff=goal_handoff(GOAL_DEFAULT), lines=None, extra=None, now=GOAL_NOW,
              ps_fail=False, active=False, lose_transcript=False, read_costs=(), ps_cost=0, size=None):
    """One Stop at the fixed time `now`. prs: {number: open | closed | merged | gone | fail}. handoff: the text
    (or bytes) to write, or None for no handoff file. lines: transcript lines after the first-turn entry. size:
    the context size the transcript's last entry holds, for a Stop that checkpoints (no lines then). read_costs
    and ps_cost: the synthetic seconds each gh read and the ps take (CLOCK_WRAPPER). The hook dies once the
    synthetic clock reaches the Stop hook's timeout."""
    put(c.fixture, json.dumps({"log": c.calls, "prs": {str(k): v for k, v in prs.items()}, "ps": list(ps),
                               "ps_fail": ps_fail, "read_costs": list(read_costs), "ps_cost": ps_cost,
                               "kill_at": nudge_hook_timeout() or 10 ** 9,
                               "heads": {str(k): list(v) for k, v in GOAL_HEADS.items()}}))
    if isinstance(handoff, bytes):
        put_bytes(c.handoff_path(), handoff)
    elif handoff is not None:
        put(c.handoff_path(), handoff)

    def via(args, payload):
        if lose_transcript:
            os.remove(payload["transcript_path"])
        env = c.env()
        env["GOAL_TEST_NOW"] = repr(float(now))
        env["GOAL_TEST_GH_LOG"] = c.timeouts
        env["GOAL_TEST_STATE"] = c.nudge_path()
        return subprocess.run([sys.executable, "-c", CLOCK_WRAPPER, MODULE] + list(args),
                              input=json.dumps(payload), capture_output=True, text=True, env=env, cwd=c.repo)

    if lines is None and size is None:
        lines = []
    return nudge(c, size or 0, active=active, lines=lines, extra=dict({"cwd": c.repo}, **(extra or {})), via=via)


def goal_message(proc):
    """The systemMessage a Stop run printed, or None."""
    try:
        obj = json.loads(proc.stdout or "")
    except ValueError:
        return None
    msg = obj.get("systemMessage") if isinstance(obj, dict) else None
    return msg if isinstance(msg, str) else None


def goal_named(proc):
    """The PR numbers the reminder line names, in order; None when the run printed no reminder."""
    msg = goal_message(proc)
    return None if msg is None else [int(n) for n in re.findall(r"#(\d+)", msg)]


def goal_spans(c):
    """Each read the Stop started, in order, as (kind, start, timeout, hang): kind gh or ps, start the synthetic clock
    when it began, timeout the total seconds it was given, hang the silence window it was given; None for neither."""
    if not os.path.isfile(c.timeouts):
        return []
    with open(c.timeouts, "r", encoding="utf-8") as f:
        rows = [ln.split() for ln in f if ln.split()[:1] in (["gh"], ["ps"])]
    return [(kind, float(start), *(None if v == "None" else float(v) for v in (timeout, hang)))
            for kind, start, timeout, hang in rows]


def goal_bounds(c, kind="gh"):
    """(timeout, hang) of each read of this kind the Stop started, in order."""
    return [(timeout, hang) for found, _start, timeout, hang in goal_spans(c) if found == kind]


def goal_state_at_first_read(c):
    """The nudge state file as the Stop's first read found it, as a dict; None when the file was not there yet
    (or the Stop made no read)."""
    if not os.path.isfile(c.timeouts):
        return None
    with open(c.timeouts, "r", encoding="utf-8") as f:
        for ln in f:
            if ln.startswith("state "):
                try:
                    return json.loads(ln[len("state "):])
                except ValueError:
                    return None
    return None


def goal_seed(c, entries):
    """Write the nudge state a earlier Stop would have left: {number: (state, age in seconds at GOAL_NOW)}."""
    put(c.nudge_path(), json.dumps({"goal_prs": {str(n): {"state": s, "at": GOAL_NOW - age}
                                                 for n, (s, age) in entries.items()}}))


def stall_fixtures():
    """hooks/test_stall_watch_stop.py, the one home of the record shapes scan_jobs reads."""
    # Importing it only defines helpers (its cases run from its own main), but it makes its scratch folder at import.
    # It gets this run's folder, so the run keeps one (test-temp-standard).
    own_run_folder = _test_temp.run_folder
    _test_temp.run_folder = lambda *a, **kw: RUN_FOLDER
    try:
        import test_stall_watch_stop as sw
    finally:
        _test_temp.run_folder = own_run_folder
    return sw


def goal_job_lines(closed=False, command="sleep 600", job="bgjob1"):
    """The transcript lines of one background shell job that still runs; with `closed`, its terminal notice too."""
    sw = stall_fixtures()
    records = sw.flagged(job, command=command) + ([sw.notice(job)] if closed else [])
    return [json.dumps(r) for r in records]


def monitor_lines(task, closed=False):
    """A persistent Monitor's call and result; with `closed`, its terminal notice too."""
    cid = "toolu_" + task
    records = [
        {"type": "assistant", "message": {"role": "assistant", "content": [
            {"type": "tool_use", "id": cid, "name": "Monitor", "input": {"command": "tail -f x", "persistent": True}}]}},
        {"type": "user", "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": cid, "content": "Monitor started (task %s)" % task}]},
         "toolUseResult": {"taskId": task, "timeoutMs": 0, "persistent": True}},
    ] + ([stall_fixtures().notice(task)] if closed else [])
    return [json.dumps(r) for r in records]


def goal_silent(label, proc):
    """No reminder line, exit 0, and no traceback: a read that cannot run says nothing and never raises."""
    msg = goal_message(proc)
    check("goal order %s: prints no reminder line" % label, msg is None, "message: %r" % msg)
    check("goal order %s: exits 0 and raises nothing" % label,
          proc.returncode == 0 and "Traceback" not in proc.stderr,
          "rc=%r stderr=%r" % (proc.returncode, proc.stderr[-300:]))


def goal_scope():
    """The scope, asserted before each subject: with this fixture and no lint, the Stop names #101. A subject
    that reads silent after this is silent for its own reason."""
    c = goal_case("goal_scope")
    try:
        proc = goal_stop(c, GOAL_OPEN)
        check("goal order scope: three open goal PRs and no lint: the Stop names the earliest, #101",
              goal_named(proc) == [101], "named: %r, stdout: %r, stderr: %r"
              % (goal_named(proc), proc.stdout[:200], proc.stderr[-200:]))
    finally:
        c.cleanup()


def case_goal_order_names_the_earliest_open_pr():
    goal_scope()
    rows = (
        ("the first cite is open", GOAL_DEFAULT, GOAL_OPEN, [101]),
        ("a merged first cite is passed over", GOAL_DEFAULT, {101: "merged", 102: "open", 103: "open"}, [102]),
        ("a closed first cite is passed over", GOAL_DEFAULT, {101: "closed", 102: "open", 103: "open"}, [102]),
        ("the order is the Goal's order, not the number's", "Merge #102 first, then #101.\n", GOAL_OPEN, [102]),
        ("a cite that comes twice counts once", "#102 now, #101 later, #102 again.\n", GOAL_OPEN, [102]),
        ("every cited PR is merged", GOAL_DEFAULT, {101: "merged", 102: "merged", 103: "merged"}, None),
        ("a first cite no PR has (a 404, such as an issue) is passed over", GOAL_DEFAULT,
         {101: "gone", 102: "open", 103: "open"}, [102]),
        ("every cite is a 404", GOAL_DEFAULT, {101: "gone", 102: "gone", 103: "gone"}, None),
        ("a 404 passes, but a failed read after it still stops the walk", GOAL_DEFAULT,
         {101: "gone", 102: "fail", 103: "open"}, None),
    )
    for label, goal, prs, want in rows:
        c = goal_case("goal_names")
        try:
            proc = goal_stop(c, prs, handoff=goal_handoff(goal), ps=["/usr/bin/vim notes.md", "gh pr view 101"])
            got = goal_named(proc)
            check("goal order names (%s): the line names %r" % (label, want), got == want,
                  "named: %r, stdout: %r" % (got, proc.stdout[:200]))
            msg = goal_message(proc)
            check("goal order names (%s): one line, exit 0" % label,
                  proc.returncode == 0 and (msg is None or "\n" not in msg.strip()),
                  "rc=%r message: %r" % (proc.returncode, msg))
            if want is None:
                check("goal order names (%s): no open PR, so no ps start" % label,
                      goal_calls(c, "ps") == 0, "ps calls: %d" % goal_calls(c, "ps"))
        finally:
            c.cleanup()
    unread = (
        ("a cite in another section is no Goal cite",
         handoff_text().replace(SECTION_BODIES["Next steps"], "Merge #101 first.\n")),
        ("a cite inside a fenced block is not read",
         goal_handoff("Plan:\n```\n#101\n```\nNothing else.\n")),
        ("a Goal with no cite", goal_handoff("Ship the check, with no PR yet.\n")),
        ("no Goal section", handoff_text(omit=("Goal",)).replace(SECTION_BODIES["Next steps"], "Merge #101.\n")),
    )
    for label, text in unread:
        c = goal_case("goal_unread")
        try:
            goal_silent("names (%s)" % label, goal_stop(c, GOAL_OPEN, handoff=text))
        finally:
            c.cleanup()


def case_goal_order_skips_a_pr_with_a_lint_running():
    goal_scope()
    rows = (
        ("a lint on #101", [GOAL_LINT_101], [102]),
        ("a lint wrapped in verdict, with more flags", ["verdict merge --lane-lint 101 --touched-tests"], [102]),
        ("lints on #101 and #102", [GOAL_LINT_101, "merge --lane-lint 102"], [103]),
        ("lints on all three", [GOAL_LINT_101, "merge --lane-lint 102", "merge --lane-lint 103"], None),
        ("a lint on a later PR only", ["merge --lane-lint 102"], [101]),
        ("a lint on #1010, which only starts with 101", ["merge --lane-lint 1010"], [101]),
        ("a lint on #10, which 101 only ends with", ["merge --lane-lint 10"], [101]),
        ("a process that holds the number but no lint flag", ["gh pr view 101", "vim lane-lint 101"], [101]),
        ("a lint by the head branch of #101", ["merge --lane-lint lane-101"], [102]),
        ("a lint by origin/ and the head branch of #101", ["merge --lane-lint origin/lane-101"], [102]),
        ("a lint by a 7-digit prefix of the head sha of #101", ["merge --lane-lint " + GOAL_HEADS[101][1][:7]], [102]),
        ("a lint by the whole head sha of #101", ["merge --lane-lint " + GOAL_HEADS[101][1]], [102]),
        ("a lint by the head branch of #102 only", ["merge --lane-lint lane-102"], [101]),
        ("a lint by a 7-digit prefix of the head sha of #102 only", ["merge --lane-lint " + GOAL_HEADS[102][1][:7]],
         [101]),
        ("a lint by a 6-digit prefix of the head sha of #101, too short to name it",
         ["merge --lane-lint " + GOAL_HEADS[101][1][:6]], [101]),
        ("a lint by a branch no cited PR has", ["merge --lane-lint lane-999"], [101]),
    )
    for label, ps, want in rows:
        c = goal_case("goal_lint")
        try:
            proc = goal_stop(c, GOAL_OPEN, ps=ps)
            got = goal_named(proc)
            check("goal order lint (%s): the line names %r" % (label, want), got == want,
                  "named: %r, stdout: %r" % (got, proc.stdout[:200]))
            check("goal order lint (%s): one ps start for the whole Stop" % label, goal_calls(c, "ps") == 1,
                  "ps calls: %d" % goal_calls(c, "ps"))
        finally:
            c.cleanup()


def case_goal_order_bounds_each_gh_read():
    goal_scope()
    c = goal_case("goal_bound")
    try:
        proc = goal_stop(c, {101: "merged", 102: "merged", 103: "open"}, read_costs=[7.0])
        got = goal_bounds(c)
        check("goal order bound: three gh reads that each take 7 s are all used: the line names #103",
              goal_named(proc) == [103], "named: %r, (timeout, hang): %r" % (goal_named(proc), got))
        check("goal order bound: each gh read gets the hook's silence window and no total time",
              got == [(None, GOAL_WINDOW)] * 3, "(timeout, hang): %r" % (got,))
    finally:
        c.cleanup()


def case_goal_order_is_silent_while_work_runs():
    goal_scope()
    rows = (
        ("a background job still runs", dict(lines=goal_job_lines())),
        ("the payload is an agent's (agent_id)", dict(extra={"agent_id": "a1b2c3"})),
        ("the Stop is a stop_hook_active re-run", dict(active=True)),
    )
    for label, kw in rows:
        c = goal_case("goal_busy")
        try:
            goal_silent(label, goal_stop(c, GOAL_OPEN, **kw))
            check("goal order (%s): makes no gh read and starts no ps" % label,
                  goal_calls(c) == 0, "calls: %d" % goal_calls(c))
        finally:
            c.cleanup()
    c = goal_case("goal_busy_done")
    try:
        proc = goal_stop(c, GOAL_OPEN, lines=goal_job_lines(closed=True))
        check("goal order (the same job, closed by its terminal notice): the line names #101 again",
              goal_named(proc) == [101], "named: %r, stdout: %r" % (goal_named(proc), proc.stdout[:200]))
    finally:
        c.cleanup()


def case_goal_order_names_the_pr_while_only_mail_wait_runs():
    goal_scope()
    c = goal_case("goal_mail_wait")
    try:
        proc = goal_stop(c, GOAL_OPEN, lines=goal_job_lines(command="~/.claude/bin/mail wait"))
        check("goal order (the only background job is a lone mail wait): the line names #101",
              goal_named(proc) == [101], "named: %r, stdout: %r, stderr: %r"
              % (goal_named(proc), proc.stdout[:200], proc.stderr[-200:]))
    finally:
        c.cleanup()


def case_goal_order_is_silent_when_a_read_fails():
    goal_scope()
    rows = (
        ("no handoff file", dict(handoff=None)),
        ("an unreadable transcript", dict(lose_transcript=True)),
        ("a handoff that is not UTF-8", dict(handoff=b"## Goal\n\xff\xfe #101 not UTF-8\n")),
        ("the PR read fails", dict(prs={101: "fail", 102: "open", 103: "open"})),
        ("the earliest PR read fails and a later one is open: the later one is not named",
         dict(prs={101: "fail", 102: "open"})),
        ("ps cannot run", dict(ps_fail=True)),
    )
    for label, kw in rows:
        c = goal_case("goal_fail")
        try:
            args = dict(prs=GOAL_OPEN)
            args.update(kw)
            goal_silent(label, goal_stop(c, args.pop("prs"), **args))
        finally:
            c.cleanup()


def case_goal_order_caches_each_read():
    goal_scope()
    merged_101 = {101: "merged", 102: "open", 103: "open"}
    c = goal_case("goal_hit")
    try:
        first = goal_stop(c, GOAL_OPEN)
        reads = goal_calls(c, "gh")
        check("goal order cache (fresh hit): the first Stop names #101 after one gh read",
              goal_named(first) == [101] and reads == 1, "named: %r, gh reads: %d" % (goal_named(first), reads))
        second = goal_stop(c, merged_101, now=GOAL_NOW + 10)  # only the cache can still say #101 is open
        check("goal order cache (fresh hit): a Stop 10 s later answers from the cache and makes no gh read",
              goal_named(second) == [101] and goal_calls(c, "gh") == reads,
              "named: %r, gh reads: %d" % (goal_named(second), goal_calls(c, "gh")))
    finally:
        c.cleanup()
    for age, label, want_named, want_reads in (
            (GOAL_TTL - 1, "an OPEN read 299 s old is fresh", [101], 0),
            (GOAL_TTL, "an OPEN read 300 s old is stale", [102], 2)):
        c = goal_case("goal_ttl")
        try:
            goal_seed(c, {101: ("OPEN", age)})
            proc = goal_stop(c, merged_101)
            check("goal order cache (TTL): %s: the line names %r" % (label, want_named),
                  goal_named(proc) == want_named, "named: %r, stdout: %r" % (goal_named(proc), proc.stdout[:200]))
            check("goal order cache (TTL): %s: %d gh read(s)" % (label, want_reads),
                  goal_calls(c, "gh") == want_reads, "gh reads: %d" % goal_calls(c, "gh"))
        finally:
            c.cleanup()
    for kept in ("MERGED", "CLOSED"):
        c = goal_case("goal_kept")
        try:
            goal_seed(c, {101: (kept, GOAL_FOREVER)})
            proc = goal_stop(c, GOAL_OPEN)  # the fixture says #101 is open: a kept read must not be re-read
            check("goal order cache (%s kept): a %s read from years ago is never read again, so #102 is named"
                  % (kept, kept), goal_named(proc) == [102] and goal_calls(c, "gh", "pulls/101") == 0,
                  "named: %r, reads of #101: %d" % (goal_named(proc), goal_calls(c, "gh", "pulls/101")))
        finally:
            c.cleanup()
    c = goal_case("goal_unknown")
    try:
        first = goal_stop(c, {101: "fail"})
        second = goal_stop(c, GOAL_OPEN, now=GOAL_NOW + 10)  # the network is back, but the failed read is kept
        check("goal order cache (failed read): a failed read says nothing, and the next Stop within the TTL "
              "makes no new read", goal_named(first) is None and goal_named(second) is None
              and goal_calls(c, "gh") == 1,
              "named: %r, %r, gh reads: %d" % (goal_named(first), goal_named(second), goal_calls(c, "gh")))
        third = goal_stop(c, GOAL_OPEN, now=GOAL_NOW + GOAL_TTL)
        check("goal order cache (failed read): after the TTL it reads again and names #101",
              goal_named(third) == [101] and goal_calls(c, "gh") == 2,
              "named: %r, gh reads: %d" % (goal_named(third), goal_calls(c, "gh")))
    finally:
        c.cleanup()


def case_goal_order_keeps_a_refreshed_read():
    """A read made while the nudge state already holds a cache must reach the state file, or the next Stop
    reads it again, and the TTL saves nothing."""
    goal_scope()
    merged_101 = {101: "merged", 102: "open", 103: "open"}
    c = goal_case("goal_refresh")
    try:
        goal_stop(c, GOAL_OPEN)
        goal_stop(c, GOAL_OPEN, now=GOAL_NOW + GOAL_TTL + 1)  # the OPEN read is stale: one new read
        reads = goal_calls(c, "gh")
        proc = goal_stop(c, merged_101, now=GOAL_NOW + GOAL_TTL + 2)  # fresh against the new read
        check("goal order cache (refresh): the stale read, read again, is kept: the next Stop makes no gh read",
              goal_named(proc) == [101] and goal_calls(c, "gh") == reads,
              "named: %r, gh reads: %d, before: %d" % (goal_named(proc), goal_calls(c, "gh"), reads))
    finally:
        c.cleanup()
    c = goal_case("goal_newcite")
    try:
        both = goal_handoff("Merge #101, then #102.\n")
        goal_stop(c, {101: "merged", 102: "open"}, handoff=goal_handoff("Merge #101.\n"))
        goal_stop(c, {101: "merged", 102: "open"}, handoff=both, now=GOAL_NOW + 1)  # #102 is new to the cache
        reads = goal_calls(c, "gh")
        proc = goal_stop(c, {101: "merged", 102: "merged"}, handoff=both, now=GOAL_NOW + 2)
        check("goal order cache (new cite): a PR read for the first time beside a stored cache is kept too",
              goal_named(proc) == [102] and goal_calls(c, "gh") == reads,
              "named: %r, gh reads: %d, before: %d" % (goal_named(proc), goal_calls(c, "gh"), reads))
    finally:
        c.cleanup()


def case_goal_order_reads_at_most_ten_prs():
    goal_scope()
    cites = list(range(201, 213))  # twelve cites: a full-size Goal
    prs = {n: "merged" for n in cites}
    prs[212] = "open"
    c = goal_case("goal_cap")
    try:
        proc = goal_stop(c, prs, handoff=goal_handoff("Merge " + ", ".join("#%d" % n for n in cites) + ".\n"))
        check("goal order cap: twelve cites make ten gh reads, and no more", goal_calls(c, "gh") == 10,
              "gh reads: %d" % goal_calls(c, "gh"))
        check("goal order cap: each of the ten reads has the silence window and no total time",
              goal_bounds(c) == [(None, GOAL_WINDOW)] * 10, "(timeout, hang): %r" % (goal_bounds(c),))
        goal_silent("cap (the first ten are merged)", proc)
        check("goal order cap: no open PR is found, so no ps start", goal_calls(c, "ps") == 0,
              "ps calls: %d" % goal_calls(c, "ps"))
    finally:
        c.cleanup()


def case_goal_order_rides_a_block_and_never_blocks_alone():
    goal_scope()
    c = goal_case("goal_alone")
    try:
        proc = goal_stop(c, GOAL_OPEN)
        obj = json.loads(proc.stdout or "{}")
        check("goal order alone: the reminder is no block and sets no exit code",
              proc.returncode == 0 and "decision" not in obj and goal_named(proc) == [101],
              "rc=%r stdout: %r" % (proc.returncode, proc.stdout[:200]))
    finally:
        c.cleanup()
    c = goal_case("goal_block")
    try:
        install_prompt(c, prompt_source())
        proc = goal_stop(c, GOAL_OPEN, handoff=goal_handoff(GOAL_DEFAULT, omit=("Next steps",)))
        check("goal order beside a block (control): the handoff with no Next steps blocks",
              block_reason(proc) is not None, "stdout: %r" % proc.stdout[:200])
        check("goal order beside a block: the same JSON object carries the line, and the exit code stays 0",
              goal_named(proc) == [101] and proc.returncode == 0,
              "named: %r, rc=%r, stdout: %r" % (goal_named(proc), proc.returncode, proc.stdout[:200]))
    finally:
        c.cleanup()


def case_goal_order_caches_a_cite_no_pr_has():
    goal_scope()
    handoff = goal_handoff("Merge #101, then #102.\n")
    c = goal_case("goal_notpr")
    try:
        first = goal_stop(c, {101: "gone", 102: "open"}, handoff=handoff)
        check("goal order cache (404): #101 is no PR, so it is passed over: the line names #102 after two gh reads",
              goal_named(first) == [102] and goal_calls(c, "gh") == 2,
              "named: %r, gh reads: %d" % (goal_named(first), goal_calls(c, "gh")))
        # The fixture now calls #101 open: only the cache can still say it is no PR.
        second = goal_stop(c, {101: "open", 102: "open"}, handoff=handoff, now=GOAL_NOW + 10)
        check("goal order cache (404 kept): a Stop 10 s later makes no new read of #101 and still names #102",
              goal_named(second) == [102] and goal_calls(c, "gh", "pulls/101") == 1,
              "named: %r, reads of #101: %d" % (goal_named(second), goal_calls(c, "gh", "pulls/101")))
        third = goal_stop(c, {101: "open", 102: "open"}, handoff=handoff, now=GOAL_NOW + GOAL_TTL)
        check("goal order cache (404 expires): at the TTL #101 is read again, and now it is named",
              goal_named(third) == [101] and goal_calls(c, "gh", "pulls/101") == 2,
              "named: %r, reads of #101: %d" % (goal_named(third), goal_calls(c, "gh", "pulls/101")))
    finally:
        c.cleanup()


def case_goal_order_reads_share_no_total():
    goal_scope()
    cites = list(range(301, 307))
    goal = "Merge " + ", ".join("#%d" % n for n in cites) + ".\n"
    prs = {n: "merged" for n in cites[:-1]}
    prs[cites[-1]] = "open"
    c = goal_case("goal_no_total")
    try:
        proc = goal_stop(c, prs, handoff=goal_handoff(goal), read_costs=[2.5])  # six reads, 15 s in all
        check("goal order total: five merged cites at 2.5 s a read and #306 open behind them: the line names #306 "
              "after six reads", goal_named(proc) == [306] and len(goal_bounds(c)) == 6,
              "named: %r, gh reads: %r" % (goal_named(proc), goal_bounds(c)))
    finally:
        c.cleanup()


def case_goal_order_ps_keeps_its_own_bound():
    goal_scope()
    handoff = goal_handoff("Merge #311, then #312.\n")
    c = goal_case("goal_ps")
    try:
        proc = goal_stop(c, {311: "merged", 312: "open"}, handoff=handoff, read_costs=[5.0, 5.0])
        check("goal order ps: after two 5 s gh reads the ps still starts, with its own 5 s",
              goal_bounds(c, "ps") == [(GOAL_PS_BOUND, None)], "ps (timeout, hang): %r" % (goal_bounds(c, "ps"),))
        check("goal order ps: the line names #312", goal_named(proc) == [312],
              "named: %r, stdout: %r" % (goal_named(proc), proc.stdout[:200]))
    finally:
        c.cleanup()


def case_goal_order_slow_reads_never_cost_a_block():
    goal_scope()
    hook = nudge_hook_timeout()
    cost = 4.0  # each read
    ok = isinstance(hook, (int, float)) and hook > 10 * cost
    check("goal order blocks (scope): the nudge Stop hook gets more time than ten 4 s reads", ok,
          "timeout: %r" % (hook,))
    if not ok:
        return
    cites = list(range(401, 413))  # twelve cites, all merged: the walk reads on to its cap of ten
    handoff = goal_handoff("Merge " + ", ".join("#%d" % n for n in cites) + ".\n")
    prs = {n: "merged" for n in cites}
    rows = (
        ("the checkpoint block", lambda c: dict(size=210000), "Rewrite your handoff at"),
        ("the owner-wait block", lambda c: dict(lines=coord_refusal(c, PUSH_PLAIN)), "Bash `%s`" % PUSH_PLAIN),
    )
    for label, kw, text in rows:
        c = goal_case("goal_block_fast")
        try:
            reason = stop_reason(goal_stop(c, prs, handoff=handoff, **kw(c)))
            check("goal order blocks (%s, control): with instant reads the Stop blocks and names it" % label,
                  reason is not None and text in reason, "reason: %r" % (reason,))
        finally:
            c.cleanup()
        c = goal_case("goal_block_slow")
        try:
            proc = goal_stop(c, prs, handoff=handoff, read_costs=[cost], **kw(c))
            reason = stop_reason(proc)
            check("goal order blocks (%s): with 4 s reads the Stop still blocks and names it" % label,
                  reason is not None and text in reason and proc.returncode == 0,
                  "rc=%r, reason: %r, stderr: %r" % (proc.returncode, reason, proc.stderr[-200:]))
            check("goal order blocks (%s): no total cuts the walk: all ten reads are made" % label,
                  len(goal_bounds(c)) == 10, "gh reads: %r" % (goal_bounds(c),))
            if label == "the checkpoint block":
                check("goal order blocks (%s): the checkpoint is recorded, so the next Stop does not repeat it" % label,
                      stored_bucket(c) == 0, "stored bucket: %r" % (stored_bucket(c),))
        finally:
            c.cleanup()


def case_goal_order_writes_state_before_its_reads():
    goal_scope()
    c = goal_case("goal_state_first")
    try:
        proc = goal_stop(c, GOAL_OPEN, size=210000)
        reason = stop_reason(proc)
        check("goal order state (control): a Stop at 210k blocks for a checkpoint and the reminder still names #101",
              reason is not None and "Rewrite your handoff at" in reason and goal_named(proc) == [101],
              "reason: %r, named: %r" % (reason, goal_named(proc)))
        seen = goal_state_at_first_read(c)
        check("goal order state: the checkpoint is in the nudge state file before the reminder makes its first read",
              isinstance(seen, dict) and seen.get("bucket") == 0, "state file at the first read: %r" % (seen,))
    finally:
        c.cleanup()


def run_goal_order_cases():
    if os.name == "nt":
        print("SKIP: goal order cases need a POSIX ps")
        return
    case_goal_order_names_the_earliest_open_pr()
    case_goal_order_skips_a_pr_with_a_lint_running()
    case_goal_order_bounds_each_gh_read()
    case_goal_order_is_silent_while_work_runs()
    case_goal_order_names_the_pr_while_only_mail_wait_runs()
    case_goal_order_is_silent_when_a_read_fails()
    case_goal_order_caches_each_read()
    case_goal_order_keeps_a_refreshed_read()
    case_goal_order_reads_at_most_ten_prs()
    case_goal_order_rides_a_block_and_never_blocks_alone()
    case_goal_order_caches_a_cite_no_pr_has()
    case_goal_order_reads_share_no_total()
    case_goal_order_ps_keeps_its_own_bound()
    case_goal_order_slow_reads_never_cost_a_block()
    case_goal_order_writes_state_before_its_reads()


def case_f3_audit_brief_done_names_answered_items():
    """F3, the brief wording: the audit brief's DONE line counts an item as done when its work landed on main, or when
    its question or feedback id is answered, closed or withdrawn (the consultant's pick, undoable). Only questions and
    feedback ids can be answered, so the line scopes that word to them. Red on the old brief, whose DONE line says
    "the item" and so counts any kind of item as answered. --audit-brief prints the brief, with the payload's transcript
    path."""
    c = Case("f3-brief")
    try:
        p = c.run(["--audit-brief"], {"session_id": c.session_id, "hook_event_name": "PreCompact",
                                      "transcript_path": os.path.join(c.repo, "transcript.jsonl"), "cwd": c.repo})
        check("F3: --audit-brief exits 0", p.returncode == 0, "rc=%r err=%r" % (p.returncode, p.stderr[-160:]))
        text = " ".join(p.stdout.split())
        phrase = ("DONE: handoff lines whose work landed on main, or whose question or feedback id is answered, "
                  "closed or withdrawn.")
        check("F3: the audit brief's DONE line scopes answered, closed or withdrawn to questions and feedback ids",
              phrase in text, "the DONE line says %r" % text[text.find("DONE:"):][:140])
    finally:
        c.cleanup()


def case_old_path_forwards_run_and_import():
    """The old path, hooks/precompact_handoff.py, is a forwarding shim kept for one release: installed settings still
    run it by that path, and loaded hooks still import it by that name. Run half: a reorient run by the old path exits 0
    and prints what the new script prints, which first names the prompt file (the marker, checked before the compare).
    Import half: `import precompact_handoff` runs, and returns the new module itself."""
    c = Case("old-path")
    new_path = os.path.join(HERE, "swlshiv_precompaction.py")
    old_path = os.path.join(HERE, "precompact_handoff.py")
    try:
        tpath = os.path.join(c.root, "transcript.jsonl")
        write_transcript(tpath, [transcript_line("user", [{"type": "text", "text": "hello"}])])
        c.run_precompact(tpath)  # a real PreCompact run first, so the reorient has a digest to name
        payload = {"session_id": c.session_id, "hook_event_name": "SessionStart", "source": "compact",
                   "cwd": c.repo}
        runs = {}
        for label, path in (("new", new_path), ("old", old_path)):
            runs[label] = subprocess.run([sys.executable, path, "--reorient"], input=json.dumps(payload),
                                         capture_output=True, text=True, env=c.env(), cwd=c.repo)
        new_out = runs["new"].stdout or ""
        check("old-path: the new script names the prompt file on reorient, so the compare has a marker",
              c.prompt_path() in new_out, "stdout: %r" % new_out)
        check("old-path: a reorient run by the old path exits 0, as the new script does",
              runs["old"].returncode == 0,
              "rc=%r stderr=%r" % (runs["old"].returncode, runs["old"].stderr[-300:]))
        check("old-path: a reorient run by the old path prints what the new script prints",
              (runs["old"].stdout or "") == new_out,
              "old: %r new: %r" % (runs["old"].stdout, new_out))
        code = ("import sys\n"
                "sys.path.insert(0, sys.argv[1])\n"
                "import precompact_handoff as old\n"
                "import swlshiv_precompaction as new\n"
                "print('imported')\n"
                "print('same module' if old is new else 'different modules')\n")
        imp = subprocess.run([sys.executable, "-c", code, HERE], capture_output=True, text=True,
                             env=c.env(), cwd=c.repo)
        check("old-path: `import precompact_handoff` runs and returns",
              imp.returncode == 0 and "imported" in (imp.stdout or ""),
              "rc=%r stdout=%r stderr=%r" % (imp.returncode, imp.stdout, imp.stderr[-300:]))
        check("old-path: `import precompact_handoff` returns the new module itself",
              "same module" in (imp.stdout or ""), "stdout: %r" % imp.stdout)
    finally:
        c.cleanup()


def call_line(name, given, uid="tu1", side=False):
    """A transcript line holding one tool_use call, as the main session (or a sidechain agent) makes it."""
    rec = json.loads(transcript_line("assistant", [{"type": "tool_use", "id": uid, "name": name, "input": given}]))
    rec["isSidechain"] = side
    return json.dumps(rec)


def case_source_tokens_take_a_six_digit_run_id():
    """A run or job id of six digits or more is a Source token, so the stamp it backs needs a read that holds the id
    (decision precompact-handoff; the question's Based on line reads the same tokens). A five-digit number is no token."""
    mod = under_test()
    tokens = mod.source_tokens("run 123456 is green")
    check("run id: a six-digit run id is a source token", "123456" in tokens, "tokens: %r" % (tokens,))
    check("run id: a five-digit number after run is no token", not mod.source_tokens("run 12345 is green"),
          "tokens: %r" % (mod.source_tokens("run 12345 is green"),))
    stamp = ("## Working premises\n- P1 [measured] The lint job passed. Source: run 123456. "
             "Checked 2026-12-01.\n")
    c = Case("runid")
    try:
        handoff = os.path.join(c.repo, "handoff.md")
        need = mod.stamp_changes("", stamp)  # glossary-ok: calls the existing stamp_changes
        other = os.path.join(c.root, "other.jsonl")
        write_transcript(other, [call_line("Read", {"file_path": "docs/todo.md"}, uid="tu8")])
        held = os.path.join(c.root, "held.jsonl")
        write_transcript(held, [call_line("Bash", {"command": "gh run view 123456"}, uid="tu9")])
        check("run id: a read of another file does not back the stamp that names run 123456",
              mod.backed_premises(other, need, handoff) == set(), "need %r, backed %r"
              % (need, mod.backed_premises(other, need, handoff)))
        check("run id: a read that holds the id backs the stamp",
              mod.backed_premises(held, need, handoff) == {"P1"}, "need %r" % (need,))
    finally:
        c.cleanup()


def boundary_line():
    """A compact_boundary record, the transcript's compaction marker."""
    return json.dumps({"type": "system", "subtype": "compact_boundary"})


def case_backed_premises_forgets_reads_before_a_compact_boundary():
    """backed_premises: a read before a compact boundary does not back a premise after it, and a read after it does.
    The pin fails when the boundary stops clearing the set."""
    mod = under_test()
    stamp = "## Working premises\n- P1 [read] The lint job passed. Source: docs/todo.md. Checked 2026-12-01.\n"
    need = mod.stamp_changes("", stamp)  # glossary-ok: calls the existing stamp_changes
    read = call_line("Read", {"file_path": "docs/todo.md"}, uid="tb1")
    c = Case("boundary")
    try:
        handoff = os.path.join(c.repo, "handoff.md")
        before = os.path.join(c.root, "before.jsonl")
        write_transcript(before, [read, boundary_line()])
        after = os.path.join(c.root, "after.jsonl")
        write_transcript(after, [boundary_line(), read])
        got = mod.backed_premises(before, need, handoff)
        check("compact boundary: a read before the boundary does not back the premise", got == set(),
              "backed %r" % (got,))
        got = mod.backed_premises(after, need, handoff)
        check("compact boundary: a read after the boundary backs the premise", got == {"P1"}, "backed %r" % (got,))
    finally:
        c.cleanup()


def case_read_call_texts_counts_only_the_sessions_reads_after_a_boundary():
    """read_call_texts, the one reader of what the session read (backed_premises and the question's Based on line):
    a read before a compact boundary is cleared, and an agent's read, a failed read and a shell call that writes are
    not evidence; a number field of a read's input is part of its text. Head-only: the function is the PR's, so main
    has no name to call."""
    mod = under_test()
    lines = [call_line("Read", {"file_path": "docs/old.md"}, uid="ra1"), boundary_line(),
             call_line("Read", {"file_path": "docs/new.md"}, uid="ra2"),
             call_line("Read", {"file_path": "docs/agent.md"}, uid="ra3", side=True),
             call_line("Read", {"file_path": "docs/failed.md"}, uid="ra4"),
             tool_result("boom", "2026-12-01T10:00:00Z", is_error=True, tool_use_id="ra4"),
             call_line("Bash", {"command": "sed -i 's/a/b/' docs/write.md"}, uid="ra5"),
             call_line("Bash", {"command": "cat docs/shell.md"}, uid="ra6"),
             call_line("mcp__github__pull_request_read", {"owner": "swlshiv", "repo": "claude-settings", "pullNumber": 4744},
                       uid="ra7")]
    texts = mod.read_call_texts([json.loads(line) for line in lines])
    joined = "\n".join(texts)
    check("read texts: a read before the compact boundary is cleared", "docs/old.md" not in joined,
          "texts %r" % (texts,))
    check("read texts: a number field of a read's input is text, so it can back a PR number", "4744" in joined,
          "texts %r" % (texts,))
    check("read texts: a read after the compact boundary is evidence", "docs/new.md" in joined, "texts %r" % (texts,))
    check("read texts: an agent's read is not evidence", "docs/agent.md" not in joined, "texts %r" % (texts,))
    check("read texts: a failed read is not evidence", "docs/failed.md" not in joined, "texts %r" % (texts,))
    check("read texts: a shell call that writes is not evidence", "sed -i" not in joined, "texts %r" % (texts,))
    check("read texts: a shell call that only reads is evidence", "docs/shell.md" in joined, "texts %r" % (texts,))


def case_read_call_texts_skips_a_read_of_the_named_path():
    """read_call_texts with skip: a Read of the skipped path (the handoff itself) is not evidence, and a Read of
    another path is. Head-only, as the case above."""
    mod = under_test()
    lines = [call_line("Read", {"file_path": "/repo/handoff.md"}, uid="rs1"),
             call_line("Read", {"file_path": "docs/todo.md"}, uid="rs2")]
    texts = mod.read_call_texts([json.loads(line) for line in lines], skip="/repo/handoff.md")
    joined = "\n".join(texts)
    check("skip path: a read of the skipped path is not evidence", "handoff.md" not in joined, "texts %r" % (texts,))
    check("skip path: a read of another path is evidence", "docs/todo.md" in joined, "texts %r" % (texts,))


def case_read_call_texts_failed_probe_is_out_by_default():
    """read_call_texts with the default failed_probes: a failed PATH probe (`command -v ruff`) is not evidence, so the
    handoff's Checked stamp and the question's Based on line read as they did before the flag. A successful probe in
    the same transcript stays in: the control that the reader does read a probe."""
    mod = under_test()
    lines = [call_line("Bash", {"command": "command -v ruff"}, uid="fp1"),
             tool_result("", "2026-12-01T10:00:00Z", is_error=True, tool_use_id="fp1"),
             call_line("Bash", {"command": "command -v black"}, uid="fp2"),
             tool_result("/usr/bin/black", "2026-12-01T10:00:01Z", is_error=False, tool_use_id="fp2")]
    texts = mod.read_call_texts([json.loads(line) for line in lines])
    check("failed probe by default: a failed command -v ruff is out of the read texts",
          not any("ruff" in text for text in texts), "texts %r" % (texts,))
    check("failed probe by default: a successful command -v black is in the read texts (the control)",
          "command -v black" in texts, "texts %r" % (texts,))


def case_read_call_texts_failed_probes_keeps_no_other_failed_shell_call():
    """read_call_texts with failed_probes True (the reply judge's absence check): a failed PATH probe is kept, and a
    failed shell call that is no PATH probe (`pytest`, exit 1) stays out. The probe match is the gate, not the flag
    alone. Head-only: failed_probes is this PR's, so main has no such keyword."""
    mod = under_test()
    lines = [call_line("Bash", {"command": "pytest hooks/test_precompact_handoff.py"}, uid="fq1"),
             tool_result("1 failed (exit 1)", "2026-12-01T10:00:00Z", is_error=True, tool_use_id="fq1"),
             call_line("Bash", {"command": "command -v ruff"}, uid="fq2"),
             tool_result("", "2026-12-01T10:00:01Z", is_error=True, tool_use_id="fq2")]
    texts = mod.read_call_texts([json.loads(line) for line in lines], failed_probes=True)
    check("failed probes flag: a failed command -v ruff is kept (the control)",
          "command -v ruff" in texts, "texts %r" % (texts,))
    check("failed probes flag: a failed pytest run (exit 1) is out of the read texts",
          not any("pytest" in text for text in texts), "texts %r" % (texts,))


def case_read_call_texts_failed_module_version_is_no_path_probe():
    """read_call_texts with failed_probes True: a failed `python -m ruff --version` asks Python for a module. It is no
    PATH probe, so its failure proves nothing about a tool on PATH, and it stays out. A failed `ruff --version` is the
    tool's own PATH probe and stays in. Head-only: failed_probes is this PR's, so main has no such keyword."""
    mod = under_test()
    lines = [call_line("Bash", {"command": "python -m ruff --version"}, uid="fm1"),
             tool_result("No module named ruff", "2026-12-01T10:00:00Z", is_error=True, tool_use_id="fm1"),
             call_line("Bash", {"command": "ruff --version"}, uid="fm2"),
             tool_result("ruff: command not found", "2026-12-01T10:00:01Z", is_error=True, tool_use_id="fm2")]
    texts = mod.read_call_texts([json.loads(line) for line in lines], failed_probes=True)
    check("module version probe: a failed python -m ruff --version is out of the read texts",
          not any("python -m ruff" in text for text in texts), "texts %r" % (texts,))
    check("module version probe: a failed ruff --version is kept as a PATH probe",
          "ruff --version" in texts, "texts %r" % (texts,))


# --------------------------------------------------------------------------- the cut file (decision precompact-handoff, item 16)
# A handoff write's removed lines go to the cut file, which the audit reads through the dropped list. The file keeps every
# line: a size cap taken from the handoff's own limit would leave out lines the audit needs.

CUT_ROWS_SRC = "\n".join([
    "import json, sys",
    "sys.path.insert(0, sys.argv[1])",
    "import reread_check",
    "import swlshiv_precompaction as ph",
    "if sys.argv[2] == 'few':",
    "    rows = [['Work in flight', 'lane:cut-row-%d' % i] for i in range(3)]",
    "else:",
    "    # Rows until their bytes pass twice the handoff size limit: estimate_tokens is about 7 bytes for 2 tokens.",
    "    rows, size, i = [], 0, 0",
    "    while size < 2 * reread_check.HANDOFF_MAX_TOKENS * 7 // 2:",
    "        rows.append(['Work in flight', 'lane:cut-row-%05d %s' % (i, 'x' * 200)])",
    "        size += len(json.dumps(rows[-1])) + 1",
    "        i += 1",
    "ph.append_cuts(sys.argv[3], rows)",
    "print(len(rows))",
])


def cut_rows(c, mode, stem):
    """Run append_cuts (the writer a handoff write calls) on rows of `mode` under `stem`. Returns (rows written, the
    cut file's values, error text): the written count is None when the run fails."""
    p = subprocess.run([sys.executable, "-c", CUT_ROWS_SRC, HERE, mode, stem], capture_output=True, text=True,
                       env=c.env(), cwd=c.repo)
    if p.returncode != 0:
        return None, [], p.stderr[-300:]
    path = os.path.join(c.cfg, "state", "handoff", "%s.cuts" % stem)
    values = [json.loads(line) for line in (read_text(path) or "").splitlines() if line.strip()]
    return int(p.stdout.strip().splitlines()[-1]), values, ""


def case_cut_file_keeps_every_row_past_the_size_limit():
    """append_cuts keeps every row a handoff write removed, with no size cap. A few rows are stored whole (the control).
    Rows past twice the handoff size limit are stored whole too, with no `more` count of rows left out: a cap taken from
    HANDOFF_MAX_TOKENS cuts the audit's input at the handoff's own size, which is no limit on the cut file."""
    c = Case("cut-cap")
    try:
        wrote, values, err = cut_rows(c, "few", "sess-few")
        check("cut cap: the control run exits 0", wrote is not None, "stderr: %r" % err)
        if wrote is not None:
            check("cut cap: a few rows are all stored, the control", len(values) == wrote,
                  "wrote %d, stored %d" % (wrote, len(values)))
        wrote, values, err = cut_rows(c, "past", "sess-past")
        check("cut cap: the large run exits 0", wrote is not None, "stderr: %r" % err)
        if wrote is not None:
            rows = [v for v in values if isinstance(v, list)]
            check("cut cap: every row past twice the size limit is stored", len(rows) == wrote,
                  "wrote %d, stored %d" % (wrote, len(rows)))
            check("cut cap: no count of rows left out is written", not any(isinstance(v, dict) for v in values),
                  "the file ends %r" % values[-1:])
    finally:
        c.cleanup()


def case_find_transcript_takes_the_latest_record():
    """A session that moved into a worktree has a copy of its transcript in two project folders. find_transcript takes the
    copy whose records are latest, not the file written last: Claude Code appends title and cost records, which carry no
    `timestamp`, to an old copy too. Read through --audit-brief with no transcript_path."""
    def rec(hhmm):
        return {"type": "user", "timestamp": "2026-12-01T%s:00.000Z" % hhmm, "message": {"content": "go"}}
    title = {"type": "custom-title", "customTitle": "t"}
    c = Case("copies")

    def put_copy(sid, folder, records, mtime):
        path = os.path.join(c.cfg, "projects", folder, sid + ".jsonl")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        write_transcript(path, [r if isinstance(r, str) else json.dumps(r) for r in records])
        os.utime(path, (mtime, mtime))
        return path

    def takes(name, sid, want):
        p = c.run(["--audit-brief"], {"session_id": sid, "cwd": c.repo})
        got = [x[len("Transcript: "):] for x in p.stdout.splitlines() if x.startswith("Transcript: ")]
        check(name, p.returncode == 0 and got == [want],
              "rc=%r want=%r got=%r err=%r" % (p.returncode, want, got, p.stderr[-300:]))

    old, new = 1000000000, 1000003600
    try:
        folders = ("repo", "repo--claude-worktrees-lane")
        for n, (a, b) in enumerate((folders, folders[::-1])):
            sid = "stale-%d" % n
            want = put_copy(sid, a, [rec("16:00"), rec("18:00")], old)
            put_copy(sid, b, [rec("16:00"), rec("17:00"), title, title], new)
            takes("copies %d: the copy with the latest record wins over a stale copy written later" % n, sid, want)

            sid = "bare-%d" % n
            want = put_copy(sid, a, [rec("16:00")], old)
            put_copy(sid, b, ["not json", title], new)
            takes("copies %d: a copy with no readable timestamp loses to one that has one" % n, sid, want)

            sid = "tie-%d" % n
            put_copy(sid, a, [rec("16:00")], old)
            want = put_copy(sid, b, [rec("16:00")], new)
            takes("copies %d: equal timestamps fall back to the file time" % n, sid, want)

        takes("copies: one copy alone is taken, with no timestamp in it", "alone",
              put_copy("alone", folders[0], [title], old))

        want = put_copy("locked", folders[0], [rec("16:00")], new)
        locked = put_copy("locked", folders[1], [title], old)
        os.chmod(locked, 0)  # Windows and root still read it: the pick is the same there
        try:
            takes("copies: a copy that cannot be opened does not raise", "locked", want)
        finally:
            os.chmod(locked, 0o600)
    finally:
        c.cleanup()


# --------------------------------------------------------------------------- the one audit brief (decision precompact-handoff, item 16)

def extract_named(brief):
    """The path the brief's `Extract:` line names, or None when the line is missing or says none was written."""
    for line in brief.splitlines():
        if line.startswith("Extract:"):
            path = line[len("Extract:"):].strip()
            return None if not path or path.lower().startswith("none") else path
    return None


def case_audit_brief_names_extract_and_the_rules():
    """The one audit brief: its first line is the `Audit:` marker, it names the extract file that PreCompact wrote, and it
    carries the rules the hand-run audit used. An id alone does not hold the ask itself. A line that says done when only part
    is done lists its open part under MISSING. The owner's feedback log is read too. The brief states no line or word
    count of its own, so no self-set number caps what the audit reports. Control: the brief names the transcript path.
    It names the reader's window files on a `Window files:` line above `Boundary:`, and tells the agent to read them whole.
    It calls them window files, never pages: that word is the waiting page's."""
    c = Case("brief-rules")
    try:
        tpath = dropped_transcript(c)
        # Two compactions, so the brief has a dropped line to name, and the count it may state shows.
        compact_twice(c, tpath, section_text([ASK_LINE, KEEP_LINE]), section_text([KEEP_LINE]))
        p = c.run(["--audit-brief"], {"session_id": c.session_id, "transcript_path": tpath, "cwd": c.repo,
                                      "hook_event_name": "PreCompact"})
        check("brief: --audit-brief exits 0", p.returncode == 0,
              "rc=%r err=%r" % (p.returncode, p.stderr[-160:]))
        brief = p.stdout
        text = " ".join(brief.split())
        check("brief control: the brief names the transcript path", tpath in brief, "no transcript path in the brief")
        lines = brief.splitlines()
        check("brief: the first line is the Audit: marker, and it is the only one",
              bool(lines) and lines[0].startswith("Audit:") and sum(1 for x in lines if x.startswith("Audit:")) == 1,
              "first line: %r" % (lines[:1],))
        path = extract_named(brief)
        check("brief: it names the extract file, and PreCompact wrote that file",
              path is not None and os.path.isfile(path), "the brief names %r" % (path,))
        check("brief: an id alone does not hold an owner ask",
              re.search(r"\bid\b[^.]{0,80}\balone\b", text, re.I) is not None,
              "the brief has no id-alone rule")
        check("brief: a line that says done when only part is done lists its open part under MISSING",
              re.search(r"\bdone\b[^.]{0,100}\bpart\b", text, re.I) is not None,
              "the brief has no half-done rule")
        check("brief: the owner's feedback log is read too", re.search(r"feedback log", text, re.I) is not None,
              "the brief never names the feedback log")
        counts = re.findall(r"\b\d+\s+(?:lines?|words?|files?)\b", text)
        check("brief: it states no line, word or file count of its own", not counts, "the brief states %r" % counts)
        pages = page_paths(c)
        check("brief: one window file is named by its one path, on a Window files: line",
              len(pages) == 1 and pages_line(brief) == "Window files: %s" % pages[0],
              "pages on disk %r, the brief's line %r" % (pages, pages_line(brief)))
        heads = [x.split(":")[0] for x in lines]
        check("brief: the Window files: line stands above Boundary:",
              "Window files" in heads and heads.index("Window files") < heads.index("Boundary"), "line heads %r" % heads)
        check("brief: it calls them window files, and never says page", "window file" in text and not says_page(brief),
              "lines that say page: %r" % says_page(brief))
        check("brief: the old order to read the transcript from the Boundary on is gone",
              "Read the transcript from the Boundary on" not in text, "the old sentence is still there")
        check("brief: the pages are read whole, with allow_large",
              "allow_large: true" in text and re.search(r"\bparallel\b", text) is not None, "no parallel allow_large read")
        check("brief: the agent writes no script to read the transcript",
              re.search(r"\bno script\b", text, re.I) is not None, "the brief does not say so")
        check("brief: a shortened or left-out entry is opened with sed by its line",
              "sed -n '<line>p'" in text, "no sed command in the brief")
    finally:
        c.cleanup()


# --------------------------------------------------------------------------- the reader's pages (decision precompact-handoff, item 16)
# --audit-brief writes the transcript from the previous compaction on as pages, one entry a line, `L<transcript line>`
# first. The times below are fixed: 10:00Z on Oct 3 is `03 05:00` Central.

PAGE_TS = "2026-10-03T10:00:00Z"
OLD_READ_PARAGRAPH = ("The Extract file holds every message the owner typed in this session, from its start, each with its "
                      "transcript line and Central time. Read all of it, in pieces when it is long. Read the Feedback log "
                      "too, when it exists. Read the transcript from the Boundary on for what else happened.")


def record(kind, content, **extra):
    """A transcript record of type `kind` whose message holds `content` (a string or a list of blocks)."""
    return json.dumps(dict({"type": kind, "message": {"content": content}, "timestamp": PAGE_TS}, **extra))


def call(tu, name, /, **tool_input):
    return {"type": "tool_use", "id": tu, "name": name, "input": tool_input}


def result(tu, text, is_error=False):
    return {"type": "tool_result", "tool_use_id": tu, "content": text, "is_error": is_error}


def queued(prompt, origin=None):
    att = {"type": "queued_command", "prompt": prompt}
    if origin:
        att["origin"] = {"kind": origin}
    return json.dumps({"type": "attachment", "attachment": att, "timestamp": PAGE_TS})


def page_paths(c):
    """The session's page files, in page order."""
    sdir = os.path.join(c.cfg, "state", "handoff")
    found = []
    for name in os.listdir(sdir) if os.path.isdir(sdir) else []:
        m = re.fullmatch(re.escape(c.session_id) + r"\.(\d+)\.window", name)
        if m:
            found.append((int(m.group(1)), os.path.join(sdir, name)))
    return [path for _n, path in sorted(found)]


def pages_line(brief):
    got = [x for x in brief.splitlines() if x.startswith("Window files:")]
    return got[0] if len(got) == 1 else None


def says_page(text):
    """The lines of `text` that say page or pages, file paths left out."""
    return [x for x in text.splitlines() if re.search(r"\bpages?\b", re.sub(r"\S*[/\\]\S*", "", x), re.I)]


def brief_of(c, tpath):
    return c.run(["--audit-brief"], {"session_id": c.session_id, "transcript_path": tpath, "cwd": c.repo,
                                     "hook_event_name": "PreCompact"})


def paged(c, records):
    """Write `records` as the transcript and run --audit-brief. Returns (the run, the lines of every page in order)."""
    tpath = os.path.join(c.root, "transcript.jsonl")
    write_transcript(tpath, records)
    p = brief_of(c, tpath)
    check("pages: --audit-brief exits 0 (%s)" % c.session_id, p.returncode == 0,
          "rc=%r err=%r" % (p.returncode, p.stderr[-300:]))
    return p, [line for path in page_paths(c) for line in read_text(path).splitlines()]


def entry_of(lines, n, kind):
    """The text of the one entry of transcript line `n` and `kind`, or None."""
    head = "L%d 03 05:00 %s: " % (n, kind)
    got = [x[len(head):] for x in lines if x.startswith(head)]
    return got[0] if len(got) == 1 else None


def holding(lines, marker):
    return [x for x in lines if marker in x]


def case_audit_pages_start_at_the_previous_boundary():
    """The pages start at the second to last compaction boundary, and at line 1 when there are fewer than two."""
    said = ["alpha-mark", "beta-mark", "gamma-mark", "delta-mark"]
    for boundaries, want in ((0, said), (1, said), (3, said[2:])):
        c = Case("pages-from-%d" % boundaries)
        try:
            records = []
            for i, mark in enumerate(said):
                records.append(record("user", mark))
                if i < boundaries:
                    records.append(boundary_line())
            _p, lines = paged(c, records)
            got = [m for m in said if holding(lines, m)]
            check("pages from: with %d boundaries the pages hold %r" % (boundaries, want), got == want, "they hold %r" % got)
        finally:
            c.cleanup()


def case_audit_pages_show_each_kind_with_its_line():
    """Each kind of entry shows with its transcript line and Central time. A sidechain record and an api-request-blob
    record show nowhere."""
    c = Case("pages-kinds")
    try:
        _p, lines = paged(c, [
            record("user", "typed-mark"),
            record("user", "peer-mark", origin={"kind": "peer"}),
            record("user", "<task-notification>notice-mark</task-notification>"),
            record("assistant", [{"type": "text", "text": "says-mark"}]),
            record("assistant", [call("t1", "Bash", command="git push origin call-mark")]),
            record("user", [result("t1", "res-mark")]),
            record("assistant", [call("t2", "Bash", command="false")]),
            record("user", [result("t2", "err-mark", is_error=True)]),
            record("user", "Stop hook feedback: hook-mark", isMeta=True),
            record("user", "summary-mark", isCompactSummary=True),
            record("user", "side-mark", isSidechain=True),
            record("assistant", [call("t3", "Bash", command="echo side-call-mark")], isSidechain=True),
            json.dumps({"type": "api-request-blob", "message": {"content": [{"type": "text", "text": "blob-mark"}]},
                        "timestamp": PAGE_TS}),
        ])
        for n, kind, mark in ((1, "USER", "typed-mark"), (2, "PEER", "peer-mark"), (3, "NOTICE", "notice-mark"),
                              (4, "SAYS", "says-mark"), (5, "CALL", "call-mark"), (6, "RES", "res-mark"),
                              (8, "ERR", "err-mark"), (9, "HOOK", "hook-mark"), (10, "SUMMARY", "summary-mark")):
            check("kinds: transcript line %d shows as %s" % (n, kind), mark in (entry_of(lines, n, kind) or ""),
                  "the lines holding %s: %r" % (mark, holding(lines, mark)))
        for mark in ("side-mark", "side-call-mark", "blob-mark"):
            check("kinds: %s shows nowhere" % mark, bool(holding(lines, "typed-mark")) and not holding(lines, mark),
                  "no page, or %r" % holding(lines, mark))
    finally:
        c.cleanup()


def case_audit_pages_say_how_much_an_entry_was_cut():
    """A cut entry ends with the count of the characters cut. A send of the session is cut at the SAYS length, a plain
    call at the CALL length. An entry at its length exactly is not cut."""
    c = Case("pages-cut")
    try:
        mail = "python3 bin/mail send lane " + "q" * 2000
        send = next(t for t in _transcript.SEND_TOOLS if t.endswith("__send_message"))
        _p, lines = paged(c, [
            record("user", "u" * 4100),
            record("user", "v" * 4000),
            record("assistant", [{"type": "text", "text": "s" * 1600}]),
            record("assistant", [call("c1", "Bash", description="d", command="echo " + "c" * 500)]),
            record("assistant", [call("c2", "SendMessage", summary="s", message="m" * 2000)]),
            record("assistant", [call("c3", send, summary="s", message="n" * 2000)]),
            record("assistant", [call("c4", "Bash", description="d", command=mail)]),
        ])
        for name, n, kind, full, limit in (
                ("a long owner message", 1, "USER", "u" * 4100, 4000),
                ("a long reply", 3, "SAYS", "s" * 1600, 1500),
                ("a long call", 4, "CALL", "Bash d | echo " + "c" * 500, 260),
                ("a SendMessage", 5, "CALL", "SendMessage s | " + "m" * 2000, 1500),
                ("a send_message", 6, "CALL", send + " s | " + "n" * 2000, 1500),
                ("a mail send", 7, "CALL", "Bash d | " + mail, 1500)):
            want = "%s [cut, %d more characters]" % (full[:limit], len(full) - limit)
            got = entry_of(lines, n, kind)
            check("cut: %s is cut at %d characters and says how many it lost" % (name, limit), got == want,
                  "got %r" % ((got if got is None else (len(got), got[:40], got[-60:])),))
        got = entry_of(lines, 2, "USER")
        check("cut control: a message at the length exactly is whole, with no mark", got == "v" * 4000,
              "got %r" % ((got if got is None else (len(got), got[-60:])),))
    finally:
        c.cleanup()


def case_audit_pages_mark_every_left_out_result():
    """A read call has its own line. Each result that is left out is marked on a line of its own with its size and its
    call's line, two results of one record each, a question-box answer too."""
    c = Case("pages-left")
    try:
        reads = (("Read", {"file_path": "/x/read-mark"}), ("Grep", {"pattern": "grep-mark"}),
                 ("Glob", {"pattern": "glob-mark"}), ("ToolSearch", {"query": "search-mark"}),
                 ("Bash", {"command": "ls ls-mark"}), ("AskUserQuestion", {"questions": []}))
        records = [record("assistant", [call("r%d" % i, name, **inp)]) for i, (name, inp) in enumerate(reads)]
        records += [record("user", [result("r%d" % i, "z" * (1000 + i))]) for i in range(4)]
        records += [record("user", [result("r4", "z" * 1004), result("r5", "z" * 1005)])]
        _p, lines = paged(c, records)
        for i, (name, inp) in enumerate(reads[:4]):
            mark = list(inp.values())[0]
            check("left out: the %s call has its own CALL line" % name, mark in (entry_of(lines, i + 1, "CALL") or ""),
                  "the lines holding %s: %r" % (mark, holding(lines, mark)))
        for i, (name, _inp) in enumerate(reads):
            want = "L%d RES: [left out, %d characters, of the call at L%d]" % (7 + min(i, 4), 1000 + i, i + 1)
            check("left out: the %s result is marked with its size and its call's line" % name, want in lines,
                  "no line %r; left-out lines %r" % (want, holding(lines, "left out")))
    finally:
        c.cleanup()


def case_audit_pages_show_a_jobs_id():
    """The result of a call that starts or stops a job shows, so its id is in the pages. A read of the waiting page's
    data shows too, cut at the SAYS length."""
    c = Case("pages-jobs")
    try:
        jobs = (("Bash", {"command": "sleep 600", "run_in_background": True}), ("Agent", {"prompt": "go"}),
                ("Task", {"prompt": "go"}), ("Workflow", {"name": "w"}), ("CronCreate", {"cron": "* * * * *"}),
                ("CronDelete", {"id": "x"}), ("ScheduleWakeup", {"delaySeconds": 60}), ("TaskStop", {"task_id": "x"}))
        records = []
        for i, (name, inp) in enumerate(jobs):
            records.append(record("assistant", [call("j%d" % i, name, **inp)]))
            records.append(record("user", [result("j%d" % i, "started job-id-%d" % i)]))
        records.append(record("assistant", [call("p", "ArtifactData", action="list", url="https://x.test/a")]))
        records.append(record("user", [result("p", "w" * 2000)]))
        _p, lines = paged(c, records)
        for i, (name, _inp) in enumerate(jobs):
            got = entry_of(lines, 2 * i + 2, "RES")
            check("jobs: the %s result shows the job's id" % name, got == "started job-id-%d" % i, "got %r" % got)
        got = entry_of(lines, 2 * len(jobs) + 2, "RES")
        check("jobs: a read of the page's data shows, cut at the SAYS length",
              got == "w" * 1500 + " [cut, 500 more characters]", "got %r" % (got if got is None else got[-60:]))
    finally:
        c.cleanup()


def case_audit_pages_read_queued_messages():
    """A queued peer message is PEER, a queued owner message is USER, a prompt that is a list is read. A queue-operation
    message that nothing later delivers shows once, by its kind, and one that is delivered shows once too."""
    c = Case("pages-queued")

    def enqueue(text):
        return json.dumps({"type": "queue-operation", "operation": "enqueue", "content": text, "timestamp": PAGE_TS})

    try:
        _p, lines = paged(c, [
            queued("queued-peer-mark", origin="peer"),
            queued("queued-owner-mark"),
            queued([{"type": "text", "text": "listed-mark"}]),
            enqueue("delivered-mark"),
            queued("delivered-mark"),
            enqueue("<task-notification>lost-mark</task-notification>"),
        ])
        for n, kind, mark in ((1, "PEER", "queued-peer-mark"), (2, "USER", "queued-owner-mark"),
                              (3, "USER", "listed-mark"), (6, "NOTICE", "lost-mark")):
            check("queued: transcript line %d shows as %s" % (n, kind), mark in (entry_of(lines, n, kind) or ""),
                  "the lines holding %s: %r" % (mark, holding(lines, mark)))
        for mark in ("lost-mark", "delivered-mark"):
            check("queued: %s shows once" % mark, len(holding(lines, mark)) == 1, "%r" % holding(lines, mark))
    finally:
        c.cleanup()


def case_audit_pages_keep_entries_whole():
    """No page passes PAGE_CHARS unless it holds one entry, and no entry is split between pages."""
    c = Case("pages-size")
    try:
        texts = ["%03d-" % i + "e" * 2990 for i in range(60)]
        _p, lines = paged(c, [record("user", t) for t in texts])
        sizes = [len(read_text(path)) for path in page_paths(c)]
        check("page size: a long stretch makes more than one page", len(sizes) > 1, "page sizes %r" % sizes)
        check("page size: no page passes 70,000 characters", bool(sizes) and max(sizes) <= 70000, "page sizes %r" % sizes)
        want = ["L%d 03 05:00 USER: %s" % (i + 1, t) for i, t in enumerate(texts)]
        check("page size: each entry is whole on one line, in order", lines == want,
              "%d lines for %d entries" % (len(lines), len(want)))
        # An entry longer than a page: only a lowered limit can make one, since every entry's cut length is under it.
        spec = importlib.util.spec_from_file_location("handoff_extract_under_test",
                                                      os.path.join(os.path.dirname(MODULE), "handoff_extract.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        window_pages = getattr(mod, "window_pages", None)
        check("page size: handoff_extract.PAGE_CHARS is 70,000", getattr(mod, "PAGE_CHARS", None) == 70000,
              "it is %r" % getattr(mod, "PAGE_CHARS", None))
        if window_pages is None:
            check("page size: an entry longer than a page stands alone on one", False, "handoff_extract has no window_pages")
            return
        tpath = os.path.join(c.root, "long.jsonl")
        write_transcript(tpath, [record("user", "before"), record("user", "g" * 3000), record("user", "after")])
        mod.PAGE_CHARS = 1000
        pages = [page.splitlines() for page in window_pages(tpath, 1)]
        check("page size: an entry longer than a page stands alone on one, whole",
              ["L2 03 05:00 USER: " + "g" * 3000] in pages and sum(len(page) for page in pages) == 3,
              "entries per page %r" % [len(page) for page in pages])
    finally:
        c.cleanup()


def image():
    return {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "aGk="}}


def words(text):
    return {"type": "text", "text": text}


def attached(**attachment):
    return json.dumps({"type": "attachment", "attachment": attachment, "timestamp": PAGE_TS})


def case_audit_window_marks_images_left_out():
    """An entry whose record holds images says how many were left out. An image-only message of the owner has its own
    line, and a result with images says so whether it shows or not."""
    c = Case("window-images")
    try:
        human = {"kind": "human"}
        _p, lines = paged(c, [
            record("user", [image(), words("one-mark")], origin=human),
            record("user", [image(), image(), words("two-mark")], origin=human),
            record("user", [image()], origin=human),
            queued([image(), image(), words("queued-mark")], origin="human"),
            record("assistant", [call("a", "Read", file_path="/x/a.png")]),
            record("user", [result("a", [image()])]),
            record("assistant", [call("b", "Read", file_path="/x/b.png")]),
            record("user", [result("b", [words("abc"), image(), image()])]),
            record("assistant", [call("d", "Bash", command="git push origin x")]),
            record("user", [result("d", [words("res-mark"), image()])]),
            record("assistant", [call("e", "Bash", command="false")]),
            record("user", [result("e", [words("err-mark"), image()], is_error=True)]),
        ])
        for name, n, kind, want in (
                ("a message with one image", 1, "USER", "one-mark [1 image left out]"),
                ("a message with two images", 2, "USER", "two-mark [2 images left out]"),
                ("an image-only message", 3, "USER", "[1 image left out]"),
                ("a queued message with images", 4, "USER", "queued-mark [2 images left out]"),
                ("a result that shows", 10, "RES", "res-mark [1 image left out]"),
                ("a failed result", 12, "ERR", "err-mark [1 image left out]")):
            got = entry_of(lines, n, kind)
            check("images: %s is marked" % name, (got or "").strip() == want, "got %r, want %r" % (got, want))
        for name, want in (("one image", "L6 RES: [left out, 0 characters and 1 image, of the call at L5]"),
                           ("text and two images", "L8 RES: [left out, 3 characters and 2 images, of the call at L7]")):
            check("images: a left-out result with %s counts them" % name, want in lines,
                  "no line %r; left-out lines %r" % (want, holding(lines, "left out,")))
    finally:
        c.cleanup()


def case_audit_window_shows_server_tool_blocks():
    """A server_tool_use block is a CALL entry, and a *_tool_result block of an assistant record is marked with its size
    and its block type."""
    c = Case("window-server")
    try:
        _p, lines = paged(c, [
            record("assistant", [{"type": "server_tool_use", "id": "s1", "name": "advisor", "input": {}}]),
            record("assistant", [{"type": "advisor_tool_result", "tool_use_id": "s1",
                                  "content": {"type": "advisor_redacted_result", "encrypted_content": "made-up"}}]),
            record("assistant", [{"type": "server_tool_use", "id": "s2", "name": "web_search",
                                  "input": {"query": "query-mark"}}]),
            record("assistant", [{"type": "web_search_tool_result", "tool_use_id": "s2", "content": []}]),
        ])
        for n, mark in ((1, "advisor"), (3, "query-mark")):
            check("server blocks: the server_tool_use of line %d is a CALL" % n, mark in (entry_of(lines, n, "CALL") or ""),
                  "got %r" % entry_of(lines, n, "CALL"))
        for n, kind in ((2, "advisor_tool_result"), (4, "web_search_tool_result")):
            rx = r"L%d RES: \[left out, \d+ characters, %s\]" % (n, kind)
            check("server blocks: the %s is marked" % kind, any(re.fullmatch(rx, x) for x in lines),
                  "no line like %r in %r" % (rx, lines))
    finally:
        c.cleanup()


def case_audit_window_shows_a_blocking_hook():
    """A hook_blocking_error attachment is a HOOK entry at the HOOK length."""
    c = Case("window-hook")
    try:
        text = "blocked-mark " + "k" * 300
        _p, lines = paged(c, [attached(type="hook_blocking_error", hookName="Stop", hookEvent="Stop", toolUseID="t",
                                       blockingError={"blockingError": text, "command": "command hook 1"})])
        got = entry_of(lines, 1, "HOOK")
        check("blocking hook: it is a HOOK entry, cut at the HOOK length",
              got == "%s [cut, %d more characters]" % (text[:200], len(text) - 200), "got %r" % got)
    finally:
        c.cleanup()


def case_audit_window_counts_what_it_does_not_show():
    """The last window file ends with one line that counts by kind what has no line of its own, sorted by name. With
    nothing hidden there is no such line."""
    c = Case("window-not-shown")
    try:
        _p, lines = paged(c, [record("user", "shown-mark")])
        check("not shown control: with nothing hidden there is no such line",
              bool(holding(lines, "shown-mark")) and not holding(lines, "NOT SHOWN"), "lines %r" % lines)
        records = [attached(type="hook_additional_context", content=["x"]),
                   attached(type="hook_additional_context", content=["y"]),
                   record("assistant", [{"type": "thinking", "thinking": "hm"}, words("says-mark")]),
                   json.dumps({"type": "system", "subtype": "turn_duration", "timestamp": PAGE_TS}),
                   record("user", "side", isSidechain=True),
                   json.dumps({"type": "api-request-blob", "timestamp": PAGE_TS}),
                   "not json {"]
        records += [record("user", "%02d-" % i + "h" * 3900) for i in range(30)]
        _p, lines = paged(c, records)
        summary = holding(lines, "NOT SHOWN:")
        last = lines[-1] if lines else ""
        check("not shown: one line, and it ends the last window file", summary == [last] and len(page_paths(c)) > 1,
              "files %d, lines with it %r, last line %r" % (len(page_paths(c)), summary, last[:80]))
        counts = {}
        if last.startswith("NOT SHOWN: "):
            for part in last[len("NOT SHOWN: "):].split(", "):
                name, _, number = part.rpartition(" ")
                counts[name] = int(number) if number.isdigit() else 0
        for name, number in (("attachment/hook_additional_context", 2), ("block/thinking", 1), ("unreadable", 1)):
            check("not shown: %s is counted %d" % (name, number), counts.get(name) == number, "counts %r" % counts)
        check("not shown: the system, sidechain and blob records count too", sum(counts.values()) == 7,
              "counts %r" % counts)
        check("not shown: the kinds are sorted by name", bool(counts) and list(counts) == sorted(counts),
              "counts %r" % counts)
    finally:
        c.cleanup()


def case_audit_window_labels_app_text_notice():
    """Local command output and a queued isMeta notice are NOTICE, never USER. A typed slash command and a peer message
    keep their labels."""
    c = Case("window-labels")
    try:
        _p, lines = paged(c, [
            record("user", "<local-command-stdout>stdout-mark</local-command-stdout>"),
            record("user", "<local-command-stderr>stderr-mark</local-command-stderr>"),
            attached(type="queued_command", commandMode="prompt", isMeta=True,
                     prompt="[Cross-session delivery notice] delivery-mark"),
            attached(type="queued_command", commandMode="prompt", isMeta=True, origin={"kind": "peer"},
                     prompt="meta-peer-mark"),
            record("user", "<command-name>/compact</command-name> slash-mark"),
        ])
        for n, kind, mark in ((1, "NOTICE", "stdout-mark"), (2, "NOTICE", "stderr-mark"), (3, "NOTICE", "delivery-mark"),
                              (4, "PEER", "meta-peer-mark"), (5, "USER", "slash-mark")):
            check("labels: %s is %s" % (mark, kind), mark in (entry_of(lines, n, kind) or ""),
                  "the lines holding it: %r" % holding(lines, mark))
    finally:
        c.cleanup()


def case_audit_window_cuts_app_text_only_after_the_end_tag():
    """The app's text is cut only after a peer message's end tag. A text of any kind that only quotes its first words
    loses nothing."""
    c = Case("window-app-text")
    try:
        quote = "This came from another Claude session tail-"
        _p, lines = paged(c, [
            record("user", "<cross-session-message>inside-mark</cross-session-message>\n" + quote + "boiler",
                   origin={"kind": "peer"}),
            record("user", "a peer quotes: " + quote + "peer", origin={"kind": "peer"}),
            record("user", "<task-notification>" + quote + "notice</task-notification>"),
            record("user", quote + "summary", isCompactSummary=True),
            record("user", "the owner quotes: " + quote + "user"),
        ])
        got = entry_of(lines, 1, "PEER") or ""
        check("app text control: after the end tag it is cut", "inside-mark" in got and "tail-boiler" not in got,
              "got %r" % got)
        for n, kind, mark in ((2, "PEER", "tail-peer"), (3, "NOTICE", "tail-notice"), (4, "SUMMARY", "tail-summary"),
                              (5, "USER", "tail-user")):
            got = entry_of(lines, n, kind) or ""
            check("app text: a %s entry that only quotes it loses nothing" % kind,
                  mark in got and "left out" not in got, "got %r" % got)
    finally:
        c.cleanup()


def case_audit_brief_without_pages_is_todays():
    """When the window files cannot be made or written, the second one too, the brief has no Window files: line, keeps
    today's read order word for word, the command exits 0 and one stderr line says so. Control: the same session with a
    good transcript gets a Window files: line, two files named as first to last."""
    c = Case("pages-none")
    try:
        tpath = os.path.join(c.root, "transcript.jsonl")
        write_transcript(tpath, [record("user", "%02d-" % i + "h" * 3900) for i in range(30)])
        p = brief_of(c, tpath)
        pages = page_paths(c)
        check("no pages control: a long stretch is named as first page to last",
              len(pages) == 2 and pages_line(p.stdout) == "Window files: %s to %s" % (pages[0], pages[-1]),
              "pages %r, line %r" % (pages, pages_line(p.stdout)))

        def todays(name, proc):
            check("no pages: %s, the command exits 0" % name, proc.returncode == 0,
                  "rc=%r err=%r" % (proc.returncode, proc.stderr[-300:]))
            check("no pages: %s, the brief is today's" % name,
                  pages_line(proc.stdout) is None and OLD_READ_PARAGRAPH in proc.stdout.splitlines(),
                  "brief: %r" % proc.stdout[-700:])
            said = proc.stderr.splitlines()
            check("no pages: %s, one stderr line says so, of window files" % name,
                  len(said) == 1 and "window file" in said[0] and not says_page(said[0]), "stderr %r" % proc.stderr[-400:])

        todays("an unreadable transcript", brief_of(c, os.path.join(c.root, "no-such.jsonl")))
        for path in pages:
            os.remove(path)
        sdir = os.path.join(c.cfg, "state", "handoff")
        first = os.path.join(sdir, "%s.1.window" % c.session_id)
        os.makedirs(first)  # a folder where the first page goes: the write is refused, to root too
        todays("a page that cannot be written", brief_of(c, tpath))
        os.rmdir(first)
        second = os.path.join(sdir, "%s.2.window" % c.session_id)
        os.makedirs(second)  # the first file is written, the second is refused
        todays("a second file that cannot be written", brief_of(c, tpath))
        shutil.rmtree(sdir)
        put(sdir, "a file, so no page can be written\n")
        todays("an unwritable state folder", brief_of(c, tpath))
    finally:
        c.cleanup()


def run_brief_here(c, mod, tpath):
    """run_audit_brief of `mod` in this process, its stdout dropped."""
    with contextlib.redirect_stdout(io.StringIO()):
        mod.run_audit_brief({"session_id": c.session_id, "transcript_path": tpath, "cwd": c.repo}, [])


def case_audit_pages_are_replaced_not_cleared_first():
    """A second run with fewer pages leaves no old page, and the first page exists at every moment: it is swapped in,
    never removed or opened for write, and the surplus pages go after it. Another session's page stays."""
    c = Case("pages-again")
    import file_lock
    saved = (os.remove, os.unlink, os.rename, os.replace, builtins.open, file_lock.replace_file)

    def restore():
        os.remove, os.unlink, os.rename, os.replace, builtins.open, file_lock.replace_file = saved

    try:
        long_path = os.path.join(c.root, "long.jsonl")
        write_transcript(long_path, [record("user", "%02d-old-" % i + "h" * 3900) for i in range(60)])
        short_path = os.path.join(c.root, "short.jsonl")
        write_transcript(short_path, [record("user", "new-mark")])
        other = os.path.join(c.cfg, "state", "handoff", "other-session.3.window")
        put(other, "other\n")
        with Env(CLAUDE_CONFIG_DIR=c.cfg):
            mod = under_test()
            run_brief_here(c, mod, long_path)
            old = page_paths(c)
            check("again control: the first run writes three pages or more", len(old) >= 3, "pages %r" % old)
            if len(old) < 3:
                return
            first, broken, swapped = old[0], [], []

            def watched(name, real):
                def run(*args, **kwargs):
                    path = str(args[0])
                    if name in ("remove", "unlink") and path.endswith(".window") and path in old:
                        with saved[4](first, encoding="utf-8") as f:
                            if "new-mark" not in f.read():
                                broken.append("%s was removed before the new first page was in" % path)
                    out = real(*args, **kwargs)
                    if not os.path.exists(first):
                        broken.append("no first page after %s %r" % (name, args[:2]))
                    return out
                return run

            def opened(path, mode="r", *args, **kwargs):
                if str(path) == first and set(mode) & set("wax+"):
                    broken.append("the first page was opened for write in place")
                return saved[4](path, mode, *args, **kwargs)

            def swap(temp, path, *args, **kwargs):
                swapped.append(path)
                return saved[5](temp, path, *args, **kwargs)

            os.remove, os.unlink = watched("remove", saved[0]), watched("unlink", saved[1])
            os.rename, os.replace = watched("rename", saved[2]), watched("replace", saved[3])
            builtins.open, file_lock.replace_file = opened, swap
            try:
                run_brief_here(c, mod, short_path)
            finally:
                restore()
        check("again: no old page is left", page_paths(c) == [first], "pages %r" % page_paths(c))
        check("again: the one page is the new one", "new-mark" in (read_text(first) or ""), "the first page is old")
        check("again: the first page exists at every moment", not broken, "; ".join(broken))
        check("again: the first page is swapped in with file_lock.replace_file", first in swapped, "swapped %r" % swapped)
        check("again: another session's page stays", os.path.isfile(other), "removed")
    finally:
        restore()
        c.cleanup()


def case_audit_pages_cost_only_their_files():
    """A brief run writes the session's pages and nothing else new, and starts no process."""
    c = Case("pages-cost")
    spawners = [(owner, name) for owner, name in ((subprocess.Popen, "__init__"), (os, "system"), (os, "posix_spawn"),
                                                  (os, "fork")) if hasattr(owner, name)]
    started = []

    def refuse(*args, **kwargs):
        started.append(repr(args[1:2] or args[:1]))
        raise OSError("no process may start (test)")

    try:
        tpath = os.path.join(c.root, "transcript.jsonl")
        write_transcript(tpath, [record("user", "cost-mark")])
        c.run_precompact(tpath)
        with Env(CLAUDE_CONFIG_DIR=c.cfg):
            mod = under_test()
            before = tree_bytes(c.cfg), tree_bytes(c.repo)
            saved = [(owner, name, getattr(owner, name)) for owner, name in spawners]
            try:
                for owner, name in spawners:
                    setattr(owner, name, refuse)
                run_brief_here(c, mod, tpath)
            finally:
                for owner, name, real in saved:
                    setattr(owner, name, real)
            after = tree_bytes(c.cfg), tree_bytes(c.repo)
        pages = page_paths(c)
        changed = changed_paths(before[0], after[0])
        check("cost: the run writes the page", len(pages) == 1, "pages %r" % pages)
        check("cost: it writes nothing else new in the config folder",
              len(changed) == len(pages) and all(str(x).endswith(".window") for x in changed), "changed %r" % (changed,))
        check("cost: it writes nothing in the repo", not changed_paths(before[1], after[1]),
              "changed %r" % (changed_paths(before[1], after[1]),))
        check("cost: it starts no process", not started, "started %r" % started)
    finally:
        c.cleanup()


# --------------------------------------------------------------------------- the extract (decision precompact-handoff, item 16)
# The extract is the owner's own words, in the order the session typed them, from the start of the transcript: every
# typed turn and every message typed mid-turn. It is the list of owner words the audit reads, in pieces.

ASK_TYPED = "put the sidebar on the right and keep the old width until I say so"
MID_TYPED = "also check that the audit hold is still on after the rewrite"
LONG_TYPED = "long " + "word " * 350   # about 1,750 characters: a long message the extract must not cut


def mid_turn_line(text):
    """An owner message typed while the session ran: a queued_command attachment."""
    return json.dumps({"type": "attachment", "attachment": {"type": "queued_command", "prompt": text},
                       "timestamp": "2026-10-03T10:00:00Z"})


def extract_of(c, tpath):
    """PreCompact, then --audit-brief. Returns (the brief's text, the text of the extract file it names or None)."""
    c.run_precompact(tpath)
    p = c.run(["--audit-brief"], {"session_id": c.session_id, "transcript_path": tpath, "cwd": c.repo,
                                  "hook_event_name": "PreCompact"})
    path = extract_named(p.stdout)
    return p.stdout, (read_text(path) if path and os.path.isfile(path) else None)


def case_extract_keeps_an_ask_typed_before_an_earlier_boundary():
    """The extract holds every owner message from the start of the transcript, not from the last compaction: an ask typed
    before the first compaction boundary is in it, whole, and the handoff holds only the lane id of that work. Control:
    the brief names the transcript path."""
    c = Case("extract-ask")
    try:
        tpath = os.path.join(c.root, "transcript.jsonl")
        write_transcript(tpath, [
            transcript_line("user", ASK_TYPED),
            boundary_line(),
            transcript_line("assistant", [{"type": "text", "text": "noted"}]),
            transcript_line("user", "a later message"),
            boundary_line(),
            transcript_line("assistant", [{"type": "text", "text": "working"}]),
        ])
        put(c.handoff_path(), section_text(["- `lane:sidebar-width` (in progress)"]))
        brief, body = extract_of(c, tpath)
        check("extract control: the brief names the transcript path", tpath in brief, "no transcript path in the brief")
        check("extract: the brief names an extract file that holds the owner's words",
              body is not None, "the brief names %r" % (extract_named(brief),))
        check("extract: the ask typed before the first boundary is in it, whole",
              folded(ASK_TYPED) in folded(body or ""), "the extract holds no such ask")
    finally:
        c.cleanup()


def case_extract_keeps_long_and_mid_turn_messages_whole():
    """The extract holds each owner message whole, whatever its length, and holds a message typed mid-turn (a queued
    command) as well as a typed turn. Control: the brief names the transcript path."""
    c = Case("extract-whole")
    try:
        tpath = os.path.join(c.root, "transcript.jsonl")
        write_transcript(tpath, [
            transcript_line("user", LONG_TYPED.strip()),
            mid_turn_line(MID_TYPED),
        ])
        brief, body = extract_of(c, tpath)
        check("extract control: the brief names the transcript path", tpath in brief, "no transcript path in the brief")
        check("extract: the brief names an extract file that holds the owner's words",
              body is not None, "the brief names %r" % (extract_named(brief),))
        check("extract: a long owner message is in it whole", folded(LONG_TYPED) in folded(body or ""),
              "the extract holds the message cut or not at all")
        check("extract: a message typed mid-turn is in it", folded(MID_TYPED) in folded(body or ""),
              "the extract holds no mid-turn message")
    finally:
        c.cleanup()


# --------------------------------------------------------------------------- owner quotes at the Stop check (decision precompact-handoff, item 16)
# A handoff line that quotes the owner in double quotes is a quote. The Stop check blocks a rewrite that drops a quote
# whose words are the owner's whole words, however many quotes the handoff holds. Stop reads the rewrite flag, which an
# audit spawn leaves; the cases set that flag by hand, as the spawn does.

READ_CHECK = os.path.join(HERE, "reread_check.py")
WHOLE_QUOTE = "keep the audit hold on the next compaction"


def quote_line(words):
    """A handoff line that quotes the owner's words in double quotes."""
    return '- Owner: "%s"' % words


def handoff_limit():
    """The handoff size limit in tokens, read from reread_check, the one home of the number."""
    p = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1]); import reread_check; "
                        "print(reread_check.HANDOFF_MAX_TOKENS)", HERE], capture_output=True, text=True)
    return int(p.stdout.strip().splitlines()[-1])


def stop_block(c, tpath, first, second, between=None, stderr=None, reply=None):
    """PreCompact with the handoff at `first`, then the handoff rewritten to `second`, then the Stop hook. Returns the
    block reason, or "" when Stop passes. `between(c)`, when given, changes the state after PreCompact and before Stop. A
    list passed as `stderr` gets Stop's stderr appended. `reply`, when given, is the audit's reply, written into the
    transcript as the audit spawn's result (add_audit_reply) after PreCompact has read the transcript."""
    put(c.handoff_path(), first)
    c.run_precompact(tpath)
    if between is not None:
        between(c)
    if reply is not None:
        add_audit_reply(tpath, reply)
    put(c.handoff_path(), second)
    put(os.path.join(c.cfg, "state", "handoff", "%s.rewrite" % c.session_id), "1")
    payload = {"session_id": c.session_id, "transcript_path": tpath, "cwd": c.repo, "hook_event_name": "Stop"}
    p = subprocess.run([sys.executable, READ_CHECK, "--stop"], input=json.dumps(payload), capture_output=True,
                       text=True, env=c.env(), cwd=c.repo)
    if stderr is not None:
        stderr.append(p.stderr or "")
    try:
        return json.loads(p.stdout.strip() or "{}").get("reason", "")
    except ValueError:
        return ""


AUDIT_BRIEF = "Audit: read the transcript at %s and list each token of the handoff as MISSING, STALE or DONE.\n"


def add_audit_reply(tpath, reply):
    """Append the audit spawn and its reply to the transcript: an Agent call whose brief names the transcript, then the
    tool result that holds the reply. Stop reads them the way it reads the audit's own spawn."""
    call = transcript_line("assistant", [{"type": "tool_use", "id": "audit1", "name": "Agent",
                                          "input": {"prompt": AUDIT_BRIEF % tpath}}])
    result = transcript_line("user", [{"type": "tool_result", "tool_use_id": "audit1", "content": reply}])
    with open(tpath, "a", encoding="utf-8") as f:
        f.write(call + "\n" + result + "\n")


def audit_stop(name, typed, first, second, reply):
    """The Stop block reason for the rewrite from `first` to `second`, in a fresh root where the transcript holds the
    user lines in `typed` and the audit replied `reply`. "" when Stop passes."""
    c = Case(name)
    try:
        tpath = os.path.join(c.root, "transcript.jsonl")
        write_transcript(tpath, [transcript_line("user", words) for words in typed])
        return stop_block(c, tpath, first, second, reply=reply)
    finally:
        c.cleanup()


LANE_LINE = "- `lane:sidebar-width` (in progress)"


def stop_is_live(c, tpath):
    """(blocked, reason): Stop blocks on this checkout a rewrite that drops a lane id the handoff held. The quote cases
    read a pass as proof of nothing until this holds, so a Stop that never judges cannot pass them."""
    reason = stop_block(c, tpath, section_text([LANE_LINE, KEEP_LINE]), section_text([KEEP_LINE]))
    return "lane:sidebar-width" in reason, reason


def case_owner_quote_is_kept_only_when_its_words_are_whole():
    """A quoted line that holds the owner's whole words is kept: a rewrite that drops it is blocked at Stop, and the block
    names it. A quoted word that is not the owner's, or that is only part of a word he typed (`ship` in `shipping`), is
    not kept. Control: Stop judges here, and a rewrite that keeps every quoted line passes Stop."""
    c = Case("quote-whole")
    try:
        tpath = os.path.join(c.root, "transcript.jsonl")
        write_transcript(tpath, [transcript_line("user", WHOLE_QUOTE),
                                 transcript_line("user", "shipping is the next step")])
        live, why = stop_is_live(c, tpath)
        check("quote control: Stop blocks a rewrite that drops a lane id, so it judges here",
              live, "the Stop reason: %r" % why[:160])
        first = section_text([quote_line(WHOLE_QUOTE), quote_line("ship"), quote_line("wicked"), KEEP_LINE])
        check("quote control: a rewrite that keeps every quoted line passes Stop",
              stop_block(c, tpath, first, first) == "", "Stop blocked the kept handoff")
        reason = stop_block(c, tpath, first, section_text([KEEP_LINE]))
        check("quote: a rewrite that drops a whole owner quote is blocked at Stop, and the block names it",
              WHOLE_QUOTE in reason, "the Stop reason: %r" % reason[:160])
        check("quote: a quoted word that is not the owner's whole words is not kept",
              not re.search(r"\b(ship|wicked)\b", reason), "the Stop reason names %r" % reason[:160])
    finally:
        c.cleanup()


def case_two_word_owner_quote_is_kept():
    """A two-word quote of the owner's words is kept as a longer one is: a rewrite that drops `love it` is blocked at Stop
    and the block names it. Control: a rewrite that keeps the line passes Stop."""
    c = Case("quote-two")
    try:
        tpath = os.path.join(c.root, "transcript.jsonl")
        write_transcript(tpath, [transcript_line("user", "love it")])
        live, why = stop_is_live(c, tpath)
        check("two-word quote control: Stop blocks a rewrite that drops a lane id, so it judges here",
              live, "the Stop reason: %r" % why[:160])
        first = section_text([quote_line("love it"), KEEP_LINE])
        check("two-word quote control: a rewrite that keeps the line passes Stop",
              stop_block(c, tpath, first, first) == "", "Stop blocked the kept handoff")
        reason = stop_block(c, tpath, first, section_text([KEEP_LINE]))
        check("two-word quote: a rewrite that drops `love it` is blocked at Stop, and the block names it",
              "love it" in reason, "the Stop reason: %r" % reason[:160])
    finally:
        c.cleanup()


def case_owner_quote_past_any_cap_is_kept():
    """No cap on the owner quotes the Stop check keeps: a handoff of quotes that fills half the handoff size limit keeps
    its last quote, and a rewrite that drops that quote is blocked at Stop and names it. The count comes from the size
    limit, not from a number of mine. Control: a rewrite that keeps every quote passes Stop."""
    c = Case("quote-past-cap")
    try:
        target = handoff_limit() * 7 // 4   # half the limit: 3.5 bytes a token, and half of it
        quotes, size, i = [], 0, 0
        while size < target:
            words = "owner line %04d keeps the audit hold for item %04d" % (i, i)
            quotes.append(words)
            size += len(quote_line(words)) + 1
            i += 1
        tpath = os.path.join(c.root, "transcript.jsonl")
        write_transcript(tpath, [transcript_line("user", words) for words in quotes])
        live, why = stop_is_live(c, tpath)
        check("past cap control: Stop blocks a rewrite that drops a lane id, so it judges here",
              live, "the Stop reason: %r" % why[:160])
        first = section_text([quote_line(words) for words in quotes] + [KEEP_LINE])
        check("past cap control: a rewrite that keeps every quote passes Stop",
              stop_block(c, tpath, first, first) == "", "Stop blocked the kept handoff")
        second = section_text([quote_line(words) for words in quotes[:-1]] + [KEEP_LINE])
        reason = stop_block(c, tpath, first, second)
        check("past cap: a rewrite that drops the last of %d owner quotes is blocked at Stop, and names it" % len(quotes),
              quotes[-1] in reason, "the Stop reason: %r" % reason[:160])
    finally:
        c.cleanup()


def case_reworded_quote_is_refused():
    """A quote keeps the owner's whole words inside its double quotes. A rewrite that changes one of those words is
    blocked at Stop, and so is one that keeps the words with the quote marks dropped, since the words then stand as prose
    and the span is no longer quoted. Each block names the owner's words. Control: a rewrite that keeps the owner's
    words exactly, in quotes, passes Stop."""
    reworded = WHOLE_QUOTE.replace("next", "following")
    c = Case("quote-reworded")
    try:
        tpath = os.path.join(c.root, "transcript.jsonl")
        write_transcript(tpath, [transcript_line("user", WHOLE_QUOTE)])
        first = section_text([quote_line(WHOLE_QUOTE), KEEP_LINE])
        check("reworded quote control: a rewrite that keeps the owner's words exactly passes Stop",
              stop_block(c, tpath, first, first) == "", "Stop blocked the kept handoff")
        reason = stop_block(c, tpath, first, section_text([quote_line(reworded), KEEP_LINE]))
        check("reworded quote: a rewrite that replaces the owner's words with one changed word is blocked at Stop, naming them",
              WHOLE_QUOTE in reason, "the Stop reason: %r" % reason[:160])
        unquoted = stop_block(c, tpath, first, section_text(["- Owner: %s" % WHOLE_QUOTE, KEEP_LINE]))
        check("unquoted quote: a rewrite that keeps the owner's words with the quote marks dropped is blocked at Stop, naming them",
              WHOLE_QUOTE in unquoted, "the Stop reason: %r" % unquoted[:160])
    finally:
        c.cleanup()


# --------------------------------------------------------------------------- the audit's reply at the Stop check
# The audit's MISSING, STALE and DONE lists and the owner's quotes decide what a rewrite may drop. Each case below writes
# the reply into the transcript as the audit spawn's result and judges the rewrite with the real Stop hook. A pass proves
# nothing until Stop judges, so each case first shows Stop block a dropped lane id or a dropped token.

PR_QUOTE = "keep the audit hold for #3840"        # the owner's words; the quoted handoff line holds #3840 once
OTHER_PR_QUOTE = "keep the audit hold for #3841"  # the owner's words for a second quoted line
PR_STALE = "STALE\n- `#3840` no longer standing\n"  # clears #3840 from the baseline; a STALE token frees no quote
ASK_QUOTE = '- Ask: "%s"' % ASK_PHRASE
ASK_REPLY = "MISSING\n- `%s` owed by the owner\n" % ASK_PHRASE
MISSING_IDS = ["#%d" % number for number in range(4101, 4121)]


def case_prose_and_named_pr_free_no_quote():
    """A DONE token frees the owner's quote only on a list item that names no other PR number. A prose line under the DONE
    list frees nothing, and neither does a list item that names another PR. Control: a list item that names the landing
    and no other PR frees the quote, so the drop passes."""
    first = section_text([quote_line(PR_QUOTE), KEEP_LINE])
    drop = section_text([KEEP_LINE])
    live = audit_stop("quote-prose-live", (PR_QUOTE,), first, section_text([]), PR_STALE + "DONE\n- `#4001` merged\n")
    check("prose DONE: Stop judges here, and blocks a dropped lane id",
          "lane:keep-me" in live, "the Stop reason: %r" % live[:160])
    prose = audit_stop("quote-prose", (PR_QUOTE,), first, drop,
                       PR_STALE + "DONE\n- `#4001` merged\n\nAlso `#3840` merged.\n")
    check("a prose line under the DONE list frees no quote: the drop is blocked, naming the owner's words",
          PR_QUOTE in prose, "the Stop reason: %r" % prose[:160])
    named = audit_stop("quote-named-pr", (PR_QUOTE,), first, drop, PR_STALE + "DONE\n- `#3840` merged in #4002\n")
    check("a DONE list item that names another PR number frees no quote: the drop is blocked, naming the owner's words",
          PR_QUOTE in named, "the Stop reason: %r" % named[:160])
    freed = audit_stop("quote-freed", (PR_QUOTE,), first, drop, PR_STALE + "DONE\n- `#3840` merged\n")
    check("control: a DONE list item that names the landing and no other PR frees the quote: the drop passes",
          freed == "", "Stop blocked the drop: %r" % freed[:160])


def case_done_list_item_frees_only_its_first_token():
    """A DONE list item with two tokens frees the quote of its first token only. Control: the first token's quote is freed
    by the same line, so the block does not name it."""
    first = section_text([quote_line(PR_QUOTE), quote_line(OTHER_PR_QUOTE), KEEP_LINE])
    reply = PR_STALE + "- `#3841` no longer standing\n" + "DONE\n- `#3840` merged, `#3841` merged\n"
    reason = audit_stop("quote-first-token", (PR_QUOTE, OTHER_PR_QUOTE), first, section_text([KEEP_LINE]), reply)
    check("a DONE list item frees only its first token's quote: the second quote is blocked, naming its words",
          OTHER_PR_QUOTE in reason, "the Stop reason: %r" % reason[:200])
    check("control: the first token's quote is freed by the same line, so the block does not name it",
          PR_QUOTE not in reason, "the Stop reason: %r" % reason[:200])


def case_landing_word_decides_a_quote_held_once():
    """A quote whose token is held once, on its own line, is freed by a DONE line only when that line says the work
    landed (merged). A DONE line with no landing word keeps it, so the landing word decides. The control is the same
    quote on a line that says merged."""
    first = section_text([quote_line(PR_QUOTE), KEEP_LINE])
    drop = section_text([KEEP_LINE])
    live = audit_stop("quote-landing-live", (PR_QUOTE,), first, section_text([]), "DONE\n- `#3840` merged\n")
    check("landing: Stop judges here, and blocks a dropped lane id",
          "lane:keep-me" in live, "the Stop reason: %r" % live[:160])
    handled = audit_stop("quote-handled", (PR_QUOTE,), first, drop, "DONE\n- `#3840` handled\n")
    check("a DONE line with no landing word keeps the quote held once: the drop is blocked, naming the owner's words",
          PR_QUOTE in handled, "the Stop reason: %r" % handled[:160])
    merged = audit_stop("quote-merged", (PR_QUOTE,), first, drop, "DONE\n- `#3840` merged\n")
    check("control: the same quote on a DONE line that says merged is freed: the drop passes",
          merged == "", "Stop blocked the drop: %r" % merged[:160])


def case_missing_phrase_is_met_only_inside_a_new_quote():
    """A MISSING token that is not an id is met only inside a double-quoted span that the old handoff did not already
    hold. A bare copy of the phrase, one more than the old handoff held, is refused; so is a second copy of a quoted span
    the old handoff held. Controls: a new quoted span that holds the phrase passes, also when it wraps across a line; a
    MISSING id held bare passes, since an id needs no quote."""
    first = section_text([ASK_LINE, KEEP_LINE])
    live = audit_stop("missing-live", (), first, section_text([]), ASK_REPLY)
    check("MISSING phrase: Stop judges here, and blocks a dropped lane id",
          "lane:card-wording-shrink" in live, "the Stop reason: %r" % live[:160])
    bare = audit_stop("missing-bare", (), first,
                      section_text([ASK_LINE, KEEP_LINE, "- Owner still wants " + ASK_PHRASE]), ASK_REPLY)
    check("a MISSING phrase held bare one more time is refused: the Stop block names it",
          ASK_PHRASE in bare, "the Stop reason: %r" % bare[:160])
    same_quote = audit_stop("missing-same-quote", (), section_text([ASK_QUOTE, KEEP_LINE]),
                            section_text([ASK_QUOTE, ASK_QUOTE, KEEP_LINE]), ASK_REPLY)
    check("a second copy of a quoted span the old handoff held is no new quote: the Stop block names the phrase",
          ASK_PHRASE in same_quote, "the Stop reason: %r" % same_quote[:160])
    new_quote = audit_stop("missing-new-quote", (), first,
                           section_text([ASK_LINE, KEEP_LINE, '- Note: "%s" for the lane.' % ASK_PHRASE]), ASK_REPLY)
    check("control: a new double-quoted span that holds the phrase meets it: Stop passes",
          new_quote == "", "Stop blocked the rewrite: %r" % new_quote[:160])
    wrapped = audit_stop("missing-wrapped-quote", (), first,
                         section_text([ASK_LINE, KEEP_LINE, '- Note: "options as rows,\nrecency fold" for the lane.']),
                         ASK_REPLY)
    check("control: a new quoted span that wraps the phrase across a line meets it: Stop passes",
          wrapped == "", "Stop blocked the rewrite: %r" % wrapped[:160])
    id_bare = audit_stop("missing-id-bare", (), section_text([KEEP_LINE]), section_text([KEEP_LINE, "- `#4100` open PR"]),
                         "MISSING\n- `#4100` open PR with no line in the handoff\n")
    check("control: a MISSING id held bare is met, since an id needs no quote: Stop passes",
          id_bare == "", "Stop blocked the rewrite: %r" % id_bare[:160])


def case_stop_block_names_every_lacking_token():
    """A rewrite that drops twenty MISSING ids is refused at Stop, and the block names every one of them. Control: a
    rewrite that holds all twenty passes Stop."""
    reply = "MISSING\n" + "".join("- `%s` open PR with no line in the handoff\n" % token for token in MISSING_IDS)
    first = section_text([KEEP_LINE])
    reason = audit_stop("block-all-dropped", (), first, section_text([KEEP_LINE]), reply)
    unnamed = [token for token in MISSING_IDS if "`%s`" % token not in reason]
    check("a rewrite that drops twenty MISSING ids is refused, and the block names every one of them",
          bool(reason) and not unnamed, "refused: %s; not named: %r" % (bool(reason), unnamed))
    held = audit_stop("block-all-held", (), first,
                      section_text([KEEP_LINE] + ["- `%s` open PR" % token for token in MISSING_IDS]), reply)
    check("control: a rewrite that holds all twenty ids passes Stop",
          held == "", "Stop blocked the rewrite: %r" % held[:160])


def quote_store_lines(err):
    """The stderr lines that name the quote store as unreadable."""
    return [line for line in err.splitlines() if "quote" in line.lower() and UNREADABLE_WORDS.search(line.lower())]


def case_unreadable_quote_store_says_so_on_stderr():
    """A quote store that Stop cannot read says so on stderr. PreCompact stores the owner's quoted spans in the state file;
    here the quotes field is a number, so Stop reads no quote and would pass a rewrite that drops the quoted line. Stop
    prints one line that names the quotes as unreadable. Control: with a readable store the same rewrite prints no such
    line, and Stop blocks the drop, so the silence does not come from a Stop that never judges quotes."""
    def unreadable_quotes(case):
        with open(case.state_path(), "r", encoding="utf-8") as f:
            state = json.load(f)
        state["quotes"] = 1
        with open(case.state_path(), "w", encoding="utf-8") as f:
            json.dump(state, f)

    first = section_text([quote_line(WHOLE_QUOTE), KEEP_LINE])
    second = section_text([KEEP_LINE])
    c = Case("quote-store-unreadable")
    try:
        tpath = os.path.join(c.root, "transcript.jsonl")
        write_transcript(tpath, [transcript_line("user", WHOLE_QUOTE)])
        err = []
        stop_block(c, tpath, first, second, between=unreadable_quotes, stderr=err)
        check("unreadable quote store: Stop says on stderr that the quotes are unreadable",
              bool(quote_store_lines("".join(err))), "stderr: %r" % "".join(err)[-200:])
    finally:
        c.cleanup()
    c = Case("quote-store-readable")
    try:
        tpath = os.path.join(c.root, "transcript.jsonl")
        write_transcript(tpath, [transcript_line("user", WHOLE_QUOTE)])
        err = []
        reason = stop_block(c, tpath, first, second, stderr=err)
        check("quote store control: with a readable store, Stop blocks the drop of the owner's quote",
              WHOLE_QUOTE in reason, "the Stop reason: %r" % reason[:160])
        check("quote store control: with a readable store, Stop prints no unreadable-quote line",
              not quote_store_lines("".join(err)), "stderr: %r" % "".join(err)[-200:])
    finally:
        c.cleanup()


# --------------------------------------------------------------------------- A replace that survives a reader
# file_lock.replace_file(temp, path, clock=..., sleep=...): on Windows a PermissionError is tried again until a
# short bound, then raised; elsewhere it is a plain os.replace. Windows gets a real open handle. Elsewhere a
# patched os.replace stands in for the refusal, and os.name reads "nt" only while the home itself runs.

ON_WINDOWS = os.name == "nt"
# A wait that never ends stops here: fake sleeps, far past any short bound.
MOST_SLEEPS = 100000


def _refusal():
    return PermissionError(13, "destination held by a reader (stand-in)")


class Reader(object):
    """A reader that holds `path` open until release()."""

    def __init__(self, path):
        self.path = path
        self.handle = None

    def __enter__(self):
        self.handle = open(self.path, "r", encoding="utf-8")
        self.real = os.replace
        if not ON_WINDOWS:
            def replace(src, dst, *a, **k):
                if self.handle is not None and dst == self.path:
                    raise _refusal()
                return self.real(src, dst, *a, **k)
            os.replace = replace
        return self

    def release(self):
        if self.handle is not None:
            self.handle.close()
            self.handle = None

    def __exit__(self, *exc):
        self.release()
        os.replace = self.real
        return False


def _replace_as(name, temp, path, clock, sleep, **more):
    """The home, with os.name reading `name` while it runs. With no home, the plain os.replace a caller does today."""
    import file_lock
    home = getattr(file_lock, "replace_file", None)
    saved = os.name
    os.name = name
    try:
        if home is None:
            os.replace(temp, path)
        else:
            home(temp, path, clock=clock, sleep=sleep, **more)
    except Exception as e:
        return "%s: %s" % (type(e).__name__, e)
    finally:
        os.name = saved
    return None


def _fake_time(on_sleep=None):
    """(clock, sleep, waits): a clock that only its own sleep moves."""
    waits = []

    def sleep(seconds):
        waits.append(seconds)
        if len(waits) > MOST_SLEEPS:
            raise RuntimeError("the wait has no bound")
        if on_sleep:
            on_sleep()

    return (lambda: 1000.0 + sum(waits)), sleep, waits


def _old_and_new(folder):
    path, temp = os.path.join(folder, "state.json"), os.path.join(folder, "state.json.tmp")
    put(path, "old")
    put(temp, "new")
    return temp, path


def _text_of(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except OSError:
        return None


def case_replace_file_waits_out_a_reader():
    folder = tempfile.mkdtemp(prefix="replace_reader_", dir=RUN_FOLDER)
    temp, path = _old_and_new(folder)
    with Reader(path) as reader:
        clock, sleep, waits = _fake_time(on_sleep=reader.release)
        err = _replace_as("nt", temp, path, clock, sleep)
    check("replace: a reader that lets go does not lose the write on Windows",
          err is None and _text_of(path) == "new" and not os.path.exists(temp) and len(waits) >= 1,
          "error %s, file %r, waits %d" % (err, _text_of(path), len(waits)))


def case_replace_file_still_raises():
    """Controls: a reader that never lets go, and a system that is not Windows."""
    folder = tempfile.mkdtemp(prefix="replace_held_", dir=RUN_FOLDER)
    temp, path = _old_and_new(folder)
    with Reader(path):
        clock, sleep, waits = _fake_time()
        err = _replace_as("nt", temp, path, clock, sleep)
    check("replace: a file never released still raises PermissionError after a short bound",
          (err or "").startswith("PermissionError") and _text_of(path) == "old" and sum(waits) <= 60,
          "error %s, file %r, waited %r s" % (err, _text_of(path), sum(waits)))

    real = os.replace

    def refuse(src, dst, *a, **k):
        raise _refusal()

    clock, sleep, waits = _fake_time()
    os.replace = refuse
    try:
        err = _replace_as("posix", temp, path, clock, sleep)
    finally:
        os.replace = real
    check("replace: off Windows a PermissionError raises at once",
          (err or "").startswith("PermissionError") and not waits, "error %s, waits %d" % (err, len(waits)))


def case_replace_file_raises_at_once_for_a_refusal_that_cannot_end():
    """On Windows a folder or a read-only file at the destination refuses every try, so no wait is owed."""
    folder = tempfile.mkdtemp(prefix="replace_never_", dir=RUN_FOLDER)
    temp, path = _old_and_new(folder)
    a_folder, read_only = os.path.join(folder, "a_folder"), os.path.join(folder, "read_only.json")
    os.mkdir(a_folder)
    put(read_only, "old")
    os.chmod(read_only, 0o444)
    pending = os.path.join(folder, "pending.json")
    real_replace, real_stat = os.replace, os.stat

    def refuse(src, dst, *a, **k):
        raise _refusal()

    def stat_or_refused(target, *a, **k):  # a file deleted while another process holds it refuses a read of its own
        if target == pending:
            raise _refusal()
        return real_stat(target, *a, **k)

    def tried(target, give_up_in=None):
        clock, sleep, waits = _fake_time()
        more = {} if give_up_in is None else {"give_up_at": clock() + give_up_in}
        err = _replace_as("nt", temp, target, clock, sleep, **more)
        return (err or "").startswith("PermissionError"), err, len(waits)

    os.replace, os.stat = refuse, stat_or_refused
    try:
        for label, target in (("a folder", a_folder), ("a read-only file", read_only)):
            raised, err, waits = tried(target)
            check("replace: %s at the destination raises at once on Windows" % label, raised and not waits,
                  "error %s, waits %d" % (err, waits))
        for label, target in (("a writable file", path), ("no file", os.path.join(folder, "absent.json")),
                              ("a file that cannot be read", pending)):
            raised, err, waits = tried(target)
            check("replace control: %s at the destination is still tried again" % label, raised and waits,
                  "error %s, waits %d" % (err, waits))
        raised, err, waits = tried(read_only, give_up_in=1.0)
        check("replace control: a caller's own give_up_at still retries a read-only destination", raised and waits,
              "error %s, waits %d" % (err, waits))
    finally:
        os.replace, os.stat = real_replace, real_stat
        os.chmod(read_only, 0o644)


class RefusedOnce(object):
    """The first os.replace onto a file named `name` is refused, as when a reader holds it. The home, when there
    is one, reads os.name as "nt" while it runs, and only then: the caller keeps the host's own name."""

    def __init__(self, name):
        self.name = name
        self.refused = 0

    def __enter__(self):
        import file_lock
        self.lock = file_lock
        self.real = os.replace
        self.home = getattr(file_lock, "replace_file", None)

        def replace(src, dst, *a, **k):
            if not self.refused and os.path.basename(dst) == self.name:
                self.refused += 1
                raise _refusal()
            return self.real(src, dst, *a, **k)

        def home(*a, **k):
            saved = os.name
            os.name = "nt"
            try:
                return self.home(*a, **k)
            finally:
                os.name = saved

        os.replace = replace
        if self.home is not None:
            file_lock.replace_file = home
        return self

    def __exit__(self, *exc):
        os.replace = self.real
        if self.home is not None:
            self.lock.replace_file = self.home
        return False


def _write_through_a_reader(label, path, write, holds):
    """Run `write()` with its first replace onto `path` refused; `holds(text of path)` says the write landed."""
    with RefusedOnce(os.path.basename(path)) as refusal:
        try:
            write()
            err = None
        except Exception as e:
            err = "%s: %s" % (type(e).__name__, e)
    text = _text_of(path)
    check("replace caller: %s keeps its write past a reader" % label,
          refusal.refused == 1 and text is not None and holds(text),
          "refused %d time(s), error %s, file %r" % (refusal.refused, err, text and text[:200]))


def case_override_write_survives_a_reader():
    import override
    path = os.path.join(tempfile.mkdtemp(prefix="replace_override_", dir=RUN_FOLDER), "session.json")
    put(path, '{"n": 1}')
    _write_through_a_reader("override._write", path, lambda: override._write(path, {"n": 2}),
                            lambda text: json.loads(text) == {"n": 2})


def case_session_home_record_survives_a_reader():
    import guard_checkout
    root = os.path.realpath(tempfile.mkdtemp(prefix="replace_home_", dir=RUN_FOLDER))
    primary = os.path.join(root, "repo")
    lane = os.path.join(primary, ".claude", "worktrees", "lane")
    os.makedirs(os.path.join(primary, ".git"))
    os.makedirs(lane)
    payload = {"session_id": "sess-replace-home"}
    record = guard_checkout.session_home_record(payload, primary)
    _write_through_a_reader("guard_checkout.session_home_keep", record,
                            lambda: guard_checkout.session_home_keep(payload, "Bash", lane),
                            lambda text: text == lane)


def case_scratchpad_writer_record_survives_a_reader():
    import guard_shared_tree
    record = os.path.join(tempfile.mkdtemp(prefix="replace_writer_", dir=RUN_FOLDER), ".writers", "abc123")
    real = guard_shared_tree.scratchpad_writer_record
    guard_shared_tree.scratchpad_writer_record = lambda where, session_id: record
    try:
        _write_through_a_reader(
            "guard_shared_tree.scratchpad_record_writer", record,
            lambda: guard_shared_tree.scratchpad_record_writer("x", "sess-replace-writer", "agent-7"),
            lambda text: text == "agent-7")
    finally:
        guard_shared_tree.scratchpad_writer_record = real


# The total-time cap of a read in the SessionEnd hook (decision hang-stop); the app cuts the event at 60 s.
SESSION_END_WAIT_MOST = 10


def _held_pointer_stops_inside_session_end(path, write):
    """A pointer file that is never released: the hook's own tries end well inside its event. The clock is fake
    only while replace_file runs, and starts at the real one, so a give_up_at the caller set still compares."""
    import file_lock
    real_replace, home = os.replace, file_lock.replace_file
    refused, waits = [], []

    def replace(src, dst, *a, **k):
        if os.path.basename(dst) == os.path.basename(path):
            refused.append(dst)
            raise _refusal()
        return real_replace(src, dst, *a, **k)

    def held(*a, **k):
        saved = os.name, time.monotonic, time.sleep
        start = time.monotonic()
        _, sleep, slept = _fake_time()
        os.name, time.monotonic, time.sleep = "nt", lambda: start + sum(slept), sleep
        try:
            return home(*a, **k)
        finally:
            os.name, time.monotonic, time.sleep = saved
            waits.extend(slept)

    os.replace, file_lock.replace_file = replace, held
    try:
        write()
    except PermissionError:
        pass
    finally:
        os.replace, file_lock.replace_file = real_replace, home
    check("replace caller: a held SessionEnd pointer stops inside its event",
          len(refused) > 1 and sum(waits) <= SESSION_END_WAIT_MOST,
          "refused %d time(s), waited %.1f s, most %d s" % (len(refused), sum(waits), SESSION_END_WAIT_MOST))


def case_precompaction_writes_survive_a_reader():
    """The three sites of swlshiv_precompaction.py: the state file, the digest and the SessionEnd pointer."""
    for site in ("state", "digest", "pointer"):
        c = Case("replace_" + site)
        try:
            tpath = os.path.join(c.root, "transcript.jsonl")
            write_transcript(tpath, [transcript_line("user", [{"type": "text", "text": "replace-marker"}])])
            with Env(CLAUDE_CONFIG_DIR=c.cfg):
                mod = under_test()
                payload = {"session_id": c.session_id, "transcript_path": tpath, "cwd": c.repo}
                if site == "state":
                    path, holds = mod.state_path(c.session_id), lambda text: json.loads(text).get("ok") is True
                    write = lambda: mod.run_precompact(payload)
                elif site == "digest":
                    path, holds = mod.digest_path(c.session_id), lambda text: "replace-marker" in text
                    write = lambda: mod.run_precompact(payload)
                else:
                    path = os.path.join(mod.pointer_dir(), "%s.json" % c.session_id)
                    holds = lambda text: json.loads(text).get("session_id") == c.session_id
                    write = lambda: mod.run_session_end(dict(payload, reason="clear"))
                _write_through_a_reader("swlshiv_precompaction %s file" % site, path, write, holds)
                if site == "pointer":
                    _held_pointer_stops_inside_session_end(path, write)
                    import git_reads
                    cap = git_reads.READ_TOTAL_SECONDS
                    del git_reads.READ_TOTAL_SECONDS
                    os.remove(path)
                    try:
                        write()
                        check("replace caller: a git_reads.py with no READ_TOTAL_SECONDS still gets the SessionEnd pointer",
                              holds(_text_of(path) or "{}"), "file %r" % _text_of(path))
                    finally:
                        git_reads.READ_TOTAL_SECONDS = cap
        finally:
            c.cleanup()


# --------------------------------------------------------------------------- the facts file (decision precompact-handoff)
# --audit-brief writes state/handoff/<session>.facts: what is true now for each thing the handoff names. One line each:
#   PR #N: draft, head <sha> | PR #N: ready, head <sha> | PR #N: not open | PR #N: UNKNOWN
#   card N: open|answered, <export commit time> | card N: UNKNOWN
#   job <id>: running
#   branch <name>: head <sha> | branch <name>: UNKNOWN
# The record branch and the named branches live on a local bare origin; gh is the goal cases' stand-in.

FACTS_V1 = "2026-12-01T12:00:00-06:00"
FACTS_V2 = "2026-12-02T12:00:00-06:00"
FACTS_SIDE = ("lane/facts-side", "lane/facts-other")
FACTS_ADDED = "2026-11-30T00:00:00Z"
FACTS_AT = "2026-12-01T00:00:00Z"
# (card number, what the facts file says, item kind, item `added`, the saved answer). A saved answer is not an answer when
# it is a comment, asks something back, is parked, or is older than the reworded item, as page.html asksBack and
# stale_pages.asks_back read it.
FACTS_CARDS = (
    (1401, "open", "decision", FACTS_ADDED, {"choice": "none", "commentOnly": True, "note": "what is this?"}),
    (1402, "open", "decision", FACTS_ADDED, {"choice": "none", "note": "which repo do you mean?"}),
    (1403, "open", "decision", FACTS_ADDED, {"parked": True, "choice": "a"}),
    (1404, "open", "decision", "2026-12-01T12:00:00Z", {"choice": "a"}),
    (1405, "answered", "decision", FACTS_ADDED, {"choice": "a", "label": "Option A"}),
    (1406, "answered", "task", FACTS_ADDED, {"done": True, "note": "did it"}),
    (1407, "answered", "decision", FACTS_ADDED, {"choice": "none"}),
    (1408, "open", "task", FACTS_ADDED, {"note": "where is the button?"}),
)


def facts_path(c, sid=None):
    return os.path.join(c.cfg, "state", "handoff", "%s.facts" % (sid or c.session_id))


def facts_lines(c):
    return (read_text(facts_path(c)) or "").splitlines()


def facts_of(c, head):
    """The facts lines that start with `head:`."""
    return [ln for ln in facts_lines(c) if ln.startswith(head + ":")]


def facts_origin(c, record=True):
    """A bare `origin` for the case repo: the side branches of FACTS_SIDE and, with `record`, a `roadmap` branch whose
    tip answers card 1347 and leaves 1388 open. The answer reaches origin after the repo's last fetch, so only a fetch
    shows it. Returns {branch: sha}."""
    bare = os.path.join(c.root, "origin.git")
    subprocess.run(["git", "init", "-q", "--bare", bare], capture_output=True, check=True)
    put(os.path.join(c.repo, ".claude", "layout-extras.json"),
        json.dumps({"kinds": {}, "waiting-page": "https://claude.ai/code/artifact/11111111-2222-3333-4444-555555555555"}))
    _git(c.repo, "add", "-A")
    _git(c.repo, "commit", "-q", "-m", "layout")
    _git(c.repo, "remote", "add", "origin", bare)
    main = _git(c.repo, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    heads = {}
    for branch in FACTS_SIDE:
        _git(c.repo, "commit", "-q", "--allow-empty", "-m", branch)
        heads[branch] = _git(c.repo, "rev-parse", "HEAD").stdout.strip()
        _git(c.repo, "push", "-q", "origin", "HEAD:refs/heads/" + branch)
    if not record:
        return heads

    def commit(files, when):
        for rel, data in files.items():
            put(os.path.join(c.repo, "waiting", rel), json.dumps(data, indent=2) + "\n")
        _git(c.repo, "add", "-A")
        env = dict(os.environ, GIT_COMMITTER_DATE=when, GIT_AUTHOR_DATE=when)
        _git(c.repo, "commit", "-q", "-m", "export", env=env)

    items = {"items/one.json": {"id": "one", "n": 1347}, "items/two.json": {"id": "two", "n": 1388}}
    answers = {"answers/one.json": {"item": "one", "n": 1347}}
    for n, _, kind, added, answer in FACTS_CARDS:
        items["items/c%d.json" % n] = {"id": "c%d" % n, "n": n, "kind": kind, "added": added}
        answers["answers/c%d.json" % n] = dict({"item": "c%d" % n, "n": n, "at": FACTS_AT}, **answer)
    # a parked line's own answer, keyed park.<id>: it answers no card
    items["items/c1409.json"] = {"id": "c1409", "n": 1409, "kind": "decision", "added": FACTS_ADDED}
    answers["answers/park.c1409.json"] = {"parked": True, "id": "c1409", "act": "unpark", "at": FACTS_AT}
    _git(c.repo, "checkout", "-q", "-b", "roadmap")
    commit(items, FACTS_V1)
    _git(c.repo, "push", "-q", "origin", "roadmap")
    commit(answers, FACTS_V2)
    _git(c.repo, "push", "-q", "origin", "HEAD:refs/heads/side")
    _git(bare, "update-ref", "refs/heads/roadmap", _git(c.repo, "rev-parse", "HEAD").stdout.strip())
    _git(c.repo, "checkout", "-q", main)
    _git(c.repo, "branch", "-q", "-D", "roadmap")
    return heads


def facts_brief(c, handoff, prs, lines=(), gh_fail=False, hidden=()):
    """--audit-brief under the process-start log, with the handoff, the gh answers and the transcript lines given.
    `hidden` names repos the token cannot see: each read of one answers HTTP 404."""
    put(c.fixture, json.dumps({"log": c.calls, "prs": {str(k): v for k, v in prs.items()}, "gh_fail": gh_fail,
                               "hidden": list(hidden),
                               "heads": {str(k): list(v) for k, v in GOAL_HEADS.items()}}))
    put(c.handoff_path(), handoff)
    tpath = os.path.join(c.root, "transcript.jsonl")
    write_transcript(tpath, [transcript_line("user", [{"type": "text", "text": "hello"}])] + list(lines))
    return run_audited(c, ["--audit-brief"], {"session_id": c.session_id, "transcript_path": tpath, "cwd": c.repo,
                                              "hook_event_name": "PreCompact"})


def git_starts_logged(c, verb=None):
    """The logged process starts of git, and with `verb` those of that git command."""
    return [ln for ln in audit_events(c) if re.search(r"\bgit(\.exe|\.cmd)?'", ln)
            and (verb is None or "'%s'" % verb in ln)]


def opened_pr_lines(number):
    """A PR-create call and its result: a PR this session opened, which the handoff need not name."""
    call = bash_call("tu-create", "gh pr create --draft --title t --body b")
    return [call, tool_result("https://github.com/o/r/pull/%d" % number, OWNER_TS, tool_use_id="tu-create")]


def case_facts_tell_the_pr_card_and_branch_state_now():
    """A handoff that says a PR is a draft and a card is open gets a facts file that says what is true now, with one
    read of each kind: one git fetch, one git grep, one git ls-remote for all named branches, and no PR read twice."""
    c = goal_case("facts-now")
    try:
        heads = facts_origin(c)
        handoff = ("## Goal\n- #101 draft, in review. #102 draft. #103 open.\n- card 1347, still open. page:1388 asked.\n"
                   "- branch `lane/facts-side` and branch `lane/facts-other` have no PR.\n"
                   "- card 1401, 1402, 1403, 1404, 1405, 1406, 1407, 1408, 1409 are on the page.\n"
                   "- swlshiv/banchi PR #45 is a draft.\n")
        p = facts_brief(c, handoff, {101: "open", 102: "draft", 103: "merged", 303: "draft", 45: "open"},
                        lines=opened_pr_lines(303), hidden=["swlshiv/banchi"])
        check("facts: --audit-brief exits 0 and raises nothing",
              p.returncode == 0 and "Traceback" not in p.stderr, "rc=%r err=%r" % (p.returncode, p.stderr[-300:]))
        text = facts_lines(c)
        for name, want in (("a PR the handoff calls a draft and that is now ready reads ready, with its head",
                            "PR #101: ready, head %s" % GOAL_HEADS[101][1]),
                           ("a PR that is still a draft reads draft", "PR #102: draft, head %s" % GOAL_HEADS[102][1]),
                           ("a PR this session opened and the handoff does not name is listed",
                            "PR #303: draft, head %s" % ("a" * 40))):
            check("facts: " + name, want in text, "want %r in %r" % (want, text))
        check("facts: a merged PR reads not open",
              [ln.split(",")[0] for ln in facts_of(c, "PR #103")] == ["PR #103: not open"], "facts: %r" % text)
        for card, state in ((1347, "answered"), (1388, "open")):
            got = facts_of(c, "card %d" % card)
            check("facts: card %d reads %s, as of the fetched export commit" % (card, state),
                  len(got) == 1 and got[0].startswith("card %d: %s" % (card, state)) and FACTS_V2[:10] in got[0],
                  "got %r of %r" % (got, text))
        for card, state in [(n, said) for n, said, _, _, _ in FACTS_CARDS] + [(1409, "open")]:
            got = facts_of(c, "card %d" % card)
            check("facts: card %d, by its saved answer, reads %s" % (card, state),
                  len(got) == 1 and got[0].startswith("card %d: %s" % (card, state)), "got %r" % got)
        about = [ln for ln in text if re.search(r"#45\b", ln)]
        check("facts: a bare #N on a line that names another repo never reads as this repo's PR",
              bool(about) and set(about) <= {"PR #45: UNKNOWN", "PR swlshiv/banchi#45: UNKNOWN"}, "got %r" % about)
        for branch in FACTS_SIDE:
            want = "branch %s: head %s" % (branch, heads[branch])
            check("facts: %s reads its head on origin" % branch, want in text, "want %r in %r" % (want, text))
        for verb in ("fetch", "grep", "ls-remote"):
            found = git_starts_logged(c, verb)
            check("facts cost: one git %s" % verb, len(found) == 1, "%d: %r" % (len(found), found))
        starts = git_starts_logged(c)
        check("facts cost: at most six git starts in all", len(starts) <= 6, "%d: %r" % (len(starts), starts))
        reads = []
        if os.path.isfile(c.calls):
            with open(c.calls, "r", encoding="utf-8") as f:
                reads = [ln.split() for ln in f if ln.startswith("gh ")]
        singles = [a for argv in reads for a in argv if re.search(r"/pulls/\d+$", a)]
        lists = [a for argv in reads for a in argv if re.search(r"/pulls(\?|$)", a)]
        check("facts cost: no PR is read twice, one list read at most per repo, and no other gh call",
              0 < len(reads) == len(singles) + len(lists) and len(singles) == len(set(singles))
              and len(lists) == len(set(lists)) <= 2, "gh calls: %r" % reads)
        check("facts: a card number is not read as a PR",
              bool(reads) and not [a for a in singles if a.endswith(("/1347", "/1388"))], "gh calls: %r" % reads)
    finally:
        c.cleanup()


def case_facts_list_running_jobs_only():
    c = goal_case("facts-jobs")
    try:
        lines = goal_job_lines(job="runjob1") + goal_job_lines(closed=True, job="endjob2")
        lines += monitor_lines("mon1") + monitor_lines("mon2", closed=True)
        lines += [json.dumps(r) for r in stall_fixtures().workflow_launch("flow1")]
        facts_brief(c, "## Goal\n- runjob1 and endjob2 still run.\n", {}, lines=lines)
        check("facts: a job still running is listed", "job runjob1: running" in facts_lines(c),
              "facts: %r" % facts_lines(c))
        check("facts: a live persistent Monitor is listed", "job mon1: running" in facts_lines(c),
              "facts: %r" % facts_lines(c))
        check("facts: a live local workflow is listed", "job flow1: running" in facts_lines(c),
              "facts: %r" % facts_lines(c))
        check("facts: an ended Monitor is not listed as running",
              os.path.isfile(facts_path(c)) and not facts_of(c, "job mon2"), "facts: %r" % facts_lines(c))
        check("facts: an ended job is not listed as running",
              os.path.isfile(facts_path(c)) and not facts_of(c, "job endjob2"), "facts: %r" % facts_lines(c))
        check("facts cost: no git ls-remote when the handoff names no branch",
              os.path.isfile(facts_path(c)) and not git_starts_logged(c, "ls-remote"),
              "%r" % git_starts_logged(c))
    finally:
        c.cleanup()


def case_facts_say_unknown_for_a_failed_read():
    """gh fails, origin cannot be reached and no record branch was ever fetched: each line reads UNKNOWN, never a
    state."""
    c = goal_case("facts-unknown")
    try:
        facts_origin(c, record=False)
        _git(c.repo, "remote", "set-url", "origin", os.path.join(c.root, "no-such.git"))
        for branch in FACTS_SIDE:
            _git(c.repo, "update-ref", "-d", "refs/remotes/origin/" + branch)
        p = facts_brief(c, "## Goal\n- #101 draft. card 1347 open. branch `lane/facts-side`.\n", {101: "open"},
                        gh_fail=True)
        check("facts unknown: --audit-brief exits 0 and raises nothing",
              p.returncode == 0 and "Traceback" not in p.stderr, "rc=%r err=%r" % (p.returncode, p.stderr[-300:]))
        for head in ("PR #101", "card 1347", "branch lane/facts-side"):
            check("facts unknown: %s reads UNKNOWN when its read fails" % head.split()[0],
                  facts_of(c, head) == [head + ": UNKNOWN"], "facts: %r" % facts_lines(c))
    finally:
        c.cleanup()
    # A 404 says nothing about a PR of a repo the token cannot see. It means `not open` only in a repo that was read.
    for name, numbers in (("one", (45,)), ("two", (45, 46))):
        c = goal_case("facts-404-" + name)
        try:
            handoff = "## Goal\n- #101 and #404 here.\n- %s waits.\n" % ", ".join("secret/repo#%d" % n for n in numbers)
            facts_brief(c, handoff, {101: "open", 404: "gone"}, hidden=["secret/repo"])
            for n in numbers:
                head = "PR secret/repo#%d" % n
                check("facts 404: %s reads UNKNOWN with %d PR(s) of an unseen repo" % (head, len(numbers)),
                      facts_of(c, head) == [head + ": UNKNOWN"], "facts: %r" % facts_lines(c))
            check("facts 404 control: a number with no PR in a repo that was read reads not open (%s)" % name,
                  facts_of(c, "PR #404") == ["PR #404: not open"], "facts: %r" % facts_lines(c))
        finally:
            c.cleanup()


def case_audit_brief_and_prompt_name_the_facts_file():
    c = goal_case("facts-brief")
    try:
        p = facts_brief(c, "## Goal\n- nothing named.\n", {})
        check("facts brief: a Facts: line names the file, and the file is written",
              "Facts: %s" % facts_path(c) in p.stdout.splitlines() and os.path.isfile(facts_path(c)),
              "brief: %r" % p.stdout[:900])
        text = " ".join(p.stdout.split())
        check("facts brief: a handoff line the facts contradict is listed under STALE",
              re.search(r"contradict[^.]{0,150}\bSTALE\b|\bSTALE\b[^.]{0,150}contradict", text) is not None,
              "no contradiction rule in the brief")
        check("facts brief: a changeable claim the file lacks is read now or said UNKNOWN",
              "UNKNOWN" in text, "the brief never says UNKNOWN")
    finally:
        c.cleanup()
    with open(os.path.join(HERE, "precompact_handoff_prompt.md"), "r", encoding="utf-8") as f:
        step3 = " ".join((step_body(f.read(), 3) or "").split())
    check("facts prompt: step 3 says the facts file outranks the compaction summary",
          re.search(r"facts file[^.]{0,100}\boutranks\b[^.]{0,60}\bcompaction summary\b", step3, re.I) is not None,
          "no such sentence in step 3")


def case_session_end_and_sweep_remove_the_facts_file():
    """A clear's SessionEnd removes this session's .facts file, and another reason keeps it. The reorient sweep removes
    one older than STALE_AGE and keeps a younger one."""
    c = Case("facts-clean")
    try:
        end = {"session_id": c.session_id, "hook_event_name": "SessionEnd", "cwd": c.repo}
        put(facts_path(c), "job x: running\n")
        c.run(["--session-end"], dict(end, reason="logout"))
        check("facts clean: a logout keeps the .facts file", os.path.isfile(facts_path(c)), "removed")
        c.run(["--session-end"], dict(end, reason="clear"))
        check("facts clean: a clear removes the .facts file", not os.path.exists(facts_path(c)), "still on disk")
        stale_age = 30 * 86400  # the age the sweep's records name, not read from the code under test
        for sid, age in (("dead-1", stale_age + 86400), ("live-1", stale_age - 86400)):
            put(facts_path(c, sid), "job x: running\n")
            then = os.path.getmtime(facts_path(c, sid)) - age
            os.utime(facts_path(c, sid), (then, then))
        c.run(["--reorient"], c.reorient_payload(source="clear"))
        check("facts clean: the sweep removes a stale .facts file",
              not os.path.exists(facts_path(c, "dead-1")), "still on disk")
        check("facts clean: the sweep keeps a .facts file under STALE_AGE old",
              os.path.isfile(facts_path(c, "live-1")), "removed")
    finally:
        c.cleanup()


def main() -> int:
    case_prompt_names_audit_agent()
    case_precompact_writes_digest_and_state()
    case_precompact_error_is_ok_false()
    case_reorient_ok_names_prompt_and_digest()
    case_reorient_tells_a_hat_holder_to_take_again()
    case_reorient_held_hat_git_starts()
    case_reorient_no_state_says_digest_missing()
    case_reorient_failed_state_says_digest_missing()
    case_settings_json()
    case_old_path_forwards_run_and_import()
    case_settings_window_reader_reads_675k()
    case_nudge()
    case_nudge_exact_boundary()
    case_nudge_uses_last_assistant_entry_and_sums_cache()
    case_nudge_stop_hook_active()
    case_nudge_failures_are_silent()
    case_nudge_limit_checkpoints()
    case_nudge_reads_messages_not_total()
    case_nudge_transcript_that_starts_before_a_compaction()
    case_nudge_close_checkpoint_dropped_and_bogus_first_entry()
    case_nudge_ignores_bogus_last_entries()
    case_nudge_settings()
    case_compact_threshold()
    case_nudge_top_checkpoint_at_threshold()
    case_checkpoint_ladder()
    case_nudge_small_room_margin()
    case_window_tiers_table()
    case_window_tier_follows_transcript_model()
    case_window_limit_suffix_forms()
    case_window_value_rows()
    case_handoff_path_not_frozen()
    case_handoffs_dir_is_made()
    case_handoffs_dir_keeps_other_sessions()
    case_prompt_lists_working_premises()
    case_prompt_step5_names_checked_stamp()
    case_prompt_names_list_home_not_copy()
    case_prompt_owner_waits_section()
    case_reorient_lists_weak_premises()
    case_reorient_premise_lines_survive_odd_text()
    case_reorient_flags_missing_premises()
    case_reorient_prints_plan_description_and_title()
    case_reorient_missing_plan_prints_not_found()
    case_reorient_moved_plan_prints_not_found()
    case_reorient_failed_git_read_prints_unknown()
    case_reorient_prints_each_plan_pointer()
    case_reorient_without_plan_pointer_prints_no_plan_line()
    case_reorient_survives_undecodable_handoff()
    case_reorient_copies_the_named_handoff()
    case_reorient_prints_the_copy_command_when_it_cannot_copy()
    case_handoff_inherit_copies_bytes_and_adds_the_line()
    case_handoff_inherit_refuses_an_existing_file()
    case_handoff_inherit_refuses_a_dangling_link()
    case_handoff_inherit_refuses_a_missing_old_handoff()
    case_handoff_inherit_refuses_a_bad_id()
    case_handoff_inherit_refuses_equal_ids()
    case_handoff_inherit_copy_drops_checked_dates()
    case_nudge_points_at_step4()
    case_premise_kinds_one_home()
    case_premise_cheap_check_reads_origin_main()
    case_premise_strength_comes_from_kinds()
    case_summary_fraction_table()
    case_summary_fraction_exact_key_beats_default()
    case_summary_fraction_sdk_or_repl()
    case_summary_fraction_falls_to_scalar()
    case_summary_fraction_defaults()
    case_summary_fraction_reads_config_dir_file()
    case_compact_threshold_reads_flag_and_remote()
    case_compact_threshold_pct_override_every_window()
    case_nudge_reads_summary_flag()
    case_digest_since_keeps_text_after_handoff()
    case_digest_lists_refused_acts_after_handoff()
    case_digest_plain_errors_are_not_refusals()
    case_digest_refusal_shapes()
    case_digest_refused_line_limits()
    case_precompact_digest_starts_at_handoff()
    case_precompact_digest_without_handoff()
    case_prompt_marker_names_the_sections()
    case_step4_bullets_lead_with_the_marker_names()
    case_code_holds_no_section_names()
    case_nudge_flags_a_damaged_handoff_once_per_mtime()
    case_nudge_sections_quiet_when_complete_absent_or_active()
    case_nudge_sections_fail_open_on_bad_prompt()
    case_nudge_sections_flags_an_empty_handoff()
    case_nudge_sections_count_numbered_headings()
    case_one_reader_for_the_premises_section()
    case_source_tokens_take_a_six_digit_run_id()
    case_backed_premises_forgets_reads_before_a_compact_boundary()
    case_read_call_texts_counts_only_the_sessions_reads_after_a_boundary()
    case_read_call_texts_skips_a_read_of_the_named_path()
    case_read_call_texts_failed_probe_is_out_by_default()
    case_read_call_texts_failed_probes_keeps_no_other_failed_shell_call()
    case_read_call_texts_failed_module_version_is_no_path_probe()
    case_owner_waits_heading_missing_blocks()
    case_owner_waits_refused_act_blocks()
    case_owner_waits_none_with_refusal_blocks()
    case_owner_waits_other_call_does_not_clear_refusal()
    case_owner_waits_cleared_by_later_success()
    case_owner_waits_plain_error_is_not_refusal()
    case_owner_waits_named_section_passes()
    case_owner_waits_blocks_once_per_stop()
    case_owner_waits_agent_payload_stays_quiet()
    case_owner_waits_non_coordinator_stays_quiet()
    case_owner_waits_lease_holder_is_coordinator()
    case_owner_waits_lease_command_moves_the_coordinator_verdict()
    case_owner_waits_lease_rows_read_from_a_copy_with_no_bin()
    case_owner_waits_lease_read_cost_of_a_plain_stop()
    case_owner_waits_no_handoff_stays_quiet()
    case_owner_waits_fails_open()
    case_owner_waits_writes_no_file_and_starts_one_git_read()
    case_owner_waits_cloud_record_id_blocks()
    case_owner_waits_cloud_other_record_stays_quiet()
    case_owner_waits_answer_key_is_the_act()
    case_owner_waits_cost_skips_plain_transcripts()
    case_owner_waits_fenced_comment_keeps_section()
    case_owner_waits_same_head_acts()
    case_owner_waits_odd_message_line_still_blocks()
    case_owner_waits_substring_act_blocks()
    case_owner_waits_alone_on_line_names_act()
    case_owner_waits_prose_line_names_no_act()
    case_f3_audit_brief_done_names_answered_items()
    case_repeated_precompact_keeps_dropped()
    case_first_compaction_writes_no_dropped()
    case_whitespace_only_change_is_not_dropped()
    case_incident_trimmed_ask_is_dropped()
    case_rewrite_to_empty_section_drops_every_line()
    case_full_size_rewrite_drops_only_the_cut_line()
    case_restamped_premise_is_not_dropped()
    case_unreadable_handoff_carries_dropped_forward()
    case_cut_file_keeps_every_row_past_the_size_limit()
    case_find_transcript_takes_the_latest_record()
    case_audit_brief_names_extract_and_the_rules()
    case_audit_pages_start_at_the_previous_boundary()
    case_audit_pages_show_each_kind_with_its_line()
    case_audit_pages_say_how_much_an_entry_was_cut()
    case_audit_pages_mark_every_left_out_result()
    case_audit_pages_show_a_jobs_id()
    case_audit_pages_read_queued_messages()
    case_audit_pages_keep_entries_whole()
    case_audit_window_marks_images_left_out()
    case_audit_window_shows_server_tool_blocks()
    case_audit_window_shows_a_blocking_hook()
    case_audit_window_counts_what_it_does_not_show()
    case_audit_window_labels_app_text_notice()
    case_audit_window_cuts_app_text_only_after_the_end_tag()
    case_audit_brief_without_pages_is_todays()
    case_audit_pages_are_replaced_not_cleared_first()
    case_audit_pages_cost_only_their_files()
    case_extract_keeps_an_ask_typed_before_an_earlier_boundary()
    case_extract_keeps_long_and_mid_turn_messages_whole()
    case_owner_quote_is_kept_only_when_its_words_are_whole()
    case_two_word_owner_quote_is_kept()
    case_owner_quote_past_any_cap_is_kept()
    case_reworded_quote_is_refused()
    case_prose_and_named_pr_free_no_quote()
    case_done_list_item_frees_only_its_first_token()
    case_landing_word_decides_a_quote_held_once()
    case_missing_phrase_is_met_only_inside_a_new_quote()
    case_stop_block_names_every_lacking_token()
    case_unreadable_quote_store_says_so_on_stderr()
    run_goal_order_cases()
    case_facts_tell_the_pr_card_and_branch_state_now()
    case_facts_list_running_jobs_only()
    case_facts_say_unknown_for_a_failed_read()
    case_audit_brief_and_prompt_name_the_facts_file()
    case_session_end_and_sweep_remove_the_facts_file()
    case_replace_file_waits_out_a_reader()
    case_replace_file_still_raises()
    case_replace_file_raises_at_once_for_a_refusal_that_cannot_end()
    case_override_write_survives_a_reader()
    case_session_home_record_survives_a_reader()
    case_scratchpad_writer_record_survives_a_reader()
    case_precompaction_writes_survive_a_reader()

    if FAILED:
        print()
        print("test_precompact_handoff FAIL: %d failing check(s)" % len(FAILED))
        return 1
    print()
    print("test_precompact_handoff PASS: all checks right")
    return 0


def run_named(names):
    """`python hooks/test_precompact_handoff.py <case> ...`: run only the named cases, so one
    case can be shown red or green without the minutes of the full run."""
    for name in names:
        fn = globals().get(name)
        if not (name.startswith("case_") and callable(fn)):
            check("named case %s exists" % name, False, "this file has no case of that name")
            continue
        fn()
    if FAILED:
        print()
        print("test_precompact_handoff FAIL: %d failing check(s)" % len(FAILED))
        return 1
    print()
    print("test_precompact_handoff PASS: named cases right")
    return 0


if __name__ == "__main__":
    try:
        names = sys.argv[1:]
        if not names and os.environ.get("MUTATE_ONLY"):  # hooks/mutate_guard.py names one required case
            cases = [fn for name, fn in sorted(globals().items()) if name.startswith("case_") and callable(fn)]
            names = [fn.__name__ for fn in named_cases(cases)]
        sys.exit(run_named(names) if names else main())
    finally:
        shutil.rmtree(RUN_FOLDER, ignore_errors=True)
