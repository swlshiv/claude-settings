#!/usr/bin/env python3
"""Cases for the wave-2 handoff hooks: decisions/precompact-handoff.md, items 8 and 9.
Standard library only, and no test runner.

Run it from the repository root:

    python hooks/test_handoff_wave2.py

Seams. Every seam is a CLI mode that reads one JSON payload on stdin.

Part 1, hooks/precompact_handoff.py:
  --session-end  (SessionEnd; session_id, reason, cwd). Reason `clear` writes one new file that
                 holds the old session id and the project dir as values. A value is a JSON
                 string or key, or a line or word of plain text. Any other reason writes no
                 pointer. Every reason records the session's project dir, in a place the
                 fallback reads. The cases check that by behavior, not by file.
  --reorient     (SessionStart; session_id, source, cwd). Source `clear`: names the OLD
                 session's handoff path, taken from the newest pointer for cwd. With no
                 pointer, it names the newest handoff for cwd. Source `fork`: names only the
                 handoff of the parent that the starting process's `--resume` flag names, never a
                 guess by cwd. With nothing to name, either prints the words "no handoff" and
                 names the NEW session's own handoff path.
                 A handoff belongs to a project dir through a record of that dir. A PreCompact,
                 a --nudge, or a SessionEnd run writes the record. Most fixtures seed a session
                 with a real PreCompact run in its dir. The quiet-session case uses --nudge and
                 SessionEnd only.
  (no flag)      PreCompact. Unchanged.
  /safe-stop     The pin. The mod runs HANDOFF_PY (mods/session-board/hooks/register.mjs) with
                 `-I -B -c`, cwd = the config dir. It reads JSON with exactly the keys handoff
                 and prompt. HANDOFF_PY is copied below, verbatim, and is not parsed.

Part 2, hooks/reread_check.py (new file):
  --post-compact (PostCompact; session_id, trigger, cwd). Sets the session's flag.
  --pre-read     (PreToolUse, tool Read; session_id, tool_name, tool_input.file_path, cwd).
                 Clears the flag when the path names this session's handoff, in any spelling:
                 full path, forward slashes (Windows only), 8.3 short name (Windows only),
                 long name, or `~/.claude/...`. It never denies the read: exit 0 and no deny or
                 block in stdout. A payload with `agent_id` (the hook fired inside an agent)
                 clears nothing: only the session's own Read counts.
  --stop         (Stop; session_id, stop_hook_active, cwd). With the flag set, stop_hook_active
                 false, and the handoff file present, prints {"decision": "block", "reason": ...},
                 and the reason names the handoff path. Otherwise exits 0 and blocks nothing.
                 Flags are per session.

Part 4, the compaction audit (hooks/reread_check.py and hooks/guard.py, rule compaction-audit,
decision precompact-handoff, item 16). After a compaction the main session must spawn one Agent whose
prompt's first non-blank line starts with `Audit:` before the guard passes its next call. Until then
the guard refuses each call the main session makes under compaction-audit, and --stop blocks once
after the handoff is read, naming the same remedy. The flag is <config dir>/state/handoff/<sid>.audit.
A spawn that a later guard rule refuses has not run, so it clears nothing. The marker is read as the
one home reads it (hooks/shared_names.py, EXPLORE_AUDIT_MARKER and BRIEF_MARKERS).
The guard is a seam too: one JSON payload on stdin, the decision on stdout. An agent's payload
(`agent_id`) is never refused and marks nothing. An Audit: brief marks the audit flag `sent` only when it
names the session's transcript path (the payload's transcript_path). The hold that a marked flag starts
clears it on a later call, and that clear sets <sid>.rewrite (decision precompact-handoff, item 16).

Part 10, the rewrite check (hooks/reread_check.py --stop, decision precompact-handoff). The next Stop after
the audit spawn judges the rewritten handoff. Required: the #N and fb- ids the handoff held at PreCompact
(the token set state.json keeps), the audit's MISSING ids, and the job ids that stall_watch.scan_jobs shows
live. The audit's DONE and STALE ids may go. An unreadable audit falls back to the baseline and the live jobs.
A #N or fb- id may also go on a proof (decision precompact-handoff, 17:19 CST Nov 26, 2026; 00:47 CST Dec 2, 2026):
the guard gathers the proof at the write, when REST shows the PR merged or closed or the feedback inbox marks the
id closed. Stop reads the proofs and makes no REST call. Part 12 holds those cases; the rest of Part 10 is unchanged.
A failed PreCompact state passes and clears the flag with one line. Helper: `precompact_handoff.py
--audit-brief` prints the brief, and the brief names the transcript path.

Bad stdin. Every mode of both modules exits 0 on empty stdin, a JSON list, JSON null, or
text that is not JSON. reread_check.py imports precompact_handoff.py; if that import fails,
every reread_check mode still exits 0.

Config. CLAUDE_CONFIG_DIR is <scratch>/home/.claude. HOME and USERPROFILE are <scratch>/home,
so `~/.claude` names the same folder as CLAUDE_CONFIG_DIR.

Stubs. PRECOMPACT_HANDOFF_UNDER_TEST and READ_CHECK_UNDER_TEST replace the two modules. An
always-pass stub (exit 0, no output) must fail every case, the /safe-stop pin included.

The /safe-stop pin guards a signature that already works, so it passes on the unchanged hook.

Each negative case carries a positive twin on a separate session. So a pass cannot come from
a hook that does nothing. The Read spelling cases and the twin use the same live check.
"""
import ast
import collections
import functools
import importlib.util
import itertools
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from case_runner_test import named_cases  # noqa: E402  the one MUTATE_ONLY filter (hooks/case_runner_test.py)
sys.path.insert(0, os.path.join(HERE, "..", "testing"))
import fake_claude  # noqa: E402  the one stub claude (testing/fake_claude.py), for a handoff write's model judge
from silent_child import silent_child  # noqa: E402  the one silent child under a short hang window (testing/silent_child.py)
import _nowindow  # noqa: E402  the one no-window child start, where each hung read is swapped in
import limits  # noqa: E402  the one home of the silence window row (hooks/limits.py)
sys.path.insert(0, os.path.join(HERE, "..", "tests"))
import lift_line  # noqa: E402  the one reader of a guard's stdout line (tests/lift_line.py)
from test_precompact_handoff import (  # noqa: E402
    ASK_LINE, ASK_PHRASE, HANDOFF_WITH_PREMISES, KEEP_LINE, KEEP_PHRASE, PLAN_LINE, PLAN_PATH, PLAN_POINTER, PLAN_SLUG,
    PLAN_TITLE,
    RUN_FOLDER, check_out_plan, commit_record, dropped_of, drops, ids_in, put, put_bytes, put_record_plan, record_name,
    record_ref, section_text, transcript_line, write_transcript)

PRECOMPACT = os.environ.get("PRECOMPACT_HANDOFF_UNDER_TEST") or os.path.join(
    HERE, "swlshiv_precompaction.py")
READ_CHECK = os.environ.get("READ_CHECK_UNDER_TEST") or os.path.join(HERE, "reread_check.py")
GUARD = os.environ.get("GUARD_UNDER_TEST") or os.path.join(HERE, "guard.py")
PROMPT_NAME = os.path.join("hooks", "precompact_handoff_prompt.md")

# Copied verbatim from mods/session-board/hooks/register.mjs (HANDOFF_PY, the .join('\n')).
# Keep the two in step by hand. Do not parse the .mjs.
HANDOFF_PY = "\n".join([
    'import sys, json',
    'sys.path.append(sys.argv[1])',
    'import precompact_handoff as p',
    'if sys.argv[3] != "plan": p.ensure_handoff_dir(sys.argv[2])',
    'print(json.dumps({"handoff": p.handoff_path(sys.argv[2]), "prompt": p.prompt_path()}))',
])

FAILED = []
Result = collections.namedtuple("Result", "returncode stdout stderr")


def check(name, condition, detail=""):
    if condition:
        print("PASS: %s" % name)
    else:
        FAILED.append(name)
        print("FAIL: %s  %s" % (name, detail))


def tail(text, n=200):
    return (text or "")[-n:]


def json_or_none(text):
    try:
        return json.loads(text)
    except ValueError:
        return None


def last_json(text):
    lines = (text or "").strip().split("\n")
    return json_or_none(lines[-1]) if lines[0] else None


def blocks(c, proc, sid):
    """Stop blocked, and the block names this session's handoff path."""
    obj = json_or_none(proc.stdout)
    return (proc.returncode == 0 and isinstance(obj, dict) and obj.get("decision") == "block"
            and c.handoff(sid) in str(obj.get("reason", "")))


def passes(proc):
    """Exit 0 and no block."""
    obj = json_or_none(proc.stdout)
    return proc.returncode == 0 and not (isinstance(obj, dict) and obj.get("decision") == "block")


def audit_blocks(proc):
    """Stop blocked for the compaction audit: the reason names the Audit: remedy, not the re-read."""
    obj = json_or_none(proc.stdout)
    reason = str(obj.get("reason", "")) if isinstance(obj, dict) else ""
    return (proc.returncode == 0 and isinstance(obj, dict) and obj.get("decision") == "block"
            and "Audit:" in reason and "not re-read" not in reason)


def audit_then_pass(c, sid, label):
    """After a read of the handoff, the next Stop names the Audit: remedy and not the re-read. The
    session's Audit: spawn is allowed (AUDIT_SPAWN, part 4 below), and the next Stop passes."""
    stop = c.stop(sid)
    check("%s clears the re-read flag: the next Stop names the Audit: remedy, not the re-read" % label,
          audit_blocks(stop), "rc=%r out=%r" % (stop.returncode, tail(stop.stdout)))
    why = allowed_why(guard_call(c, sid, "Agent", AUDIT_SPAWN))
    check("%s, then the Audit: spawn is allowed" % label, why == "", why)
    after = c.stop(sid)
    check("%s, then the Audit: spawn: the next Stop passes" % label, passes(after),
          "rc=%r out=%r" % (after.returncode, tail(after.stdout)))


def read_allowed(proc):
    """Exit 0 and no deny or block. A Read hook must never stop the read itself."""
    low = (proc.stdout or "").lower()
    return proc.returncode == 0 and "deny" not in low and "block" not in low


def strings_in(data):
    """The strings a file holds: JSON keys and values when it parses to an object or list;
    otherwise its lines and its words."""
    text = data.decode("utf-8", "replace")
    obj = json_or_none(text)
    if not isinstance(obj, (dict, list)):
        return text.splitlines() + text.split()
    out = []

    def walk(node):
        if isinstance(node, str):
            out.append(node)
        elif isinstance(node, dict):
            for k, v in node.items():
                out.append(k)
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(obj)
    return out


def same_dir(a, b):
    """The same folder: equal after normpath, or equal after realpath. A short 8.3 name on
    Windows (SHIVAM~1) and its long name are the same folder."""
    if os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b)):
        return True
    try:
        return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))
    except (OSError, ValueError):
        return False


def holds_pointer(data, sid, project):
    """One value is exactly the session id, and one value is the project dir."""
    strings = [s.strip() for s in strings_in(data)]
    return any(s == sid for s in strings) and any(same_dir(s, project) for s in strings if s)


def spell(c, sid, label):
    """One spelling of the session's handoff path, or None when this platform has none."""
    if label == "full path":
        return c.handoff(sid)
    if label == "forward slashes":
        return c.handoff(sid).replace("\\", "/") if os.sep == "\\" else None
    if label == "tilde":
        return "~/.claude/handoffs/%s.md" % sid
    raise ValueError(label)


def set_age(path, age):
    """Make a file `age` seconds old."""
    t = time.time() - age
    os.utime(path, (t, t))


def spellings(path):
    """(short, long, reason) for an existing path on Windows: its 8.3 short spelling and its
    long spelling. short is None, with the reason, on a platform with no 8.3 names, or when
    the volume gives this path no short name."""
    if sys.platform != "win32":
        return None, None, "no 8.3 short names on %s" % sys.platform
    import ctypes
    kernel = ctypes.windll.kernel32

    def convert(fn, p):
        buf = ctypes.create_unicode_buffer(32768)
        return buf.value if fn(p, buf, 32768) else None

    long_name = convert(kernel.GetLongPathNameW, path)
    short_name = convert(kernel.GetShortPathNameW, long_name) if long_name else None
    if not long_name or not short_name:
        return None, None, "Windows could not convert the path"
    if short_name == long_name:
        return None, None, "the volume gives this path no 8.3 short name"
    return short_name, long_name, ""


BAD_STDIN = (("empty", ""), ("JSON list", "[]"), ("JSON null", "null"), ("not JSON", "{not json"))

# The gh stand-in. Every case runs with it first on PATH and with the folder of the real gh left off PATH, so no case
# reaches GitHub. GH_REPO names a fake repo (never the real origin), and the stand-in answers that repo's #N ids from
# the case's fixture as bare keys ("#N"). Another owner/repo answers from "owner/repo#N", and a key with no entry
# is a 404. No fixture at all fails every call. The stand-in is its own copy: test_ci_wake.py's stand-in is written at
# that file's import, and test_guard's make_fake_gh is loaded into the guard harness, which this stdlib file does not run.
# The one call that is no PR read is the repo-names read: one gh call per rewrite write, made only when a #N needs
# classifying. The fixture's "names" key answers it with the owner's names, as `gh repo list --json name` prints them
# (30 names unless --limit N or --paginate is passed). {"fail": ...} is a failed read; no "names" key is unsupported.
# Both are rc 1. This repo's identity comes from GH_REPO alone: the case folder has no git remote.
GH_LOCAL_REPO = "example-owner/example-repo"
GH_MERGED = {"state": "closed", "merged": True}   # a fixture answer: the PR is merged
GH_CLOSED = {"state": "closed"}                  # closed, not merged
# An open PR: the keys ci_wake.pr_fields reads of an open PR. The stub passes head and html_url through; without them an
# open read is UNKNOWN, which keeps every PR required and so proves nothing about OPEN.
GH_OPEN = {"state": "open", "head": {"ref": "feature", "sha": "1" * 40},
           "html_url": "https://github.com/example-owner/example-repo/pull/1"}
GH_FAILS = {"fail": "HTTP 500: server error"}    # a REST failure, not a 404
GH_ENV_DROP = {"PATH", "GH_REPO", "GH_TOKEN", "GITHUB_TOKEN", "GH_HOST", "GH_ENTERPRISE_TOKEN", "GH_CONFIG_DIR"}
GH_STUB_SRC = r'''
import json, os, re, sys, time
REST = re.compile(r"^repos/([^/]+)/([^/]+)/(?:pulls|issues)/(\d+)$")

def key_of(argv):
    local = tuple(os.environ.get("GH_STUB_LOCAL", "").split("/", 1))
    if argv[:2] == ["pr", "view"] and len(argv) > 2 and argv[2].isdigit():
        return "#" + argv[2], None
    if argv[:1] == ["api"]:
        for arg in argv[1:]:
            m = REST.match(arg)
            if m:
                owner, name, number = m.groups()
                if (owner, name) in (("{owner}", "{repo}"), local):
                    return "#" + number, number
                return "%s/%s#%s" % (owner, name, number), number
    return None, None

def names_read(argv, table):
    """The repo-names read, answered from the fixture's "names" list as gh repo list --json name prints it: a JSON list of
    {"name", "full_name"} objects, the first 30 names unless --limit N or --paginate is given."""
    answer = table.get("names")
    if answer is None:
        sys.stderr.write("stub gh: unsupported: %s\n" % " ".join(argv))
        return 1
    if isinstance(answer, dict):
        sys.stderr.write("gh: %s\n" % answer.get("fail", "failed"))
        return 1
    if "--paginate" not in argv:
        limit = int(argv[argv.index("--limit") + 1]) if "--limit" in argv else 30
        answer = answer[:limit]
    owner = os.environ.get("GH_STUB_LOCAL", "").split("/", 1)[0]
    sys.stdout.write(json.dumps([{"name": name, "full_name": "%s/%s" % (owner, name)} for name in answer]) + "\n")
    return 0

def main(argv):
    log = os.environ.get("GH_STUB_LOG")
    if log:
        # One file per call, named by time and pid: the proof reads run at once, and two appends to one file can
        # overwrite each other on Windows, which lost a call's line in some runs.
        with open("%s.%020d.%d" % (log, time.time_ns(), os.getpid()), "w", encoding="utf-8") as f:
            f.write(json.dumps(argv) + "\n")
    key, number = key_of(argv)
    table = {}
    fixture = os.environ.get("GH_STUB_FIXTURE", "")
    if fixture and os.path.isfile(fixture):
        with open(fixture, encoding="utf-8") as f:
            table = json.load(f)
    if key is None:
        return names_read(argv, table)
    answer = table.get(key)
    if answer is None:
        sys.stderr.write("gh: Not Found (HTTP 404)\n")
        return 1
    if "fail" in answer:
        sys.stderr.write("gh: %s\n" % answer["fail"])
        return 1
    merged = bool(answer.get("merged"))
    state = "closed" if answer.get("state") == "closed" else "open"
    if argv[:2] == ["pr", "view"]:
        out = {"state": "MERGED" if merged else state.upper()}
    else:
        out = {"number": int(number), "state": state, "merged_at": "2026-11-26T17:19:00Z" if merged else None}
        out.update({k: answer[k] for k in ("head", "html_url") if k in answer})
    sys.stdout.write(json.dumps(out) + "\n")
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
'''


def write_gh_stub():
    """The stand-in's folder: gh.cmd (what shutil.which finds on Windows) and an sh launcher, both run the stub file."""
    folder = os.path.join(RUN_FOLDER, "gh-stub")
    os.makedirs(folder, exist_ok=True)
    stub_py = os.path.join(folder, "gh_stub.py")
    with open(stub_py, "w", encoding="utf-8") as f:
        f.write(GH_STUB_SRC)
    with open(os.path.join(folder, "gh.cmd"), "w", encoding="utf-8", newline="") as f:
        f.write('@echo off\r\n"%s" "%s" %%*\r\n' % (sys.executable, stub_py))
    launcher = os.path.join(folder, "gh")
    with open(launcher, "w", encoding="utf-8", newline="\n") as f:
        f.write('#!/bin/sh\nexec "%s" "%s" "$@"\n' % (sys.executable, stub_py))
    os.chmod(launcher, 0o755)
    return folder


# The stand-in `git`: one file per start in GIT_STUB_LOG, then the real git at GIT_STUB_REAL, by its absolute path.
# stub_path drops every folder that holds a real gh, and on Ubuntu that folder holds git too, so git gets its own folder,
# kept first. Each case counts its git starts through this stand-in (git_starts), the record's cost line.
GIT_REAL = shutil.which("git") or "git"
GIT_STUB_SRC = '''import json, os, subprocess, sys, time
LOG = os.environ.get("GIT_STUB_LOG")
if LOG:
    with open("%s.%d.%d" % (LOG, time.time_ns(), os.getpid()), "w", encoding="utf-8") as f:
        f.write(json.dumps(sys.argv[1:]))
sys.exit(subprocess.call([os.environ["GIT_STUB_REAL"]] + sys.argv[1:]))
'''


def write_git_stub():
    """The git stand-in's folder: a launcher that runs GIT_STUB_SRC, for sh and for Windows (git.cmd)."""
    folder = os.path.join(RUN_FOLDER, "git-stub")
    os.makedirs(folder, exist_ok=True)
    stub_py = os.path.join(folder, "git_stub.py")
    with open(stub_py, "w", encoding="utf-8") as f:
        f.write(GIT_STUB_SRC)
    with open(os.path.join(folder, "git.cmd"), "w", encoding="utf-8", newline="") as f:
        f.write('@echo off\r\n"%s" "%s" %%*\r\n' % (sys.executable, stub_py))
    launcher = os.path.join(folder, "git")
    with open(launcher, "w", encoding="utf-8", newline="\n") as f:
        f.write('#!/bin/sh\nexec "%s" "%s" "$@"\n' % (sys.executable, stub_py))
    os.chmod(launcher, 0o755)
    return folder


def stub_path(folder, git_folder):
    """PATH with the gh stand-in folder, then the git stand-in folder, first. Every other folder that holds a real gh is
    left off, so a bare `gh` finds the stand-in and a bare `git` finds the counting stand-in."""
    names = ("gh", "gh.exe", "gh.cmd", "gh.bat")
    keep = [p for p in os.environ.get("PATH", "").split(os.pathsep)
            if p and not any(os.path.isfile(os.path.join(p, n)) for n in names)]
    # A real gh can sit beside ps (/usr/bin on Linux), so that folder is left off: the fork cases still need ps.
    ps = shutil.which("ps")
    if ps and os.name != "nt" and not os.path.lexists(os.path.join(folder, "ps")):
        os.symlink(ps, os.path.join(folder, "ps"))
    return os.pathsep.join([folder, git_folder] + keep)


GH_FOLDER = write_gh_stub()
GIT_FOLDER = write_git_stub()
GH_PATH = stub_path(GH_FOLDER, GIT_FOLDER)


def git_starts(c):
    """How many git processes the stand-in started in this case: one file per start, in the case's root."""
    folder, base = os.path.split(c.git_log)
    return sum(1 for name in os.listdir(folder) if name.startswith(base + "."))


def gh_log_files(c):
    """The stand-in's log of this case: one file per call, sorted by its time stamp."""
    folder, base = os.path.split(c.gh_log)
    return [os.path.join(folder, name) for name in sorted(os.listdir(folder)) if name.startswith(base + ".")]


def gh_calls(c):
    """The argv of each call the stand-in got in this case, in order. [] when there was none."""
    calls = []
    for path in gh_log_files(c):
        with open(path, encoding="utf-8") as f:
            calls.append(json.loads(f.read()))
    return calls


def load_stub_module():
    """The stand-in's own file, imported: its key_of is the one home of what a PR read is, so gh_calls can split the calls."""
    spec = importlib.util.spec_from_file_location("gh_stub", os.path.join(GH_FOLDER, "gh_stub.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


GH_STUB = load_stub_module()


def pr_read(argv):
    """True when the stand-in answers argv as a PR read: `pr view N`, or a REST pulls or issues read of one number."""
    return GH_STUB.key_of(argv)[0] is not None


def gh_answers(c, table):
    """Write the case's REST answers: {"#N": answer} for the local repo, {"owner/repo#N": answer} for another."""
    with open(c.gh_fixture, "w", encoding="utf-8") as f:
        json.dump(table, f)


# Stands in for the claude process: it runs the hook as its child and ignores the flags after the path.
FORK_PARENT = "import subprocess,sys; sys.exit(subprocess.run([sys.executable,sys.argv[1],'--reorient']).returncode)"
# The hook reads its parent's flags with `ps`, which Windows lacks: a Windows fork has an unknown parent.
READS_PARENT = os.name != "nt"


class Case(object):
    """A scratch home: config dir, one project dir, and a helper to make more dirs."""

    def __init__(self, name):
        self.root = tempfile.mkdtemp(prefix="wave2_%s_" % name, dir=RUN_FOLDER)
        self.home = os.path.join(self.root, "home")
        self.cfg = os.path.join(self.home, ".claude")
        os.makedirs(self.cfg, exist_ok=True)
        self.proj = self.dir("proj")
        self.gh_log = os.path.join(self.root, "gh.log")
        self.gh_fixture = os.path.join(self.root, "gh.json")
        self.git_log = os.path.join(self.root, "git-starts")
        self.git_real = GIT_REAL   # a case that makes git fail sets this to a path that is not a program

    def dir(self, name):
        path = os.path.join(self.root, name)
        os.makedirs(path, exist_ok=True)
        return path

    def env(self):
        env = {k: v for k, v in os.environ.items() if k.upper() not in GH_ENV_DROP}   # every spelling of PATH goes
        env["PATH"] = GH_PATH
        env["GIT_STUB_REAL"] = self.git_real
        env["GIT_STUB_LOG"] = self.git_log
        env["GH_REPO"] = GH_LOCAL_REPO
        env["GH_STUB_LOCAL"] = GH_LOCAL_REPO
        env["GH_STUB_LOG"] = self.gh_log
        env["GH_STUB_FIXTURE"] = self.gh_fixture
        env["CLAUDE_CONFIG_DIR"] = self.cfg
        env["HOME"] = self.home
        env["USERPROFILE"] = self.home
        return env

    def run(self, module, flag, payload, cwd=None):
        """One hook mode, payload on stdin. A missing module is a failed run, not a crash."""
        if not os.path.isfile(module):
            return Result(127, "", "module missing: %s" % module)
        args = [sys.executable, module] + ([flag] if flag else [])
        proc = subprocess.run(args, input=json.dumps(payload), capture_output=True, text=True,
                              env=self.env(), cwd=cwd or self.proj)
        return Result(proc.returncode, proc.stdout or "", proc.stderr or "")

    def handoff(self, sid):
        return os.path.join(self.cfg, "handoffs", "%s.md" % sid)

    def pointer(self, sid):
        """The /clear pointer of a session: state/handoff/pointers/<sid>.json."""
        return os.path.join(self.cfg, "state", "handoff", "pointers", "%s.json" % sid)

    def state(self, name):
        """A file in state/handoff/, such as <sid>.dir or <sid>.reread."""
        return os.path.join(self.cfg, "state", "handoff", name)

    def snapshot(self):
        """Every file under the config dir: {absolute path: bytes}. Folders are not counted."""
        out = {}
        for dp, _, names in os.walk(self.cfg):
            for name in names:
                path = os.path.join(dp, name)
                with open(path, "rb") as f:
                    out[path] = f.read()
        return out

    def changed(self, before):
        """Files new or changed since `before`, as {path: bytes}. A deleted file maps to None."""
        now = self.snapshot()
        out = {p: d for p, d in now.items() if before.get(p) != d}
        for p in before:
            if p not in now:
                out[p] = None
        return out

    def backdate(self, changed, seconds):
        t = time.time() - seconds
        for p, data in changed.items():
            if data is not None and os.path.isfile(p):
                os.utime(p, (t, t))

    def session_end(self, sid, reason, cwd=None):
        return self.run(PRECOMPACT, "--session-end", {
            "session_id": sid, "hook_event_name": "SessionEnd", "reason": reason,
            "cwd": cwd or self.proj})

    def reorient(self, sid, source, cwd=None, parent=None, flag_sid=None, flag="--resume"):
        """`parent` starts the hook under a process that carries the fork flags `--resume <parent>
        --fork-session --session-id <flag_sid or sid>`, as Claude Code's own process does."""
        payload = {"session_id": sid, "hook_event_name": "SessionStart", "source": source,
                   "cwd": cwd or self.proj}
        if not parent:
            return self.run(PRECOMPACT, "--reorient", payload)
        proc = subprocess.run([sys.executable, "-c", FORK_PARENT, PRECOMPACT, flag, parent,
                               "--fork-session", "--session-id", flag_sid or sid],
                              input=json.dumps(payload), capture_output=True, text=True,
                              env=self.env(), cwd=cwd or self.proj)
        return Result(proc.returncode, proc.stdout or "", proc.stderr or "")

    def pre_compact(self, sid, cwd):
        tp = os.path.join(self.root, "transcript-%s.jsonl" % sid)
        write_transcript(tp, [transcript_line("user", [{"type": "text", "text": "hello"}])])
        return self.run(PRECOMPACT, "", {
            "session_id": sid, "hook_event_name": "PreCompact", "transcript_path": tp,
            "cwd": cwd})

    def link(self, sid, cwd, age):
        """A session that compacted in `cwd`, so its PreCompact state names the dir. Its
        handoff file is `age` seconds old, so the newest one is the smallest age."""
        self.pre_compact(sid, cwd)
        path = self.handoff(sid)
        put(path, "HANDOFF %s\n" % sid)
        t = time.time() - age
        os.utime(path, (t, t))

    def post_compact(self, sid):
        return self.run(READ_CHECK, "--post-compact", {
            "session_id": sid, "hook_event_name": "PostCompact", "trigger": "auto",
            "cwd": self.proj})

    def read(self, sid, file_path, extra=None):
        payload = {
            "session_id": sid, "hook_event_name": "PreToolUse", "tool_name": "Read",
            "tool_input": {"file_path": file_path}, "cwd": self.proj}
        payload.update(extra or {})
        return self.run(READ_CHECK, "--pre-read", payload)

    def stop(self, sid, active=False):
        return self.run(READ_CHECK, "--stop", {
            "session_id": sid, "hook_event_name": "Stop", "stop_hook_active": active,
            "cwd": self.proj})

    def seed_handoff(self, sid):
        """This session's handoff file exists, so a Stop block has a path to name."""
        put(self.handoff(sid), "HANDOFF %s\n" % sid)

    def nudge(self, sid, cwd=None, size=1000, active=False):
        """A --nudge run for one session. A 1000-token first-turn line comes first, then a
        line of `size` + 1000 input tokens, so the hook reads `size` message tokens. `active` sets
        stop_hook_active, the continuation Stop that follows a block."""
        tp = os.path.join(self.root, "nudge-%s.jsonl" % sid)

        def line(n):
            usage = {"input_tokens": n, "cache_creation_input_tokens": 0,
                     "cache_read_input_tokens": 0}
            return json.dumps({"type": "assistant", "message": {
                "model": "claude-test", "content": [], "usage": usage}})
        write_transcript(tp, [line(1000), line(size + 1000)])
        return self.run(PRECOMPACT, "--nudge", {
            "session_id": sid, "hook_event_name": "Stop", "stop_hook_active": active,
            "transcript_path": tp, "cwd": cwd or self.proj})

    def run_text(self, module, flag, text):
        """One hook mode with raw text on stdin. Case.run sends JSON only, so bad stdin goes here."""
        args = [sys.executable, module] + ([flag] if flag else [])
        proc = subprocess.run(args, input=text, capture_output=True, text=True,
                              env=self.env(), cwd=self.proj)
        return Result(proc.returncode, proc.stdout or "", proc.stderr or "")

    def cleanup(self):
        shutil.rmtree(self.root, ignore_errors=True)


# --------------------------------------------------------------------------- part 1


def case_session_end_clear_writes_pointer():
    """SessionEnd with reason clear writes a pointer that holds the old session id and the
    project dir."""
    c = Case("end_clear")
    try:
        before = c.snapshot()
        proc = c.session_end("old-1", "clear")
        new = [d for d in c.changed(before).values() if d is not None]
        check("session-end clear: exits 0", proc.returncode == 0,
              "rc=%r err=%r" % (proc.returncode, tail(proc.stderr)))
        check("session-end clear: a file holds the old session id and the project dir",
              any(holds_pointer(d, "old-1", c.proj) for d in new),
              "changed files: %d" % len(new))
    finally:
        c.cleanup()


def case_session_end_other_reason_writes_no_pointer():
    """SessionEnd with any other reason writes no pointer, but it still records the dir. Check
    by behavior: a clear run's pointer still names its handoff, though a newer session ended
    for another reason in the same dir. Each reason first gets a positive twin, a clear run
    that writes a pointer holding the old session id and the dir."""
    for reason in ("logout", "prompt_input_exit", "other"):
        c = Case("end_" + reason)
        try:
            c.link("old-1", c.proj, age=100)
            before = c.snapshot()
            c.session_end("old-1", "clear")
            twin = [d for d in c.changed(before).values() if d is not None]
            check("session-end %s: positive twin, a clear run writes the pointer" % reason,
                  any(holds_pointer(d, "old-1", c.proj) for d in twin),
                  "changed files: %d" % len(twin))
            put(c.handoff("other-1"), "HANDOFF other-1\n")
            c.session_end("other-1", reason)
            out = c.reorient("new-1", "clear").stdout
            check("session-end %s: clear start names the pointer's handoff (old-1)" % reason,
                  c.handoff("old-1") in out, "stdout: %r" % tail(out, 300))
            check("session-end %s: a newer session that ended for this reason is not named "
                  "(other-1)" % reason, c.handoff("other-1") not in out,
                  "stdout: %r" % tail(out, 300))
        finally:
            c.cleanup()


def case_reorient_names_newest_pointer_same_dir():
    """SessionStart clear names the handoff of the NEWEST pointer for the same dir. The older
    handoff is newer by mtime, so the pointer, not the mtime, must decide. Fork reads no
    pointer: see case_fork_ignores_stale_pointer."""
    c = Case("ptr_clear")
    try:
        c.link("old-1", c.proj, age=0)
        c.link("old-2", c.proj, age=100)
        before = c.snapshot()
        c.session_end("old-1", "clear")
        c.backdate(c.changed(before), 100)
        c.session_end("old-2", "clear")
        out = c.reorient("new-1", "clear").stdout
        check("reorient clear: names the newest pointer's handoff (old-2)",
              c.handoff("old-2") in out, "stdout: %r" % tail(out, 300))
        check("reorient clear: does not name the older pointer's handoff (old-1)",
              c.handoff("old-1") not in out, "stdout: %r" % tail(out, 300))
        check("reorient clear: names the new session's own handoff path",
              c.handoff("new-1") in out, "stdout: %r" % tail(out, 300))
    finally:
        c.cleanup()


def case_reorient_ignores_pointer_for_other_dir():
    """A pointer for another project dir is ignored. This dir's own handoff is named."""
    for source in ("clear",):
        c = Case("otherdir_" + source)
        try:
            other = c.dir("other")
            c.link("a-old", c.proj, age=0)
            c.session_end("a-old", "clear", cwd=c.proj)
            c.link("b-old", other, age=50)
            out = c.reorient("new-b", source, cwd=other).stdout
            check("reorient %s, pointer for another dir: names this dir's handoff (b-old)"
                  % source, c.handoff("b-old") in out, "stdout: %r" % tail(out, 300))
            check("reorient %s, pointer for another dir: does not name a-old" % source,
                  c.handoff("a-old") not in out, "stdout: %r" % tail(out, 300))
        finally:
            c.cleanup()


def case_reorient_no_pointer_names_newest_handoff_same_dir():
    """With no pointer, SessionStart clear names the newest handoff for the same dir.
    A newer handoff from another dir must not win."""
    for source in ("clear",):
        c = Case("newest_" + source)
        try:
            other = c.dir("other")
            c.link("old-1", c.proj, age=200)
            c.link("old-2", c.proj, age=100)
            c.link("b-1", other, age=0)
            out = c.reorient("new-1", source).stdout
            check("reorient %s, no pointer: names the newest handoff for this dir (old-2)"
                  % source, c.handoff("old-2") in out, "stdout: %r" % tail(out, 300))
            check("reorient %s, no pointer: does not name the older same-dir handoff (old-1)"
                  % source, c.handoff("old-1") not in out, "stdout: %r" % tail(out, 300))
            check("reorient %s, no pointer: does not name another dir's handoff (b-1)" % source,
                  c.handoff("b-1") not in out, "stdout: %r" % tail(out, 300))
        finally:
            c.cleanup()


def case_reorient_none_says_so():
    """With no handoff and no pointer anywhere, SessionStart clear or fork says so: the
    words "no handoff"."""
    for source in ("clear", "fork"):
        c = Case("none_" + source)
        try:
            proc = c.reorient("new-1", source)
            check("reorient %s, no handoff at all: exits 0 and says no handoff" % source,
                  proc.returncode == 0 and "no handoff" in proc.stdout.lower(),
                  "rc=%r stdout: %r" % (proc.returncode, tail(proc.stdout, 300)))
        finally:
            c.cleanup()


def case_cleared_reorient_lists_every_old_premise():
    """After /clear or a fork, the old handoff's premises came from another session, so the
    message lists every one of them, a ruling too. Clear goes by pointer, fork by its parent."""
    for source, by_pointer in (("clear", True), ("fork", False)):
        if source == "fork" and not READS_PARENT:
            continue
        c = Case("clr_prem_" + source)
        try:
            c.link("old-1", c.proj, age=10)
            put(c.handoff("old-1"), HANDOFF_WITH_PREMISES)
            if by_pointer:
                c.session_end("old-1", "clear")
            out = c.reorient("new-1", source, parent="old-1" if source == "fork" else None).stdout
            check("reorient %s: live control, names the old handoff" % source,
                  c.handoff("old-1") in out, "stdout: %r" % tail(out, 300))
            ids = ids_in(out)
            check("reorient %s: lists every premise id of the old handoff (P1 to P5)" % source,
                  {"P1", "P2", "P3", "P4", "P5"} <= ids, "listed: %r" % sorted(ids))
        finally:
            c.cleanup()


def case_fork_ignores_stale_pointer():
    """Fork names its parent's handoff, read from the fork flags of the process that started it, and
    reads neither pointer nor folder. Setup, as in the incident: the parent is recorded
    in a worktree dir, the fork starts in the project dir, where an unrelated session holds the newest
    handoff and a cleared one left a pointer. The clear twin names the pointer's handoff."""
    c = Case("fork_stale")
    try:
        c.link("parent-1", c.dir("worktree"), age=200)
        c.link("stale-1", c.proj, age=100)
        c.session_end("stale-1", "clear")
        c.link("unrelated-1", c.proj, age=0)
        if READS_PARENT:
            fork = c.reorient("fork-1", "fork", parent="parent-1").stdout
            check("fork: names the parent's handoff (parent-1)",
                  c.handoff("parent-1") in fork, "stdout: %r" % tail(fork, 300))
            check("fork: names neither the dir's newest (unrelated-1) nor the pointer's (stale-1)",
                  c.handoff("unrelated-1") not in fork and c.handoff("stale-1") not in fork,
                  "stdout: %r" % tail(fork, 300))
        if READS_PARENT:
            short = c.reorient("fork-r", "fork", parent="parent-1", flag="-r").stdout
            check("fork started with -r: names the parent's handoff (parent-1)",
                  c.handoff("parent-1") in short, "stdout: %r" % tail(short, 300))
        unknown = [("no fork flags", {}), ("a parent with no handoff", {"parent": "ghost-1"}),
                   ("flags of another session", {"parent": "parent-1", "flag_sid": "someone-else"})]
        for n, (label, kw) in enumerate(unknown):
            sid = "fork-none-%d" % n
            out = c.reorient(sid, "fork", **kw).stdout
            check("fork, %s: says no handoff and copies none" % label,
                  "no handoff" in out.lower() and not os.path.exists(c.handoff(sid))
                  and c.handoff("parent-1") not in out and c.handoff("unrelated-1") not in out,
                  "stdout: %r" % tail(out, 300))
        clear = c.reorient("clear-1", "clear").stdout
        check("twin, clear in the same setup: names the pointer's handoff (stale-1)",
              c.handoff("stale-1") in clear, "stdout: %r" % tail(clear, 300))
    finally:
        c.cleanup()


def case_quiet_session_found_by_fallback():
    """A session that never compacted is still found by /clear. Its dir is recorded when a
    --nudge run or a SessionEnd run (any reason) happens for it. Negative twin: a newer handoff
    in another dir, from a session that ran only --nudge there, is not named."""
    for label in ("nudge", "session end"):
        c = Case("quiet_" + label.replace(" ", "_"))
        try:
            put(c.handoff("quiet-1"), "HANDOFF quiet-1\n")
            set_age(c.handoff("quiet-1"), 100)
            if label == "nudge":
                ran = c.nudge("quiet-1", cwd=c.proj)
            else:
                ran = c.session_end("quiet-1", "logout", cwd=c.proj)
            check("%s run for a quiet session: exits 0" % label, ran.returncode == 0,
                  "rc=%r err=%r" % (ran.returncode, tail(ran.stderr)))
            other = c.dir("other")
            put(c.handoff("other-1"), "HANDOFF other-1\n")
            c.nudge("other-1", cwd=other)
            out = c.reorient("new-1", "clear").stdout
            check("clear after a %s run: names the quiet session's handoff (quiet-1)" % label,
                  c.handoff("quiet-1") in out, "stdout: %r" % tail(out, 300))
            check("clear after a %s run: does not name the newer handoff in another dir "
                  "(other-1)" % label, c.handoff("other-1") not in out,
                  "stdout: %r" % tail(out, 300))
        finally:
            c.cleanup()


def case_reorient_matches_either_spelling_of_proj():
    """The project dir given as its 8.3 short name or its long name names the same handoff,
    for clear (through the pointer, then the newest handoff). A fork reads no dir. Skips, with the
    reason, where this platform or volume has no 8.3 name for the dir."""
    c = Case("dot3_dir")
    try:
        short, long_name, why = spellings(c.proj)
        if short is None:
            print("SKIP: reorient by 8.3 dir spelling: %s" % why)
            return
        c.link("p-old", c.proj, age=0)
        c.session_end("p-old", "clear", cwd=c.proj)
        for source in ("clear",):
            for label, cwd in (("short", short), ("long", long_name)):
                out = c.reorient("new-%s-%s" % (source, label), source, cwd=cwd).stdout
                check("reorient %s, dir given as its %s name: names the project's handoff "
                      "(p-old)" % (source, label), c.handoff("p-old") in out,
                      "stdout: %r" % tail(out, 300))
    finally:
        c.cleanup()


def case_safe_stop_entry_pinned():
    """The /safe-stop seam: a pin on a signature that already works."""
    c = Case("safe_stop")
    try:
        hooks_dir = os.path.dirname(PRECOMPACT)
        handoffs = os.path.join(c.cfg, "handoffs")
        want_prompt = os.path.join(c.cfg, PROMPT_NAME)

        def call(mode, sid):
            return subprocess.run(
                [sys.executable, "-I", "-B", "-c", HANDOFF_PY, hooks_dir, sid, mode],
                capture_output=True, text=True, env=c.env(), cwd=c.cfg)

        proc = call("plan", "safe-1")
        obj = last_json(proc.stdout)
        check("safe-stop pin, plan: exits 0 and prints exactly the keys handoff and prompt",
              proc.returncode == 0 and isinstance(obj, dict) and set(obj) == {"handoff", "prompt"},
              "rc=%r out=%r err=%r" % (proc.returncode, tail(proc.stdout), tail(proc.stderr)))
        check("safe-stop pin, plan: the paths are the per-session handoff and the prompt file",
              isinstance(obj, dict) and obj.get("handoff") == c.handoff("safe-1")
              and obj.get("prompt") == want_prompt, "obj=%r" % (obj,))
        check("safe-stop pin, plan: makes no handoffs folder", not os.path.isdir(handoffs))

        proc = call("run", "safe-1")
        obj = last_json(proc.stdout)
        check("safe-stop pin, run: same output shape and paths",
              proc.returncode == 0 and isinstance(obj, dict)
              and set(obj) == {"handoff", "prompt"} and obj.get("handoff") == c.handoff("safe-1")
              and obj.get("prompt") == want_prompt,
              "rc=%r out=%r err=%r" % (proc.returncode, tail(proc.stdout), tail(proc.stderr)))
        check("safe-stop pin, run: makes the handoffs folder", os.path.isdir(handoffs))
    finally:
        c.cleanup()


# --------------------------------------------------------------------------- part 2


def live_ok():
    """A flagged session, in a case of its own, must block. A pass in a case below means
    nothing unless this holds."""
    c = Case("live")
    try:
        c.seed_handoff("live-1")
        c.post_compact("live-1")
        return blocks(c, c.stop("live-1"), "live-1")
    finally:
        c.cleanup()


def case_post_compact_sets_flag():
    """PostCompact sets the flag. The next Stop blocks once and names the handoff path."""
    c = Case("flag")
    try:
        c.seed_handoff("s-1")
        proc = c.post_compact("s-1")
        check("post-compact: exits 0", proc.returncode == 0,
              "rc=%r err=%r" % (proc.returncode, tail(proc.stderr)))
        stop = c.stop("s-1")
        check("post-compact sets the flag: the next Stop blocks and names the handoff",
              blocks(c, stop, "s-1"), "rc=%r out=%r" % (stop.returncode, tail(stop.stdout)))
        reason = str((json_or_none(stop.stdout) or {}).get("reason", ""))
        check("post-compact: the Stop refusal cites decision precompact-handoff",
              "decision precompact-handoff" in reason, "reason=%r" % reason)
    finally:
        c.cleanup()


def case_stop_needs_handoff_file():
    """A flagged session with no handoff file: Stop does not block, since there is no path to
    name. The same session, once its handoff file exists, blocks (positive twin)."""
    c = Case("nofile")
    try:
        c.post_compact("nf-1")
        absent = c.stop("nf-1")
        check("flag set, handoff file absent: Stop does not block",
              passes(absent), "rc=%r out=%r" % (absent.returncode, tail(absent.stdout)))
        c.seed_handoff("nf-1")
        present = c.stop("nf-1")
        check("the same flagged session, handoff file present: Stop blocks (positive twin)",
              blocks(c, present, "nf-1"), "rc=%r out=%r" % (present.returncode, tail(present.stdout)))
    finally:
        c.cleanup()


def case_read_of_handoff_clears_flag():
    """A Read of this session's handoff clears the flag, in every spelling this platform has."""
    check("read clears flag: live control, a flagged session blocks", live_ok())
    for i, label in enumerate(("full path", "forward slashes", "tilde")):
        c = Case("read%d" % i)
        try:
            spelled = spell(c, "r-1", label)
            if spelled is None:
                print("SKIP: read by %s: no such spelling on this platform" % label)
                continue
            c.seed_handoff("r-1")
            c.post_compact("r-1")
            check("read by %s, live control: the flagged session blocks before the read" % label,
                  blocks(c, c.stop("r-1"), "r-1"), "")
            rd = c.read("r-1", spelled)
            check("read by %s: the read is not denied" % label, read_allowed(rd),
                  "rc=%r out=%r" % (rd.returncode, tail(rd.stdout)))
            audit_then_pass(c, "r-1", "read by %s" % label)
        finally:
            c.cleanup()


def case_read_of_other_file_keeps_flag():
    """A Read of any other file keeps the flag. Includes a prefix of the handoff path and
    another session's handoff."""
    check("read keeps flag: live control, a flagged session blocks", live_ok())
    c = Case("other")
    try:
        c.seed_handoff("o-1")
        c.post_compact("o-1")
        others = [
            os.path.join(c.proj, "README.md"),
            c.handoff("o-1") + ".bak",
            os.path.join(c.cfg, "handoffs", "other-session.md"),
        ]
        for other in others:
            rd = c.read("o-1", other)
            check("read of %s: the read is not denied" % os.path.basename(other),
                  read_allowed(rd), "rc=%r out=%r" % (rd.returncode, tail(rd.stdout)))
        stop = c.stop("o-1")
        check("reads of other files keep the flag: the next Stop blocks and names the handoff",
              blocks(c, stop, "o-1"), "rc=%r out=%r" % (stop.returncode, tail(stop.stdout)))
    finally:
        c.cleanup()


def case_agent_read_keeps_flag():
    """A Read inside an agent carries agent_id. It must not clear the main session's flag:
    the agent is not the session that has to re-read its handoff. The session's own Read,
    after the agent's, still clears it (positive twin, same session)."""
    check("agent read keeps flag: live control, a flagged session blocks", live_ok())
    c = Case("subread")
    try:
        c.seed_handoff("sub-1")
        c.post_compact("sub-1")
        inside = {"agent_id": "agent-abc123", "agent_type": "question-reviewer"}
        for label in ("full path", "tilde"):
            rd = c.read("sub-1", spell(c, "sub-1", label), extra=inside)
            check("agent read by %s: the read is not denied" % label, read_allowed(rd),
                  "rc=%r out=%r" % (rd.returncode, tail(rd.stdout)))
        stop = c.stop("sub-1")
        check("agent reads of the handoff keep the flag: the next Stop blocks",
              blocks(c, stop, "sub-1"), "rc=%r out=%r" % (stop.returncode, tail(stop.stdout)))
        c.read("sub-1", c.handoff("sub-1"))
        audit_then_pass(c, "sub-1", "the session's own Read after them")
    finally:
        c.cleanup()


def case_stop_hook_active_passes():
    """stop_hook_active true passes, so a block cannot loop. Its twin, the same flagged
    state without the flag, must block."""
    c = Case("active")
    try:
        c.seed_handoff("a-1")
        c.seed_handoff("a-2")
        c.post_compact("a-1")
        c.post_compact("a-2")
        twin = c.stop("a-2", active=False)
        check("stop_hook_active twin: a flagged session without it blocks",
              blocks(c, twin, "a-2"), "rc=%r out=%r" % (twin.returncode, tail(twin.stdout)))
        looped = c.stop("a-1", active=True)
        check("stop_hook_active true: passes, so the block cannot loop",
              passes(looped), "rc=%r out=%r" % (looped.returncode, tail(looped.stdout)))
    finally:
        c.cleanup()


def case_stop_no_flag_passes():
    """A session with no flag passes. Flags are per session: a flagged sibling still blocks."""
    c = Case("noflag")
    try:
        c.seed_handoff("n-2")
        c.post_compact("n-2")
        plain = c.stop("n-1")
        check("no flag: a session that never compacted passes", passes(plain),
              "rc=%r out=%r" % (plain.returncode, tail(plain.stdout)))
        sibling = c.stop("n-2")
        check("flags are per session: the flagged sibling still blocks",
              blocks(c, sibling, "n-2"), "rc=%r out=%r" % (sibling.returncode, tail(sibling.stdout)))
    finally:
        c.cleanup()


# --------------------------------------------------------------------------- the run


def case_read_by_8dot3_spelling_clears_flag():
    """A Read of this session's handoff clears the flag by its 8.3 short name and by its long
    name. Each spelling gets its own flagged session, checked live before the read. Skips,
    with the reason, where this platform or volume has no 8.3 name for the file."""
    for tag, want_short in (("short", True), ("long", False)):
        c = Case("dot3_read_" + tag)
        try:
            c.seed_handoff("d-1")
            short, long_name, why = spellings(c.handoff("d-1"))
            if short is None:
                print("SKIP: read by %s name: %s" % (tag, why))
                continue
            spelled = short if want_short else long_name
            c.post_compact("d-1")
            check("read by %s name, live control: the flagged session blocks before the read"
                  % tag, blocks(c, c.stop("d-1"), "d-1"), "")
            rd = c.read("d-1", spelled)
            check("read by %s name: the read is not denied" % tag, read_allowed(rd),
                  "rc=%r out=%r" % (rd.returncode, tail(rd.stdout)))
            audit_then_pass(c, "d-1", "read by %s name" % tag)
        finally:
            c.cleanup()


def sibling_dir(c, tag, sibling):
    """A scratch dir with a copy of reread_check.py, and a swlshiv_precompaction.py beside it holding
    `sibling` (text). `sibling` None leaves the sibling out. The one home of these copies."""
    d = c.dir("sib_" + tag)
    shutil.copy(READ_CHECK, os.path.join(d, "reread_check.py"))
    shutil.copy(os.path.join(os.path.dirname(READ_CHECK), "utf8_streams.py"), d)  # its main block switches the streams first
    if sibling is not None:
        put(os.path.join(d, "swlshiv_precompaction.py"), sibling)
    return d


def real_sibling():
    """The text of the real hooks/precompact_handoff.py."""
    with open(PRECOMPACT, encoding="utf-8") as f:
        return f.read()


def case_sibling_import_failure_exits_zero():
    """reread_check.py imports its sibling precompact_handoff.py. With the sibling missing, or
    present but raising on import, each reread_check mode exits 0. Live control: a copy that
    has the real sibling still blocks. The copies sit in this case's scratch dir."""
    c = Case("import")
    try:
        probe = {"session_id": "imp-1", "hook_event_name": "Stop", "stop_hook_active": False,
                 "tool_name": "Read", "tool_input": {"file_path": c.handoff("imp-1")},
                 "cwd": c.proj}
        for tag, variant, sibling in (
                ("missing", "no sibling", None),
                ("raises", "sibling raises on import",
                 "raise ImportError('test stub: sibling import fails')\n")):
            d = sibling_dir(c, tag, sibling)
            for flag in ("--post-compact", "--pre-read", "--stop"):
                proc = c.run(os.path.join(d, "reread_check.py"), flag, probe)
                check("%s, %s: exits 0" % (variant, flag), proc.returncode == 0,
                      "rc=%r err=%r" % (proc.returncode, tail(proc.stderr)))
        mod = os.path.join(sibling_dir(c, "real", real_sibling()), "reread_check.py")
        c.seed_handoff("imp-1")
        c.run(mod, "--post-compact", probe)
        stop = c.run(mod, "--stop", probe)
        check("live control, copied real sibling: Stop still blocks", blocks(c, stop, "imp-1"),
              "rc=%r out=%r" % (stop.returncode, tail(stop.stdout)))
    finally:
        c.cleanup()


def _live_session_end(c):
    before = c.snapshot()
    proc = c.session_end("live-1", "clear")
    new = [d for d in c.changed(before).values() if d is not None]
    return proc.returncode == 0 and any(holds_pointer(d, "live-1", c.proj) for d in new)


def _live_reorient(c):
    return "no handoff" in c.reorient("live-1", "clear").stdout.lower()


def _live_precompact(c):
    proc = c.pre_compact("live-1", c.proj)
    c.seed_handoff("live-1")
    return proc.returncode == 0 and c.handoff("live-1") in c.reorient("new-1", "clear").stdout


def _live_nudge(c):
    return blocks(c, c.nudge("live-1", size=250000), "live-1")


def _live_post_compact(c):
    c.seed_handoff("live-1")
    c.post_compact("live-1")
    return blocks(c, c.stop("live-1"), "live-1")


def _live_pre_read(c):
    c.seed_handoff("live-1")
    c.post_compact("live-1")
    if not blocks(c, c.stop("live-1"), "live-1"):
        return False
    c.read("live-1", c.handoff("live-1"))
    return audit_blocks(c.stop("live-1"))


def case_bad_stdin_and_live_control_per_mode():
    """Every mode of both modules exits 0 on bad stdin: empty, a JSON list, JSON null, or text
    that is not JSON. Each mode also has a live control in the same case: the mode must still
    do its job on a valid payload. An always-pass stub fails the controls."""
    modes = (
        (PRECOMPACT, "--session-end", _live_session_end),
        (PRECOMPACT, "--reorient", _live_reorient),
        (PRECOMPACT, "--nudge", _live_nudge),
        (PRECOMPACT, "", _live_precompact),
        (READ_CHECK, "--post-compact", _live_post_compact),
        (READ_CHECK, "--pre-read", _live_pre_read),
        (READ_CHECK, "--stop", _live_post_compact),
    )
    for module, flag, live in modes:
        mode = flag or "(no flag, PreCompact)"
        c = Case("bad_" + (flag.strip("-") or "precompact"))
        try:
            check("live control %s: the mode works on a valid payload" % mode, live(c), "")
            for label, text in BAD_STDIN:
                proc = c.run_text(module, flag, text)
                check("bad stdin (%s) to %s: exits 0" % (label, mode), proc.returncode == 0,
                      "rc=%r err=%r" % (proc.returncode, tail(proc.stderr)))
        finally:
            c.cleanup()



STALE_AGE = 400 * 86400  # seconds: no live session is this old

UNREADABLE_SRC = "\n".join([
    "import runpy, sys",
    "class Unreadable(object):",
    "    def read(self, *args):",
    "        raise OSError('stdin unreadable (test)')",
    "sys.stdin = Unreadable()",
    "sys.argv = sys.argv[1:]",
    "runpy.run_path(sys.argv[0], run_name='__main__')",
    "",
])


# The guard's load brake reads the free space of the home drive (hooks/guard_load_brake.py _read_disk). On a nearly full drive
# it refuses every Agent call, which stops these cases before the compaction-audit step they pin. The brake has its
# own cases (tests/guard/s39497-load-brake.py), so the guard runs here with the drive read as roomy. The launcher runs
# the guard as __main__ with its own folder first on sys.path, as `python guard.py` does.
# With HOME_MARKER_ENV set, the launcher also sets the home's EXPLORE_AUDIT_MARKER (hooks/shared_names.py) to
# that value before any module imports it, so the guard and reread_check read the same mocked marker.
HOME_MARKER_ENV = "WAVE2_HOME_MARKER"   # the launcher below reads this name, spelled out
ROOMY_DISK_SRC = "\n".join([
    "import collections, os, re, runpy, shutil, sys, types",
    "Usage = collections.namedtuple('Usage', 'total used free')",
    "shutil.disk_usage = lambda path: Usage(total=100 * 2**30, used=20 * 2**30, free=80 * 2**30)",
    "sys.argv = sys.argv[1:]",
    "sys.path[0] = os.path.dirname(os.path.abspath(sys.argv[0]))",
    "marker = os.environ.get('WAVE2_HOME_MARKER')",
    "if marker is not None:",
    "    home = os.path.join(sys.path[0], 'shared_names.py')",
    "    with open(home, encoding='utf-8') as f:",
    "        text = f.read()",
    "    text = re.sub(r'^EXPLORE_AUDIT_MARKER = .*$', 'EXPLORE_AUDIT_MARKER = ' + repr(marker), text, flags=re.M)",
    "    mod = types.ModuleType('shared_names')",
    "    mod.__file__ = home",
    "    exec(compile(text, home, 'exec'), mod.__dict__)",
    "    sys.modules['shared_names'] = mod",
    "runpy.run_path(sys.argv[0], run_name='__main__')",
    "",
])


def run_unreadable(c, launcher, module, flag):
    """One hook mode whose stdin read raises OSError. Not a JSON error: a failed read."""
    proc = subprocess.run([sys.executable, launcher, module, flag], input="", capture_output=True,
                          text=True, env=c.env(), cwd=c.proj)
    return Result(proc.returncode, proc.stdout or "", proc.stderr or "")


def lock_against_delete(c, sid):
    """Make the pointer of `sid` impossible to delete in this run -> an undo function, and
    whether the lock holds. Windows: the file is read-only. POSIX: its folder is read-only. Root
    ignores mode bits, so a root run marks the file immutable (chattr +i); where that fails, the
    lock check fails the case rather than passing it."""
    ptr, pdir = c.pointer(sid), os.path.dirname(c.pointer(sid))
    if os.name == "nt":
        os.chmod(ptr, stat.S_IREAD)
        target, undo = ptr, (lambda: os.chmod(ptr, stat.S_IREAD | stat.S_IWRITE))
    elif os.geteuid() == 0:
        def chattr(flag):
            try:
                subprocess.run(["chattr", flag, ptr], capture_output=True)
            except OSError:
                pass   # no chattr: the lock check below fails the case
        chattr("+i")
        target, undo = ptr, (lambda: chattr("-i"))
    else:
        os.chmod(pdir, 0o555)
        target, undo = pdir, (lambda: os.chmod(pdir, 0o755))
    return undo, not os.access(target, os.W_OK)


def case_clear_pointer_without_handoff_names_none():
    """The newest /clear pointer names a session with no handoff. The reorient names no other
    session's handoff (old-a has one, under an older pointer), says none, and consumes the newest
    pointer. Twin: the same setup, but the newest session has a handoff, and it is named."""
    c = Case("ptr_no_handoff")
    try:
        c.link("old-a", c.proj, age=100)
        c.session_end("old-a", "clear")
        set_age(c.pointer("old-a"), 200)
        c.session_end("old-b", "clear")   # the newest pointer; old-b never had a handoff
        out = c.reorient("new-1", "clear").stdout
        check("clear, newest pointer has no handoff: says no handoff", "no handoff" in out.lower(),
              "stdout: %r" % tail(out, 300))
        check("clear, newest pointer has no handoff: names no other session's handoff (old-a)",
              c.handoff("old-a") not in out, "stdout: %r" % tail(out, 300))
        check("clear, newest pointer has no handoff: the newest pointer (old-b) is consumed",
              not os.path.exists(c.pointer("old-b")), "")
    finally:
        c.cleanup()

    t = Case("ptr_no_handoff_twin")
    try:
        t.link("old-a", t.proj, age=100)
        t.session_end("old-a", "clear")
        set_age(t.pointer("old-a"), 200)
        t.link("old-b", t.proj, age=50)
        t.session_end("old-b", "clear")
        out = t.reorient("new-1", "clear").stdout
        check("twin, newest pointer has a handoff: names it (old-b)", t.handoff("old-b") in out,
              "stdout: %r" % tail(out, 300))
    finally:
        t.cleanup()


def case_unusable_pointers_are_removed():
    """Pointers that can never be used do not pile up: a malformed pointer, and an older pointer
    whose session has no handoff. A reorient run for the dir removes them, and the newest pointer
    is consumed."""
    c = Case("junk_ptrs")
    try:
        put(c.pointer("junk-1"), "{not json")
        c.session_end("gone-1", "clear")
        set_age(c.pointer("gone-1"), 300)
        c.session_end("gone-2", "clear")
        c.reorient("new-1", "clear")
        for sid in ("junk-1", "gone-1", "gone-2"):
            check("unusable pointer %s is removed after the reorient run" % sid,
                  not os.path.exists(c.pointer(sid)), "still on disk")
    finally:
        c.cleanup()


def case_stale_records_are_swept():
    """A .dir record and a .reread flag with no live session behind them are stale: a reorient
    run removes both. A live session's fresh .dir record and fresh flag stay. The sweep point is
    SessionStart reorient, the mode that already reads these records."""
    c = Case("stale_records")
    try:
        c.link("live-1", c.proj, age=0)
        c.session_end("live-1", "logout")   # records live-1.dir, any reason
        put(c.state("live-1.reread"), "1")
        put(c.state("dead-1.dir"), c.proj)
        put(c.state("dead-1.reread"), "1")
        set_age(c.state("dead-1.dir"), STALE_AGE)
        set_age(c.state("dead-1.reread"), STALE_AGE)
        c.reorient("new-1", "clear")
        check("stale .dir record (dead-1, 400 days old, no session) is removed",
              not os.path.exists(c.state("dead-1.dir")), "still on disk")
        check("stale .reread flag (dead-1, 400 days old) is removed",
              not os.path.exists(c.state("dead-1.reread")), "still on disk")
        check("live session's .dir record stays", os.path.exists(c.state("live-1.dir")),
              "removed")
        check("live session's fresh .reread flag stays", os.path.exists(c.state("live-1.reread")),
              "removed")
    finally:
        c.cleanup()


def precompact_module():
    """hooks/precompact_handoff.py imported in this process, or None when the import fails."""
    try:
        spec = importlib.util.spec_from_file_location("precompact_under_test", PRECOMPACT)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    except Exception:
        return None


def sweep_flag_step(ext):
    """The reorient sweep drops a stale <sid><ext> record and keeps one under STALE_AGE old.
    STALE_AGE is read from the module under test. The stale files are one day past it and
    the control one day inside it, so no verdict sits on the boundary. The stale .dir record
    goes first: its removal shows the sweep ran, so a surviving flag is the sweep's verdict."""
    mod = precompact_module()
    stale_age = getattr(mod, "STALE_AGE", None) if mod is not None else None
    if not isinstance(stale_age, int):
        check("sweep %s: STALE_AGE is an int in precompact_handoff" % ext, False,
              "STALE_AGE is %r" % (stale_age,))
        return
    c = Case("sweep_%s" % ext.lstrip("."))
    try:
        c.link("live-1", c.proj, age=0)
        c.session_end("live-1", "logout")   # records live-1.dir, any reason
        put(c.state("dead-1.dir"), c.proj)
        put(c.state("dead-1%s" % ext), "1")
        put(c.state("live-1%s" % ext), "1")
        set_age(c.state("dead-1.dir"), stale_age + 86400)
        set_age(c.state("dead-1%s" % ext), stale_age + 86400)
        set_age(c.state("live-1%s" % ext), stale_age - 86400)
        res = c.reorient("new-1", "clear")
        check("sweep %s: the reorient run exits 0" % ext, res.returncode == 0,
              "returncode %r, stderr %r" % (res.returncode, tail(res.stderr)))
        check("sweep %s: stale dead-1.dir is removed (the sweep ran)" % ext,
              not os.path.exists(c.state("dead-1.dir")), "still on disk")
        check("sweep %s: stale dead-1%s is removed" % (ext, ext),
              not os.path.exists(c.state("dead-1%s" % ext)), "still on disk")
        check("sweep %s: live-1%s, under STALE_AGE old, is kept" % (ext, ext),
              os.path.exists(c.state("live-1%s" % ext)), "removed")
    finally:
        c.cleanup()


def case_stale_rewrite_flag_is_swept():
    """A stale .rewrite flag goes in a reorient run, and a .rewrite flag under STALE_AGE old stays."""
    sweep_flag_step(".rewrite")


def case_stale_checkpoint_flag_is_swept():
    """A stale .checkpoint flag goes in a reorient run, and a .checkpoint flag under STALE_AGE old stays."""
    sweep_flag_step(".checkpoint")


def case_stale_audit_flag_is_swept():
    """A stale .audit flag goes in a reorient run, and an .audit flag under STALE_AGE old stays."""
    sweep_flag_step(".audit")


def case_audit_pages_are_swept_and_cleared():
    """The reader's window files, <sid>.<n>.window, go like the extract: a stale one in a reorient run, and a session's
    own ones when it ends for /clear. So does a temp file left by a write, <sid>.<n>.window.tmp. Another session's files
    stay, and so do all on a plain exit."""
    sweep_flag_step(".1.window")
    sweep_flag_step(".1.window.tmp")
    c = Case("pages_clear")
    try:
        mine = [c.state("old-1.1.window"), c.state("old-1.2.window"), c.state("old-1.3.window.tmp")]
        other, other_tmp = c.state("keep-1.1.window"), c.state("keep-1.2.window.tmp")
        for path in mine + [other, other_tmp]:
            put(path, "L1 page\n")
        c.session_end("old-1", "logout")
        check("pages: a plain exit keeps them", all(os.path.exists(p) for p in mine), "removed")
        proc = c.session_end("old-1", "clear")
        check("pages: the /clear session end exits 0", proc.returncode == 0, "stderr %r" % tail(proc.stderr))
        check("pages: /clear removes the session's pages", not any(os.path.exists(p) for p in mine),
              "still on disk: %r" % [p for p in mine if os.path.exists(p)])
        check("pages: /clear keeps another session's page", os.path.exists(other), "removed")
        check("pages: /clear keeps another session's temp file", os.path.exists(other_tmp), "removed")
    finally:
        c.cleanup()


def case_failed_pointer_delete_is_logged():
    """A pointer that cannot be deleted is logged to stderr, naming the pointer. The reorient
    still exits 0. Silence hides the stale pointer."""
    c = Case("delete_logged")
    undo = None
    try:
        c.link("old-1", c.proj, age=100)
        c.session_end("old-1", "clear")
        undo, locked = lock_against_delete(c, "old-1")
        check("failed pointer delete, precondition: the pointer cannot be deleted in this run",
              locked, "")
        proc = c.reorient("new-1", "clear")
        check("failed pointer delete: the reorient still exits 0", proc.returncode == 0,
              "rc=%r" % proc.returncode)
        check("failed pointer delete: logged to stderr, naming the pointer (old-1)",
              "old-1" in proc.stderr, "stderr: %r" % tail(proc.stderr, 300))
    finally:
        if undo is not None:
            undo()
        c.cleanup()


def case_unreadable_stdin_reread_exits_zero():
    """reread_check reads stdin in a try that catches only ValueError. A stdin whose read raises
    OSError must still exit 0 in every mode. The control proves the launcher is not what exits 0."""
    c = Case("unreadable")
    try:
        launcher = os.path.join(c.root, "unreadable_stdin.py")
        put(launcher, UNREADABLE_SRC)
        for flag in ("--post-compact", "--pre-read", "--stop"):
            proc = run_unreadable(c, launcher, READ_CHECK, flag)
            check("unreadable stdin (read raises OSError), reread_check %s: exits 0" % flag,
                  proc.returncode == 0, "rc=%r err=%r" % (proc.returncode, tail(proc.stderr)))
        control = run_unreadable(c, launcher, os.path.join(c.root, "no_such_module.py"), "--stop")
        check("control: a missing module under the same launcher does not exit 0",
              control.returncode != 0, "rc=%r" % control.returncode)
    finally:
        c.cleanup()


# --------------------------------------------------------------------------- part 4
# The compaction audit (hooks/reread_check.py, hooks/guard.py). Each case reads the seams' output and
# files only, so a missing name in the code under test is a failed check, never a crash.

AUDIT_RULE = "compaction-audit"
HANDOFF_RULE = "handoff-unread"
SID = "5b1d7e90-0000-4000-8000-0000000c0a11"   # the main session in every part 4 case
AGENT_ID = "a7f3c9e10b2d4e58"   # an agent's id on the payload
ENV_DROP = ("CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_REMOTE", "CLAUDE_CODE_REMOTE_SESSION_ID",
            "CLAUDE_PROJECT_DIR", "PYTHONPATH")
BASH = {"command": "echo hi"}
# The session's transcript path, as the payloads carry it. Relative on purpose: every hook here runs with
# cwd = Case.proj, so a case that reads the transcript writes it there. The rule compares strings, so the
# brief and the payload name the same path. An Audit: brief clears nothing unless it names this path.
SESSION_TRANSCRIPT = "transcript-%s.jsonl" % SID
AUDIT_SPAWN = {"description": "audit", "subagent_type": "Explore", "model": "sonnet",
               "prompt": "Audit: check the handoff against the repo. Transcript: " + SESSION_TRANSCRIPT}
# The audit's reply, as its spawn's result holds it: a DONE list only, so the rewrite check has nothing to require.
AUDIT_REPORT = "DONE\n- `#40002` merged\n"
# The same Audit: brief with no transcript path: the stray spawn that the path rule refuses.
PATHLESS_SPAWN = {"description": "audit", "subagent_type": "Explore", "model": "sonnet",
                  "prompt": "Audit: check the handoff against the repo."}
PLAIN_SPAWN = {"description": "look", "prompt": "Read the repo and list its tests."}
# Names the transcript path, so the path rule passes it and only the first-line rule refuses it.
QUOTED_SPAWN = {"description": "look", "subagent_type": "Explore", "model": "sonnet",
                "prompt": "Read the repo.\n\nAudit: this line is quoted, not the first one.\nTranscript: " + SESSION_TRANSCRIPT}
BLANK_SPAWN = {"description": "audit", "subagent_type": "Explore", "model": "sonnet",
               "prompt": "\n\n   Audit: check after blank lines\nTranscript: " + SESSION_TRANSCRIPT}
PATHLESS_BLANK = dict(BLANK_SPAWN, prompt="\n\n   Audit: check after blank lines\nmore text")
# An Explore may run Haiku (HAIKU_ROLES in hooks/guard_rule9.py), so an Explore spawn on Haiku passes every rule.
# A general-purpose spawn on Haiku is refused by agent-model-floor, a rule that runs after compaction-audit.
HAIKU_AUDIT_SPAWN = {"description": "audit", "subagent_type": "general-purpose", "model": "haiku",
                     "prompt": "Audit: check the handoff against the repo. Transcript: " + SESSION_TRANSCRIPT}


def step(name, why):
    """One step of a case: check() with the one cause on its failing line. True when the step holds,
    so a case stops at a scope that was not reached."""
    check(name, not why, why)
    return not why


def exit_why(proc):
    return "" if proc.returncode == 0 else "rc=%r err=%r" % (proc.returncode, tail(proc.stderr))


def audit_flag(c, sid):
    """The flag PostCompact writes beside the reread flag."""
    return c.state("%s.audit" % sid)


def rewrite_flag(c, sid):
    """The flag the audit's pass sets once the audit clears: the rewritten handoff is still to be judged."""
    return c.state("%s.rewrite" % sid)


def seed_window_flag(path):
    """Put a window flag on disk as PostCompact or the audit's pass would: the post-compaction window is open."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("1")


def flag_text(path):
    """The text of a flag file, or None when the file is gone."""
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return None


def audit_sent(c, sid):
    """'' when the audit flag is on disk and reads `sent`, the mark an Audit: spawn leaves: the spawn passed, and the
    hold clears the flag on a later call (decision precompact-handoff, item 16). Else why."""
    path = audit_flag(c, sid)
    if not os.path.isfile(path):
        return "the audit flag is gone right after the Audit: spawn, so the audit does not hold while its agent runs"
    with open(path, encoding="utf-8") as f:
        text = f.read().strip()
    return "" if text == "sent" else "the audit flag reads %r after the Audit: spawn, want the mark `sent`" % text


def write_call(c):
    return {"file_path": os.path.join(c.proj, "notes.md"), "content": "x"}


# The Prior work line each Agent spawn here carries when it names none (rule spawn-searches-existing-builds). These cases test
# other rules, so the spawn gets a named line and is not refused under that one. A named line passes without a search. The
# text matches the owner-judge helper's default, which this file cannot import: it runs as its own process.
PRIOR_WORK_DEFAULT = "Prior work: fixture default, no real build"


def judge_stub(c):
    """The stub claude folder for a handoff write's model judge (testing/fake_claude.py), one per case."""
    return os.path.join(c.root, "fake-claude")


def prior_hits_stub(c):
    """The stand-in search a guard child reaches through CLAUDE_PRIOR_HITS_TOOL (hooks/guard_inject.py). A spawn whose
    Prior work line is backed by a run in the transcript starts it. It fails at once, so the spawn gets the not-finished
    block, and no case starts the real bin/item-search. Written once per case, in the case's own folder."""
    path = os.path.join(c.root, "prior_hits_stub.py")
    if not os.path.isfile(path):
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("import sys\nsys.exit(1)\n")
    return path


def guard_proc(c, sid, tool, tool_input, agent_id=None, home=None, extra_env=None, src=None,
               transcript=SESSION_TRANSCRIPT):
    """One PreToolUse payload through hooks/guard.py, as Claude Code sends it: the process result (Result), for a case
    that reads stdout itself (a systemMessage, which guard_call does not parse). The arguments are guard_call's. `agent_id` is set on a call made from inside an agent. `home` is the
    audit marker the home holds for this call (see ROOMY_DISK_SRC); None leaves the home as it is.
    `extra_env` adds variables to the guard's environment; `src` replaces the launcher (ROOMY_DISK_SRC).
    `transcript` is the payload's transcript_path (SESSION_TRANSCRIPT by default, as Claude Code sends it);
    None leaves the key out."""
    if tool == "Agent" and isinstance(tool_input, dict) and isinstance(tool_input.get("prompt"), str) \
            and "Prior work" not in tool_input["prompt"]:
        tool_input = dict(tool_input, prompt=tool_input["prompt"] + "\n" + PRIOR_WORK_DEFAULT)
    body = {"hook_event_name": "PreToolUse", "session_id": sid, "tool_name": tool,
            "tool_input": tool_input, "cwd": c.proj}
    if transcript:
        body["transcript_path"] = transcript
    if agent_id:
        body["agent_id"] = agent_id
    env = c.env()
    for name in ENV_DROP:
        env.pop(name, None)
    env["CLAUDE_GUARD_ROOT_PID"] = str(os.getpid())
    env["CLAUDE_PRIOR_HITS_TOOL"] = prior_hits_stub(c)
    if home is not None:
        env[HOME_MARKER_ENV] = home
    env.update(extra_env or {})
    if "handoffs" in json.dumps(body).lower():
        # A handoff write that removes a line calls the model judge. The stub answers it: no case makes a real call.
        stub = judge_stub(c)
        fake_claude.install(stub)
        env["PATH"] = fake_claude.with_stub(stub, env.get("PATH", ""))
    proc = subprocess.run([sys.executable, "-c", src or ROOMY_DISK_SRC, GUARD], input=json.dumps(body),
                          capture_output=True, text=True, env=env, cwd=c.proj, timeout=120)
    return Result(proc.returncode, proc.stdout or "", proc.stderr or "")


def guard_call(c, sid, tool, tool_input, agent_id=None, home=None, extra_env=None, src=None,
               transcript=SESSION_TRANSCRIPT):
    """One PreToolUse payload through hooks/guard.py, as Claude Code sends it: (decision, reason).
    An empty stdout is an allow. The arguments are guard_proc's."""
    proc = guard_proc(c, sid, tool, tool_input, agent_id=agent_id, home=home, extra_env=extra_env, src=src,
                      transcript=transcript)
    out = (proc.stdout or "").strip()
    if proc.returncode != 0:
        return "exit %d" % proc.returncode, tail(proc.stderr)
    if not out or lift_line.rewrite_block(out) is not None:   # a spawn's rewritten input has no permissionDecision: an allow
        return "allow", ""
    try:
        block = json.loads(out)["hookSpecificOutput"]
        return block["permissionDecision"], block["permissionDecisionReason"]
    except (ValueError, KeyError, TypeError):
        return "unparsable", out[:120]


def allowed_why(got):
    """'' when the guard let the call through, with no reason printed."""
    decision, reason = got
    return "" if decision == "allow" else "%s: %s, want allowed" % (decision, reason[:80])


def refused_by(got, rule):
    """'' when the guard refused the call under `rule`: a deny whose reason opens with `<rule>:`."""
    decision, reason = got
    if decision != "deny":
        return "%s: %s, want a refusal by %s" % (decision, reason[:80], rule)
    if not reason.startswith(rule + ":"):
        return "refused by %s, want %s" % (reason.split(":", 1)[0][:40], rule)
    return ""


def names_remedy(got):
    """'' when the refusal names the Audit: marker, the remedy that clears it."""
    return "" if "Audit:" in got[1] else "the refusal does not name the Audit: remedy: %s" % got[1][:80]


def compact(c, sid, read=True):
    """A handoff on disk, then PostCompact, then (when `read`) a Read of that handoff. Returns the
    PostCompact run and the Read run, or None for a Read that was not made."""
    c.seed_handoff(sid)
    post = c.post_compact(sid)
    rd = c.read(sid, c.handoff(sid)) if read else None
    return post, rd


def case_compaction_audit_refuses_bash_and_write():
    """After compaction and a Read of the handoff, a Bash or Write call with no Audit: spawn is refused by
    compaction-audit, and the refusal names the Audit: remedy. The Read clears the reread flag only."""
    c = Case("refuse")
    try:
        post, rd = compact(c, SID)
        if not step("--post-compact exits 0", exit_why(post)):
            return
        if not step("the Read of the handoff exits 0", exit_why(rd)):
            return
        step("the Read of the handoff clears the reread flag",
             "" if not os.path.isfile(c.state("%s.reread" % SID)) else "the reread flag is still set after the Read")
        bash = guard_call(c, SID, "Bash", BASH)
        step("after the read, a Bash call is refused by compaction-audit",
             refused_by(bash, AUDIT_RULE) or names_remedy(bash))
        write = guard_call(c, SID, "Write", write_call(c))
        step("after the read, a Write call is refused by compaction-audit",
             refused_by(write, AUDIT_RULE) or names_remedy(write))
    finally:
        c.cleanup()


def case_audit_spawn_clears_flag_and_writes_pass():
    """An Audit: spawn from the main session is allowed and marks the audit flag `sent`: the hold. The audit reports
    into the transcript before the next call, so the hold opens and clears the flag. After it, Bash, Write and Stop
    all pass. (With no report and no writes the hold pauses instead: decision precompact-handoff, item 21.)"""
    c = Case("clears")
    try:
        post, rd = compact(c, SID)
        if not step("--post-compact wrote the audit flag, so the Audit: spawn has a flag to clear",
                    "" if os.path.isfile(audit_flag(c, SID)) else "no %s.audit flag after --post-compact" % SID):
            return
        # The path twin runs first: a brief with no transcript path must not clear the flag that the next spawn clears.
        bare = guard_call(c, SID, "Agent", PATHLESS_SPAWN)
        step("an Audit: brief that names no transcript path is refused by compaction-audit, so it clears nothing",
             refused_by(bare, AUDIT_RULE) or names_remedy(bare))
        spawn = guard_call(c, SID, "Agent", AUDIT_SPAWN)
        if not step("the Audit: spawn from the main session is allowed", allowed_why(spawn)):
            return
        step("the Audit: spawn marks the audit flag sent, so the hold holds it", audit_sent(c, SID))
        write_transcript_at(c, [spawn_call("t1", AUDIT_SPAWN), spawn_result("t1", AUDIT_REPORT)])
        step("the next call, with the report in the transcript, opens the hold: Bash is allowed",
             allowed_why(guard_call(c, SID, "Bash", BASH)))
        step("the open hold clears the audit flag",
             "" if not os.path.isfile(audit_flag(c, SID)) else "the audit flag is still set after the next call")
        step("after the spawn, a Write call is allowed", allowed_why(guard_call(c, SID, "Write", write_call(c))))
        stop = c.stop(SID)
        step("after the spawn, Stop is quiet",
             "" if passes(stop) else "Stop blocked: %r" % tail(stop.stdout))
    finally:
        c.cleanup()


def case_no_compaction_never_refused():
    """With no compaction no flag is set, and no call is refused: Bash, Write, a plain Agent spawn and an
    Audit: spawn all pass. The Audit: spawn writes no audit flag."""
    c = Case("clean")
    try:
        c.seed_handoff(SID)
        step("with no compaction, neither flag is set",
             "" if not (os.path.isfile(c.state("%s.reread" % SID)) or os.path.isfile(audit_flag(c, SID)))
             else "a flag is set with no compaction")
        step("with no compaction, a Bash call is allowed", allowed_why(guard_call(c, SID, "Bash", BASH)))
        step("with no compaction, a Write call is allowed",
             allowed_why(guard_call(c, SID, "Write", write_call(c))))
        step("with no compaction, a plain Agent spawn is allowed",
             allowed_why(guard_call(c, SID, "Agent", PLAIN_SPAWN)))
        step("with no compaction, an Audit: spawn is allowed",
             allowed_why(guard_call(c, SID, "Agent", AUDIT_SPAWN)))
        step("with no compaction, an Audit: spawn writes no audit flag",
             "" if not os.path.isfile(audit_flag(c, SID)) else "an audit flag appeared with no compaction")
    finally:
        c.cleanup()


def case_post_compact_writes_audit_flag():
    """PostCompact still sets the reread flag, and also writes the audit flag beside it."""
    c = Case("flag-file")
    try:
        post, _ = compact(c, SID, read=False)
        if not step("--post-compact exits 0", exit_why(post)):
            return
        step("--post-compact still sets the reread flag",
             "" if os.path.isfile(c.state("%s.reread" % SID)) else "no reread flag after --post-compact")
        step("--post-compact writes the audit flag, state/handoff/<sid>.audit",
             "" if os.path.isfile(audit_flag(c, SID)) else "no %s.audit flag after --post-compact" % SID)
    finally:
        c.cleanup()


def case_quoted_or_plain_spawn_is_refused_and_clears_nothing():
    """An Agent whose Audit: line is not its first non-blank line, or that has no Audit: line, is refused by
    compaction-audit. The refused spawns clear nothing: a Bash call is still refused after them."""
    c = Case("quoted")
    try:
        post, rd = compact(c, SID)
        if not step("--post-compact and the Read exit 0", exit_why(post) or exit_why(rd)):
            return
        quoted = guard_call(c, SID, "Agent", QUOTED_SPAWN)
        step("an Agent whose Audit: line is quoted on a later line is refused by compaction-audit",
             refused_by(quoted, AUDIT_RULE) or names_remedy(quoted))
        plain = guard_call(c, SID, "Agent", PLAIN_SPAWN)
        step("a plain Agent spawn with no Audit: line is refused by compaction-audit",
             refused_by(plain, AUDIT_RULE) or names_remedy(plain))
        step("after the refused spawns, a Bash call is still refused by compaction-audit",
             refused_by(guard_call(c, SID, "Bash", BASH), AUDIT_RULE))
    finally:
        c.cleanup()


def case_agent_payload_never_refused_or_clears():
    """A call whose payload carries agent_id is never refused by compaction-audit and clears nothing: the
    main session's Bash call is still refused after an agent's Bash call and an agent's Audit: spawn."""
    c = Case("agent")
    try:
        post, rd = compact(c, SID)
        if not step("--post-compact and the Read exit 0", exit_why(post) or exit_why(rd)):
            return
        step("the main session's Bash call is refused by compaction-audit",
             refused_by(guard_call(c, SID, "Bash", BASH), AUDIT_RULE))
        step("a Bash call whose payload carries agent_id is allowed",
             allowed_why(guard_call(c, SID, "Bash", BASH, agent_id=AGENT_ID)))
        step("an Audit: spawn whose payload carries agent_id is allowed",
             allowed_why(guard_call(c, SID, "Agent", AUDIT_SPAWN, agent_id=AGENT_ID)))
        step("the agent's Audit: spawn clears nothing: the main session's Bash call is still refused",
             refused_by(guard_call(c, SID, "Bash", BASH), AUDIT_RULE))
    finally:
        c.cleanup()


def case_unread_handoff_is_refused_first():
    """While the handoff is unread, handoff-unread refuses first, for a Bash call and for an Audit: spawn, and
    the refused spawn leaves the audit flag set. Once the handoff is read, compaction-audit refuses."""
    c = Case("unread-first")
    try:
        post, _ = compact(c, SID, read=False)
        if not step("--post-compact exits 0", exit_why(post)):
            return
        step("with the handoff unread, a Bash call is refused by handoff-unread",
             refused_by(guard_call(c, SID, "Bash", BASH), HANDOFF_RULE))
        step("with the handoff unread, an Audit: spawn is refused by handoff-unread",
             refused_by(guard_call(c, SID, "Agent", AUDIT_SPAWN), HANDOFF_RULE))
        step("the refused Audit: spawn leaves the audit flag set",
             "" if os.path.isfile(audit_flag(c, SID)) else "no %s.audit flag after --post-compact" % SID)
        rd = c.read(SID, c.handoff(SID))
        if not step("the Read of the handoff exits 0", exit_why(rd)):
            return
        step("once the handoff is read, a Bash call is refused by compaction-audit",
             refused_by(guard_call(c, SID, "Bash", BASH), AUDIT_RULE))
    finally:
        c.cleanup()


def case_stop_blocks_for_audit_after_read():
    """Stop blocks while the handoff is unread, and names the handoff. Once the handoff is read, Stop blocks
    and names the Audit: remedy. With stop_hook_active set, Stop is quiet."""
    c = Case("stop-audit")
    try:
        compact(c, SID, read=False)
        unread = c.stop(SID)
        step("with the handoff unread, Stop blocks and names the handoff path",
             "" if blocks(c, unread, SID) else "rc=%r out=%r" % (unread.returncode, tail(unread.stdout)))
        c.read(SID, c.handoff(SID))
        first = c.stop(SID)
        obj = json_or_none(first.stdout)
        reason = str(obj.get("reason", "")) if isinstance(obj, dict) else ""
        step("after the read, Stop blocks and names the Audit: remedy",
             "" if (first.returncode == 0 and isinstance(obj, dict) and obj.get("decision") == "block"
                    and "Audit:" in reason)
             else "rc=%r out=%r, want a block that names Audit:" % (first.returncode, tail(first.stdout)))
        again = c.stop(SID, active=True)
        step("Stop with stop_hook_active set is quiet",
             "" if passes(again) else "Stop blocked again: %r" % tail(again.stdout))
    finally:
        c.cleanup()


def case_stop_quiet_without_compaction():
    """With no compaction, Stop is quiet: the audit does not reach a session that never compacted."""
    c = Case("stop-clean")
    try:
        c.seed_handoff(SID)
        stop = c.stop(SID)
        step("with no compaction, Stop is quiet",
             "" if passes(stop) else "Stop blocked: %r" % tail(stop.stdout))
    finally:
        c.cleanup()


def case_audit_marker_after_blank_lines_clears():
    """The Audit: marker counts on the first non-blank line, after blank lines and spaces. That spawn marks
    the audit flag sent (the hold)."""
    c = Case("blank-lines")
    try:
        post, rd = compact(c, SID)
        if not step("--post-compact wrote the audit flag, so the spawn has a flag to clear",
                    "" if os.path.isfile(audit_flag(c, SID)) else "no %s.audit flag after --post-compact" % SID):
            return
        bare = guard_call(c, SID, "Agent", PATHLESS_BLANK)
        step("the same brief after blank lines, with no transcript path, is refused by compaction-audit",
             refused_by(bare, AUDIT_RULE) or names_remedy(bare))
        spawn = guard_call(c, SID, "Agent", BLANK_SPAWN)
        step("an Audit: spawn whose marker follows blank lines is allowed", allowed_why(spawn))
        step("that spawn marks the audit flag sent, the hold", audit_sent(c, SID))
    finally:
        c.cleanup()


def cut_function(text, name):
    """The source `text` with its top-level `def name` removed, or None when it has none. ast finds
    the lines, so the cut follows the parser, not a text pattern."""
    lines = text.splitlines(True)
    for node in ast.parse(text).body:
        if isinstance(node, ast.FunctionDef) and node.name == name:
            first = min([node.lineno] + [d.lineno for d in node.decorator_list])
            return "".join(lines[:first - 1] + lines[node.end_lineno:])
    return None


def case_refused_audit_spawn_keeps_flag():
    """An Audit: spawn that a later guard rule refuses (agent-model-floor) has not run, so it clears
    nothing: the audit flag stays, the next Bash call is still refused by compaction-audit, and Stop
    still blocks with the Audit: remedy."""
    c = Case("refused-keeps")
    try:
        post, rd = compact(c, SID)
        if not step("--post-compact and the Read exit 0", exit_why(post) or exit_why(rd)):
            return
        refused = guard_call(c, SID, "Agent", HAIKU_AUDIT_SPAWN)
        if not step("the Audit: spawn on Haiku is refused by agent-model-floor, a later rule",
                    refused_by(refused, "agent-model-floor")):
            return
        step("the refused Audit: spawn leaves the audit flag set",
             "" if os.path.isfile(audit_flag(c, SID)) else "the audit flag is gone after the refused Audit: spawn")
        step("after the refused spawn, a Bash call is still refused by compaction-audit",
             refused_by(guard_call(c, SID, "Bash", BASH), AUDIT_RULE))
        stop = c.stop(SID)
        step("after the refused spawn, Stop still blocks and names the Audit: remedy",
             "" if audit_blocks(stop) else "Stop did not block for the audit: rc=%r out=%r"
             % (stop.returncode, tail(stop.stdout)))
    finally:
        c.cleanup()


def case_refused_then_accepted_audit_spawn_clears():
    """After a refused Audit: spawn, the same spawn on Sonnet is allowed, marks the audit flag sent (the hold),
    and the next Bash call passes once the audit has reported into the transcript, so the hold opens. The refused spawn
    leaves the flag set, for the accepted spawn to mark."""
    c = Case("refused-then-ok")
    try:
        post, rd = compact(c, SID)
        if not step("--post-compact and the Read exit 0", exit_why(post) or exit_why(rd)):
            return
        refused = guard_call(c, SID, "Agent", HAIKU_AUDIT_SPAWN)
        if not step("the Audit: spawn on Haiku is refused by agent-model-floor, a later rule",
                    refused_by(refused, "agent-model-floor")):
            return
        step("the refused Audit: spawn leaves the audit flag set, for the accepted spawn to clear",
             "" if os.path.isfile(audit_flag(c, SID)) else "the audit flag is gone after the refused Audit: spawn")
        accepted = dict(HAIKU_AUDIT_SPAWN, model="sonnet")
        step("the same Audit: spawn on Sonnet is allowed", allowed_why(guard_call(c, SID, "Agent", accepted)))
        step("the accepted Audit: spawn marks the audit flag sent, the hold", audit_sent(c, SID))
        write_transcript_at(c, [spawn_call("t1", accepted), spawn_result("t1", AUDIT_REPORT)])
        step("after the accepted spawn and its report, a Bash call passes", allowed_why(guard_call(c, SID, "Bash", BASH)))
    finally:
        c.cleanup()


def case_audit_marker_judged_like_the_home():
    """A brief whose first non-blank line opens `**Audit:**` carries the Audit: marker, as the one home
    reads it (hooks/shared_names.py: the first-line audit row of BRIEF_MARKERS, case-sensitive). Its
    spawn marks the audit flag sent (the hold). A lowercase `audit:` first line does not carry it: its spawn
    is refused by compaction-audit and marks nothing. The lowercase case is a green control."""
    bold = {"description": "audit", "subagent_type": "Explore", "model": "sonnet",
            "prompt": "**Audit:** check the handoff against the repo. Transcript: " + SESSION_TRANSCRIPT}
    c = Case("bold-audit")
    try:
        compact(c, SID)
        step("a `**Audit:**` first line is the Audit: marker: its spawn is allowed",
             allowed_why(guard_call(c, SID, "Agent", bold)))
        step("a `**Audit:**` first line: its spawn marks the audit flag sent, the hold", audit_sent(c, SID))
    finally:
        c.cleanup()
    # The transcript path is named, so the path rule passes this brief and only the marker's case decides it.
    lower = dict(bold, prompt="audit: check the handoff against the repo. Transcript: " + SESSION_TRANSCRIPT)
    d = Case("lower-audit")
    try:
        compact(d, SID)
        got = guard_call(d, SID, "Agent", lower)
        step("a lowercase `audit:` first line is not the marker: its spawn is refused by compaction-audit",
             refused_by(got, AUDIT_RULE) or names_remedy(got))
        step("a lowercase `audit:` spawn leaves the audit flag set",
             "" if os.path.isfile(audit_flag(d, SID)) else "the audit flag is gone after the lowercase spawn")
    finally:
        d.cleanup()


def case_reader_follows_the_home_constant():
    """audit_spawn reads the marker from hooks/shared_names.py, the one home, and keeps no copy of it.
    Scratch copies of shared_names.py and reread_check.py, with the home's constant set to `Probe:`:
    `Probe:` opens an audit brief and `Audit:` does not."""
    c = Case("home-pin")
    try:
        names = os.path.join(HERE, "shared_names.py")
        with open(names, encoding="utf-8") as f:
            home = f.read()
        line = 'EXPLORE_AUDIT_MARKER = "Audit:"'
        if not step("the home sets EXPLORE_AUDIT_MARKER to `Audit:`, so there is one line to change",
                    "" if home.count(line) == 1 else "shared_names.py has %d such lines" % home.count(line)):
            return
        d = c.dir("home_probe")
        put(os.path.join(d, "shared_names.py"), home.replace(line, 'EXPLORE_AUDIT_MARKER = "Probe:"'))
        shutil.copy(READ_CHECK, os.path.join(d, "reread_check.py"))
        shutil.copy(PRECOMPACT, os.path.join(d, "swlshiv_precompaction.py"))
        code = ("import json, sys; import reread_check as r; "
                "print(json.dumps(r.audit_spawn(json.loads(sys.argv[1]), ('Agent', 'Task'))))")

        def judged(prompt):
            body = {"session_id": SID, "tool_name": "Agent", "tool_input": {"prompt": prompt},
                    "transcript_path": SESSION_TRANSCRIPT}
            proc = subprocess.run([sys.executable, "-c", code, json.dumps(body)], cwd=d,
                                  capture_output=True, text=True, env=c.env(), timeout=120)
            return proc.returncode, proc.stdout.strip(), proc.stderr

        rc, out, err = judged("Probe: check the handoff. " + SESSION_TRANSCRIPT)
        step("the reader follows the home: `Probe:` opens an audit brief once the home says `Probe:`",
             "" if (rc == 0 and out == "true") else "rc=%r out=%r err=%r" % (rc, out, tail(err)))
        rc, out, err = judged("Audit: check the handoff. " + SESSION_TRANSCRIPT)
        step("the reader follows the home: `Audit:` opens no audit brief once the home says `Probe:`",
             "" if (rc == 0 and out == "false") else "rc=%r out=%r err=%r" % (rc, out, tail(err)))
    finally:
        c.cleanup()


def case_stale_sibling_without_audit_flag_path_exits_zero():
    """reread_check.py reads audit_flag_path from its sibling. A stale sibling that lacks that name
    (an older copy) must not make a mode exit non-zero: each mode exits 0. Live control: the real
    sibling, copied the same way, still blocks."""
    c = Case("stale-sibling")
    try:
        stale = cut_function(real_sibling(), "audit_flag_path")
        if not step("the real sibling defines audit_flag_path, so there is a name to remove",
                    "" if stale is not None else "hooks/swlshiv_precompaction.py defines no audit_flag_path"):
            return
        d = sibling_dir(c, "stale", stale)
        probe_import = subprocess.run(
            [sys.executable, "-c", "import swlshiv_precompaction as p; "
             "print(hasattr(p, 'reread_flag_path'), hasattr(p, 'audit_flag_path'))"],
            cwd=d, capture_output=True, text=True, env=c.env(), timeout=120)
        if not step("the stale sibling imports, keeps reread_flag_path and lacks audit_flag_path",
                    "" if probe_import.returncode == 0 and probe_import.stdout.strip() == "True False"
                    else "rc=%r out=%r err=%r" % (probe_import.returncode, probe_import.stdout.strip(),
                                                   tail(probe_import.stderr))):
            return
        probe = {"session_id": "stale-1", "hook_event_name": "Stop", "stop_hook_active": False,
                 "tool_name": "Read", "tool_input": {"file_path": c.handoff("stale-1")}, "cwd": c.proj}
        for flag in ("--post-compact", "--pre-read", "--stop"):
            proc = c.run(os.path.join(d, "reread_check.py"), flag, probe)
            step("stale sibling, %s: exits 0" % flag, exit_why(proc))
        real = os.path.join(sibling_dir(c, "stale_real", real_sibling()), "reread_check.py")
        c.seed_handoff("stale-1")
        c.run(real, "--post-compact", probe)
        stop = c.run(real, "--stop", probe)
        step("live control, the real sibling copied the same way: Stop still blocks",
             "" if blocks(c, stop, "stale-1") else "rc=%r out=%r" % (stop.returncode, tail(stop.stdout)))
    finally:
        c.cleanup()


# --------------------------------------------------------------------------- part 4, the remedy texts
# The compaction-audit refusal (hooks/guard.py COMPACTION_AUDIT_REASON) and reread_check's Stop remedy
# (audit_reason) each name the audit marker in backticks after `first line is`. Both must name the home's
# marker (hooks/shared_names.py), so an agent that follows either text is accepted by the guard. Under the
# mocked home `Probe:` the refusal keeps the literal `Audit:`: that is the defect. `Audit:` is the unchanged
# home, the green control of each case.

PROBE = "Probe:"
UNPATCHED = "Audit:"
SPAWN_TAIL = " check the handoff against the repo. Transcript: " + SESSION_TRANSCRIPT
PATHLESS_TAIL = " check the handoff against the repo."   # the tail with no transcript path: refused by compaction-audit


def home_line_why():
    """'' when hooks/shared_names.py has one EXPLORE_AUDIT_MARKER line, the line the launcher rewrites."""
    with open(os.path.join(HERE, "shared_names.py"), encoding="utf-8") as f:
        lines = sum(1 for line in f if line.startswith("EXPLORE_AUDIT_MARKER = "))
    return "" if lines == 1 else "shared_names.py has %d EXPLORE_AUDIT_MARKER lines, want 1" % lines


def remedy_marker(text):
    """The marker a remedy names: the backticked text after `first line is `. "" when it names none."""
    found = re.search(r"first line is `([^`]*)`", text or "")
    return found.group(1) if found else ""


def stop_reason(c, sid, home):
    """The reason of reread_check's Stop block under the home marker `home`, or "" when Stop does not block.
    The flags are files in the config dir, so the module that set them does not matter here."""
    body = {"session_id": sid, "hook_event_name": "Stop", "stop_hook_active": False, "cwd": c.proj}
    env = c.env()
    env[HOME_MARKER_ENV] = home
    proc = subprocess.run([sys.executable, "-c", ROOMY_DISK_SRC, READ_CHECK, "--stop"],
                          input=json.dumps(body), capture_output=True, text=True, env=env,
                          cwd=c.proj, timeout=120)
    obj = json_or_none(proc.stdout)
    if proc.returncode == 0 and isinstance(obj, dict) and obj.get("decision") == "block":
        return str(obj.get("reason", ""))
    return ""


def names_home_marker(home):
    """The Stop remedy and the compaction-audit refusal each name the home's marker `home`. Scope first: the
    refusal is compaction-audit's. Then the subject, the marker each remedy names. Under the mocked `Probe:`
    home the refusal names `Audit:`: that step is the red."""
    c = Case("names-home")
    try:
        if not step("the home holds one EXPLORE_AUDIT_MARKER line, so the mock reaches it", home_line_why()):
            return
        post, rd = compact(c, SID)
        if not step("--post-compact and the Read exit 0", exit_why(post) or exit_why(rd)):
            return
        stop = remedy_marker(stop_reason(c, SID, home))
        refusal = guard_call(c, SID, "Bash", BASH, home=home)
        if not step("after the read, a Bash call is refused by compaction-audit", refused_by(refusal, AUDIT_RULE)):
            return
        step("reread_check's Stop remedy names the home marker `%s`" % home,
             "" if stop == home else "the Stop remedy names `%s`" % (stop or "no marker"))
        named = remedy_marker(refusal[1])
        step("the compaction-audit refusal names the home marker `%s`" % home,
             "" if named == home else "the refusal names `%s`" % (named or "no marker"))
    finally:
        c.cleanup()


def spawn_from_remedy(home, source):
    """A spawn whose brief opens with the marker one remedy names, and whose other fields are AUDIT_SPAWN's.
    `source` is "stop" (reread_check's Stop remedy) or "refusal" (the compaction-audit refusal). The spawn
    must pass the guard and mark the owed audit flag sent, as the remedy promises."""
    c = Case("spawn-%s" % source)
    try:
        if not step("the home holds one EXPLORE_AUDIT_MARKER line, so the mock reaches it", home_line_why()):
            return
        post, rd = compact(c, SID)
        if not step("--post-compact and the Read exit 0", exit_why(post) or exit_why(rd)):
            return
        if source == "stop":
            text = stop_reason(c, SID, home)
        else:
            refusal = guard_call(c, SID, "Bash", BASH, home=home)
            if not step("after the read, a Bash call is refused by compaction-audit",
                        refused_by(refusal, AUDIT_RULE)):
                return
            text = refusal[1]
        marker = remedy_marker(text)
        if not step("the %s remedy names a marker" % source, "" if marker else "the remedy names no marker"):
            return
        bare = guard_call(c, SID, "Agent", dict(AUDIT_SPAWN, prompt=marker + PATHLESS_TAIL), home=home)
        step("a spawn built from the %s remedy with no transcript path is refused by compaction-audit" % source,
             refused_by(bare, AUDIT_RULE))
        got = guard_call(c, SID, "Agent", dict(AUDIT_SPAWN, prompt=marker + SPAWN_TAIL), home=home)
        if not step("a spawn built word for word from the %s remedy is allowed" % source, allowed_why(got)):
            return
        step("that spawn marks the audit flag sent, the hold", audit_sent(c, SID))
    finally:
        c.cleanup()


def case_remedies_name_probe_home():
    """Red on the old code: with the home marker `Probe:`, the compaction-audit refusal still names `Audit:`
    while the Stop remedy names `Probe:`."""
    names_home_marker(PROBE)


def case_remedies_name_unpatched_home():
    """Green control: the unchanged home (`Audit:`) through the same launcher. Both remedies name it."""
    names_home_marker(UNPATCHED)


def case_stop_remedy_spawn_clears_probe_home():
    """Green: a spawn built from reread_check's Stop remedy passes the guard under the `Probe:` home. This
    shows the guard's audit_spawn reads the mocked marker, the scope for the refusal case below."""
    spawn_from_remedy(PROBE, "stop")


def case_refusal_remedy_spawn_clears_probe_home():
    """Red on the old code: a spawn built from the compaction-audit refusal's remedy, under the `Probe:` home,
    is refused by compaction-audit instead of passing the guard."""
    spawn_from_remedy(PROBE, "refusal")


def case_refusal_remedy_spawn_clears_unpatched_home():
    """Green control: the same spawn, built from the refusal's remedy, under the unchanged `Audit:` home."""
    spawn_from_remedy(UNPATCHED, "refusal")


def case_stop_remedy_spawn_clears_unpatched_home():
    """Green control: the same spawn, built from the Stop remedy, under the unchanged `Audit:` home."""
    spawn_from_remedy(UNPATCHED, "stop")


# The audit helper's command is the one the compaction-audit refusal prints (AUDIT_REMEDY in hooks/reread_check.py,
# carried by COMPACTION_AUDIT_REASON in hooks/guard.py). The cases read it from the refusal text, never copy it here.
HELPER_NAME = "swlshiv_precompaction.py"


def remedy_commands(text):
    """The backticked spans in a remedy that run the audit helper, with the handoff path already filled in."""
    return [span for span in re.findall(r"`([^`\n]+)`", text or "") if HELPER_NAME in span]


def case_f1_printed_helper_command_passes_while_owed():
    """Red on the old code: with the audit owed, the audit helper command that the compaction-audit refusal prints is
    allowed by the guard. The old guard refuses that command as compaction-audit, so the printed remedy cannot run.
    The refusal must print at least one such command: a remedy with none fails here, so the case never passes by
    checking nothing."""
    c = Case("f1-cmd")
    try:
        post, rd = compact(c, SID)
        if not step("--post-compact and the Read exit 0", exit_why(post) or exit_why(rd)):
            return
        refusal = guard_call(c, SID, "Bash", BASH)
        if not step("after the read, a Bash call is refused by compaction-audit", refused_by(refusal, AUDIT_RULE)):
            return
        commands = remedy_commands(refusal[1])
        if not step("the refusal prints an audit helper command in backticks",
                    "" if commands else "no backticked span in the refusal runs %s" % HELPER_NAME):
            return
        for cmd in commands:
            if not step("with the audit owed, the guard allows the helper command the refusal prints",
                        allowed_why(guard_call(c, SID, "Bash", {"command": cmd}))):
                return
    finally:
        c.cleanup()


def case_f1_refusal_names_session_transcript_while_owed():
    """Red on the old code: the compaction-audit refusal holds the session's transcript path, so a hand-written
    `Audit:` brief can name it. audit_spawn clears the audit only for a brief that names that path. The old refusal
    holds the handoff path and no transcript path."""
    c = Case("f1-transcript")
    try:
        post, rd = compact(c, SID)
        if not step("--post-compact and the Read exit 0", exit_why(post) or exit_why(rd)):
            return
        refusal = guard_call(c, SID, "Bash", BASH)
        if not step("after the read, a Bash call is refused by compaction-audit", refused_by(refusal, AUDIT_RULE)):
            return
        step("the refusal holds the session's transcript path, which an Audit: brief must name",
             "" if SESSION_TRANSCRIPT in refusal[1] else "the refusal holds no %s" % SESSION_TRANSCRIPT)
    finally:
        c.cleanup()


def case_f1_other_commands_stay_refused_while_owed():
    """Green control: while the audit is owed, a Bash call that is not the helper command stays refused by
    compaction-audit. So do a look-alike that chains a command after the helper, and the helper under another path."""
    c = Case("f1-control")
    try:
        post, rd = compact(c, SID)
        if not step("--post-compact and the Read exit 0", exit_why(post) or exit_why(rd)):
            return
        brief = ' --audit-brief --handoff "%s"' % c.handoff(SID)
        helper = 'python3 "%s"' % os.path.realpath(PRECOMPACT)
        copies = c.dir("copies")
        other = os.path.join(copies, HELPER_NAME)
        shutil.copy(PRECOMPACT, other)
        other_form = 'python3 "%s"' % other + brief
        cases = (("an ordinary Bash call", BASH),
                 ("the helper command with a chained rm", {"command": helper + brief + "; rm -rf x"}),
                 ("the helper copied under another path", {"command": other_form}))
        for label, tool_input in cases:
            step("while the audit is owed, %s stays refused by compaction-audit" % label,
                 refused_by(guard_call(c, SID, "Bash", tool_input), AUDIT_RULE))
    finally:
        c.cleanup()


def hook_dir(c, name):
    """The hooks/ folder of a scratch install root: copies of reread_check.py, swlshiv_precompaction.py and shared_names.py,
    with lint/_transcript.py beside hooks/. The root holds hooks/ and lint/ as the repo does, so shared_names.install_root
    finds lint/ and reread_check imports BLOB_TYPE from it. The one home of the copies a child process imports from."""
    d = c.dir(os.path.join(name, "hooks"))
    for src, dst in ((READ_CHECK, "reread_check.py"), (PRECOMPACT, "swlshiv_precompaction.py"),
                     (os.path.join(HERE, "shared_names.py"), "shared_names.py")):
        shutil.copy(src, os.path.join(d, dst))
    lint = c.dir(os.path.join(name, "lint"))
    shutil.copy(os.path.join(HERE, os.pardir, "lint", "_transcript.py"), os.path.join(lint, "_transcript.py"))
    return d


def parse_audit_of(c, text):
    """reread_check.parse_audit of `text`, run in a scratch folder that holds copies of the hook's modules:
    (the parsed lists or None, why), where `why` names a failed run."""
    d = hook_dir(c, "parse")
    code ="import json, sys; import reread_check as r; print(json.dumps(r.parse_audit(sys.stdin.read())))"
    proc = subprocess.run([sys.executable, "-c", code], input=text, capture_output=True, text=True, cwd=d,
                          env=c.env(), timeout=120)
    if proc.returncode != 0:
        return None, "rc=%r err=%r" % (proc.returncode, tail(proc.stderr))
    try:
        return json.loads(proc.stdout), ""
    except ValueError:
        return None, "parse_audit printed no JSON: %r" % tail(proc.stdout)


def case_f2_missing_item_with_two_spans_requires_first_only():
    """Red on the old code: a MISSING item with two backticked spans requires only its first token. The audit brief asks
    for exactly one backticked token per item, so a second span is no required token. The old parse_audit takes both."""
    c = Case("f2-two-spans")
    try:
        lists, why = parse_audit_of(c, "MISSING\n- `#412` blocks on `fb-1130-2`\n")
        if not step("parse_audit reads a MISSING list from the reply",
                    why or ("" if lists and "MISSING" in lists else "no MISSING list in %r" % (lists,))):
            return
        step("a MISSING item with two spans requires only its first token",
             "" if lists["MISSING"] == ["#412"] else "required tokens %r, want ['#412']" % (lists["MISSING"],))
    finally:
        c.cleanup()


def case_f2_missing_items_each_require_their_own_token():
    """Green control: two MISSING items, each with one backticked token, require one token each, in order."""
    c = Case("f2-two-items")
    try:
        lists, why = parse_audit_of(c, "MISSING\n- `#412`\n- `fb-1130-2`\n")
        if not step("parse_audit reads a MISSING list from the reply",
                    why or ("" if lists and "MISSING" in lists else "no MISSING list in %r" % (lists,))):
            return
        step("two MISSING items each require their own token",
             "" if lists["MISSING"] == ["#412", "fb-1130-2"] else "required tokens %r, want ['#412', 'fb-1130-2']"
             % (lists["MISSING"],))
    finally:
        c.cleanup()


def guard_module():
    """hooks/guard.py imported in this process, or None when the import fails. The guard imports reread_check."""
    try:
        spec = importlib.util.spec_from_file_location("guard_under_test", GUARD)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    except Exception:
        return None


def case_remedy_cite_twins_match():
    """The guard's refusal (guard.COMPACTION_AUDIT_REASON) spells its cite as a literal, since the refusal-cite scan
    reads literals only. reread_check.AUDIT_CITE is its twin. Pinned equal: the refusal ends with the twin, and the
    Stop text audit_reason builds ends with it exactly once. A change to one that misses the other goes red."""
    rc = read_check_module()
    if not step("reread_check.py imports in this process", "" if rc is not None else "the import raised"):
        return
    guard = guard_module()
    if not step("guard.py imports in this process", "" if guard is not None else "the import raised"):
        return
    cite = rc.AUDIT_CITE
    refusal = guard.COMPACTION_AUDIT_REASON
    step("the guard's refusal ends with reread_check.AUDIT_CITE",
         "" if refusal.endswith(cite) else "the refusal ends %r, the twin is %r" % (refusal[-60:], cite))
    stop = rc.audit_reason("/handoff.md")
    step("the Stop text ends with reread_check.AUDIT_CITE",
         "" if stop.endswith(cite) else "the Stop text ends %r, the twin is %r" % (stop[-60:], cite))
    step("the Stop text holds reread_check.AUDIT_CITE exactly once",
         "" if stop.count(cite) == 1 else "the cite appears %d times in the Stop text" % stop.count(cite))


# --------------------------------------------------------------------------- part 5
# Owed state is per session: PostCompact writes <session_id>.reread and <session_id>.audit under state/handoff/.
# An agent shares its parent's session_id and carries agent_id, so an agent's compaction must not owe its
# parent anything. Each case builds its own config dir (Case) and reads the guard's answer on the calls it names.

OTHER_SID = "5b1d7e90-0000-4000-8000-0000000c0b11"   # session B, a second session in the same folder; SID is session A
OWED_RULES = (HANDOFF_RULE, AUDIT_RULE)


def owed_flags(c, sid):
    """The owed-state flag files that exist for one session, by name."""
    return [name for name in ("%s.reread" % sid, "%s.audit" % sid) if os.path.isfile(c.state(name))]


def owed_refusal(got):
    """The owed-state rule that refused a call, or '' when neither of them refused it."""
    decision, reason = got
    if decision != "deny":
        return ""
    return next((rule for rule in OWED_RULES if reason.startswith(rule + ":")), "")


def no_owed_flag(c, sid):
    """'' when the session has no owed flag, else the flag names that are set."""
    flags = owed_flags(c, sid)
    return "" if not flags else "session %s has owed flags: %s" % (sid, ", ".join(flags))


def owes_read_and_audit(c, sid, other, who, other_who):
    """Session `sid` (named `who` in messages) compacts. Its next Bash call is refused by handoff-unread, and after
    its Read of the handoff by compaction-audit. Session `other` (`other_who`) did not compact, so its Bash call is
    allowed."""
    c.seed_handoff(sid)
    post = c.post_compact(sid)
    if not step("PostCompact for %s exits 0" % who, exit_why(post)):
        return
    step("%s's compaction sets its own owed flags" % who,
         "" if len(owed_flags(c, sid)) == 2 else "owed flags for %s: %s" % (who, owed_flags(c, sid)))
    step("%s's Bash call is allowed: %s's compaction does not reach it" % (other_who, who),
         allowed_why(guard_call(c, other, "Bash", BASH)))
    step("%s's Bash call is refused by handoff-unread before it reads its handoff" % who,
         refused_by(guard_call(c, sid, "Bash", BASH), HANDOFF_RULE))
    rd = c.read(sid, c.handoff(sid))
    if not step("the Read of %s's handoff exits 0" % who, exit_why(rd)):
        return
    step("%s's Bash call is refused by compaction-audit after its Read" % who,
         refused_by(guard_call(c, sid, "Bash", BASH), AUDIT_RULE))


def case_other_session_compaction_owes_nothing():
    """Session B compacts in the same project folder and session A does not. B's PostCompact sets B's own flags
    (the scope, so the case cannot pass by doing nothing). A has no owed flag, and A's Bash call is allowed."""
    c = Case("other-sid")
    try:
        c.seed_handoff(SID)
        c.seed_handoff(OTHER_SID)
        post = c.post_compact(OTHER_SID)
        if not step("session B's PostCompact exits 0", exit_why(post)):
            return
        step("session B's own Bash call is refused by handoff-unread, so its compaction took hold",
             refused_by(guard_call(c, OTHER_SID, "Bash", BASH), HANDOFF_RULE))
        step("session A has no owed flag after session B compacted", no_owed_flag(c, SID))
        step("session A's Bash call is allowed after session B compacted",
             allowed_why(guard_call(c, SID, "Bash", BASH)))
    finally:
        c.cleanup()


def case_compacting_session_still_owes_read_and_audit():
    """Session B's own compaction still makes B owe its read and its audit, and session A stays free. Keying the
    flags by session must not weaken the session that compacted."""
    c = Case("own-b")
    try:
        owes_read_and_audit(c, OTHER_SID, SID, "session B", "session A")
    finally:
        c.cleanup()


def case_own_compaction_owes_read_and_audit():
    """Session A's own compaction makes A owe its read and its audit, and session B stays free."""
    c = Case("own-a")
    try:
        owes_read_and_audit(c, SID, OTHER_SID, "session A", "session B")
    finally:
        c.cleanup()


def case_stop_checkpoint_owes_nothing():
    """The Stop-hook checkpoint at a large context (about 358k tokens, decision precompact-handoff) sets no owed flag,
    so session A's Bash call is allowed."""
    c = Case("checkpoint")
    try:
        c.seed_handoff(SID)
        nudge = c.nudge(SID, size=358000)
        if not step("the Stop-hook checkpoint exits 0", exit_why(nudge)):
            return
        step("the Stop-hook checkpoint sets no owed flag for session A", no_owed_flag(c, SID))
        step("session A's Bash call is allowed after the Stop-hook checkpoint",
             allowed_why(guard_call(c, SID, "Bash", BASH)))
    finally:
        c.cleanup()


def case_main_transcript_compaction_owes_flags():
    """Control for the agent cases: a PostCompact whose transcript_path is the main session's own transcript
    sets both owed flags, and session A's Bash call is refused by handoff-unread."""
    c = Case("main-transcript")
    try:
        c.seed_handoff(SID)
        tp = os.path.join(c.cfg, "projects", "proj", "%s.jsonl" % SID)
        write_transcript(tp, [transcript_line("user", [{"type": "text", "text": "hello"}])])
        post = c.run(READ_CHECK, "--post-compact", {
            "session_id": SID, "hook_event_name": "PostCompact", "trigger": "auto",
            "cwd": c.proj, "transcript_path": tp})
        if not step("PostCompact with the main transcript exits 0", exit_why(post)):
            return
        step("a PostCompact with the main transcript sets both owed flags",
             "" if len(owed_flags(c, SID)) == 2 else "owed flags for A: %s" % owed_flags(c, SID))
        step("session A's Bash call is refused by handoff-unread after its own compaction",
             refused_by(guard_call(c, SID, "Bash", BASH), HANDOFF_RULE))
    finally:
        c.cleanup()


def case_agent_handoff_write_keeps_owed_read():
    """Session A owes its read after its own compaction. An agent of A (agent_id set) writes A's handoff file.
    The write is not refused by an owed-state rule and leaves A's owed flags as they were, so A's Bash call is
    still refused by handoff-unread."""
    c = Case("agent-write")
    try:
        c.seed_handoff(SID)
        post = c.post_compact(SID)
        if not step("PostCompact for session A exits 0", exit_why(post)):
            return
        before = owed_flags(c, SID)
        if not step("session A owes its read before the agent writes",
                    "" if "%s.reread" % SID in before else "no reread flag before the write"):
            return
        write = guard_call(c, SID, "Write",
                           {"file_path": c.handoff(SID), "content": "HANDOFF rewritten by an agent\n"},
                           agent_id=AGENT_ID)
        step("the agent's Write is not refused by an owed-state rule",
             "" if not owed_refusal(write) else "the agent's Write was refused by %s" % owed_refusal(write))
        put(c.handoff(SID), "HANDOFF rewritten by an agent\n")
        step("the agent's write leaves session A's owed flags as they were",
             "" if owed_flags(c, SID) == before else "owed flags changed: %s -> %s" % (before, owed_flags(c, SID)))
        step("session A's Bash call is still refused by handoff-unread after the agent's write",
             refused_by(guard_call(c, SID, "Bash", BASH), HANDOFF_RULE))
    finally:
        c.cleanup()


def case_agent_compaction_owes_nothing():
    """An agent of session A compacts. Its PostCompact carries A's session id and agent_id, and A's main context
    did not compact. The PostCompact must set no owed flag for A, so A's Bash call is allowed."""
    c = Case("agent-compact")
    try:
        c.seed_handoff(SID)
        post = c.run(READ_CHECK, "--post-compact", {
            "session_id": SID, "hook_event_name": "PostCompact", "trigger": "auto",
            "cwd": c.proj, "agent_id": AGENT_ID})
        if not step("the agent's PostCompact exits 0", exit_why(post)):
            return
        step("an agent's compaction (agent_id set) sets no owed flag for its main session",
             no_owed_flag(c, SID))
        step("session A's Bash call is allowed after an agent's compaction",
             allowed_why(guard_call(c, SID, "Bash", BASH)))
    finally:
        c.cleanup()


def case_agent_transcript_compaction_owes_nothing():
    """The same agent compaction with no agent_id on the payload. Its transcript_path is the agent's own file
    under the session's `subagents` folder, so the PostCompact sets no owed flag for the main session."""
    c = Case("agent-transcript")
    try:
        c.seed_handoff(SID)
        tp = os.path.join(c.cfg, "projects", "proj", SID, "subagents", "agent-%s.jsonl" % AGENT_ID)
        write_transcript(tp, [transcript_line("user", [{"type": "text", "text": "hello"}])])
        post = c.run(READ_CHECK, "--post-compact", {
            "session_id": SID, "hook_event_name": "PostCompact", "trigger": "auto",
            "cwd": c.proj, "transcript_path": tp})
        if not step("the agent transcript's PostCompact exits 0", exit_why(post)):
            return
        step("an agent's compaction (its transcript under subagents/) sets no owed flag for the main session",
             no_owed_flag(c, SID))
        step("session A's Bash call is allowed after an agent's compaction seen by transcript",
             allowed_why(guard_call(c, SID, "Bash", BASH)))
    finally:
        c.cleanup()


def case_unkeyed_legacy_flag_owes_nothing():
    """A flag left on disk in the old shared form, with no session id in its name, is never read as an owed state.
    Neither session's Bash call is refused. No file of that form exists on this machine, so none needs migrating."""
    c = Case("legacy")
    try:
        c.seed_handoff(SID)
        c.seed_handoff(OTHER_SID)
        for name in ("reread", "audit"):
            put(c.state(name), "1")
        step("session A's Bash call is allowed with an unkeyed legacy flag on disk",
             allowed_why(guard_call(c, SID, "Bash", BASH)))
        step("session B's Bash call is allowed with an unkeyed legacy flag on disk",
             allowed_why(guard_call(c, OTHER_SID, "Bash", BASH)))
    finally:
        c.cleanup()


# --------------------------------------------------------------------------- part 6
# A Read clears the reread flag only when the Reads so far cover the whole handoff (decision
# precompact-handoff, item 9). Each case puts the handoff on disk, sets the flag with PostCompact, then Reads.

LINES50 = "".join("line %02d\n" % i for i in range(1, 51))   # 50 lines of 8 bytes each


def flag_set(c, sid):
    return os.path.isfile(c.state("%s.reread" % sid))


def read_range(c, sid, path, offset=None, limit=None):
    """One PreToolUse Read of `path`. offset and limit are sent only when given, as Claude Code sends them."""
    tool_input = {"file_path": path}
    if offset is not None:
        tool_input["offset"] = offset
    if limit is not None:
        tool_input["limit"] = limit
    return c.run(READ_CHECK, "--pre-read", {
        "session_id": sid, "hook_event_name": "PreToolUse", "tool_name": "Read",
        "tool_input": tool_input, "cwd": c.proj})


def compact_with(c, sid, text):
    """The handoff on disk holds `text` byte for byte, and PostCompact sets the flag. Returns the PostCompact run."""
    put_bytes(c.handoff(sid), text.encode("utf-8"))
    return c.post_compact(sid)


def case_partial_read_keeps_flag():
    """A Read of lines 1-10 of a 50-line handoff keeps the flag set. The next Bash call is refused by
    handoff-unread, and the refusal names the unread lines 11-50."""
    c = Case("partial-read")
    try:
        if not step("PostCompact exits 0", exit_why(compact_with(c, SID, LINES50))):
            return
        rd = read_range(c, SID, c.handoff(SID), offset=1, limit=10)
        if not step("the Read of lines 1-10 exits 0", exit_why(rd)):
            return
        step("a Read of lines 1-10 keeps the reread flag set",
             "" if flag_set(c, SID) else "the Read of lines 1-10 cleared the reread flag")
        got = guard_call(c, SID, "Bash", BASH)
        if step("the Bash call is refused by handoff-unread after the partial Read",
                refused_by(got, HANDOFF_RULE)):
            step("the refusal names the unread lines 11-50",
                 "" if "11-50" in got[1] else "the refusal does not name 11-50: %r" % got[1][:120])
    finally:
        c.cleanup()


def case_pages_clear_flag_when_covered():
    """Lines 1-25, then lines 26-50, of a 50-line handoff. The flag stays set after the first page and is
    cleared by the second."""
    c = Case("pages")
    try:
        if not step("PostCompact exits 0", exit_why(compact_with(c, SID, LINES50))):
            return
        first = read_range(c, SID, c.handoff(SID), offset=1, limit=25)
        if not step("the Read of lines 1-25 exits 0", exit_why(first)):
            return
        step("after lines 1-25 the reread flag is still set",
             "" if flag_set(c, SID) else "the Read of lines 1-25 cleared the reread flag")
        second = read_range(c, SID, c.handoff(SID), offset=26, limit=25)
        if not step("the Read of lines 26-50 exits 0", exit_why(second)):
            return
        step("after lines 26-50 the reread flag is cleared",
             "" if not flag_set(c, SID) else "the reread flag is still set after lines 26-50")
    finally:
        c.cleanup()


def case_out_of_order_pages_clear_flag():
    """Lines 26-50, then lines 1-25. The flag stays set after the first page and is cleared by the second."""
    c = Case("out-of-order")
    try:
        if not step("PostCompact exits 0", exit_why(compact_with(c, SID, LINES50))):
            return
        first = read_range(c, SID, c.handoff(SID), offset=26, limit=25)
        if not step("the Read of lines 26-50 exits 0", exit_why(first)):
            return
        step("after lines 26-50 the reread flag is still set",
             "" if flag_set(c, SID) else "the Read of lines 26-50 cleared the reread flag")
        second = read_range(c, SID, c.handoff(SID), offset=1, limit=25)
        if not step("the Read of lines 1-25 exits 0", exit_why(second)):
            return
        step("after lines 1-25 the reread flag is cleared",
             "" if not flag_set(c, SID) else "the reread flag is still set after both pages")
    finally:
        c.cleanup()


def case_overlapping_pages_clear_flag():
    """Lines 1-30, then lines 20-50. The two overlap and together cover the handoff, so the flag is cleared by
    the second Read. The first Read alone leaves it set."""
    c = Case("overlap")
    try:
        if not step("PostCompact exits 0", exit_why(compact_with(c, SID, LINES50))):
            return
        first = read_range(c, SID, c.handoff(SID), offset=1, limit=30)
        if not step("the Read of lines 1-30 exits 0", exit_why(first)):
            return
        step("after lines 1-30 the reread flag is still set",
             "" if flag_set(c, SID) else "the Read of lines 1-30 cleared the reread flag")
        second = read_range(c, SID, c.handoff(SID), offset=20, limit=31)
        if not step("the Read of lines 20-50 exits 0", exit_why(second)):
            return
        step("after lines 20-50 the reread flag is cleared",
             "" if not flag_set(c, SID) else "the reread flag is still set after the overlapping Read")
    finally:
        c.cleanup()


def case_plain_read_of_small_handoff_clears_flag():
    """A plain Read (no offset, no limit) of a handoff under the size limit clears the flag. Green on the
    old code: a regression pin for the one Read that clears it whole."""
    c = Case("plain-read")
    try:
        if not step("PostCompact exits 0", exit_why(compact_with(c, SID, LINES50))):
            return
        rd = read_range(c, SID, c.handoff(SID))
        if not step("the plain Read exits 0", exit_why(rd)):
            return
        step("a plain Read of the handoff clears the reread flag",
             "" if not flag_set(c, SID) else "the plain Read did not clear the reread flag")
    finally:
        c.cleanup()


def case_limit5_read_keeps_flag():
    """A Read with limit 5 of a 50-line handoff keeps the flag set. A real session made this Read and the
    flag cleared, so the rule was too loose."""
    c = Case("limit5")
    try:
        if not step("PostCompact exits 0", exit_why(compact_with(c, SID, LINES50))):
            return
        rd = read_range(c, SID, c.handoff(SID), limit=5)
        if not step("the Read with limit 5 exits 0", exit_why(rd)):
            return
        step("a Read with limit 5 keeps the reread flag set",
             "" if flag_set(c, SID) else "the Read with limit 5 cleared the reread flag")
    finally:
        c.cleanup()


def case_offset_zero_read_counts_as_line_one():
    """A Read with offset 0 and limit 25 counts lines 1-25, the same as offset 1 and limit 25: the next Bash call is
    refused naming lines 26-50, and a Read of lines 26-50 clears the flag. case_pages_clear_flag_when_covered is the
    green control, the same pages asked for with offset 1 and 26."""
    c = Case("offset-zero")
    try:
        if not step("PostCompact exits 0", exit_why(compact_with(c, SID, LINES50))):
            return
        first = read_range(c, SID, c.handoff(SID), offset=0, limit=25)
        if not step("the Read with offset 0 and limit 25 exits 0", exit_why(first)):
            return
        step("after offset 0 and limit 25 the reread flag is still set",
             "" if flag_set(c, SID) else "the Read with offset 0 and limit 25 cleared the reread flag")
        got = guard_call(c, SID, "Bash", BASH)
        if step("the Bash call is refused by handoff-unread after the offset 0 Read",
                refused_by(got, HANDOFF_RULE)):
            step("the refusal names the unread lines 26-50, so offset 0 counted lines 1-25",
                 "" if "26-50" in got[1] else "the refusal does not name 26-50: %r" % got[1][:120])
        second = read_range(c, SID, c.handoff(SID), offset=26, limit=25)
        if not step("the Read of lines 26-50 exits 0", exit_why(second)):
            return
        step("after lines 26-50 the reread flag is cleared",
             "" if not flag_set(c, SID) else "the reread flag is still set after lines 26-50")
    finally:
        c.cleanup()


# --------------------------------------------------------------------------- part 7
# The size limit on a session handoff (decision precompact-handoff). A token is ceil(UTF-8 bytes / 3.5), and
# HANDOFF_MAX_TOKENS is 10000 in hooks/reread_check.py: 35000 bytes is the most that passes (10000 tokens),
# and 35001 bytes is 10001 tokens. Every handoff a case writes has the six required sections, so the
# handoff-sections rule never refuses it first.

SIZE_RULE = "handoff-too-big"
SIZE_LIMIT = 10000
BASE_SECTIONS = ("# Handoff\n\n## Goal\nFix the handoff.\n\n## Working premises\nNone yet.\n\n"
                 "## Where things stand\nThe reread check is in review.\n\n## Work in flight\nNothing.\n\n"
                 "## Next steps\n- Go on.\n\n## Files and commands\nhooks/reread_check.py\n")
FILLER_LINE = "Filler: \n"   # 9 bytes: the filler's label and its newline
CUT_LINE = "Cut: " + "k" * 500 + "\n"   # 506 bytes, one line of the handoff that a case shrinks or grows


def token_estimate(n):
    """ceil(n / 3.5) for a byte count n, in whole numbers."""
    return (2 * n + 6) // 7


def handoff_text(total, middle=""):
    """A handoff of exactly `total` UTF-8 bytes: the six sections, then `middle`, then a filler line of w's."""
    head = BASE_SECTIONS + middle
    pad = total - len(head.encode("utf-8")) - len(FILLER_LINE)
    if pad < 0:
        raise ValueError("handoff_text: %d bytes is too small for the sections" % total)
    return head + "Filler: " + "w" * pad + "\n"


def handoff_multibyte(min_bytes):
    """A handoff of at least `min_bytes` UTF-8 bytes and fewer characters: its filler is e-acute, two bytes each."""
    head = BASE_SECTIONS
    pairs = (min_bytes - len(head.encode("utf-8")) - len(FILLER_LINE) + 1) // 2
    return head + "Filler: " + "é" * pairs + "\n"


def write_handoff(c, text, sid=SID, agent_id=None, call=guard_call):
    return call(c, sid, "Write", {"file_path": c.handoff(sid), "content": text}, agent_id=agent_id)


def edit_handoff(c, old, new, replace_all=False, sid=SID, agent_id=None, call=guard_call):
    return call(c, sid, "Edit", {"file_path": c.handoff(sid), "old_string": old, "new_string": new,
                                 "replace_all": replace_all}, agent_id=agent_id)


def multi_edit_handoff(c, edits, sid=SID, agent_id=None, call=guard_call):
    return call(c, sid, "MultiEdit", {"file_path": c.handoff(sid), "edits": edits}, agent_id=agent_id)


def size_refusal(got, tokens):
    """'' when the guard refused the call under handoff-too-big and its reason gives the estimate, the limit
    and the remedy words (history, review rounds, CI). Else the first thing that is missing."""
    why = refused_by(got, SIZE_RULE)
    if why:
        return why
    reason = got[1]
    missing = [w for w in (str(tokens), str(SIZE_LIMIT), "history", "review rounds") if w not in reason.lower()]
    if not re.search(r"\bCI\b", reason):
        missing.append("CI")
    return "" if not missing else "the refusal lacks %s: %r" % (", ".join(missing), reason[:160])


def read_check_module():
    """hooks/reread_check.py imported in this process, or None when the import fails."""
    try:
        spec = importlib.util.spec_from_file_location("reread_check_under_test", READ_CHECK)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    except Exception:
        return None


def case_size_limit_constant_is_10000_tokens():
    """hooks/reread_check.py holds HANDOFF_MAX_TOKENS = 10000."""
    mod = read_check_module()
    value = getattr(mod, "HANDOFF_MAX_TOKENS", None) if mod is not None else None
    check("reread_check: HANDOFF_MAX_TOKENS is 10000", value == SIZE_LIMIT,
          "HANDOFF_MAX_TOKENS is %r" % (value,))


def case_write_over_limit_is_refused():
    """A main-session Write of 35001 bytes (10001 tokens) to the handoff is refused by handoff-too-big. The reason
    gives the estimate, the limit and the remedy words."""
    c = Case("too-big-write")
    try:
        step("a Write of 35001 bytes (10001 tokens) to the handoff is refused by handoff-too-big",
             size_refusal(write_handoff(c, handoff_text(35001)), token_estimate(35001)))
    finally:
        c.cleanup()


def case_write_at_limit_passes():
    """A main-session Write of exactly 35000 bytes (10000 tokens) passes. Green on the old code: the boundary pin
    that the refusal above must not move."""
    c = Case("at-limit")
    try:
        step("a Write of exactly 35000 bytes (10000 tokens) to the handoff passes",
             allowed_why(write_handoff(c, handoff_text(35000))))
    finally:
        c.cleanup()


def case_write_counts_utf8_bytes_not_characters():
    """A Write with fewer characters than the limit and more UTF-8 bytes is refused: the estimate counts bytes."""
    c = Case("utf8-bytes")
    try:
        text = handoff_multibyte(35001)
        size = len(text.encode("utf-8"))
        chars = len(text)
        if not step("the fixture is over the limit in bytes and under it in characters",
                    "" if size > 35000 and chars < 35000 else "bytes %d, characters %d" % (size, chars)):
            return
        step("a Write over the limit in UTF-8 bytes is refused, though its characters are under it",
             size_refusal(write_handoff(c, text), token_estimate(size)))
    finally:
        c.cleanup()


def case_write_over_limit_to_other_path_passes():
    """A Write of 40000 bytes to a file that is not the session handoff passes."""
    c = Case("other-path")
    try:
        other = os.path.join(c.proj, "notes.md")
        step("a Write of 40000 bytes to another file passes",
             allowed_why(guard_call(c, SID, "Write", {"file_path": other, "content": "w" * 40000})))
    finally:
        c.cleanup()


def case_agent_write_over_limit_is_refused():
    """An agent's Write of 35001 bytes to the session's handoff is refused by handoff-too-big, as a main-session
    Write is."""
    c = Case("agent-too-big")
    try:
        step("an agent's Write of 35001 bytes to the handoff is refused by handoff-too-big",
             size_refusal(write_handoff(c, handoff_text(35001), agent_id=AGENT_ID), token_estimate(35001)))
    finally:
        c.cleanup()


def case_edit_over_limit_is_refused():
    """An Edit whose result is 36001 bytes (10286 tokens) is refused. The file on disk is 30000 bytes, under the
    limit, so the Edit is what takes it over. An Edit to 31000 bytes passes."""
    c = Case("edit-grow")
    try:
        before = handoff_text(30000)
        put_bytes(c.handoff(SID), before.encode("utf-8"))
        big = "- Go on. " + "z" * 6000
        after = before.replace("- Go on.", big, 1)
        step("an Edit to 36001 bytes (over the limit) is refused by handoff-too-big",
             size_refusal(edit_handoff(c, "- Go on.", big), token_estimate(len(after.encode("utf-8")))))
        small = "- Go on. " + "z" * 1000
        step("an Edit to 31000 bytes (under the limit) passes",
             allowed_why(edit_handoff(c, "- Go on.", small)))
    finally:
        c.cleanup()


def case_edit_replace_all_counts_every_occurrence():
    """Three occurrences of `Mark ZZ` in a 30000-byte handoff. With replace_all false the Edit replaces the first
    one, which is under the limit, and passes. With replace_all true it replaces all three, which is over the
    limit, and is refused."""
    c = Case("replace-all")
    try:
        before = handoff_text(30000, "Mark ZZ one\nMark ZZ two\nMark ZZ three\n")
        put_bytes(c.handoff(SID), before.encode("utf-8"))
        new = "Mark " + "y" * 2000
        first_only = before.replace("Mark ZZ", new, 1)
        every = before.replace("Mark ZZ", new)
        step("the fixture: one replacement is under the limit and all three are over it",
             "" if (token_estimate(len(first_only.encode("utf-8"))) <= SIZE_LIMIT
                   and token_estimate(len(every.encode("utf-8"))) > SIZE_LIMIT)
             else "one replacement %d bytes, all %d bytes" % (len(first_only.encode("utf-8")),
                                                            len(every.encode("utf-8"))))
        step("an Edit with replace_all false (one replacement, under the limit) passes",
             allowed_why(edit_handoff(c, "Mark ZZ", new, replace_all=False)))
        step("an Edit with replace_all true (three replacements, over the limit) is refused by handoff-too-big",
             size_refusal(edit_handoff(c, "Mark ZZ", new, replace_all=True),
                          token_estimate(len(every.encode("utf-8")))))
    finally:
        c.cleanup()


def case_over_limit_file_write_shrink_passes_grow_refused():
    """The handoff on disk is 36000 bytes (10286 tokens), over the limit. A Write that makes it smaller passes
    even though the result is still over the limit. A Write of the same size, or larger, is refused."""
    c = Case("shrink-write")
    try:
        before = handoff_text(36000, CUT_LINE)
        put_bytes(c.handoff(SID), before.encode("utf-8"))
        step("the handoff on disk is over the limit before the Write",
             "" if token_estimate(len(before.encode("utf-8"))) > SIZE_LIMIT else "the fixture is under the limit")
        smaller = handoff_text(35500)
        step("a Write of 35500 bytes (still over the limit, smaller than the file) passes",
             allowed_why(write_handoff(c, smaller)))
        step("a Write of 36000 bytes (the same size as the file) is refused by handoff-too-big",
             size_refusal(write_handoff(c, handoff_text(36000)), token_estimate(36000)))
        step("a Write of 36500 bytes (larger than the file) is refused by handoff-too-big",
             size_refusal(write_handoff(c, handoff_text(36500)), token_estimate(36500)))
    finally:
        c.cleanup()


def case_over_limit_file_edit_shrink_passes_grow_refused():
    """The handoff on disk is 36000 bytes, over the limit. An Edit that cuts 506 bytes passes: the result is still
    over the limit but smaller. An Edit that keeps the size, or grows it, is refused."""
    c = Case("shrink-edit")
    try:
        before = handoff_text(36000, CUT_LINE)
        put_bytes(c.handoff(SID), before.encode("utf-8"))
        step("an Edit that removes the cut line (35494 bytes, smaller, still over the limit) passes",
             allowed_why(edit_handoff(c, CUT_LINE, "")))
        same = "Cut: " + "j" * 500 + "\n"
        same_after = before.replace(CUT_LINE, same, 1)
        step("an Edit that keeps the file the same size is refused by handoff-too-big",
             size_refusal(edit_handoff(c, CUT_LINE, same), token_estimate(len(same_after.encode("utf-8")))))
        grow = "Cut: " + "k" * 600 + "\n"
        grow_after = before.replace(CUT_LINE, grow, 1)
        step("an Edit that grows the file is refused by handoff-too-big",
             size_refusal(edit_handoff(c, CUT_LINE, grow), token_estimate(len(grow_after.encode("utf-8")))))
    finally:
        c.cleanup()


# --------------------------------------------------------------------------- part 8
# A Read clears the reread flag only when its range counts: at most READ_CAP_TOKENS = 25000 tokens and at most
# 2000 lines (the Read default when no limit is given). The hook cannot see what a Read returned, so a range over
# the cap counts nothing. An agent's write of the handoff sets the read flag inside the post-compaction window (the audit
# or rewrite flag on disk), and owes nothing outside it (decision precompact-handoff, rule 3). A text change while a read
# is owed drops the lines read.

READ_CAP_TOKENS = 25000


def long_lines(count, width):
    """`count` lines of exactly `width` bytes each, newline included."""
    out = []
    for i in range(1, count + 1):
        head = "line %03d " % i
        out.append(head + "x" * (width - len(head) - 1) + "\n")
    return "".join(out)


ONE_HUNDRED_LONG = long_lines(100, 900)   # 90000 bytes, 25715 tokens: over READ_CAP_TOKENS in one range
SHORT_2500 = "".join("l%04d\n" % i for i in range(1, 2501))   # 2500 lines of 6 bytes: 15000 bytes, 4286 tokens


def case_plain_read_over_cap_keeps_flag():
    """A plain Read (no offset, no limit) of a 100-line handoff of 90000 bytes (25715 tokens) keeps the flag set:
    its one range is over READ_CAP_TOKENS, so it counts nothing."""
    c = Case("read-over-cap")
    try:
        if not step("PostCompact exits 0", exit_why(compact_with(c, SID, ONE_HUNDRED_LONG))):
            return
        rd = read_range(c, SID, c.handoff(SID))
        if not step("the plain Read exits 0", exit_why(rd)):
            return
        step("a plain Read of a 25715-token handoff keeps the reread flag set",
             "" if flag_set(c, SID) else "the plain Read cleared the reread flag")
    finally:
        c.cleanup()


def case_range_over_cap_counts_nothing():
    """Lines 1-100 of the same 90000-byte handoff, asked for with limit 100: the range is over the cap, so the flag
    stays set."""
    c = Case("range-over-cap")
    try:
        if not step("PostCompact exits 0", exit_why(compact_with(c, SID, ONE_HUNDRED_LONG))):
            return
        rd = read_range(c, SID, c.handoff(SID), offset=1, limit=100)
        if not step("the Read of lines 1-100 exits 0", exit_why(rd)):
            return
        step("a Read of lines 1-100 (25715 tokens) keeps the reread flag set",
             "" if flag_set(c, SID) else "the Read of lines 1-100 cleared the reread flag")
    finally:
        c.cleanup()


def case_pages_under_cap_clear_flag():
    """Lines 1-50, then lines 51-100, of the 90000-byte handoff. Each page is 12858 tokens, under the cap, and
    together they cover the handoff: the flag is cleared by the second page."""
    c = Case("pages-under-cap")
    try:
        if not step("PostCompact exits 0", exit_why(compact_with(c, SID, ONE_HUNDRED_LONG))):
            return
        first = read_range(c, SID, c.handoff(SID), offset=1, limit=50)
        if not step("the Read of lines 1-50 exits 0", exit_why(first)):
            return
        step("after lines 1-50 the reread flag is still set",
             "" if flag_set(c, SID) else "the Read of lines 1-50 cleared the reread flag")
        second = read_range(c, SID, c.handoff(SID), offset=51, limit=50)
        if not step("the Read of lines 51-100 exits 0", exit_why(second)):
            return
        step("after lines 51-100 the reread flag is cleared",
             "" if not flag_set(c, SID) else "the reread flag is still set after lines 51-100")
    finally:
        c.cleanup()


def case_plain_read_past_2000_lines_keeps_flag():
    """A plain Read of a 2500-line handoff covers only lines 1-2000, the Read default. The flag stays set."""
    c = Case("plain-2000")
    try:
        if not step("PostCompact exits 0", exit_why(compact_with(c, SID, SHORT_2500))):
            return
        rd = read_range(c, SID, c.handoff(SID))
        if not step("the plain Read exits 0", exit_why(rd)):
            return
        step("a plain Read of a 2500-line handoff keeps the reread flag set",
             "" if flag_set(c, SID) else "the plain Read cleared the reread flag")
    finally:
        c.cleanup()


def case_range_over_2000_lines_counts_nothing():
    """Lines 1-2500 of a 2500-line handoff, asked for with limit 2500: over 2000 lines, so the range counts nothing
    and the flag stays set."""
    c = Case("range-over-2000")
    try:
        if not step("PostCompact exits 0", exit_why(compact_with(c, SID, SHORT_2500))):
            return
        rd = read_range(c, SID, c.handoff(SID), offset=1, limit=2500)
        if not step("the Read of lines 1-2500 exits 0", exit_why(rd)):
            return
        step("a Read of lines 1-2500 keeps the reread flag set",
             "" if flag_set(c, SID) else "the Read of lines 1-2500 cleared the reread flag")
    finally:
        c.cleanup()


def case_agent_write_sets_read_flag():
    """Inside the post-compaction window (the audit flag on disk), an agent's Write of the session's handoff sets the
    reread flag. The main session's next Bash call is refused by handoff-unread, and the refusal says an agent rewrote
    the handoff. The agent's write leaves the audit flag as it was."""
    c = Case("agent-write-flag")
    try:
        seed_window_flag(audit_flag(c, SID))
        put_bytes(c.handoff(SID), handoff_text(600).encode("utf-8"))
        step("no reread flag before the agent writes",
             "" if not flag_set(c, SID) else "the reread flag is set before any agent write")
        rewritten = handoff_text(700)
        if not step("the agent's Write is allowed", allowed_why(write_handoff(c, rewritten, agent_id=AGENT_ID))):
            return
        put_bytes(c.handoff(SID), rewritten.encode("utf-8"))
        got = guard_call(c, SID, "Bash", BASH)
        if not step("the main session's Bash call is refused by handoff-unread after the agent's write",
                    refused_by(got, HANDOFF_RULE)):
            return
        step("the refusal says an agent rewrote the handoff",
             "" if "agent" in got[1].lower() and "rewrote" in got[1].lower()
             else "the refusal does not say an agent rewrote it: %r" % got[1][:120])
        step("the agent's write leaves the audit flag as it was",
             "" if flag_text(audit_flag(c, SID)) == "1"
             else "the audit flag reads %r after the agent's write, want \"1\"" % flag_text(audit_flag(c, SID)))
    finally:
        c.cleanup()


def case_agent_write_outside_window_owes_nothing():
    """Outside the post-compaction window (no audit flag and no rewrite flag on disk), an agent's Write of the handoff
    owes the session nothing: no reread flag is set, and the session's next Bash call is allowed. Only a write inside
    the window owes the read. The Edit and MultiEdit paths share reread_check.agent_rewrite's tool-name test with the
    Write path, so this one Write case covers them (decision precompact-handoff, rule 3)."""
    c = Case("agent-write-outside-window")
    try:
        put_bytes(c.handoff(SID), handoff_text(600).encode("utf-8"))
        if not step("no window flag before the agent writes",
                    "" if not (os.path.isfile(audit_flag(c, SID)) or os.path.isfile(rewrite_flag(c, SID)))
                    else "a window flag is on disk before the agent's write"):
            return
        rewritten = handoff_text(700)
        if not step("the agent's Write is allowed", allowed_why(write_handoff(c, rewritten, agent_id=AGENT_ID))):
            return
        put_bytes(c.handoff(SID), rewritten.encode("utf-8"))
        if not step("the agent's write outside the window owes no read: the reread flag is not set",
                    "" if not flag_set(c, SID)
                    else "the agent's write outside the window set the reread flag"):
            return
        step("the main session's next Bash call is allowed after the agent's write outside the window",
             allowed_why(guard_call(c, SID, "Bash", BASH)))
    finally:
        c.cleanup()


def case_agent_write_in_rewrite_window_sets_read_flag():
    """Inside the post-compaction window with the rewrite flag alone (the audit has passed and the rewrite is owed its
    judgment), an agent's Write of the handoff sets the reread flag: the main session's next Bash call is refused by
    handoff-unread, and the refusal says an agent rewrote the handoff."""
    c = Case("agent-write-rewrite-window")
    try:
        seed_window_flag(rewrite_flag(c, SID))
        put_bytes(c.handoff(SID), handoff_text(600).encode("utf-8"))
        rewritten = handoff_text(700)
        if not step("the agent's Write is allowed", allowed_why(write_handoff(c, rewritten, agent_id=AGENT_ID))):
            return
        put_bytes(c.handoff(SID), rewritten.encode("utf-8"))
        got = guard_call(c, SID, "Bash", BASH)
        if not step("the main session's Bash call is refused by handoff-unread after an agent's write in the rewrite window",
                    refused_by(got, HANDOFF_RULE)):
            return
        step("the refusal says an agent rewrote the handoff",
             "" if "agent" in got[1].lower() and "rewrote" in got[1].lower()
             else "the refusal does not say an agent rewrote it: %r" % got[1][:120])
    finally:
        c.cleanup()


def case_agent_edit_sets_read_flag():
    """Inside the post-compaction window, an agent's Edit of the session's handoff sets the reread flag, as its Write
    does: the main session's next Bash call is refused by handoff-unread, and the refusal says an agent rewrote the
    handoff."""
    c = Case("agent-edit-flag")
    try:
        seed_window_flag(audit_flag(c, SID))
        put_bytes(c.handoff(SID), handoff_text(600).encode("utf-8"))
        step("no reread flag before the agent edits",
             "" if not flag_set(c, SID) else "the reread flag is set before any agent edit")
        old, new = "- Go on.", "- Go on, then check the premises."
        if not step("the agent's Edit is allowed", allowed_why(edit_handoff(c, old, new, agent_id=AGENT_ID))):
            return
        put_bytes(c.handoff(SID), handoff_text(600).replace(old, new, 1).encode("utf-8"))
        got = guard_call(c, SID, "Bash", BASH)
        if not step("the main session's Bash call is refused by handoff-unread after the agent's edit",
                    refused_by(got, HANDOFF_RULE)):
            return
        step("the refusal says an agent rewrote the handoff",
             "" if "agent" in got[1].lower() and "rewrote" in got[1].lower()
             else "the refusal does not say an agent rewrote it: %r" % got[1][:120])
    finally:
        c.cleanup()


def case_agent_multiedit_sets_read_flag():
    """Inside the post-compaction window, an agent's MultiEdit of the session's handoff sets the reread flag, as its
    Edit does: the main session's next Bash call is refused by handoff-unread, and the refusal says an agent rewrote
    the handoff."""
    c = Case("agent-multiedit-flag")
    try:
        seed_window_flag(audit_flag(c, SID))
        put_bytes(c.handoff(SID), handoff_text(600).encode("utf-8"))
        step("no reread flag before the agent's MultiEdit",
             "" if not flag_set(c, SID) else "the reread flag is set before any agent MultiEdit")
        old, new = "- Go on.", "- Go on, then check the premises."
        edits = [{"old_string": old, "new_string": new, "replace_all": False}]
        if not step("the agent's MultiEdit is allowed",
                    allowed_why(multi_edit_handoff(c, edits, agent_id=AGENT_ID))):
            return
        put_bytes(c.handoff(SID), handoff_text(600).replace(old, new, 1).encode("utf-8"))
        got = guard_call(c, SID, "Bash", BASH)
        if not step("the main session's Bash call is refused by handoff-unread after the agent's MultiEdit",
                    refused_by(got, HANDOFF_RULE)):
            return
        step("the refusal says an agent rewrote the handoff",
             "" if "agent" in got[1].lower() and "rewrote" in got[1].lower()
             else "the refusal does not say an agent rewrote it: %r" % got[1][:120])
    finally:
        c.cleanup()


def case_main_write_sets_no_flag():
    """The main session's own Write of the handoff sets no reread flag and no audit flag, and its next Bash call is
    allowed. Green on the old code: the control for the agent cases above."""
    c = Case("main-write-flag")
    try:
        rewritten = handoff_text(700)
        if not step("the main session's Write is allowed", allowed_why(write_handoff(c, rewritten))):
            return
        put_bytes(c.handoff(SID), rewritten.encode("utf-8"))
        step("the main session's Write sets no reread flag",
             "" if not flag_set(c, SID) else "the main session's Write set the reread flag")
        step("the main session's Write sets no audit flag",
             "" if not os.path.isfile(audit_flag(c, SID)) else "the main session's Write set the audit flag")
        step("the main session's Bash call is allowed after its own Write",
             allowed_why(guard_call(c, SID, "Bash", BASH)))
    finally:
        c.cleanup()


def case_agent_rewrite_partial_read_keeps_flag_whole_read_clears():
    """Inside the post-compaction window, after an agent's rewrite sets the flag, a partial Read (lines 1-10 of 20)
    keeps it set, and a whole Read (no offset, no limit) clears it. The same range rule as a compaction's flag. The
    audit is still owed, so the next Bash call is refused by compaction-audit, not allowed."""
    c = Case("agent-partial-whole")
    try:
        seed_window_flag(audit_flag(c, SID))
        put_bytes(c.handoff(SID), handoff_text(600).encode("utf-8"))
        rewritten = handoff_text(700)
        if not step("the agent's Write is allowed", allowed_why(write_handoff(c, rewritten, agent_id=AGENT_ID))):
            return
        put_bytes(c.handoff(SID), rewritten.encode("utf-8"))
        if not step("the agent's rewrite sets the reread flag",
                    "" if flag_set(c, SID) else "the agent's rewrite did not set the reread flag"):
            return
        partial = read_range(c, SID, c.handoff(SID), offset=1, limit=10)
        if not step("the partial Read exits 0", exit_why(partial)):
            return
        step("after the partial Read (lines 1-10 of 20) the reread flag is still set",
             "" if flag_set(c, SID) else "the partial Read cleared the reread flag")
        whole = read_range(c, SID, c.handoff(SID))
        if not step("the whole Read exits 0", exit_why(whole)):
            return
        step("after the whole Read the reread flag is cleared",
             "" if not flag_set(c, SID) else "the whole Read did not clear the reread flag")
        step("the main session's Bash call is refused by compaction-audit after the whole Read, the audit still owed",
             refused_by(guard_call(c, SID, "Bash", BASH), AUDIT_RULE))
    finally:
        c.cleanup()


# A read is owed after a compaction. Lines read of one text of the handoff count for none of another: a text change
# drops them (the digest of the text the ranges were read from). The cases below read lines 1-10 of a 20-line handoff,
# change the text at line 4, then read lines 11-20.

TWENTY = handoff_text(600)   # 20 lines: the six sections (19 lines) and one filler line
REWRITE = TWENTY.replace("Fix the handoff.", "Fix the handoff now.", 1)   # line 4 changes: lines 1-10 are unread


def owed_split_read(c, rewrite):
    """A compaction owes the handoff's read. Lines 1-10 of TWENTY are read. Then `rewrite(c)` changes the handoff to
    REWRITE (None for no change), and lines 11-20 are read. True when the compaction, the partial Read, the rewrite and
    the Read of lines 11-20 all hold."""
    if not step("PostCompact exits 0", exit_why(compact_with(c, SID, TWENTY))):
        return False
    if not step("the Read of lines 1-10 exits 0", exit_why(read_range(c, SID, c.handoff(SID), offset=1, limit=10))):
        return False
    if not step("the Read of lines 1-10 keeps the reread flag set",
                "" if flag_set(c, SID) else "the Read of lines 1-10 cleared the reread flag"):
        return False
    if rewrite is not None and not rewrite(c):
        return False
    return step("the Read of lines 11-20 exits 0", exit_why(read_range(c, SID, c.handoff(SID), offset=11, limit=10)))


def agent_rewrite_owed(c):
    """An agent's Write of REWRITE over the handoff, inside the window the owed read opened. True when it is allowed."""
    if not step("the agent's Write of the handoff is allowed",
                allowed_why(write_handoff(c, REWRITE, agent_id=AGENT_ID))):
        return False
    put_bytes(c.handoff(SID), REWRITE.encode("utf-8"))
    return True


def untagged_rewrite_owed(c):
    """REWRITE replaces the handoff's text with no Write, Edit or MultiEdit for the guard to tag, as a write from a
    Bash call would. The text change alone must drop the lines read, whoever made it."""
    put_bytes(c.handoff(SID), REWRITE.encode("utf-8"))
    return True


def rewrite_then_read_rest(c):
    """After owed_split_read with a rewrite: the flag stays set, Bash is refused by handoff-unread, a whole Read clears
    the flag, and the audit is still owed, so Bash is then refused by compaction-audit. True when every step holds."""
    if not step("the Read of lines 11-20 keeps the reread flag set after the rewrite",
                "" if flag_set(c, SID) else "the Read of lines 11-20 cleared the reread flag, though lines 1-10 of "
                "the rewritten handoff were never read"):
        return False
    if not step("the Bash call is refused by handoff-unread after the rewrite and the Read of lines 11-20",
                refused_by(guard_call(c, SID, "Bash", BASH), HANDOFF_RULE)):
        return False
    whole = read_range(c, SID, c.handoff(SID))
    if not step("the whole Read of the rewritten handoff exits 0", exit_why(whole)):
        return False
    if not step("the whole Read of the rewritten handoff clears the reread flag",
                "" if not flag_set(c, SID) else "the whole Read did not clear the reread flag"):
        return False
    return step("the Bash call is then refused by compaction-audit, the audit flag still owed",
                refused_by(guard_call(c, SID, "Bash", BASH), AUDIT_RULE))


def case_rewrite_while_owed_drops_read_ranges():
    """A compaction owes the handoff's read, and lines 1-10 of a 20-line handoff are read. Then the text changes at
    line 4 with no tagged write. Lines 1-10 of the new text were never read, so the Read of lines 11-20 must leave the
    reread flag set. Red where the ranges are not keyed to the text they were read from."""
    c = Case("rewrite-owed")
    try:
        if owed_split_read(c, untagged_rewrite_owed):
            rewrite_then_read_rest(c)
    finally:
        c.cleanup()


def case_agent_rewrite_in_window_drops_read_ranges():
    """The same split read, with the rewrite made by an agent's Write inside the post-compaction window. The Write sets
    the reread flag and the lines read before it count for none of the new text, so the Read of lines 11-20 keeps the
    flag set. Green on the old code too, where the agent's write already drops the ranges: it pins that rule."""
    c = Case("agent-rewrite-owed")
    try:
        seed_window_flag(audit_flag(c, SID))
        if owed_split_read(c, agent_rewrite_owed):
            rewrite_then_read_rest(c)
    finally:
        c.cleanup()


def case_owed_split_read_clears_without_rewrite():
    """The control for the two cases above, with no rewrite: lines 1-10, then lines 11-20 of the same 20-line handoff
    cover every line, so the second Read clears the reread flag. Green on the old code."""
    c = Case("owed-split")
    try:
        if owed_split_read(c, None):
            step("with no rewrite, the Reads of lines 1-10 and 11-20 clear the reread flag",
                 "" if not flag_set(c, SID) else "the reread flag is still set after lines 1-10 and 11-20")
    finally:
        c.cleanup()


# --------------------------------------------------------------------------- part 9
# The cost of the handoff check on an allowed call (decision precompact-handoff, item 9). The reread flag is checked
# first, so a session with no flag never opens its handoff file. The probe is a launcher that logs each open and
# stat of a handoff file in the guard's own process. Its positive twin, a flagged session, must show the probe at
# work, or the no-flag case proves nothing.

COST_LOG_ENV = "WAVE2_COST_LOG"


def probe_preamble(match, watch_stat=True):
    """Source that logs, to the file named by COST_LOG_ENV, each path an open (and, with watch_stat, each
    os.stat) makes where `match` is true. `match` is Python on the name `s`. The one home of the open probe."""
    lines = [
        "import builtins, os",
        "_log = os.environ.get(%r)" % COST_LOG_ENV,
        "_real_open = builtins.open",
        "_real_stat = os.stat",
        "def _note(p):",
        "    if _log and isinstance(p, (str, bytes)):",
        "        s = os.fsdecode(p)",
        "        if %s:" % match,
        "            with _real_open(_log, 'a', encoding='utf-8') as f:",
        "                f.write(s + chr(10))",
        "def _open(p, *a, **k):",
        "    _note(p)",
        "    return _real_open(p, *a, **k)",
        "builtins.open = _open",
    ]
    if watch_stat:
        lines += ["def _stat(p, *a, **k):", "    _note(p)", "    return _real_stat(p, *a, **k)", "os.stat = _stat"]
    return "\n".join(lines + [""])


COST_PREAMBLE = probe_preamble("'handoffs' in s and os.path.basename(s).endswith('.md')")
COST_SRC = COST_PREAMBLE + "\n" + ROOMY_DISK_SRC


def probed_bash(c, sid, log):
    """One Bash call through the guard with the probe on: (decision, reason)."""
    return guard_call(c, sid, "Bash", BASH, extra_env={COST_LOG_ENV: log}, src=COST_SRC)


def handoff_probe_hits(log, sid):
    """The probe log's lines that name this session's handoff file. [] when nothing was logged."""
    if not os.path.isfile(log):
        return []
    with open(log, encoding="utf-8") as f:
        lines = [line.strip() for line in f]
    return [s for s in lines if os.path.basename(s) == "%s.md" % sid]


def case_no_flag_call_opens_no_handoff():
    """A Bash call from a session with no flag is allowed, and the guard opens or stats its handoff file 0 times."""
    c = Case("cost-no-flag")
    try:
        c.seed_handoff(SID)
        log = os.path.join(c.root, "probe.log")
        if not step("the Bash call is allowed", allowed_why(probed_bash(c, SID, log))):
            return
        hits = handoff_probe_hits(log, SID)
        step("a Bash call from a session with no flag opens or stats its handoff file 0 times",
             "" if not hits else "the guard touched the handoff %d time(s): %r" % (len(hits), hits[:2]))
    finally:
        c.cleanup()


def case_flagged_call_opens_the_handoff():
    """The positive twin: with the flag set, the same Bash call reads the handoff (the probe logs it) and is refused
    by handoff-unread."""
    c = Case("cost-flagged")
    try:
        c.seed_handoff(SID)
        if not step("PostCompact exits 0", exit_why(c.post_compact(SID))):
            return
        log = os.path.join(c.root, "probe.log")
        got = probed_bash(c, SID, log)
        if not step("the probe logs the flagged call's open or stat of the handoff",
                    "" if handoff_probe_hits(log, SID) else "no handoff open or stat was logged"):
            return
        step("the flagged Bash call is refused by handoff-unread", refused_by(got, HANDOFF_RULE))
    finally:
        c.cleanup()


# --------------------------------------------------------------------------- part 10
# The rewrite check (decision precompact-handoff). The audit spawn sets <sid>.rewrite. The next Stop judges the
# handoff against: the #N and fb- ids the handoff held at PreCompact (state.json keeps them), the audit's MISSING
# ids, and the job ids that stall_watch.scan_jobs shows live. The audit's DONE and STALE ids may go, and so may a
# baseline job that is no longer live. The audit's reply is read from the transcript: a heading line whose first
# word is MISSING, STALE or DONE (any case, with count or colon text after it), then one item per line, each with
# one backticked token. A token on the heading line itself counts too.

BASE_PR_DONE = "#3840"       # merged; the audit lists it DONE, so the rewrite may drop it
BASE_PR_OPEN = "#3873"       # open; the audit lists no item for it, so the rewrite keeps it
BASE_FB_STALE = "fb-1312-1"  # the audit lists it STALE, so the rewrite may drop it
BASE_FB_OPEN = "fb-1313-2"   # standing; the audit lists no item for it, so the rewrite keeps it
BASE_FB_CLOSED = "fb-1314-3"  # answered; the audit lists it DONE (F3), so the rewrite may drop it
JOB_DEAD = "bk9dead01"       # launched before PreCompact, finished before the Stop: may be dropped
JOB_NEW = "bk9new03"         # launched after PreCompact, still running at the Stop: required
PR_MISSING = "#3900"         # the audit lists it MISSING: required
AUDIT_AGENT = "a1b2c3d4e5f60718"   # the audit agent's id, on its async launch result
BASELINE = (BASE_PR_DONE, BASE_PR_OPEN, BASE_FB_STALE, BASE_FB_OPEN, JOB_DEAD)
KEPT = (BASE_PR_OPEN, BASE_FB_OPEN, JOB_NEW, PR_MISSING)   # what a passing rewrite keeps
AUDIT_REPLY = "\n".join([
    "MISSING", "- `%s` open PR with no line in the handoff" % PR_MISSING,
    "STALE", "- `%s` no longer standing" % BASE_FB_STALE,
    "DONE", "- `%s` merged" % BASE_PR_DONE, ""])
# The owner's words, and the handoff lines that quote them (decision precompact-handoff, item 16: a line that quotes him).
QUOTE_OWNER = ("Please keep the owner's quoted words — of the handoff — whole, always. "
               "Also keep the rule of the second line whole.")
QUOTE_SPAN = "keep the owner’s quoted words — of the handoff — whole"   # the span the handoff quotes
QUOTE_SPAN_TWO = "keep the rule of the second line whole"
QUOTE_LINE = '- The owner wrote "%s" as a rule.' % QUOTE_SPAN
RELEASE_TOKEN = "release-freeze-note"   # a DONE or STALE token that the quoted line names, unique in the old handoff
RELEASE_SPAN = "release-freeze-note stays open until the freeze ends"
RELEASE_OWNER = 'Keep it as I said: "%s" and nothing more.' % RELEASE_SPAN
RELEASE_LINE = '- The owner wrote "%s" as a rule.' % RELEASE_SPAN
ONE_WORD_HELD = "kestrel"   # a one-word token that is no id kind: only the audit's MISSING list asks for it
TRANSCRIPT_NAME = os.path.basename(SESSION_TRANSCRIPT)
TRANSCRIPT_PROBE_SRC = (probe_preamble("os.path.basename(s) == %r" % TRANSCRIPT_NAME, watch_stat=False)
                        + "\n" + ROOMY_DISK_SRC)


def handoff_with(tokens):
    """A handoff that names each token once, in a line of its own."""
    return "# Handoff\n\n## Goal\nFix the handoff.\n\n## Open\n" + "".join("- `%s` line\n" % t for t in tokens)


def owner_rec(words):
    """One of his typed turns in the compact form the harness writes. owner_messages matches the bytes `"type":"user"`,
    so rec()'s spaced form would hide the turn from it."""
    line = {"type": "user", "message": {"content": [{"type": "text", "text": words}]}, "timestamp": "2026-10-03T10:00:00Z"}
    return json.dumps(line, separators=(",", ":"))


def rec(kind, blocks, **extra):
    """One transcript record as the harness writes it. `extra` holds top-level keys such as toolUseResult."""
    line = {"type": kind, "message": {"content": blocks}, "timestamp": "2026-10-03T10:00:00Z"}
    line.update(extra)
    return json.dumps(line)


def launch_shell(job, tu):
    """A background shell call and its launch result. The result carries the job id, as scan_jobs reads it."""
    call = {"type": "tool_use", "id": tu, "name": "Bash",
            "input": {"command": "sleep 900", "description": "wait", "run_in_background": True}}
    result = {"type": "tool_result", "tool_use_id": tu, "content": "Command running in background with ID: " + job}
    return [rec("assistant", [call]), rec("user", [result], toolUseResult={"backgroundTaskId": job})]


def finish(job):
    """The task notice that ends a background job."""
    note = "<task-notification>\n<task-id>%s</task-id>\n<status>completed</status>\n</task-notification>" % job
    return rec("user", [{"type": "text", "text": note}])


def spawn_call(tu, tool_input):
    return rec("assistant", [{"type": "tool_use", "id": tu, "name": "Agent", "input": tool_input}])


def spawn_result(tu, content, **extra):
    return rec("user", [{"type": "tool_result", "tool_use_id": tu, "content": content}], **extra)


def request_blob(tu, tool_input):
    """A resumed session's api-request-blob record: a copy of an earlier request, with no timestamp, that re-quotes the
    spawn call `tu`. The shape is the one a real transcript holds: a top-level message whose content lists the call."""
    return json.dumps({"type": "api-request-blob", "hash": "h1", "sessionId": SID,
                       "message": {"content": [{"type": "tool_use", "id": tu, "name": "Agent", "input": tool_input}]}})


def write_transcript_at(c, lines):
    """The session's transcript, where SESSION_TRANSCRIPT names it. The hooks run with cwd = c.proj."""
    put(os.path.join(c.proj, SESSION_TRANSCRIPT), "\n".join(lines) + "\n")


def pre_compact_at(c, sid):
    return c.run(PRECOMPACT, "", {"session_id": sid, "hook_event_name": "PreCompact",
                                   "transcript_path": SESSION_TRANSCRIPT, "cwd": c.proj})


def stop_at(c, sid, probe_log=None, active=False):
    """The Stop run, with the session's transcript path. `active` is stop_hook_active: true on a Stop that follows an
    earlier Stop block. With probe_log, the run logs its opens of that transcript."""
    body = {"session_id": sid, "hook_event_name": "Stop", "stop_hook_active": active,
            "cwd": c.proj, "transcript_path": SESSION_TRANSCRIPT}
    if probe_log is None:
        return c.run(READ_CHECK, "--stop", body)
    env = c.env()
    env[COST_LOG_ENV] = probe_log
    proc = subprocess.run([sys.executable, "-c", TRANSCRIPT_PROBE_SRC, READ_CHECK, "--stop"],
                          input=json.dumps(body), capture_output=True, text=True, env=env, cwd=c.proj, timeout=120)
    return Result(proc.returncode, proc.stdout or "", proc.stderr or "")


def transcript_probe_hits(log):
    """The probe log's lines that name the session's transcript. [] when nothing was logged."""
    if not os.path.isfile(log):
        return []
    with open(log, encoding="utf-8") as f:
        return [line.strip() for line in f if os.path.basename(line.strip()) == TRANSCRIPT_NAME]


def audit_judged(c, payload):
    """hooks/reread_check.py audit_spawn on one payload, in a child process: (rc, stdout, stderr)."""
    code = ("import json, sys; import reread_check as r; "
            "print(json.dumps(r.audit_spawn(json.loads(sys.argv[1]), ('Agent', 'Task'))))")
    proc = subprocess.run([sys.executable, "-c", code, json.dumps(payload)],
                          cwd=os.path.dirname(os.path.abspath(READ_CHECK)), capture_output=True, text=True,
                          env=c.env(), timeout=120)
    return proc.returncode, proc.stdout.strip(), proc.stderr


def state_json(c, sid):
    """The raw text of the session's state/handoff/<sid>.json, or '' when it is missing."""
    path = c.state("%s.json" % sid)
    if not os.path.isfile(path):
        return ""
    with open(path, encoding="utf-8") as f:
        return f.read()


def state_tokens(c, sid):
    """The parsed "tokens" list of the session's state/handoff/<sid>.json, or None when the file or the list is missing.
    The raw text also holds the handoff itself, so a token check reads this list, not the file's text."""
    state = json_or_none(state_json(c, sid))
    tokens = state.get("tokens") if isinstance(state, dict) else None
    return tokens if isinstance(tokens, list) else None


def rewrite_flow(c, sid, tokens, mode="sync", probe_log=None, reply=None, baseline=BASELINE, chained=False,
                 full=False, baseline_text=None, rewrite_text=None, before_stop=None, owner=(), opened=()):
    """One compaction, one audit and one rewrite. The handoff holds `baseline` at PreCompact. The audit's result is
    `mode`: sync (`reply`, or AUDIT_REPLY when none is given, as its tool result), async (the audit still runs: its
    launch result only), or null (a result the transcript cannot read). Then the handoff becomes handoff_with(tokens),
    and Stop runs. With `chained`, a Stop before the spawn blocks for the audit, and the Stop after the rewrite runs
    with stop_hook_active true, as a Stop does after an earlier block. Returns the runs and the rewrite flag: pre,
    post, read, first (the Stop before the spawn; None unless chained), spawn (the guard's decision), flag, stop.
    `full` routes the rewrite through the guard instead: a six-section handoff (full_handoff) written by a plain Write
    after one plain Bash call that opens the audit hold. `baseline_text`, `rewrite_text` replace the texts the flow
    writes. `before_stop(c)` runs just before Stop, for a case that changes the gh answers. The result also holds
    window (the rewrite flag after the plain call), write (the guard's process result for the Write), and calls and
    calls_after (the gh calls before and after Stop). No count holds the calls of the audit spawn, which writes the
    facts file from GitHub. `owner` is a list of his typed messages, written before PreCompact.
    `opened` is a list of the PRs the session opened: a PR number in this repo, or a (repo, number) pair for one in
    another repo, or a list of those for the PRs one Bash call opened. Each one's `gh pr create` call and its result are in
    the transcript before PreCompact (pr_create_lines)."""
    base_text = baseline_text if baseline_text is not None else (
        full_handoff(work=tok_lines(baseline)) if full else handoff_with(baseline))
    put(c.handoff(sid), base_text)
    before = ([rec("user", [{"type": "text", "text": "hello"}])]
              + [owner_rec(words) for words in owner] + [line for n in opened for line in pr_create_lines(n)]
              + launch_shell(JOB_DEAD, "tu-dead"))
    write_transcript_at(c, before)
    pre = pre_compact_at(c, sid)
    post = c.post_compact(sid)
    rd = c.read(sid, c.handoff(sid))
    first = stop_at(c, sid) if chained else None
    unspawned = set(gh_log_files(c))
    spawn = guard_call(c, sid, "Agent", AUDIT_SPAWN)
    for path in set(gh_log_files(c)) - unspawned:
        os.remove(path)   # the spawn's facts file reads GitHub: a case counts the reads of the write and of Stop
    flag = os.path.isfile(c.state("%s.rewrite" % sid))
    after = [spawn_call("tu-audit", AUDIT_SPAWN)]
    if mode == "sync":
        after.append(spawn_result("tu-audit", AUDIT_REPLY if reply is None else reply))
    elif mode == "null":
        after.append(spawn_result("tu-audit", None))
    else:
        after.append(spawn_result("tu-audit", "Async agent launched", toolUseResult={
            "isAsync": True, "status": "async_launched", "agentId": AUDIT_AGENT, "outputFile": "/wave2/audit.output"}))
    after += [finish(JOB_DEAD)] + launch_shell(JOB_NEW, "tu-new")
    write_transcript_at(c, before + after)
    window = write = None
    if full:
        guard_proc(c, sid, "Bash", BASH)   # the plain call that opens the audit hold and sets <sid>.rewrite
        window = os.path.isfile(c.state("%s.rewrite" % sid))
        text = rewrite_text if rewrite_text is not None else full_handoff(work=tok_lines(tokens))
        write = guard_proc(c, sid, "Write", {"file_path": c.handoff(sid), "content": text})
        put(c.handoff(sid), text)
        c.read(sid, c.handoff(sid))   # a read before Stop, owed by no rewrite (ruling of 16:34 CST Dec 6, 2026); it keeps each Stop case on the judgment it tests
    else:
        put(c.handoff(sid), rewrite_text if rewrite_text is not None else handoff_with(tokens))
    if before_stop is not None:
        before_stop(c)
    calls = len(gh_calls(c))
    stop = stop_at(c, sid, probe_log, active=chained)
    return {"pre": pre, "post": post, "read": rd, "first": first, "spawn": spawn, "flag": flag, "stop": stop,
            "window": window, "write": write, "calls": calls, "calls_after": len(gh_calls(c))}


def flow_why(flow):
    """'' when the compaction, the read and the audit spawn ran, and the spawn was allowed. A guard-routed flow also
    needs the plain call to open the rewrite window, and the rewrite's Write to be allowed."""
    why = exit_why(flow["pre"]) or exit_why(flow["post"]) or exit_why(flow["read"]) or allowed_why(flow["spawn"])
    if why or flow["write"] is None:
        return why
    if not flow["window"]:
        return "the plain call did not open the rewrite window (no %s.rewrite)" % SID
    return allowed_why(guard_verdict(flow["write"])[:2])


def guard_verdict(proc):
    """(decision, reason, systemMessage) of one guard process result. An empty stdout is an allow. A systemMessage
    with no decision is an allow that carries the message, as a warning does. So is a hookSpecificOutput that holds
    additionalContext and no permissionDecision, as an allowed call with a failed judge prints."""
    out = (proc.stdout or "").strip()
    if proc.returncode != 0:
        return "exit %d" % proc.returncode, tail(proc.stderr), ""
    if not out:
        return "allow", "", ""
    obj = json_or_none(out)
    if not isinstance(obj, dict):
        return "unparsable", out[:120], ""
    msg = str(obj.get("systemMessage", "") or "")
    if lift_line.rewrite_block(out) is not None:   # a spawn's rewritten input has no permissionDecision: an allow
        return "allow", "", msg
    block = obj.get("hookSpecificOutput")
    if isinstance(block, dict):
        if "permissionDecision" not in block and block.get("additionalContext"):
            return "allow", "", msg
        return str(block.get("permissionDecision", "unparsable")), str(block.get("permissionDecisionReason", "")), msg
    if msg:
        return "allow", "", msg
    return "unparsable", out[:120], msg


def rewrite_block_why(stop, token):
    """'' when Stop blocks, and the reason names `token` and a remedy that keeps it. Else the one cause."""
    obj = json_or_none(stop.stdout)
    if stop.returncode != 0 or not (isinstance(obj, dict) and obj.get("decision") == "block"):
        return "Stop did not block: rc=%r out=%r" % (stop.returncode, tail(stop.stdout))
    reason = str(obj.get("reason", ""))
    if token not in reason:
        return "the block does not name %s: %r" % (token, tail(reason, 160))
    if "keep" not in reason.lower():
        return "the block names %s but gives no remedy that keeps it" % token
    return ""


def rewrite_passes_why(stop):
    return "" if passes(stop) else "Stop blocked: %r" % tail(stop.stdout)


def audit_block_why(stop):
    """'' when Stop blocks and the reason is the audit's remedy. Else the one cause."""
    obj = json_or_none(stop.stdout)
    if stop.returncode != 0 or not (isinstance(obj, dict) and obj.get("decision") == "block"):
        return "Stop did not block: rc=%r out=%r" % (stop.returncode, tail(stop.stdout))
    reason = str(obj.get("reason", ""))
    return "" if "audit" in reason else "the block is not the audit block: %r" % tail(reason, 160)


def without(tokens, *drop):
    return tuple(t for t in tokens if t not in drop)


def dropped_rule_lines(brief):
    """The brief's lines that speak of dropped lines."""
    return [line for line in brief.splitlines() if "dropped" in line.lower()]


def dropped_rule_sentences(rules):
    """The sentences of the dropped-line rules, each cut after a full stop or a semicolon."""
    return [s for line in rules for s in re.split(r"(?<=[.;])\s+", line)]


def skip_sentences(rules):
    """The sentences of the dropped-line rules that tell the audit to skip a line."""
    return [s for s in dropped_rule_sentences(rules) if re.search(r"\bskip", s, re.I)]


def open_work_left(sentence):
    """True when a sentence says other open work on the line keeps a skip from holding: other, else or another, with
    open, remain, pending, unfinished or left. Any wording with those words passes."""
    return bool(re.search(r"\b(?:other|else|another)\b", sentence, re.I)
                and re.search(r"\b(?:open|remains?|remaining|pending|unfinished|left)\b", sentence, re.I))


def case_audit_brief_names_paths():
    """The helper's brief names the session's transcript path and its state file, and its first line passes
    audit_spawn. A first compaction stores no dropped line, and the brief says so. After a cut, the brief asks for the
    dropped line as MISSING, with a verbatim run of the lost words and never an id the handoff still holds, and does not
    paste the line. It skips a line that an earlier audit reply listed DONE or STALE, or whose PR is merged or closed,
    only when no other open work remains on that line, and it names the read `gh pr view N --json state` for a PR's
    state. DONE is a skip reason only, never a mark. An unchanged compaction carries the list, and the brief does not
    call that list since the compaction before."""
    c = Case("brief")
    try:
        proc = c.run(PRECOMPACT, "--audit-brief", {"session_id": SID, "hook_event_name": "PreCompact",
                                                    "transcript_path": SESSION_TRANSCRIPT, "cwd": c.proj})
        if not step("--audit-brief exits 0", exit_why(proc)):
            return
        step("the audit brief names the session's transcript path",
             "" if SESSION_TRANSCRIPT in proc.stdout else "the brief names no transcript path: %r" % tail(proc.stdout, 160))
        step("the audit brief names the state file that holds the dropped lines",
             "" if c.state("%s.json" % SID) in proc.stdout else "the brief names no state path: %r" % tail(proc.stdout, 160))
        step("a first compaction's brief says no dropped lines are stored",
             "" if re.search(r"no dropped lines? (?:is |are )?stored", proc.stdout, re.I)
             else "the brief says nothing about stored dropped lines: %r" % dropped_rule_lines(proc.stdout))
        rc, out, err = audit_judged(c, {"session_id": SID, "tool_name": "Agent",
                                        "tool_input": {"prompt": proc.stdout}, "transcript_path": SESSION_TRANSCRIPT})
        step("the audit brief passes audit_spawn",
             "" if (rc == 0 and out == "true") else "rc=%r out=%r err=%r" % (rc, out, tail(err)))
    finally:
        c.cleanup()

    c = Case("brief-cut")
    try:
        put(c.handoff(SID), section_text([ASK_LINE, KEEP_LINE]))
        write_transcript_at(c, [rec("user", [{"type": "text", "text": "hello"}])])
        pre_compact_at(c, SID)
        put(c.handoff(SID), section_text([KEEP_LINE]))
        pre = pre_compact_at(c, SID)
        if not step("the two compactions exit 0", exit_why(pre)):
            return
        proc = c.run(PRECOMPACT, "--audit-brief", {"session_id": SID, "hook_event_name": "PreCompact",
                                                    "transcript_path": SESSION_TRANSCRIPT, "cwd": c.proj})
        if not step("--audit-brief exits 0 after a cut", exit_why(proc)):
            return
        step("after a cut, the brief names the state file that holds the dropped lines",
             "" if c.state("%s.json" % SID) in proc.stdout else "the brief names no state path: %r" % tail(proc.stdout, 160))
        rules = dropped_rule_lines(proc.stdout)
        step("after a cut, the brief asks for a dropped line as MISSING",
             "" if any("MISSING" in line for line in rules) else "the dropped-line rule names no MISSING: %r" % rules)
        sentences = dropped_rule_sentences(rules)
        step("after a cut, the MISSING rule asks for a verbatim run of the lost words, with no word count",
             "" if any(re.search(r"\bverbatim run of the lost words\b", s, re.I)
                       and not re.search(r"\b\d+\s*(?:to|-)\s*\d+\s+words?\b", s, re.I) for s in sentences)
             else "the dropped-line rule names no verbatim run of the lost words: %r" % rules)
        step("after a cut, the MISSING rule never takes an id the handoff still holds",
             "" if any(re.search(r"\b(?:never|not|no)\b", s, re.I) and re.search(r"\bids?\b", s, re.I)
                       and re.search(r"\b(?:still|holds|keeps)\b", s, re.I) for s in sentences)
             else "no dropped-line sentence bars an id the handoff still holds: %r" % rules)
        skips = skip_sentences(rules)
        step("the dropped-line rule skips a line an earlier audit reply listed DONE or STALE",
             "" if any(re.search(r"(earlier|previous|prior)\b.*\baudit|audit\b.*(earlier|previous|prior)", s, re.I)
                       and "DONE" in s and "STALE" in s for s in skips)
             else "no skip clause names an earlier audit's DONE or STALE lines: %r" % rules)
        step("the dropped-line rule skips a line whose PR GitHub shows merged or closed",
             "" if any("merged" in s.lower() and "closed" in s.lower() for s in skips)
             else "no skip clause names a merged or closed PR: %r" % rules)
        step("a skip for an earlier DONE or STALE line, or a merged or closed PR, holds only when no other open work remains on that line",
             "" if any(open_work_left(s) and re.search(r"\bDONE\b|\bSTALE\b|\bmerged\b|\bclosed\b|\bskip", s, re.I)
                       for s in sentences)
             else "no dropped-line sentence limits the skip to when no other open work remains: %r" % rules)
        step("after a cut, the brief names the read gh pr view N --json state for a PR's state",
             "" if re.search(r"gh pr view\s+\S+\s+--json\s+[\w,]*\bstate\b", proc.stdout)
             else "the brief names no gh pr view read of a PR's state: %r" % tail(proc.stdout, 160))
        step("the dropped-line rule offers no DONE mark: DONE appears only in a skip or open-work clause",
             "" if not any("DONE" in s and not re.search(r"\bskip", s, re.I) and not open_work_left(s) for s in sentences)
             else "the dropped-line rule offers DONE outside a skip clause: %r" % rules)
        step("the brief does not paste the dropped line's text",
             "" if ASK_PHRASE not in proc.stdout else "the brief pastes the dropped line: %r" % tail(proc.stdout, 160))
        rc, out, err = audit_judged(c, {"session_id": SID, "tool_name": "Agent",
                                        "tool_input": {"prompt": proc.stdout}, "transcript_path": SESSION_TRANSCRIPT})
        step("the brief after a cut passes audit_spawn",
             "" if (rc == 0 and out == "true") else "rc=%r out=%r err=%r" % (rc, out, tail(err)))
    finally:
        c.cleanup()

    c = Case("brief-carried")
    try:
        put(c.handoff(SID), section_text([ASK_LINE, KEEP_LINE]))
        write_transcript_at(c, [rec("user", [{"type": "text", "text": "hello"}])])
        pre_compact_at(c, SID)
        put(c.handoff(SID), section_text([KEEP_LINE]))
        pre_compact_at(c, SID)
        pre = pre_compact_at(c, SID)   # the handoff is unchanged, so the stored list is carried over
        if not step("the compaction on the unchanged handoff exits 0", exit_why(pre)):
            return
        proc = c.run(PRECOMPACT, "--audit-brief", {"session_id": SID, "hook_event_name": "PreCompact",
                                                    "transcript_path": SESSION_TRANSCRIPT, "cwd": c.proj})
        if not step("--audit-brief exits 0 after an unchanged compaction", exit_why(proc)):
            return
        rules = dropped_rule_lines(proc.stdout)
        step("after an unchanged compaction, the brief still names the state file that holds the dropped lines",
             "" if c.state("%s.json" % SID) in proc.stdout else "the brief names no state path: %r" % tail(proc.stdout, 160))
        step("after an unchanged compaction, the carried dropped line is still asked for as MISSING",
             "" if any("MISSING" in line for line in rules) else "the dropped-line rule names no MISSING: %r" % rules)
        step("after an unchanged compaction, the brief does not call the list since the compaction before",
             "" if not any(re.search(r"since\s+the\s+compaction\s+before", line, re.I) for line in rules)
             else "the carried list is called since the compaction before: %r" % rules)
        rc, out, err = audit_judged(c, {"session_id": SID, "tool_name": "Agent",
                                        "tool_input": {"prompt": proc.stdout}, "transcript_path": SESSION_TRANSCRIPT})
        step("the brief after an unchanged compaction passes audit_spawn",
             "" if (rc == 0 and out == "true") else "rc=%r out=%r err=%r" % (rc, out, tail(err)))
    finally:
        c.cleanup()


def case_foreign_audit_spawn_keeps_flag():
    """An Audit: brief that names no transcript path is refused by compaction-audit and clears nothing: the audit flag
    stays, and the next Bash call is still refused. The same brief with the path is allowed."""
    c = Case("foreign")
    try:
        post, rd = compact(c, SID)
        if not step("--post-compact and the Read exit 0", exit_why(post) or exit_why(rd)):
            return
        bare = guard_call(c, SID, "Agent", PATHLESS_SPAWN)
        step("an Audit: brief that names no transcript path is refused by compaction-audit",
             refused_by(bare, AUDIT_RULE) or names_remedy(bare))
        step("the refused brief leaves the audit flag set",
             "" if os.path.isfile(audit_flag(c, SID)) else "the audit flag was cleared by a brief with no transcript path")
        step("after it, a Bash call is still refused by compaction-audit",
             refused_by(guard_call(c, SID, "Bash", BASH), AUDIT_RULE))
        step("an Audit: brief that names the transcript path is allowed",
             allowed_why(guard_call(c, SID, "Agent", AUDIT_SPAWN)))
    finally:
        c.cleanup()


def case_audit_spawn_sets_rewrite_flag():
    """The Audit: spawn marks the audit flag sent, the hold. When the hold opens on the next call, that call sets
    <sid>.rewrite, the flag the Stop judgment waits for. The spawn itself sets no rewrite flag."""
    c = Case("rewrite-flag")
    try:
        post, rd = compact(c, SID)
        if not step("--post-compact and the Read exit 0", exit_why(post) or exit_why(rd)):
            return
        spawn = guard_call(c, SID, "Agent", AUDIT_SPAWN)
        if not step("the Audit: spawn is allowed", allowed_why(spawn)):
            return
        step("the audit spawn marks the audit flag sent, the hold", audit_sent(c, SID))
        step("the spawn itself sets no rewrite flag",
             "" if not os.path.isfile(c.state("%s.rewrite" % SID)) else "the rewrite flag is set by the spawn itself")
        write_transcript_at(c, [spawn_call("t1", AUDIT_SPAWN), spawn_result("t1", AUDIT_REPORT)])
        step("the next call, with the report in the transcript, opens the hold: Bash is allowed",
             allowed_why(guard_call(c, SID, "Bash", BASH)))
        step("the open hold sets the rewrite flag, state/handoff/<sid>.rewrite",
             "" if os.path.isfile(c.state("%s.rewrite" % SID)) else "no %s.rewrite flag after the hold opened" % SID)
    finally:
        c.cleanup()


def case_precompact_state_holds_tokens():
    """PreCompact stores the handoff's #N and fb- ids (the baseline) in the state.json "tokens" list."""
    c = Case("state-tokens")
    try:
        put(c.handoff(SID), handoff_with(BASELINE))
        write_transcript_at(c, [rec("user", [{"type": "text", "text": "hello"}])])
        pre = pre_compact_at(c, SID)
        if not step("PreCompact exits 0", exit_why(pre)):
            return
        raw = state_json(c, SID)
        if not step("state.json records a good digest run (ok true)",
                    "" if (json_or_none(raw) or {}).get("ok") is True else "state.json: %r" % tail(raw, 120)):
            return
        tokens = state_tokens(c, SID)
        for token in (BASE_PR_OPEN, BASE_FB_OPEN):
            step("state.json tokens hold the baseline token %s" % token,
                 "" if tokens is not None and token in tokens else "state.json tokens %r lack %s" % (tokens, token))
    finally:
        c.cleanup()


def case_stop_blocks_dropped_pr_or_fb():
    """Stop blocks when the rewrite drops a baseline #N, or a baseline fb- id, that the audit did not list as DONE
    or STALE. The block names the token and a remedy that keeps it. Two sessions: a PR and a feedback id."""
    c1 = Case("drop-pr")
    try:
        f = rewrite_flow(c1, SID, without(KEPT, BASE_PR_OPEN))
        if not step("the compaction, the read and the audit spawn run, and the spawn is allowed", flow_why(f)):
            return
        step("a rewrite that drops the open PR %s is refused at Stop, naming it and a remedy" % BASE_PR_OPEN,
             rewrite_block_why(f["stop"], BASE_PR_OPEN))
    finally:
        c1.cleanup()
    c2 = Case("drop-fb")
    try:
        f = rewrite_flow(c2, SID, without(KEPT, BASE_FB_OPEN))
        if not step("the compaction, the read and the audit spawn run, and the spawn is allowed", flow_why(f)):
            return
        step("a rewrite that drops the standing fb- id %s is refused at Stop, naming it and a remedy" % BASE_FB_OPEN,
             rewrite_block_why(f["stop"], BASE_FB_OPEN))
    finally:
        c2.cleanup()


def case_done_or_stale_token_may_be_dropped():
    """A rewrite that drops the DONE PR, the STALE id and the dead baseline job passes Stop, and the passing Stop
    clears the rewrite flag. Its twin: a rewrite that drops a token the audit did not list is refused.
    Re-pinned (decision precompact-handoff, 17:19 CST Nov 26, 2026): the audit's DONE and STALE lists still free an id with
    no REST read, so the DONE path makes no gh call (the stand-in is on PATH and fails by default). Part 12 holds the
    proof path. This case's expectations are unchanged."""
    c1 = Case("done-ok")
    try:
        f = rewrite_flow(c1, SID, KEPT)
        if not step("the compaction, the read and the audit spawn run, and the spawn is allowed", flow_why(f)):
            return
        step("a rewrite that drops the DONE PR, the STALE id and the dead job passes Stop",
             rewrite_passes_why(f["stop"]))
        step("the DONE and STALE path makes no gh call", "" if not gh_calls(c1) else "gh calls: %r" % gh_calls(c1))
        step("the passing Stop clears the rewrite flag",
             "" if not os.path.isfile(c1.state("%s.rewrite" % SID)) else "the rewrite flag is still set after the pass")
    finally:
        c1.cleanup()
    c2 = Case("done-twin")
    try:
        f = rewrite_flow(c2, SID, without(KEPT, BASE_PR_OPEN))
        if not step("the compaction, the read and the audit spawn run, and the spawn is allowed", flow_why(f)):
            return
        step("the twin: a token the audit did not list is still refused when dropped",
             rewrite_block_why(f["stop"], BASE_PR_OPEN))
    finally:
        c2.cleanup()


def case_live_job_id_is_required():
    """A job that scan_jobs shows live at Stop is required in the rewrite, even though PreCompact did not name it."""
    c = Case("job-live")
    try:
        f = rewrite_flow(c, SID, without(KEPT, JOB_NEW))
        if not step("the compaction, the read and the audit spawn run, and the spawn is allowed", flow_why(f)):
            return
        step("a rewrite that drops the live job %s is refused at Stop, naming it" % JOB_NEW,
             rewrite_block_why(f["stop"], JOB_NEW))
    finally:
        c.cleanup()


def case_missing_token_is_required():
    """A token the audit lists MISSING is required in the rewrite. A multi-word token (the brief asks for a verbatim run
    of words in backticks) is required as a whole phrase: a rewrite that drops it is refused, and the block names it.
    Which copies meet it (a bare copy does not; a new double-quoted span does) is pinned in test_precompact_handoff.py
    (case_missing_phrase_is_met_only_inside_a_new_quote)."""
    c = Case("missing")
    try:
        f = rewrite_flow(c, SID, without(KEPT, PR_MISSING))
        if not step("the compaction, the read and the audit spawn run, and the spawn is allowed", flow_why(f)):
            return
        step("a rewrite that drops the audit's MISSING PR %s is refused at Stop, naming it" % PR_MISSING,
             rewrite_block_why(f["stop"], PR_MISSING))
    finally:
        c.cleanup()

    phrase_reply = "\n".join([
        "MISSING", "- `%s` open PR with no line in the handoff" % PR_MISSING,
        "- `%s` owed by the owner" % ASK_PHRASE,
        "STALE", "- `%s` no longer standing" % BASE_FB_STALE,
        "DONE", "- `%s` merged" % BASE_PR_DONE, ""])
    c = Case("missing-phrase-dropped")
    try:
        f = rewrite_flow(c, SID, KEPT, reply=phrase_reply)
        if step("the compaction, the read and the audit spawn run, and the spawn is allowed", flow_why(f)):
            step("a rewrite that drops the multi-word MISSING phrase is refused at Stop, naming it",
                 rewrite_block_why(f["stop"], ASK_PHRASE))
    finally:
        c.cleanup()


def case_one_word_missing_token_the_handoff_held_is_required():
    """A MISSING token that the old handoff held at compaction is required in the rewrite. The token is no id kind, so only
    the audit's MISSING list asks for it: a rewrite that drops it is refused at Stop, and the block names it. A bare copy of
    it is no meeting, however many copies the old handoff held: only a new double-quoted span meets it
    (case_missing_phrase_is_met_only_inside_a_new_quote). The rule has no length floor, so a one-word and a two-letter token
    both refuse."""
    def reply_for(token):
        return "\n".join(["MISSING", "- `%s` open PR with no line in the handoff" % PR_MISSING,
                          "- `%s` ask the owner gave" % token,
                          "STALE", "- `%s` no longer standing" % BASE_FB_STALE,
                          "DONE", "- `%s` merged" % BASE_PR_DONE, ""])
    c = Case("one-word-held-drop")
    try:
        f = rewrite_flow(c, SID, KEPT, baseline=BASELINE + (ONE_WORD_HELD,), reply=reply_for(ONE_WORD_HELD))
        if step("the compaction, the read and the audit spawn run, and the spawn is allowed", flow_why(f)):
            step("a rewrite that drops the one-word MISSING token %s, which the old handoff held, is refused at Stop, naming it"
                 % ONE_WORD_HELD, rewrite_block_why(f["stop"], ONE_WORD_HELD))
    finally:
        c.cleanup()
    rows = (
        # (label, token, copies in the old handoff, bare copies in the rewrite)
        ("one-word-once", ONE_WORD_HELD, 1, 1),
        ("one-word-twice", ONE_WORD_HELD, 1, 2),
        ("two-letter-once", "ox", 1, 1),
        ("two-letter-twice", "ox", 1, 2),
        ("one-word-held-twice", ONE_WORD_HELD, 2, 2),
        ("one-word-held-thrice", ONE_WORD_HELD, 2, 3),
    )
    for label, token, old_n, new_n in rows:
        c = Case("held-%s" % label)
        try:
            f = rewrite_flow(c, SID, KEPT + (token,) * new_n, baseline=BASELINE + (token,) * old_n, reply=reply_for(token))
            if not step("the compaction, the read and the audit spawn run, and the spawn is allowed (%s)" % label, flow_why(f)):
                continue
            step("the MISSING token %s, held %d time(s) by the old handoff, is refused at Stop when the rewrite holds %d bare "
                 "copies, naming it (%s)" % (token, old_n, new_n, label), rewrite_block_why(f["stop"], "`%s`" % token))
        finally:
            c.cleanup()


def done_reply(done_line):
    """An audit reply that lists PR_MISSING MISSING and STALE for BASE_FB_STALE, with the DONE line the case gives. The
    STALE section is kept so BASE_FB_STALE does not block the rewrite on its own."""
    return "\n".join(["MISSING", "- `%s` open PR with no line in the handoff" % PR_MISSING,
                       "STALE", "- `%s` no longer standing" % BASE_FB_STALE,
                       "DONE", done_line, "- `%s` merged" % BASE_PR_DONE, ""])


def quote_spans_of(c):
    """The quoted spans PreCompact stored in the state file for this session, in order."""
    return [q[0] for q in ((json_or_none(state_json(c, SID)) or {}).get("quotes") or []) if q]


def quote_state_step(c, span):
    """True when PreCompact stores `span` as a quote the rewrite may not reword. Records the step."""
    return step("PreCompact keeps the quoted span %r in the state file" % span,
                "" if span in quote_spans_of(c) else "state quotes: %r" % (quote_spans_of(c),))


def no_landing_quote_refused(c, baseline, owner, reply, span, why):
    """The rewrite that drops the quoted line `span` is refused at Stop, naming the span, when the audit's `reply` lists its
    id DONE or STALE on a line that names no landing. The flow's own steps run first; a failed step returns."""
    f = rewrite_flow(c, SID, KEPT, baseline_text=baseline, owner=owner, reply=reply)
    if not step("the compaction, the read and the audit spawn run, and the spawn is allowed", flow_why(f)):
        return
    if not quote_state_step(c, span):
        return
    step(why, rewrite_block_why(f["stop"], span))


def case_done_line_with_landing_frees_quote():
    """A quoted line whose token the audit lists DONE, on a line that names the landing (`merged`), may go: a rewrite that
    drops it passes. The token sits inside the quote and once in the old handoff, so its own landing frees it. Its twin:
    with no DONE entry for the token, the drop is refused. STALE frees no quote (case_stale_frees_no_quote_on_gone_path)."""
    c1 = Case("done-freed")
    try:
        f = rewrite_flow(c1, SID, KEPT, baseline_text=handoff_with(BASELINE) + RELEASE_LINE + "\n",
                         owner=(RELEASE_OWNER,), reply=done_reply("- `%s` merged" % RELEASE_TOKEN))
        if not step("the compaction, the read and the audit spawn run, and the spawn is allowed", flow_why(f)):
            return
        if not quote_state_step(c1, RELEASE_SPAN):
            return
        step("a quoted line whose token the audit lists DONE, with the landing named (merged), may go: the drop passes",
             rewrite_passes_why(f["stop"]))
    finally:
        c1.cleanup()
    c2 = Case("done-not-freed")
    try:
        f = rewrite_flow(c2, SID, KEPT, baseline_text=handoff_with(BASELINE) + RELEASE_LINE + "\n",
                         owner=(RELEASE_OWNER,),
                         reply="STALE\n- `%s` no longer standing\nDONE\n- `%s` merged\n" % (BASE_FB_STALE, BASE_PR_DONE))
        if not step("the compaction, the read and the audit spawn run, and the spawn is allowed", flow_why(f)):
            return
        if not quote_state_step(c2, RELEASE_SPAN):
            return
        step("twin: with no DONE entry for its token, the drop of the quoted line is refused, naming its span",
             rewrite_block_why(f["stop"], RELEASE_SPAN))
    finally:
        c2.cleanup()


def case_done_without_landing_keeps_quote_on_id_path():
    """A quoted line whose id the audit lists DONE on a line with no landing is kept: the rewrite that drops it is refused.
    The id is the one on the quoted line."""
    c = Case("done-id-no-landing")
    try:
        done_line = '- The owner wrote "%s" for `%s`.' % (QUOTE_SPAN, BASE_PR_DONE)
        reply = "STALE\n- `%s` no longer standing\nDONE\n- `%s` handled\n" % (BASE_FB_STALE, BASE_PR_DONE)
        no_landing_quote_refused(c, handoff_with(BASELINE) + done_line + "\n", (QUOTE_OWNER,), reply, QUOTE_SPAN,
                                 "a DONE line with no landing does not free the quoted line on its id, so the drop is refused, naming its span")
    finally:
        c.cleanup()


def case_stale_without_landing_keeps_quote_on_id_path():
    """A quoted line whose id the audit lists STALE on a line with no landing is kept: the rewrite that drops it is refused."""
    c = Case("stale-id-no-landing")
    try:
        stale_line = '- The owner wrote "%s" for `%s`.' % (QUOTE_SPAN_TWO, BASE_FB_STALE)
        reply = "STALE\n- `%s` no longer standing\nDONE\n- `%s` merged\n" % (BASE_FB_STALE, BASE_PR_DONE)
        no_landing_quote_refused(c, handoff_with(BASELINE) + stale_line + "\n", (QUOTE_OWNER,), reply, QUOTE_SPAN_TWO,
                                 "a STALE line with no landing does not free the quoted line on its id, so the drop is refused, naming its span")
    finally:
        c.cleanup()


def case_done_without_landing_keeps_quote_on_gone_path():
    """A quoted line that holds a DONE token the audit names only once, on a line with no landing, is kept. Control: the
    same quoted line is freed when its DONE line names the landing (merged)."""
    c1 = Case("done-gone-landing")
    try:
        reply = "STALE\n- `%s` no longer standing\nDONE\n- `%s` merged\n- `%s` merged\n" % (
            BASE_FB_STALE, RELEASE_TOKEN, BASE_PR_DONE)
        f = rewrite_flow(c1, SID, KEPT, baseline_text=handoff_with(BASELINE) + RELEASE_LINE + "\n",
                         owner=(RELEASE_OWNER,), reply=reply)
        if not step("the compaction, the read and the audit spawn run, and the spawn is allowed (landing control)", flow_why(f)):
            return
        if not quote_state_step(c1, RELEASE_SPAN):
            return
        step("control: a DONE line that names the landing frees the quoted line on the gone path, so the drop passes",
             rewrite_passes_why(f["stop"]))
    finally:
        c1.cleanup()
    for label, done_text in (("handled", "handled"), ("superseded", "superseded by #4002"), ("never-landed", "never landed")):
        c2 = Case("done-gone-no-landing-%s" % label)
        try:
            reply = "STALE\n- `%s` no longer standing\nDONE\n- `%s` %s\n- `%s` merged\n" % (
                BASE_FB_STALE, RELEASE_TOKEN, done_text, BASE_PR_DONE)
            no_landing_quote_refused(c2, handoff_with(BASELINE) + RELEASE_LINE + "\n", (RELEASE_OWNER,), reply, RELEASE_SPAN,
                                     "a DONE line that says %r does not free the quoted line on the gone path, so the drop is refused, naming its span"
                                     % done_text)
        finally:
            c2.cleanup()


def case_stale_frees_no_quote_on_gone_path():
    """A quoted line that holds a STALE token the audit names only once is kept, with or without a landing on its STALE
    line: STALE frees no quote. The token sits inside the quote and once in the old handoff, the place where a DONE landing
    would free it."""
    for label, stale_text in (("no-landing", "no longer standing"), ("landing", "closed in #4002")):
        c = Case("stale-gone-%s" % label)
        try:
            reply = "STALE\n- `%s` %s\n- `%s` no longer standing\nDONE\n- `%s` merged\n" % (
                RELEASE_TOKEN, stale_text, BASE_FB_STALE, BASE_PR_DONE)
            no_landing_quote_refused(c, handoff_with(BASELINE) + RELEASE_LINE + "\n", (RELEASE_OWNER,), reply, RELEASE_SPAN,
                                     "a STALE line that says %r does not free the quoted line on the gone path, so the drop is refused, naming its span"
                                     % stale_text)
        finally:
            c.cleanup()


def case_short_done_token_frees_no_quote():
    """A DONE token that the old handoff holds more than once frees no quoted line, even with its landing named. `#3840`
    is on its own line at PreCompact and again inside the quoted line, so the audit's DONE (merged) does not free the
    quote: a rewrite that drops the quoted line is refused, naming its span. Control: the rewrite that keeps the quoted
    line passes Stop."""
    quoted = '- The owner wrote "%s" for `%s`.' % (QUOTE_SPAN, BASE_PR_DONE)
    baseline = handoff_with(BASELINE) + quoted + "\n"
    reply = done_reply("- `%s` merged" % BASE_PR_DONE)
    c1 = Case("short-done-drop")
    try:
        f = rewrite_flow(c1, SID, KEPT, baseline_text=baseline, owner=(QUOTE_OWNER,), reply=reply)
        if not step("the compaction, the read and the audit spawn run, and the spawn is allowed", flow_why(f)):
            return
        if not quote_state_step(c1, QUOTE_SPAN):
            return
        step("a DONE token the old handoff holds twice frees no quote: the drop of the quoted line is refused, naming its span",
             rewrite_block_why(f["stop"], QUOTE_SPAN))
    finally:
        c1.cleanup()
    c2 = Case("short-done-keep")
    try:
        f = rewrite_flow(c2, SID, KEPT, baseline_text=baseline, owner=(QUOTE_OWNER,), reply=reply,
                         rewrite_text=handoff_with(KEPT) + '- The owner wrote "%s" for `%s`.\n' % (QUOTE_SPAN, BASE_PR_DONE))
        if not step("the compaction, the read and the audit spawn run, and the spawn is allowed (control)", flow_why(f)):
            return
        step("control: a rewrite that keeps the quoted line passes Stop", rewrite_passes_why(f["stop"]))
    finally:
        c2.cleanup()


def case_unreadable_audit_falls_back():
    """An audit result the transcript cannot read: MISSING is unknown, so nothing is required on its account; a DONE
    token must still be kept (the baseline holds). Control: keeping the DONE PR passes. Twin: dropping it is refused."""
    keep = without(KEPT, PR_MISSING)
    c1 = Case("unreadable-ok")
    try:
        f = rewrite_flow(c1, SID, keep + (BASE_PR_DONE, BASE_FB_STALE), mode="null")
        if not step("the compaction, the read and the audit spawn run, and the spawn is allowed", flow_why(f)):
            return
        step("with an unreadable audit, a rewrite that keeps the baseline and the live jobs passes Stop",
             rewrite_passes_why(f["stop"]))
    finally:
        c1.cleanup()
    c2 = Case("unreadable-drop")
    try:
        f = rewrite_flow(c2, SID, keep + (BASE_FB_STALE,), mode="null")
        if not step("the compaction, the read and the audit spawn run, and the spawn is allowed", flow_why(f)):
            return
        step("with an unreadable audit, dropping the baseline DONE PR %s is refused at Stop" % BASE_PR_DONE,
             rewrite_block_why(f["stop"], BASE_PR_DONE))
    finally:
        c2.cleanup()


def case_stop_quiet_while_audit_runs():
    """While the audit agent runs in the background, Stop is quiet even though the rewrite dropped an open PR. Once the
    audit's reply is in the transcript, the same drop is refused: the twin."""
    c1 = Case("quiet-async")
    try:
        f = rewrite_flow(c1, SID, without(KEPT, BASE_PR_OPEN), mode="async")
        if not step("the compaction, the read and the audit spawn run, and the spawn is allowed", flow_why(f)):
            return
        step("while the audit runs in the background, Stop passes quietly", rewrite_passes_why(f["stop"]))
    finally:
        c1.cleanup()
    c2 = Case("quiet-sync")
    try:
        f = rewrite_flow(c2, SID, without(KEPT, BASE_PR_OPEN), mode="sync")
        if not step("the compaction, the read and the audit spawn run, and the spawn is allowed", flow_why(f)):
            return
        step("twin: once the audit's reply is in, the same drop of %s is refused" % BASE_PR_OPEN,
             rewrite_block_why(f["stop"], BASE_PR_OPEN))
    finally:
        c2.cleanup()


def case_failed_precompact_passes_and_clears():
    """A failed PreCompact state (ok false, no baseline) passes the rewrite Stop and clears its flag, with one line that
    says the baseline was unreadable. The spawn still sets the flag, so the Stop has something to clear."""
    c = Case("failed-pre")
    try:
        put(c.handoff(SID), handoff_with(BASELINE))
        pre = pre_compact_at(c, SID)   # no transcript on disk: the digest fails
        if not step("PreCompact exits 0 on a failed digest", exit_why(pre)):
            return
        if not step("state.json records the failed run (ok false)",
                    "" if (json_or_none(state_json(c, SID)) or {}).get("ok") is False
                    else "state.json: %r" % tail(state_json(c, SID), 120)):
            return
        post, rd = compact(c, SID)
        if not step("--post-compact and the Read exit 0", exit_why(post) or exit_why(rd)):
            return
        spawn = guard_call(c, SID, "Agent", AUDIT_SPAWN)
        if not step("the Audit: spawn is allowed", allowed_why(spawn)):
            return
        step("the audit spawn marks the audit flag sent, the hold", audit_sent(c, SID))
        write_transcript_at(c, [spawn_call("t1", AUDIT_SPAWN), spawn_result("t1", AUDIT_REPORT)])
        step("the next call, with the report in the transcript, opens the hold: Bash is allowed",
             allowed_why(guard_call(c, SID, "Bash", BASH)))
        step("the open hold sets the rewrite flag",
             "" if os.path.isfile(c.state("%s.rewrite" % SID)) else "no %s.rewrite flag after the hold opened" % SID)
        put(c.handoff(SID), handoff_with(without(KEPT, BASE_PR_OPEN)))
        stop = stop_at(c, SID)
        step("with a failed PreCompact state, Stop passes without judging the rewrite", rewrite_passes_why(stop))
        step("the passing Stop clears the rewrite flag",
             "" if not os.path.isfile(c.state("%s.rewrite" % SID)) else "the rewrite flag is still set after the pass")
        lines = [ln for ln in (stop.stdout + stop.stderr).splitlines() if ln.strip()]
        step("the Stop prints one line that says the baseline was unreadable",
             "" if (len(lines) == 1 and "baseline" in lines[0])
             else "want one line that names the baseline, got %d line(s): %r" % (len(lines), tail("\n".join(lines), 160)))
    finally:
        c.cleanup()


def case_rewrite_check_cost():
    """With no rewrite flag, Stop opens the session's transcript 0 times. The twin: with the flag set by an audit spawn,
    the same Stop opens it."""
    c1 = Case("cost-none")
    try:
        put(c1.handoff(SID), handoff_with(BASELINE))
        write_transcript_at(c1, [rec("user", [{"type": "text", "text": "hello"}])])
        log1 = os.path.join(c1.root, "probe.log")
        stop = stop_at(c1, SID, probe_log=log1)
        step("with no rewrite flag, Stop passes", rewrite_passes_why(stop))
        hits = transcript_probe_hits(log1)
        step("with no rewrite flag, Stop opens the session's transcript 0 times",
             "" if not hits else "Stop opened the transcript %d time(s)" % len(hits))
    finally:
        c1.cleanup()
    c2 = Case("cost-flagged")
    try:
        log2 = os.path.join(c2.root, "probe.log")
        f = rewrite_flow(c2, SID, KEPT, probe_log=log2)
        if not step("the compaction, the read and the audit spawn run, and the spawn is allowed", flow_why(f)):
            return
        step("the twin: with the rewrite flag, Stop opens the session's transcript",
             "" if transcript_probe_hits(log2) else "Stop did not open the transcript")
    finally:
        c2.cleanup()


def case_f1_heading_spellings_start_the_list():
    """F1: a MISSING heading that is not exactly `MISSING` still starts its list: `MISSING items:`, `MISSING (2):`,
    `Missing`, `missing`, and a token on the heading line itself. Each spelling: a rewrite that drops the audit's
    MISSING PR is refused at Stop, naming it and a remedy. Red on the exact-match heading parser, which starts no list
    for these lines, so the PR is never required."""
    row = "- `%s` open PR with no line in the handoff" % PR_MISSING
    rest = ["STALE", "- `%s` no longer standing" % BASE_FB_STALE, "DONE", "- `%s` merged" % BASE_PR_DONE]
    spellings = (
        ("items", "MISSING items:", [row]),
        ("count", "MISSING (2):", [row]),
        ("title", "Missing", [row]),
        ("lower", "missing", [row]),
        ("inline", "MISSING: `%s` open PR with no line in the handoff" % PR_MISSING, []),
    )
    for short, heading, body in spellings:
        c = Case("f1-" + short)
        try:
            reply = "\n".join([heading] + body + rest + [""])
            f = rewrite_flow(c, SID, without(KEPT, PR_MISSING), reply=reply)
            if not step("F1 (%s): the compaction, the read and the audit spawn run, and the spawn is allowed" % short,
                        flow_why(f)):
                continue
            step("F1: the heading %r starts the MISSING list, so a rewrite that drops its PR %s is refused at Stop, naming it"
                 % (heading, PR_MISSING), rewrite_block_why(f["stop"], PR_MISSING))
        finally:
            c.cleanup()


def case_f2_rewrite_after_earlier_block_is_judged():
    """F2: the rewrite check judges a Stop that follows an earlier block (stop_hook_active true). The chain: the first
    Stop blocks for the audit, the audit spawns, and the rewrite drops the audit's MISSING PR. The next Stop, with
    stop_hook_active true, blocks naming it. The Stop after that, on the same unchanged handoff, passes: one block per
    chain. A rewrite that keeps every token then passes and clears the flag. Red on the old check, which skips every
    Stop with stop_hook_active true."""
    c = Case("f2-chain")
    try:
        f = rewrite_flow(c, SID, without(KEPT, PR_MISSING), chained=True)
        if not step("the compaction, the read and the audit spawn run, and the spawn is allowed", flow_why(f)):
            return
        step("the Stop before the audit spawn blocks for the audit", audit_block_why(f["first"]))
        step("F2: a rewrite that drops the audit's MISSING PR %s is refused at the Stop that follows an earlier block, "
             "naming it" % PR_MISSING, rewrite_block_why(f["stop"], PR_MISSING))
        step("F2: the next Stop, on the handoff unchanged since that block, passes",
             rewrite_passes_why(stop_at(c, SID, active=True)))
        put(c.handoff(SID), handoff_with(KEPT))
        step("F2: a rewrite that keeps every token passes the Stop that follows an earlier block",
             rewrite_passes_why(stop_at(c, SID, active=True)))
        step("F2: the passing Stop clears the rewrite flag",
             "" if not os.path.isfile(c.state("%s.rewrite" % SID)) else "the rewrite flag is still set after the pass")
    finally:
        c.cleanup()


def case_f3_closed_feedback_done_may_be_dropped():
    """F3, green control: a closed feedback id the audit lists under DONE (answered, closed or withdrawn) may go in the
    rewrite, so a rewrite that drops it passes Stop. Twin: the same id, listed under neither DONE nor STALE, is refused.
    Green on the old code, where the DONE list already frees the id. The brief's DONE wording is pinned in
    test_precompact_handoff.py."""
    head = ["MISSING", "- `%s` open PR with no line in the handoff" % PR_MISSING,
            "STALE", "- `%s` no longer standing" % BASE_FB_STALE,
            "DONE", "- `%s` merged" % BASE_PR_DONE]
    baseline = BASELINE + (BASE_FB_CLOSED,)
    c1 = Case("f3-done")
    try:
        f = rewrite_flow(c1, SID, KEPT, reply="\n".join(head + ["- `%s` answered" % BASE_FB_CLOSED, ""]),
                         baseline=baseline)
        if not step("the compaction, the read and the audit spawn run, and the spawn is allowed", flow_why(f)):
            return
        step("F3: a rewrite that drops %s, which the audit lists under DONE, passes Stop" % BASE_FB_CLOSED,
             rewrite_passes_why(f["stop"]))
    finally:
        c1.cleanup()
    c2 = Case("f3-twin")
    try:
        f = rewrite_flow(c2, SID, KEPT, reply="\n".join(head + [""]), baseline=baseline)
        if not step("the compaction, the read and the audit spawn run, and the spawn is allowed", flow_why(f)):
            return
        step("F3 twin: a rewrite that drops %s, listed under neither DONE nor STALE, is refused" % BASE_FB_CLOSED,
             rewrite_block_why(f["stop"], BASE_FB_CLOSED))
    finally:
        c2.cleanup()


def parse_audit_run(c, text):
    """parse_audit of `text`, run as the hook loads it: scratch copies of reread_check.py, swlshiv_precompaction.py and
    shared_names.py in one dir. Returns (parsed, why): why names the one cause when the run itself fails."""
    d = hook_dir(c, "parse_audit")
    code = "import json, sys; import reread_check as r; print(json.dumps(r.parse_audit(sys.stdin.read())))"
    proc = subprocess.run([sys.executable, "-c", code], cwd=d, input=text, capture_output=True, text=True,
                          env=c.env(), timeout=120)
    if proc.returncode != 0:
        return None, "parse_audit did not run: rc=%r err=%r" % (proc.returncode, tail(proc.stderr))
    return json.loads(proc.stdout.strip() or "null"), ""


def audit_reply_of(c, lines):
    """audit_reply of the transcript `lines`, written at SESSION_TRANSCRIPT in c.proj, run in a child process that
    loads the scratch copies of the hook (hook_dir). The path stays relative: audit_spawn accepts a spawn only when its
    prompt names the exact path that audit_reply is given. Returns (agent, parsed, why): `why` names the one cause when
    the child run itself fails."""
    write_transcript_at(c, lines)
    d = hook_dir(c, "audit_reply")
    code = ("import json, sys; sys.path.insert(0, %r); import reread_check as r; "
            "print(json.dumps(r.audit_reply(%r)))" % (d, SESSION_TRANSCRIPT))
    proc = subprocess.run([sys.executable, "-c", code], cwd=c.proj, capture_output=True, text=True,
                          env=c.env(), timeout=120)
    if proc.returncode != 0:
        return None, None, "audit_reply did not run: rc=%r err=%r" % (proc.returncode, tail(proc.stderr))
    try:
        agent, parsed = json.loads(proc.stdout.strip())
    except ValueError:
        return None, None, "audit_reply printed no (agent, parsed) pair: %r" % tail(proc.stdout)
    return agent, parsed, ""


def case_n1_prose_line_is_not_a_heading():
    """N1: a prose line that only starts with a heading word is no heading. In the reply MISSING, a token, then the prose
    line "Done reading the transcript", then a token, the prose line starts no DONE list, so the second token stays under
    MISSING. Red on the heading parser, whose DONE heading takes any words after the word."""
    c = Case("n1-prose")
    try:
        parsed, why = parse_audit_run(c, "MISSING\n- `#3900`\nDone reading the transcript\n- `#3901`\n")
        if not step("N1: parse_audit runs on the reply", why):
            return
        missing = (parsed or {}).get("MISSING", [])
        step("N1: the prose line `Done reading the transcript` is no heading, so `#3901` stays under MISSING; "
             "MISSING is %r, parsed %r" % (missing, parsed),
             "" if "#3901" in missing else "`#3901` is not under MISSING")
    finally:
        c.cleanup()


def case_n2_heading_count_with_words_is_a_heading():
    """N2: the heading `MISSING (2 items):` is a heading, so its tokens go under MISSING. Red on the heading parser, whose
    count takes digits only, so the line starts no list and `#3900` and `#3901` are never required."""
    c = Case("n2-count-words")
    try:
        parsed, why = parse_audit_run(c, "MISSING (2 items):\n- `#3900`\n- `#3901`\n")
        if not step("N2: parse_audit runs on the reply", why):
            return
        missing = (parsed or {}).get("MISSING", [])
        step("N2: the heading `MISSING (2 items):` starts the MISSING list, so `#3900` and `#3901` are under MISSING; "
             "MISSING is %r, parsed %r" % (missing, parsed),
             "" if ("#3900" in missing and "#3901" in missing) else "the tokens are not under MISSING")
    finally:
        c.cleanup()


def case_n3_f1_spellings_and_fence_lines_are_controls():
    """N3, green controls: the five F1 heading spellings still start the MISSING list, and a code-fence line is no heading.
    The fence lines "```" and "```text" parse to no list. A fence line under a MISSING heading starts no list of its
    own, so the token after it stays under MISSING. Green on the current heading parser."""
    row = "- `#3900` open PR with no line in the handoff"
    spellings = (("MISSING items:", row), ("MISSING (2):", row), ("Missing", row), ("missing", row),
                 ("MISSING: `#3900` open PR with no line in the handoff", None))
    c = Case("n3-controls")
    try:
        for heading, body in spellings:
            reply = "\n".join([heading] + ([body] if body else []) + [""])
            parsed, why = parse_audit_run(c, reply)
            if not step("N3: parse_audit runs on the heading %r" % heading, why):
                continue
            step("N3: the heading %r still starts the MISSING list, so `#3900` is under MISSING; parsed %r"
                 % (heading, parsed),
                 "" if "#3900" in (parsed or {}).get("MISSING", []) else "`#3900` is not under MISSING")
        for fence in ("```", "```text"):
            parsed, why = parse_audit_run(c, fence + "\n")
            if not step("N3: parse_audit runs on the fence line %r" % fence, why):
                continue
            step("N3: the code-fence line %r is no heading, so the reply has no list; parsed %r" % (fence, parsed),
                 "" if parsed is None else "parsed %r" % (parsed,))
        parsed, why = parse_audit_run(c, "MISSING\n```\n- `#3900`\n```\n")
        if step("N3: parse_audit runs on a fence under a MISSING heading", why):
            step("N3: a fence line under a MISSING heading starts no list, so `#3900` stays under MISSING; parsed %r"
                 % (parsed,),
                 "" if "#3900" in (parsed or {}).get("MISSING", []) else "`#3900` is not under MISSING")
    finally:
        c.cleanup()


def case_n4_differing_rewrite_is_blocked_again():
    """N4: a rewrite whose text differs from the blocked text, and still drops the audit's MISSING PR, is blocked again at a
    Stop with stop_hook_active true. The block stamps the flag with the blocked text's hash, so only an unchanged text
    passes that Stop. Green on the current check. Red under the mutant `seen = "blocked:"`, which passes every Stop
    that follows a block."""
    c = Case("n4-differs")
    try:
        f = rewrite_flow(c, SID, without(KEPT, PR_MISSING), chained=True)
        if not step("the compaction, the read and the audit spawn run, and the spawn is allowed", flow_why(f)):
            return
        step("N4: the Stop before the audit spawn blocks for the audit", audit_block_why(f["first"]))
        step("N4: a rewrite that drops the audit's MISSING PR %s is refused at the Stop after the audit" % PR_MISSING,
             rewrite_block_why(f["stop"], PR_MISSING))
        put(c.handoff(SID), handoff_with(without(KEPT, PR_MISSING)) + "Reworded: the same open items, said again.\n")
        step("N4: a rewrite that differs from the blocked text and still drops %s is blocked again at a Stop with "
             "stop_hook_active true" % PR_MISSING,
             rewrite_block_why(stop_at(c, SID, active=True), PR_MISSING))
    finally:
        c.cleanup()


def case_f6_missing_handoff_passes_and_keeps_flag():
    """F6, pinned as it is, green: with the handoff file gone at Stop, Stop passes and the rewrite flag stays set. The
    rewrite cannot be read, so it is not judged, and the flag waits for a Stop that can read it."""
    c = Case("f6-gone")
    try:
        post, rd = compact(c, SID)
        if not step("--post-compact and the Read exit 0", exit_why(post) or exit_why(rd)):
            return
        spawn = guard_call(c, SID, "Agent", AUDIT_SPAWN)
        if not step("the Audit: spawn is allowed", allowed_why(spawn)):
            return
        if not step("the audit spawn marks the audit flag sent, the hold", audit_sent(c, SID)):
            return
        write_transcript_at(c, [spawn_call("t1", AUDIT_SPAWN), spawn_result("t1", AUDIT_REPORT)])
        if not step("the next call, with the audit's report in the transcript, opens the hold: Bash is allowed",
                    allowed_why(guard_call(c, SID, "Bash", BASH))):
            return
        os.remove(c.handoff(SID))
        stop = stop_at(c, SID)
        step("F6: with the handoff file gone, Stop passes", rewrite_passes_why(stop))
        step("F6: with the handoff file gone, the rewrite flag stays set",
             "" if os.path.isfile(c.state("%s.rewrite" % SID)) else "the rewrite flag was cleared with no handoff read")
    finally:
        c.cleanup()


def case_audit_reply_skips_request_blob():
    """audit_reply skips a resumed session's api-request-blob record. The blob re-quotes the audit spawn's tool_use after
    the spawn's own result. Read as a new spawn, it wipes the reply and the background agent id, so audit_reply gives
    (None, None) and the Stop check takes the audit's reply for unreadable. Each blob check expects the reply the
    control reads from the same records without the blob."""
    c = Case("audit-reply-blob")
    try:
        lists = {"MISSING": [PR_MISSING], "STALE": [BASE_FB_STALE], "DONE": [BASE_PR_DONE]}
        call = spawn_call("tu-audit", AUDIT_SPAWN)
        launch = spawn_result("tu-audit", "Async agent launched", toolUseResult={
            "isAsync": True, "status": "async_launched", "agentId": AUDIT_AGENT, "outputFile": "/wave2/audit.output"})
        report = rec("user", [{"type": "text", "text": "<task-notification>\n<task-id>%s</task-id>\n<result>\n%s"
                                                       "</result>\n</task-notification>" % (AUDIT_AGENT, AUDIT_REPLY)}])
        blob = request_blob("tu-audit", AUDIT_SPAWN)

        sync_reply = spawn_result("tu-audit", AUDIT_REPLY)
        agent, parsed, why = audit_reply_of(c, [call, sync_reply])
        if not step("control: audit_reply runs on a sync spawn's reply", why):
            return
        check("control: the sync reply is read, with no agent id", (agent, parsed) == (None, lists),
              "audit_reply gave %r" % ((agent, parsed),))
        agent, parsed, why = audit_reply_of(c, [call, sync_reply, blob])
        if not step("blob: audit_reply runs with a request blob after a sync reply", why):
            return
        check("blob after a sync reply: audit_reply still reads the reply", (agent, parsed) == (None, lists),
              "the blob that re-quotes the spawn wiped the reply: audit_reply gave %r" % ((agent, parsed),))

        agent, parsed, why = audit_reply_of(c, [call, launch, report])
        if not step("control: audit_reply runs on a background spawn's report", why):
            return
        check("control: the background report is read, with the agent id", (agent, parsed) == (AUDIT_AGENT, lists),
              "audit_reply gave %r" % ((agent, parsed),))
        agent, parsed, why = audit_reply_of(c, [call, launch, blob, report])
        if not step("blob: audit_reply runs with a request blob after a background launch", why):
            return
        check("blob after a background launch: audit_reply still reads the agent and its report",
              (agent, parsed) == (AUDIT_AGENT, lists),
              "the blob that re-quotes the spawn wiped the agent id: audit_reply gave %r" % ((agent, parsed),))
    finally:
        c.cleanup()


# --------------------------------------------------------------------------- part 12
# The drop check (decision precompact-handoff, 17:19 CST Nov 26, 2026; pick 00:47 CST Dec 2, 2026). A baseline #N or
# fb- id may go in a rewrite when a proof shows it done. The proofs: GitHub REST shows the PR merged or closed, or the
# session's feedback inbox marks the feedback id closed. The guard gathers the proofs at the write, into <sid>.gone,
# while <sid>.rewrite exists. Stop judges the rewrite against the proofs and makes no REST call. A failed read, a 404, a
# #N on a line that names another repo, an unreadable inbox and an id with an open twin keep the id. No guard refuses a
# dropped token at the write; the rule handoff-item-desc is in the guard family file.

FULL_SECTIONS = ("Goal", "Working premises", "Where things stand", "Work in flight", "Next steps", "Files and commands")
PREMISE_LINE = "- P1 [ruling] Drops are proved by REST or the inbox. Source: owner, 2026-11-26, NO HOME YET, branch claude/x-1. Checked never.\n"
NO_LIST = "MISSING\n- none\nSTALE\n- none\nDONE\n- none\n"      # a readable audit reply that names no id
STEP_MISSING = "\n".join(["MISSING", "- `step:foo` open step with no line in the handoff",
                          "STALE", "- none", "DONE", "- none", ""])
# One line per drop-case token. The line holds its token and no other id of the drop cases, so a rewrite that drops a
# token drops exactly that line. #3844 names another owner/repo on its line; the local repo has it merged, so a
# wrong local lookup would drop it.
DROP_LINES = (
    ("#3840", "- `#3840` merged pull request line"),
    ("#3841", "- `#3841` closed, not merged, pull request line"),
    ("#3842", "- `#3842` pull request line that REST does not know"),
    ("#3843", "- `#3843` pull request line whose REST read fails"),
    ("#3873", "- `#3873` open pull request line"),
    ("#3844", "- `#3844` is the acme/widgets pull request, merged"),
    ("#959", "- `#959` on q_max main, the pull request to merge"),   # another repo of the owner, by its bare name
    ("#960", "- `#960` on %s, the pull request to merge" % GH_LOCAL_REPO),   # this repo, by its owner/name
    ("fb-1320-1", "- `fb-1320-1` feedback line, closed in the inbox"),
    ("fb-1321-2", "- `fb-1321-2` feedback line, closed once and open once"),
    ("fb-1322-3", "- `fb-1322-3` feedback line, not in the inbox"),
)
# #959 and #960 are merged in the local repo's REST answers, so a wrong local lookup of either frees its drop.
DROP_GH = {"#3840": GH_MERGED, "#3841": GH_CLOSED, "#3843": GH_FAILS, "#3844": GH_MERGED, "#3873": GH_OPEN,
           "#959": GH_MERGED, "#960": GH_MERGED}
INBOX_CLOSED = ("- fb-1320-1 [note] -> docs/notes/example.md [closed]\n"
                "- fb-1321-2 [note] -> docs/notes/a.md [closed]\n"
                "- fb-1321-2 [note] -> docs/notes/b.md\n")
NAMES_FOR_OWNER = ["example-repo", "q_max"]   # this repo's bare name, and a second repo of the same owner
NAMES_PAST_FIRST_PAGE = ["repo-%02d" % n for n in range(1, 31)] + ["q_max"]   # q_max is the 31st name
STAND_LINES = ("- `#3873` open pull request line", "- `#3874` open pull request line")
# A 295-character line: the bare name q_max sits past char 240, the cut the old PreCompact made. The control line has the
# same length and names no repo.
LONG_NAME_LINE = "- `#959` pull request to merge, " + "with its own words here, " * 10 + "on q_max main"
LONG_PLAIN_LINE = "- `#959` pull request to merge, " + "with its own words here, " * 10 + "on the default branch"
# 200 distinct ids, each on a line that names no repo, fill the id cap (IDS_KEPT = 200). #959 is the 201st id, past it.
CAP_FILLER = ["- `#%d` open work line with its own words here" % n for n in range(4001, 4201)]
CAP_PLAIN_959 = "- `#959` pull request to merge"


def tok_lines(tokens):
    """One line per token, with words beside it, as a handoff's Work in flight holds them."""
    return ["- `%s` line of work" % t for t in tokens]


def job_line(job):
    return "- `%s` background job, still running at the Stop" % job   # the live-job rule needs it in every rewrite


def full_handoff(work=(), stand=()):
    """A handoff with all six sections: each line of `work` under Work in flight, each of `stand` under Where things
    stand. The Working premises line is the same in every handoff a case writes, so no premise stamp changes."""
    bodies = {
        "Goal": "Fix the handoff drop check.\n",
        "Working premises": PREMISE_LINE,
        "Where things stand": "".join(line + "\n" for line in stand) or "Nothing standing.\n",
        "Work in flight": "".join(line + "\n" for line in work) or "Nothing in flight.\n",
        "Next steps": "The builder adds the check.\n",
        "Files and commands": "hooks/reread_check.py and hooks/guard_handoff.py.\n",
    }
    return "# Handoff\n\n" + "".join("## %s\n%s\n" % (name, bodies[name]) for name in FULL_SECTIONS)


def drop_base_text():
    return full_handoff(work=[line for _, line in DROP_LINES])


def drop_text(dropped):
    """The rewrite of a drop case: every line but those of the `dropped` tokens, and the running job's line."""
    return full_handoff(work=[line for tok, line in DROP_LINES if tok not in dropped] + [job_line(JOB_NEW)])


def write_inbox(c, sid, text):
    """The session's owner-feedback inbox, where local_time.inbox_paths puts it: <config>/handoffs/<sid>.inbox.md."""
    path = os.path.join(c.cfg, "handoffs", "%s.inbox.md" % sid)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def drop_flow(c, dropped, gh=DROP_GH, inbox=None, before_stop=None, base_text=None, rewrite_text=None, opened=()):
    """One compaction, an audit that names no id, and a guard-routed rewrite that drops the `dropped` lines. `base_text`
    and `rewrite_text` replace the handoff the compaction starts from and the rewrite the flow writes. `opened` lists
    the PR numbers the session opened before the compaction (rewrite_flow)."""
    gh_answers(c, gh)
    if inbox is not None:
        write_inbox(c, SID, inbox)
    return rewrite_flow(c, SID, (), reply=NO_LIST, full=True,
                        baseline_text=base_text if base_text is not None else drop_base_text(),
                        rewrite_text=rewrite_text if rewrite_text is not None else drop_text(dropped),
                        before_stop=before_stop, opened=opened)


# The PRs this session opened. After a compaction the rewrite must name each PR the session opened that GitHub still
# shows open. The create is a `gh pr create` call in the transcript before PreCompact, and the handoff never names that
# PR at PreCompact, so only this rule holds the id. A PR merged or closed is not required. A failed read keeps it required.
OPENED_COMMAND = "gh pr create --title opened --body opened"


def opened_command(repo=None):
    """The `gh pr create` the fixtures write: bare for a PR in this repo, with -R for a PR in `repo`."""
    return OPENED_COMMAND if repo is None else "gh pr create -R %s --title opened --body opened" % repo


class ApiCreate:
    """A Bash call that opens a PR with `gh api`, and what it printed. cwd is the folder its record names, if any."""

    def __init__(self, command, out, error=False, call_id="tu-api", cwd=None):
        self.command, self.out, self.error, self.id, self.cwd = command, out, error, call_id, cwd


def pr_create_lines(entry):
    """A `gh pr create` call and its result, as the transcript holds them. `entry` is a PR number in this repo, a (repo,
    number) pair for a PR in another repo, or a list of those: the PRs one Bash call opened, a `gh pr create` for each,
    joined with `&&`, and a result with each PR's URL on its own line, as the shell prints them. An ApiCreate is one Bash
    call with the command and the result it holds."""
    if isinstance(entry, ApiCreate):
        lines = [rec("assistant", [{"type": "tool_use", "id": entry.id, "name": "Bash",
                                    "input": {"command": entry.command, "description": "open the PR"}}]),
                 rec("user", [{"type": "tool_result", "tool_use_id": entry.id, "content": entry.out,
                               "is_error": entry.error}])]
        return lines if entry.cwd is None else [json.dumps(dict(json.loads(line), cwd=entry.cwd)) for line in lines]
    entries = entry if isinstance(entry, list) else [entry]
    pairs = [e if isinstance(e, tuple) else (GH_LOCAL_REPO, e) for e in entries]
    tu = "tu-open-%d" % pairs[0][1]
    command = " && ".join(opened_command(None if repo == GH_LOCAL_REPO else repo) for repo, _ in pairs)
    call = {"type": "tool_use", "id": tu, "name": "Bash", "input": {"command": command, "description": "open the PRs"}}
    result = {"type": "tool_result", "tool_use_id": tu,
              "content": "".join("https://github.com/%s/pull/%d\n" % (repo, number) for repo, number in pairs)}
    return [rec("assistant", [call]), rec("user", [result])]


def opened_scope(number, repo=None):
    """'' when stall_watch's create reader takes the fixture's `gh pr create` as a create that opens PR `number` in `repo`
    (this repo when None). A fixture the reader does not see would make a case red for no claim of the rule, so the scope
    step runs before the flow."""
    stall = importlib.import_module("stall_watch")
    events = [e for e in stall.track_events(opened_command(repo), "tu-open-%d" % number, "/work/checkout") if e[0] == "track"]
    kinds = [e[2] for e in events]
    if kinds != ["create"]:
        return "the reader takes the fixture's create of #%d as %r, not as a PR opened" % (number, kinds)
    got = events[0][3][1]
    return "" if got == repo else "the reader takes the fixture's create of #%d as made in %r, not in %r" % (number, got, repo)


def opened_scope_many(entries):
    """'' when stall_watch's create reader takes each PR of `entries` (pr_create_lines' forms) as one create, in order,
    made in its repo: a bare create for this repo, a -R create for another. Run on the one command the entries make."""
    pairs = [e if isinstance(e, tuple) else (GH_LOCAL_REPO, e) for e in entries]
    command = " && ".join(opened_command(None if repo == GH_LOCAL_REPO else repo) for repo, _ in pairs)
    stall = importlib.import_module("stall_watch")
    events = [e for e in stall.track_events(command, "tu-open-%d" % pairs[0][1], "/work/checkout") if e[0] == "track"]
    kinds = [e[2] for e in events]
    if kinds != ["create"] * len(pairs):
        return "the reader takes the fixtures' creates as %r, not as %d PRs opened" % (kinds, len(pairs))
    got = [e[3][1] for e in events]
    want = [None if repo == GH_LOCAL_REPO else repo for repo, _ in pairs]
    return "" if got == want else "the reader takes the creates as made in %r, not in %r" % (got, want)


def opened_rewrite(named=()):
    """A rewrite that drops no drop-base line: every line kept, the running job's line, and `named` lines more."""
    return full_handoff(work=[line for _, line in DROP_LINES] + [job_line(JOB_NEW)] + list(named))


def case_drop_merged_pr_may_go():
    """Fails on the old code. REST shows #3840 merged, so a rewrite that drops its line may go. The audit lists no id, so only
    the proof can free it: on main the rewrite is refused. The names list is the owner's known list, which the write reads."""
    c = Case("drop-merged")
    try:
        f = drop_flow(c, ("#3840",), gh=dict(DROP_GH, names=NAMES_FOR_OWNER))
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("a rewrite that drops #3840, which REST shows merged, passes Stop", rewrite_passes_why(f["stop"]))
    finally:
        c.cleanup()


def case_drop_closed_pr_may_go():
    """Fails on the old code. REST shows #3841 closed without a merge: the id may go, as a merged one may."""
    c = Case("drop-closed")
    try:
        f = drop_flow(c, ("#3841",), gh=dict(DROP_GH, names=NAMES_FOR_OWNER))
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("a rewrite that drops #3841, which REST shows closed, passes Stop", rewrite_passes_why(f["stop"]))
    finally:
        c.cleanup()


def case_drop_open_pr_is_kept():
    """GREEN control. #3873 is open: the drop is refused at Stop, and the block names it."""
    c = Case("drop-open")
    try:
        f = drop_flow(c, ("#3873",))
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("a rewrite that drops the open PR #3873 is refused at Stop", rewrite_block_why(f["stop"], "#3873"))
    finally:
        c.cleanup()


def case_drop_rest_failure_keeps():
    """GREEN control. The REST read of #3843 fails (HTTP 500): UNKNOWN, so the id is kept and the drop is refused."""
    c = Case("drop-rest-fails")
    try:
        f = drop_flow(c, ("#3843",))
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("a rewrite that drops #3843, whose REST read fails, is refused at Stop",
             rewrite_block_why(f["stop"], "#3843"))
    finally:
        c.cleanup()


def case_drop_unknown_pr_keeps():
    """GREEN control. REST answers 404 for #3842: no proof, so the id is kept and the drop is refused."""
    c = Case("drop-404")
    try:
        f = drop_flow(c, ("#3842",))
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("a rewrite that drops #3842, which REST answers 404 for, is refused at Stop",
             rewrite_block_why(f["stop"], "#3842"))
    finally:
        c.cleanup()


def case_drop_other_repo_line_keeps():
    """GREEN control. The line of #3844 names acme/widgets, so its #N is no local PR. REST has the local #3844 merged;
    a drop that reads the local repo would pass, so the refusal shows the proof was not taken from the local repo."""
    c = Case("drop-other-repo")
    try:
        f = drop_flow(c, ("#3844",))
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("a rewrite that drops #3844, a #N on a line that names another owner/repo, is refused at Stop",
             rewrite_block_why(f["stop"], "#3844"))
    finally:
        c.cleanup()


def case_drop_closed_inbox_fb_may_go():
    """Fails on the old code. The owner-feedback inbox marks fb-1320-1 closed, so a rewrite that drops its line may go."""
    c = Case("drop-fb-closed")
    try:
        f = drop_flow(c, ("fb-1320-1",), inbox=INBOX_CLOSED)
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("a rewrite that drops fb-1320-1, closed in the inbox, passes Stop", rewrite_passes_why(f["stop"]))
    finally:
        c.cleanup()


def case_drop_fb_with_open_twin_is_kept():
    """GREEN control. fb-1321-2 is closed on one inbox line and open on another: the open twin keeps it."""
    c = Case("drop-fb-twin")
    try:
        f = drop_flow(c, ("fb-1321-2",), inbox=INBOX_CLOSED)
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("a rewrite that drops fb-1321-2, with an open twin in the inbox, is refused at Stop",
             rewrite_block_why(f["stop"], "fb-1321-2"))
    finally:
        c.cleanup()


def case_drop_unreadable_inbox_keeps():
    """GREEN control. The inbox path is a folder, so the inbox cannot be read: fb-1320-1 is kept, and the drop is refused."""
    c = Case("drop-fb-unreadable")
    try:
        os.makedirs(os.path.join(c.cfg, "handoffs", "%s.inbox.md" % SID), exist_ok=True)
        f = drop_flow(c, ("fb-1320-1",))
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("a rewrite that drops fb-1320-1 with an unreadable inbox is refused at Stop",
             rewrite_block_why(f["stop"], "fb-1320-1"))
    finally:
        c.cleanup()


def case_stop_reads_proofs_not_rest():
    """Fails on the old code. The write proves #3840 merged. Then REST fails for every id before Stop. Stop passes on the proof
    the write gathered, and makes no gh call during Stop (the count is the same before and after)."""
    c = Case("stop-proofs")
    try:
        f = drop_flow(c, ("#3840",), gh=dict(DROP_GH, names=NAMES_FOR_OWNER),
                      before_stop=lambda cc: gh_answers(cc, {"#3840": GH_FAILS}))
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("Stop passes a drop that the write proved, with REST failing at Stop", rewrite_passes_why(f["stop"]))
        step("Stop makes no gh call (%d before, %d after)" % (f["calls"], f["calls_after"]),
             "" if f["calls_after"] == f["calls"] else "Stop made %d gh call(s)" % (f["calls_after"] - f["calls"]))
    finally:
        c.cleanup()


def case_stop_without_proof_refuses_with_no_gh_call():
    """GREEN control. A rewrite made with a plain put (no guard write, so no proof) drops #3840, which REST shows merged.
    Stop refuses it, and Stop makes no gh call."""
    c = Case("stop-no-proof")
    try:
        gh_answers(c, {"#3840": GH_MERGED})
        f = rewrite_flow(c, SID, KEPT, reply=NO_LIST)
        if not step("the compaction, the read and the audit spawn run, and the spawn is allowed", flow_why(f)):
            return
        step("a rewrite with no guard proof that drops #3840 is refused at Stop", rewrite_block_why(f["stop"], "#3840"))
        step("Stop made no gh call", "" if f["calls_after"] == f["calls"] == 0 else "gh calls: %r" % gh_calls(c))
    finally:
        c.cleanup()


def case_no_drop_costs_no_gh_call():
    """GREEN control, the cost pin. A rewrite that drops nothing asks REST for nothing, at the write or at Stop."""
    c = Case("cost-none")
    try:
        f = drop_flow(c, ())
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("a rewrite that drops nothing makes 0 gh calls (%d)" % len(gh_calls(c)),
             "" if not gh_calls(c) else "gh calls: %r" % gh_calls(c))
        step("and the rewrite passes Stop", rewrite_passes_why(f["stop"]))
    finally:
        c.cleanup()


def case_opened_open_pr_is_required():
    """Fails on the old code. The session opened #3880, and in the same Bash call acme/widgets #3894. GitHub shows both
    open, and the handoff never names either. The rewrite drops nothing, so only the opened-PR rule holds the ids: Stop
    refuses the rewrite, naming each. The old reader keeps only the last URL of a call, so #3880 is let go."""
    c = Case("opened-open")
    try:
        opened = [3880, ("acme/widgets", 3894)]
        f = drop_flow(c, (), gh={"#3880": GH_OPEN, "acme/widgets#3894": GH_OPEN}, opened=(opened,))
        if not step("the reader takes the two creates in one Bash call as PRs this session opened",
                    opened_scope_many(opened)):
            return
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("a rewrite that drops nothing is refused at Stop while #3880, an open PR the session opened, is not named",
             rewrite_block_why(f["stop"], "#3880"))
        step("a rewrite that drops nothing is refused at Stop while acme/widgets #3894, open, is not named",
             rewrite_block_why(f["stop"], "#3894"))
    finally:
        c.cleanup()


def case_opened_unknown_pr_is_required():
    """Fails on the old code. The session opened #3881, and its REST read fails (HTTP 500): UNKNOWN, so the PR stays
    required, as a dropped id with a failed read stays. The rewrite drops nothing, and Stop refuses it, naming #3881."""
    c = Case("opened-read-fails")
    try:
        f = drop_flow(c, (), gh={"#3881": GH_FAILS}, opened=(3881,))
        if not step("the reader takes the fixture's create of #3881 as a PR this session opened", opened_scope(3881)):
            return
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("a rewrite that drops nothing is refused at Stop while #3881, opened here with a failed read, is not named",
             rewrite_block_why(f["stop"], "#3881"))
    finally:
        c.cleanup()


def case_opened_named_pr_passes_with_no_read():
    """GREEN control, the cost pin. The session opened four PRs, all open on GitHub: #3882 and #3890 in this repo, and
    acme/widgets #3885 and #3891. The rewrite names each in a form the handoff may use: #3882 by its number, acme/widgets#3885
    by owner/repo and number, and #3890 and #3891 by their full URLs. Stop passes, and the flow makes no gh call: a PR the
    rewrite names is not read. The old code reads the two URLs, so the Stop step fails there."""
    c = Case("opened-named")
    try:
        opened = (3882, ("acme/widgets", 3885), 3890, ("acme/widgets", 3891))
        names = ["- `#3882` open pull request, opened by this session",
                 "- `acme/widgets#3885` open pull request in acme/widgets",
                 "- https://github.com/example-owner/example-repo/pull/3890 open pull request",
                 "- https://github.com/acme/widgets/pull/3891 open pull request in acme/widgets"]
        gh = {"#3882": GH_OPEN, "acme/widgets#3885": GH_OPEN, "#3890": GH_OPEN, "acme/widgets#3891": GH_OPEN}
        f = drop_flow(c, (), gh=gh, opened=opened, rewrite_text=opened_rewrite(names))
        if not step("the reader takes each of the four creates as a PR this session opened", opened_scope_many(list(opened))):
            return
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("a rewrite that names each open PR, by number, owner/repo number or full URL, passes Stop",
             rewrite_passes_why(f["stop"]))
        step("the flow makes no gh call (%d)" % len(gh_calls(c)),
             "" if not gh_calls(c) else "gh calls: %r" % gh_calls(c))
    finally:
        c.cleanup()


API_CREATE = "gh api -X POST repos/%s/pulls -f title='a b' -f head=x -f base=main -F draft=true" % GH_LOCAL_REPO
API_WIDGETS = API_CREATE.replace(GH_LOCAL_REPO, "acme/widgets")
API_SHA = "62b18d5820e623d60ba63e120b785b60113f17ec"
API_URL = "https://github.com/%s/pull/%d"
API_REFUSED = '{"message":"Validation Failed","status":"422"}'  # gh prints GitHub's answer with no newline after it


def case_opened_api_pr_is_required():
    """Fails on the old code. The session opened #3886 with `gh api -X POST repos/<repo>/pulls`, and GitHub shows it open.
    The handoff never names it, so Stop refuses the rewrite. The old scan reads no `gh api` create and lets it go."""
    c = Case("opened-api")
    try:
        made = ApiCreate(API_CREATE + " --jq '.number, .head.sha'", "3886\n%s\n" % API_SHA)
        f = drop_flow(c, (), gh={"#3886": GH_OPEN}, opened=(made,))
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("a rewrite that drops nothing is refused at Stop while #3886, opened with gh api, is not named",
             rewrite_block_why(f["stop"], "#3886"))
    finally:
        c.cleanup()


def api_made(*creates):
    """The PRs OpenedPRs.made holds after the scan of a transcript with these ApiCreate calls: sorted [(number, repo)]."""
    stall = importlib.import_module("stall_watch")
    c = Case("api-made")
    try:
        path = os.path.join(c.root, "scan.jsonl")
        with open(path, "w", encoding="utf-8") as f:
            for made in creates:
                lines = pr_create_lines(made)
                if not all(isinstance(json.loads(line), dict) for line in lines):
                    return "the fixture's lines are no transcript records"
                f.writelines(line + "\n" for line in lines)
        prs = stall.OpenedPRs()
        stall.scan_jobs(path, prs=prs)
        if prs.opened or prs.drafts:
            return "the create reached the CI wait's own PRs: %r %r" % (prs.opened, prs.drafts)
        return sorted((number, repo) for (number, _), repo in prs.made.items())
    finally:
        c.cleanup()


def case_api_create_forms():
    """Fails on the old code. Each form a `gh api` create prints gives its PR, in the repo the route names. A call that opens
    nothing, or whose number cannot be told, gives none: a wrong number would hold every later Stop."""
    here, widgets = GH_LOCAL_REPO, "acme/widgets"
    own = API_CREATE.replace(here, "{owner}/{repo}")
    body = json.dumps({"url": "https://api.github.com/repos/acme/widgets/pulls/41", "html_url": API_URL % (widgets, 41),
                       "number": 41, "body": "Follows " + API_URL % (widgets, 7), "comments": 0})
    good = (
        ("number and sha lines", API_CREATE + " --jq '.number, .head.sha'", "4011\n%s\n" % API_SHA, [("4011", here)]),
        ("the number alone", API_CREATE + " --jq .number", "4017", [("4017", here)]),
        ("a hash number line", API_CREATE + " --jq '\"#\\(.number) draft=\\(.draft)\"' 2>&1 | head -2", "#3929 draft=true",
         [("3929", here)]),
        ("a URL in a line", API_WIDGETS + " --jq '\"\\(.number) \\(.html_url)\"'", "39 " + API_URL % (widgets, 39),
         [("39", widgets)]),
        ("a small object", API_CREATE + " --jq '{n:.number,head:.head.sha,draft:.draft}'",
         '{"draft":true,"head":"%s","n":3997}' % API_SHA, [("3997", here)]),
        ("the whole answer, whose body cites another PR", API_WIDGETS, body, [("41", widgets)]),
        ("fields and no method", API_CREATE.replace("-X POST ", "") + " --jq .number", "4018", [("4018", here)]),
        ("a renamed repo: the URL's repo wins", API_WIDGETS + " --jq .html_url", API_URL % ("acme/gadgets", 40),
         [("40", "acme/gadgets")]),
        ("the API's full address", API_WIDGETS.replace("repos/", "https://api.github.com/repos/") + " --jq .number", "43",
         [("43", widgets)]),
        ("the folder's own repo", API_CREATE.replace(here, "{owner}/{repo}") + " --jq .number", "44", [("44", None)]),
        ("the folder's own repo, old form", API_CREATE.replace(here, ":owner/:repo") + " --jq .number", "50", [("50", None)]),
        ("the number and the sha on one line", API_CREATE + " --jq '\"\\(.number) \\(.head.sha)\"'", "51 %s" % API_SHA,
         [("51", here)]),
        ("another call that failed before it, with the URL", "gh api repos/o/r/git/ref/heads/x; " + API_WIDGETS + " --jq .html_url",
         "%sgh: Not Found (HTTP 404)\n%s" % (API_REFUSED, API_URL % (widgets, 52)), [("52", widgets)]),
        ("a variable route, with the URL", API_CREATE.replace(here, "$R") + " --jq .html_url", API_URL % (widgets, 45),
         [("45", widgets)]),
        ("a commit before it, the number", "git commit -m m && git push && " + API_CREATE + " --jq .number",
         "[x 1a2b3c4] m\n 1 file changed, 2 insertions(+)\n46\n", [("46", here)]),
        ("a commit before it, the URL", "git commit -m m && " + API_WIDGETS + " --jq .html_url",
         "[x 1a2b3c4] m\n 1 file changed, 2 insertions(+)\n%s\n" % (API_URL % (widgets, 47)), [("47", widgets)]),
        ("a word count before it", "wc -l body.md && " + API_CREATE + " --jq .number", "12 body.md\n48\n", [("48", here)]),
        ("other output with no number of its own", "git push origin x && " + API_CREATE + " --jq .number",
         "branch 'x' set up to track 'origin/x'.\n540\n", [("540", here)]),
        ("an object with the answer's id beside the number", API_CREATE + " --jq '{id:.id,n:.number}'",
         '{"id":2938472934,"n":4011}', [("4011", here)]),
        ("another folder's own repo, with the URL", "cd ../w && " + own + " --jq .html_url",
         API_URL % (widgets, 53), [("53", widgets)]),
    )
    for name, command, out, want in good:
        got = api_made(ApiCreate(command, out))
        step("gh api create, %s: opens %r" % (name, want), "" if got == want else "got %r" % (got,))
    none = (
        ("a read of the pulls list", "gh api 'repos/%s/pulls?state=open' --jq '.[].number'" % here, "4011", False),
        ("a PATCH of one PR", "gh api -X PATCH repos/%s/pulls/4011 -f title=x --jq .number" % here, "4011", False),
        ("a create that failed", API_CREATE + " --jq .number", "gh: Validation Failed (HTTP 422)", True),
        ("a create that failed in a pipe, after a commit", "git commit -m m; " + API_CREATE + " --jq .number 2>&1 | tail -2",
         " 1 file changed, 2 insertions(+)\n%sgh: Validation Failed (HTTP 422)" % API_REFUSED, False),
        ("a create that failed in a pipe, after a number", "echo 12; " + API_CREATE + " --jq .number 2>&1 | tail -3",
         "12\n%sgh: Validation Failed (HTTP 422)" % API_REFUSED, False),
        ("a create that met a server error, after a number", "echo 12; " + API_CREATE + " --jq .number 2>&1 | tail -3",
         "12\n<html>Bad Gateway</html>gh: HTTP 502", False),
        ("a create with no network, after a number", "echo 12; " + API_CREATE + " --jq .number 2>&1 | tail -3",
         "12\nerror connecting to api.github.com\ncheck your internet connection", False),
        ("a number for a repo that is a variable", API_CREATE.replace(here, "$R") + " --jq .number", "49", False),
        ("a create whose answer is an error", API_CREATE, '{"message":"Validation Failed","status":"422"}', False),
        ("a quoted create", "echo \"%s\"" % API_CREATE.replace("'", ""), "4011", False),
        ("two numbers for one create", "echo 12; " + API_CREATE + " --jq .number", "12\n4011\n", False),
        ("an object with only the answer's id", API_CREATE + " --jq '{id:.id}'", '{"id":2938472934}', False),
        ("the number alone, for another folder's own repo", "cd ../w && " + own + " --jq .number", "54", False),
        ("the number alone, for another folder's own repo, in a subshell", "(cd ../w && " + own + " --jq .number)", "55", False),
        ("the number alone, after a popd", "popd && " + own + " --jq .number", "56", False),
        ("an object with two numbers", API_CREATE + " --jq '{number:.id,n:.number}'", '{"id":9,"n":4011}', False),
    )
    for name, command, out, error in none:
        got = api_made(ApiCreate(command, out, error))
        step("%s opens no PR" % name, "" if got == [] else "got %r" % (got,))
    got = api_made(ApiCreate(API_CREATE + " --jq .number && " + API_WIDGETS + " --jq .html_url",
                             "4020\n%s\n" % (API_URL % (widgets, 42))))
    want = [("4020", here), ("42", widgets)]
    step("two creates in one call open both", "" if got == want else "got %r" % (got,))
    got = api_made(ApiCreate("cd /w/repo && " + own + " --jq .number", "57", cwd="/w/repo"))
    step("a cd to the folder the call is in opens its PR", "" if got == [("57", None)] else "got %r" % (got,))


def case_opened_done_pr_may_go():
    """GREEN control. The session opened #3883, merged, and #3884, closed without a merge. GitHub shows both done, so
    neither is required: a rewrite that drops nothing passes Stop."""
    c = Case("opened-done")
    try:
        f = drop_flow(c, (), gh={"#3883": GH_MERGED, "#3884": GH_CLOSED}, opened=(3883, 3884))
        if not step("the reader takes the fixtures' creates of #3883 and #3884 as PRs this session opened",
                    opened_scope(3883) or opened_scope(3884)):
            return
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("a rewrite that drops nothing passes Stop, with the merged #3883 and the closed #3884 the session opened",
             rewrite_passes_why(f["stop"]))
    finally:
        c.cleanup()


def case_opened_other_repo_pr_is_required():
    """Fails on the old code. The session opened acme/widgets #3885 with `gh pr create -R acme/widgets`, and GitHub shows it
    open there. The rewrite names only the bare `#3885`, which is this repo's number, so it does not name acme's PR: Stop
    refuses it, and the block names acme/widgets. The old code reads the bare token as naming the PR and lets it go. A read
    in this repo would find this repo's #3885 merged, so the PR must be read in its own repo."""
    c = Case("opened-other-repo")
    try:
        f = drop_flow(c, (), gh={"#3885": GH_MERGED, "acme/widgets#3885": GH_OPEN}, opened=(("acme/widgets", 3885),),
                      rewrite_text=opened_rewrite(["- `#3885` pull request in this repo"]))
        if not step("the reader takes the fixture's create of acme/widgets #3885 as a PR this session opened",
                    opened_scope(3885, "acme/widgets")):
            return
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("a rewrite that names only the bare #3885 is refused at Stop, since that is not acme/widgets #3885",
             rewrite_block_why(f["stop"], "#3885"))
        step("the block names acme/widgets, the repo of the PR it refuses", rewrite_block_why(f["stop"], "acme/widgets"))
    finally:
        c.cleanup()


class StepClock(object):
    """A synthetic clock for read_pr_states: monotonic() moves 10 seconds a call, from 0, so a total time on the reads is
    spent after two of them, with no wait on a real clock. time() is a fixed moment. Every other attribute is the real
    time module's."""

    def __init__(self):
        self.ticks = itertools.count(0, 10)  # next() is atomic under the GIL, so the read threads share one count

    def monotonic(self):
        return next(self.ticks)

    def time(self):
        return 1800000000.0

    def __getattr__(self, name):
        return getattr(time, name)


def load_reread_check():
    """(module, why): hooks/reread_check.py loaded from the file under test (READ_CHECK). why is "" after a load."""
    try:
        spec = importlib.util.spec_from_file_location("reread_check_under_test", READ_CHECK)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    except Exception as e:
        return None, "cannot load %s: %s" % (READ_CHECK, e)
    if not hasattr(module, "read_pr_states") or getattr(module, "ph", None) is None:
        return None, "%s has no read_pr_states, or no swlshiv_precompaction import" % READ_CHECK
    return module, ""


def read_pr_states_in_process(c, numbers, max_ids, clock=None):
    """read_pr_states, called in this process under case c's stand-in gh, on `clock` for both modules that read the time
    (None: the real clock). -> (states, reads, why): states is the call's result, reads the PR numbers the stand-in got,
    in call order. why names a failed load, and is "" after a load."""
    module, why = load_reread_check()
    if why:
        return None, [], why
    before = len(gh_calls(c))
    with mock.patch.dict(os.environ, c.env(), clear=True), mock.patch.object(module, "time", clock or time), \
            mock.patch.object(module.ph, "time", clock or time):
        states = module.read_pr_states(numbers, c.proj, max_ids=max_ids)
    reads = [int(GH_STUB.key_of(argv)[1]) for argv in gh_calls(c)[before:] if pr_read(argv)]
    return states, reads, ""


def pr_read_cap_row():
    """The cap row. 30 merged PRs, passed in descending order, with max_ids 5. The call reads the first 5 numbers passed and no
    more, and each number past the cap stays None. An empty list reads nothing."""
    c = Case("pr-read-cap")
    try:
        numbers = list(reversed(range(5000, 5030)))
        gh_answers(c, {"#%d" % n: GH_MERGED for n in numbers})
        empty, empty_reads, why = read_pr_states_in_process(c, [], 5)
        if not step("reread_check.read_pr_states is called from the file under test", why):
            return
        step("an empty list reads no PR and returns {}", "" if empty == {} and not empty_reads else
             "result %r, reads %r" % (empty, empty_reads))
        states, reads, why = read_pr_states_in_process(c, numbers, 5)
        step("the cap reads the first 5 numbers passed, and no more (%d read)" % len(reads),
             "" if sorted(reads) == sorted(numbers[:5]) else "reads: %r" % sorted(reads))
        expect = {n: ("MERGED" if i < 5 else None) for i, n in enumerate(numbers)}
        wrong = {n: states.get(n) for n in numbers if states.get(n) != expect[n]}
        step("a number the cap reads is MERGED, and one past it is None", "" if not wrong else "states: %r" % wrong)
    finally:
        c.cleanup()


def pr_read_no_total_row():
    """The no-total row. The same 30 merged PRs, max_ids 30, on the synthetic clock, which moves 10 seconds a call: every
    number is read and is MERGED, however long the reads take in all. A failed read, which is no hung read, ends no group:
    30 numbers that each answer HTTP 500 are all asked."""
    c = Case("pr-read-no-total")
    try:
        numbers = list(reversed(range(5000, 5030)))
        gh_answers(c, {"#%d" % n: GH_MERGED for n in numbers})
        states, reads, why = read_pr_states_in_process(c, numbers, 30, clock=StepClock())
        if not step("reread_check.read_pr_states is called from the file under test", why):
            return
        step("30 reads that pass 30 seconds in all are all made (%d made)" % len(reads),
             "" if len(reads) == 30 else "reads: %r" % reads)
        step("every number read is MERGED", "" if all(states.get(n) == "MERGED" for n in numbers) else
             "states: %r" % states)
        gh_answers(c, {"#%d" % n: GH_FAILS for n in numbers})
        _states, reads, _why = read_pr_states_in_process(c, numbers, 30)
        step("a failed read ends no group: all 30 failing numbers are asked (%d asked)" % len(reads),
             "" if len(reads) == 30 else "reads: %r" % reads)
    finally:
        c.cleanup()


def _is_gh(args):
    return os.path.basename(str(args[0])).lower().split(".")[0] == "gh"


def pr_read_hung_row():
    """The hung rows, on the real hang stop with a short window (testing/silent_child.py). The first hung read ends the
    group: of 10 numbers only the reads already running were started, and each number is unknown. Across repos, a hung
    read in the first repo means the second is not read, and both pull requests stay required."""
    c = Case("pr-read-hung")
    try:
        module, why = load_reread_check()
        if not step("reread_check.read_pr_states is called from the file under test", why):
            return
        numbers = list(range(5000, 5010))
        with mock.patch.dict(os.environ, c.env(), clear=True), silent_child(_nowindow, _is_gh) as reached:
            states = module.read_pr_states(numbers, c.proj, max_ids=len(numbers))
        step("a hung gh ends the group: at most the %d reads already running start (%d started)"
             % (module.PROOF_WORKERS, len(reached)),
             "" if 0 < len(reached) <= module.PROOF_WORKERS else "started: %d" % len(reached))
        step("every number of a hung group is unknown", "" if states == {n: None for n in numbers} else
             "states: %r" % states)
        opened = [("101", "acme/widgets"), ("102", "acme/gears")]
        with mock.patch.dict(os.environ, c.env(), clear=True), silent_child(_nowindow, _is_gh) as reached:
            found = module.open_opened(opened, "", set(), c.proj)
        step("a hung read in one repo ends the group: the next repo is not read (%d reads)" % len(reached),
             "" if len(reached) == 1 else "started: %d" % len(reached))
        step("both unread pull requests stay required",
             "" if sorted(found) == ["acme/gears#102", "acme/widgets#101"] else "required: %r" % found)
    finally:
        c.cleanup()


def repo_names_window_row():
    """The repo-names read stops on the hook's silence window, not on a total: a read that takes 15 synthetic seconds and
    answers is used."""
    c = Case("repo-names-window")
    try:
        module, why = load_reread_check()
        if not step("reread_check.repo_names is called from the file under test", why):
            return
        ci_wake = importlib.import_module("ci_wake")
        given = []

        def gh(args, cwd, timeout=ci_wake.READ_TIMEOUT, hang=None):
            given.append(hang)
            if hang is None and timeout < 15:
                raise ci_wake.Unknown("timed out")
            return 0, json.dumps([{"name": "Other"}]), ""

        with mock.patch.object(ci_wake, "gh", gh):
            names = module.repo_names(("acme", "widgets"), c.proj)
        step("a repo list that takes 15 s and answers is used", "" if names == {"other"} else "names: %r" % names)
        want = limits.limit("hook-read-silence-seconds")
        step("the repo list read gets the hook's silence window", "" if given == [want] else "hang given: %r" % given)
    finally:
        c.cleanup()


def case_drop_asks_once_per_distinct_id():
    """A cost pin, green on the old code and on the fix. A rewrite that drops two distinct PRs asks REST once for each, and
    no id twice. The repo-names read is not counted here: case_stand_and_names_reads_are_the_only_calls pins it. The PR read
    behind it, read_pr_states in hooks/reread_check.py, has one count limit: past max_ids a number is not read. It has no
    total time: each read stops on the hook's silence window, and the first hung read ends the group. A number not read
    stays None, never a state."""
    c = Case("cost-two")
    try:
        f = drop_flow(c, ("#3840", "#3841"))
        if step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            reads = [argv for argv in gh_calls(c) if pr_read(argv)]
            step("two dropped PRs make two PR reads at the write (%d made)" % len(reads),
                 "" if len(reads) == 2 else "PR reads: %r" % reads)
            step("no id is asked twice", "" if len({json.dumps(a) for a in reads}) == len(reads) else "a repeated read: %r" % reads)
        pr_read_cap_row()
        pr_read_no_total_row()
        pr_read_hung_row()
        repo_names_window_row()
    finally:
        c.cleanup()


def case_stand_merged_pr_warns_not_refuses():
    """Fails on the old code. #3840 is merged and kept under Where things stand, inside the rewrite window: the write is allowed
    and carries a systemMessage that names it. A warning, not a refusal."""
    c = Case("stand-merged")
    try:
        gh_answers(c, {"#3840": GH_MERGED})
        f = rewrite_flow(c, SID, (), reply=NO_LIST, full=True, baseline_text=drop_base_text(),
                         rewrite_text=full_handoff(work=[line for tok, line in DROP_LINES if tok != "#3840"]
                                                   + [job_line(JOB_NEW)],
                                                   stand=["- `#3840` merged pull request line"]))
        if not step("the plain call opens the window and the stand write runs", flow_why(f)):
            return
        decision, reason, msg = guard_verdict(f["write"])
        step("a kept merged #N under Where things stand is allowed, not refused",
             "" if decision == "allow" else "%s: %s" % (decision, reason[:80]))
        step("and it carries a systemMessage that names #3840",
             "" if "#3840" in msg else "no systemMessage naming #3840: %r" % tail(msg))
    finally:
        c.cleanup()


def case_stand_unknown_pr_does_not_warn():
    """GREEN control. The REST read of the stand #N fails: UNKNOWN, so the write is allowed with no warning."""
    c = Case("stand-unknown")
    try:
        gh_answers(c, {"#3840": GH_FAILS})
        f = rewrite_flow(c, SID, (), reply=NO_LIST, full=True, baseline_text=drop_base_text(),
                         rewrite_text=full_handoff(work=[line for tok, line in DROP_LINES if tok != "#3840"]
                                                   + [job_line(JOB_NEW)],
                                                   stand=["- `#3840` merged pull request line"]))
        if not step("the plain call opens the window and the stand write runs", flow_why(f)):
            return
        decision, reason, msg = guard_verdict(f["write"])
        step("the write is allowed", "" if decision == "allow" else "%s: %s" % (decision, reason[:80]))
        step("and carries no warning", "" if not msg else "a systemMessage: %r" % tail(msg))
    finally:
        c.cleanup()


def case_stand_warning_is_inside_the_window_only():
    """GREEN control. Outside a rewrite window, the same merged #N under Where things stand gets no warning."""
    c = Case("stand-outside")
    try:
        gh_answers(c, {"#3840": GH_MERGED})
        text = full_handoff(stand=["- `#3840` merged pull request line"])
        verdict = guard_verdict(guard_proc(c, SID, "Write", {"file_path": c.handoff(SID), "content": text}))
        step("the write outside a window is allowed", "" if verdict[0] == "allow" else "%s: %s" % verdict[:2])
        step("and carries no warning", "" if not verdict[2] else "a systemMessage: %r" % tail(verdict[2]))
    finally:
        c.cleanup()


def case_step_hyphen_slug_is_not_held_by_its_prefix():
    """Fails on the old code, one cause. The audit's MISSING list names `step:foo`. The rewrite holds only `step:foo-bar`, a
    different id. Stop must refuse. On main, _held reads `step:foo` inside `step:foo-bar` as held, so Stop passes."""
    c = Case("step-hyphen")
    try:
        f = rewrite_flow(c, SID, (), reply=STEP_MISSING, full=True, baseline_text=full_handoff(),
                         rewrite_text=full_handoff(work=["- `step:foo-bar` open step with its own words here",
                                                         job_line(JOB_NEW)]))
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("a rewrite that holds only step:foo-bar is refused at Stop for the MISSING step:foo",
             rewrite_block_why(f["stop"], "step:foo"))
    finally:
        c.cleanup()


def case_step_missing_id_is_refused():
    """GREEN control. The rewrite holds neither step id, so the MISSING step:foo is refused as it should be."""
    c = Case("step-missing")
    try:
        f = rewrite_flow(c, SID, (), reply=STEP_MISSING, full=True, baseline_text=full_handoff(),
                         rewrite_text=full_handoff(work=["- `step:bar-baz` open step with its own words here",
                                                         job_line(JOB_NEW)]))
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("a rewrite that holds neither step id is refused at Stop for the MISSING step:foo",
             rewrite_block_why(f["stop"], "step:foo"))
    finally:
        c.cleanup()


def case_precompact_state_holds_step_and_lane_ids():
    """Fails on the old code. PreCompact keeps the handoff's step:, lane: and plan: ids in state.json, as it keeps #N and fb-
    ids. The plan is on disk, so the id is one a rewrite may not drop (the plan cases below)."""
    c = Case("state-step-lane")
    try:
        put_record_plan(c.proj)
        put(c.handoff(SID), full_handoff(work=["- `step:foo-bar` open step with its own words here",
                                               "- `lane:lane-one` lane with its own words here", PLAN_LINE]))
        write_transcript_at(c, [rec("user", [{"type": "text", "text": "hello"}])])
        pre = pre_compact_at(c, SID)
        if not step("PreCompact exits 0", exit_why(pre)):
            return
        raw = state_json(c, SID)
        if not step("state.json records a good digest run (ok true)",
                    "" if (json_or_none(raw) or {}).get("ok") is True else "state.json: %r" % tail(raw, 120)):
            return
        tokens = state_tokens(c, SID)
        for token in ("step:foo-bar", "lane:lane-one", PLAN_POINTER):
            step("state.json tokens hold the baseline id %s" % token,
                 "" if tokens is not None and token in tokens else "state.json tokens %r lack %s" % (tokens, token))
    finally:
        c.cleanup()


def case_audit_brief_asks_for_step_and_lane_ids():
    """Fails on the old code. The audit brief names step: and lane: ids among the tokens each list item carries."""
    c = Case("brief-step-lane")
    try:
        proc = c.run(PRECOMPACT, "--audit-brief", {"session_id": SID, "hook_event_name": "PreCompact",
                                                    "transcript_path": SESSION_TRANSCRIPT, "cwd": c.proj})
        if not step("--audit-brief exits 0", exit_why(proc)):
            return
        for token in ("`step:", "`lane:"):
            step("the audit brief asks for %s ids" % token,
                 "" if token in proc.stdout else "the brief does not name %s" % token)
    finally:
        c.cleanup()


def case_foreign_bare_name_line_keeps_its_pr():
    """Fails on the old code. #959 sits on a line that names q_max, another repo of the owner, by its bare name. The names
    read marks that line foreign, so no local read frees the drop. On the old code the local read shows #959 merged, and
    Stop passes the drop."""
    c = Case("bare-name")
    try:
        f = drop_flow(c, ("#959",), gh=dict(DROP_GH, names=NAMES_FOR_OWNER))
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("a rewrite that drops #959, on a line that names q_max by its bare name, is refused at Stop",
             rewrite_block_why(f["stop"], "#959"))
    finally:
        c.cleanup()


def case_foreign_bare_name_past_first_page_keeps_its_pr():
    """Fails on the old code. q_max is the 31st name the owner holds. gh repo list shows 30 names by default, so the names
    read must ask for the whole list. A read of the first page misses q_max, the line is no foreign line, and the local read
    frees #959."""
    c = Case("bare-name-page")
    try:
        f = drop_flow(c, ("#959",), gh=dict(DROP_GH, names=NAMES_PAST_FIRST_PAGE))
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("a rewrite that drops #959, on a line that names q_max, the 31st name, is refused at Stop",
             rewrite_block_why(f["stop"], "#959"))
    finally:
        c.cleanup()


def case_long_line_name_past_cut_keeps_its_pr():
    """Fails on the old code. #959's line is 295 characters and names q_max past char 240, the cut the old PreCompact stores.
    The stored line names no other repo, so the local read, which shows #959 merged, frees the drop. The write judges the
    whole line, every distinct word, so q_max is found and the id is kept (decision precompact-handoff, 17:19 CST Nov 26,
    2026 and the Sim Manager pick, 00:47 CST Dec 2, 2026: UNKNOWN keeps the id)."""
    c = Case("long-name")
    try:
        if not step("the fixture's bare name sits past the 240-character cut",
                    "" if len(LONG_NAME_LINE) > 240 and LONG_NAME_LINE.find("q_max") >= 240 else "the name is inside the cut"):
            return
        f = drop_flow(c, ("#959",), gh=dict(DROP_GH, names=NAMES_FOR_OWNER),
                      base_text=full_handoff(work=[LONG_NAME_LINE]), rewrite_text=full_handoff(work=[job_line(JOB_NEW)]))
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("a rewrite that drops #959, on a line whose bare name q_max sits past the cut, is refused at Stop",
             rewrite_block_why(f["stop"], "#959"))
    finally:
        c.cleanup()


def case_long_line_plain_name_may_go():
    """GREEN control, the same length. The 295-character line names no other repo at all, so the write reads it whole and the
    merged #959 may go. Only the name past the cut decides the case above, not the length."""
    c = Case("long-plain")
    try:
        f = drop_flow(c, ("#959",), gh=dict(DROP_GH, names=NAMES_FOR_OWNER),
                      base_text=full_handoff(work=[LONG_PLAIN_LINE]), rewrite_text=full_handoff(work=[job_line(JOB_NEW)]))
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("a rewrite that drops #959, on a long line that names no other repo, passes Stop",
             rewrite_passes_why(f["stop"]))
    finally:
        c.cleanup()


def case_unstored_line_keeps_its_pr():
    """Fails on the old code. #959 is the 201st distinct id, past the cap of 200 ids (IDS_KEPT), so PreCompact stores no entry
    for it. An id with no entry is UNKNOWN, so it is kept and a rewrite that drops it is refused at Stop. On the old code,
    where the cap was 120 lines, #959's line is unstored and the local read frees the drop. The names read answers the
    owner's names, so an absent read cannot be the reason for the block."""
    c = Case("unstored")
    try:
        f = drop_flow(c, ("#959",), gh=dict(DROP_GH, names=NAMES_FOR_OWNER), base_text=full_handoff(work=CAP_FILLER + [CAP_PLAIN_959]),
                      rewrite_text=full_handoff(work=CAP_FILLER + [job_line(JOB_NEW)]))
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("a rewrite that drops #959, the line past the cap that PreCompact did not store, is refused at Stop",
             rewrite_block_why(f["stop"], "#959"))
    finally:
        c.cleanup()


def case_stored_line_plain_name_may_go():
    """GREEN control. The same merged #959, on the first line that holds a #N, is stored, names no other repo, and may go.
    Only the position past the cap separates this case from the one above. The names read answers the owner's names: an
    absent read keeps the id (UNKNOWN), which would block this case for a reason that is not the position."""
    c = Case("stored")
    try:
        f = drop_flow(c, ("#959",), gh=dict(DROP_GH, names=NAMES_FOR_OWNER), base_text=full_handoff(work=[CAP_PLAIN_959] + CAP_FILLER),
                      rewrite_text=full_handoff(work=CAP_FILLER + [job_line(JOB_NEW)]))
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("a rewrite that drops #959, stored on its own line, passes Stop", rewrite_passes_why(f["stop"]))
    finally:
        c.cleanup()


def case_names_read_failure_keeps_the_id():
    """Fails on the old code. The names read fails, so the write cannot tell whether q_max, which the line of #959 names,
    is another repo of the owner. UNKNOWN keeps the id (decision precompact-handoff, 17:19 CST Nov 26, 2026 and
    the Sim Manager pick, 00:47 CST Dec 2, 2026). The old code reads the local #959 as merged and passes Stop. The
    known-empty control is case_empty_names_read_keeps_today_rule."""
    c = Case("names-fail")
    try:
        f = drop_flow(c, ("#959",), gh=dict(DROP_GH, names={"fail": "HTTP 500: server error"}))
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("a rewrite that drops #959 is refused at Stop when the names read fails", rewrite_block_why(f["stop"], "#959"))
    finally:
        c.cleanup()


def case_empty_names_read_keeps_today_rule():
    """GREEN control, the empty state. The owner's names list is empty, so no line names another repo, and the drop of #959
    passes Stop on the local read, as it does on the old code."""
    c = Case("names-empty")
    try:
        f = drop_flow(c, ("#959",), gh=dict(DROP_GH, names=[]))
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("a rewrite that drops #959 passes Stop when the names list is empty", rewrite_passes_why(f["stop"]))
    finally:
        c.cleanup()


def case_line_naming_this_repo_keeps_its_pr_provable():
    """Fails on the old code. #960 sits on a line that names this repo (GH_LOCAL_REPO, the repo GH_REPO names). That line is
    no other repo's, so the local read, which shows #960 merged, frees the drop. The old code reads the owner/name pair as
    another repo, and refuses the drop at Stop."""
    c = Case("self-line")
    try:
        f = drop_flow(c, ("#960",), gh=dict(DROP_GH, names=NAMES_FOR_OWNER))
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("a rewrite that drops #960, on a line that names this repo, passes Stop",
             rewrite_passes_why(f["stop"]))
    finally:
        c.cleanup()


def case_stand_and_names_reads_are_the_only_calls():
    """Fails on the old code, the cost pin. A rewrite that keeps two #N under Where things stand and drops nothing makes the
    two stand reads and one names read across the whole flow, and no other gh call. The old code makes no names read."""
    c = Case("cost-stand")
    try:
        gh = dict(DROP_GH, names=NAMES_FOR_OWNER)
        gh["#3874"] = GH_OPEN
        gh_answers(c, gh)
        f = rewrite_flow(c, SID, (), reply=NO_LIST, full=True, baseline_text=full_handoff(stand=STAND_LINES),
                         rewrite_text=full_handoff(work=[job_line(JOB_NEW)], stand=STAND_LINES))
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        calls = gh_calls(c)
        reads = [argv for argv in calls if pr_read(argv)]
        others = [argv for argv in calls if not pr_read(argv)]
        step("the two stand #N make two PR reads (%d made)" % len(reads), "" if len(reads) == 2 else "PR reads: %r" % reads)
        step("the one names read is the only other gh call (%d made)" % len(others),
             "" if len(others) == 1 else "other gh calls: %r" % others)
    finally:
        c.cleanup()


def missing_reply(token):
    """An audit reply that lists `token` as its one MISSING item, with empty STALE and DONE lists."""
    return "\n".join(["MISSING", "- `%s` the token the rewrite must keep" % token, "STALE", "- none", "DONE", "- none", ""])


def case_fb_suffix_holds_its_feedback_id():
    """The kept id of `fb-0102-3-x` is `fb-0102-3`, and a rewrite that keeps the line holds it. On the old code _held
    reads the hyphen after `fb-0102-3` as the end of the token, so Stop refuses a rewrite that keeps the line."""
    c = Case("fb-suffix")
    try:
        f = drop_flow(c, (), base_text=full_handoff(work=["- `fb-0102-3-x` feedback to answer on the merge"]),
                      rewrite_text=full_handoff(work=["- `fb-0102-3-x` feedback to answer on the merge", job_line(JOB_NEW)]))
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("a rewrite that keeps the line fb-0102-3-x, which holds fb-0102-3, passes Stop", rewrite_passes_why(f["stop"]))
    finally:
        c.cleanup()


def case_lease_brake_holds_lease_at_stop():
    """The audit lists `lease` as MISSING. A rewrite that keeps the line `lease-brake` holds `lease`, so Stop passes. On the
    old code _held reads the hyphen after `lease` as the end of the token, and Stop refuses the rewrite."""
    c = Case("lease-brake")
    try:
        f = rewrite_flow(c, SID, (), reply=missing_reply("lease"), full=True, baseline_text=full_handoff(),
                         rewrite_text=full_handoff(work=["- `lease-brake` brake to release on the merge", job_line(JOB_NEW)]))
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("a rewrite that keeps the line lease-brake, which holds the MISSING lease, passes Stop",
             rewrite_passes_why(f["stop"]))
    finally:
        c.cleanup()


def case_job_suffix_holds_its_job_id_at_stop():
    """The audit lists `b1x2y3` as MISSING. A rewrite that keeps the line `job b1x2y3-running` holds `b1x2y3`, so Stop
    passes. On the old code _held reads the hyphen after `b1x2y3` as the end of the token, and Stop refuses the rewrite."""
    c = Case("job-suffix")
    try:
        f = rewrite_flow(c, SID, (), reply=missing_reply("b1x2y3"), full=True, baseline_text=full_handoff(),
                         rewrite_text=full_handoff(work=["- `job b1x2y3-running` background job, still running", job_line(JOB_NEW)]))
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("a rewrite that keeps the line job b1x2y3-running, which holds the MISSING b1x2y3, passes Stop",
             rewrite_passes_why(f["stop"]))
    finally:
        c.cleanup()


def case_cs_step_is_no_step_id_at_compaction():
    """`cs-step:foo-bar` is no step id, so PreCompact keeps no token for it: a rewrite that drops the line passes Stop.
    On the old code the lookbehind reads the hyphen before `step:` as a word edge, so the id is kept and Stop refuses."""
    c = Case("cs-step-kept")
    try:
        f = drop_flow(c, (), base_text=full_handoff(work=["- `cs-step:foo-bar` step line to finish"]),
                      rewrite_text=full_handoff(work=[job_line(JOB_NEW)]))
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("a rewrite that drops the line cs-step:foo-bar, which is no step id, passes Stop", rewrite_passes_why(f["stop"]))
    finally:
        c.cleanup()


def case_cs_step_holds_no_step_id_at_stop():
    """The audit lists `step:foo` as MISSING. A rewrite that keeps only `cs-step:foo` does not hold `step:foo`, so Stop
    refuses it for step:foo. On the old code _held reads `step:foo` inside `cs-step:foo` as held, so Stop passes."""
    c = Case("cs-step-held")
    try:
        f = rewrite_flow(c, SID, (), reply=STEP_MISSING, full=True, baseline_text=full_handoff(),
                         rewrite_text=full_handoff(work=["- `cs-step:foo` open step with its own words here", job_line(JOB_NEW)]))
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("a rewrite that keeps only cs-step:foo is refused at Stop for the MISSING step:foo",
             rewrite_block_why(f["stop"], "step:foo"))
    finally:
        c.cleanup()


def pr_words_module():
    """hooks/precompact_handoff.py loaded from PRECOMPACT, where pr_words and names_other_repo live."""
    spec = importlib.util.spec_from_file_location("precompact_pr_words", PRECOMPACT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def case_look_alike_host_does_not_mark_its_pr_foreign():
    """Fails on the old code, one cause. `notgithub.com` is a look-alike host, not github.com, and the line names no other
    repo, so #12 stays judgeable. The old test `"github.com" in line` matches the substring and marks #12 foreign."""
    foreign, words = pr_words_module().pr_words("- `#12` pull request to merge, mirror on notgithub.com")
    step("#12 on a line that names only the look-alike host notgithub.com is not foreign, so it stays judgeable",
         "" if "#12" not in foreign and "#12" in words else "foreign: %r, judgeable: %r" % (foreign, sorted(words)))


def case_host_path_marks_its_pr_foreign():
    """Green on the old code and after the fix. `github.com/example-owner/other-repo` names another repo, so #12 is foreign.
    No owner/repo pair is found in that path (the slash before the owner blocks it), so only the host can mark it."""
    foreign, _words = pr_words_module().pr_words("- `#12` pull request to merge, see github.com/example-owner/other-repo")
    step("#12 on a line that names github.com/example-owner/other-repo is foreign",
         "" if "#12" in foreign else "foreign: %r" % (foreign,))


def case_subdomain_host_marks_its_pr_foreign():
    """Green on the old code and after the fix. A subdomain of github.com, written without a scheme, names another host, so
    #12 is foreign: a whole-host match must still count subdomains such as gist.github.com."""
    foreign, _words = pr_words_module().pr_words("- `#12` pull request to merge, see gist.github.com/x")
    step("#12 on a line that names gist.github.com/x, a subdomain with no scheme, is foreign",
         "" if "#12" in foreign else "foreign: %r" % (foreign,))


@functools.lru_cache(maxsize=None)
def chosen_cases(only):
    """The cases that may print `only`, the value of MUTATE_ONLY (case_runner_test.named_cases). One pass parses every
    case function, so it is made once per run, not once per case."""
    return frozenset(named_cases([fn for name, fn in globals().items() if name.startswith("case_") and callable(fn)]))


def held_back(case):
    """True when MUTATE_ONLY names a case that `case` cannot print."""
    only = os.environ.get("MUTATE_ONLY")
    return bool(only) and case not in chosen_cases(only)


def run_case(case):
    """Print the case's name, flushed, before it runs, so a run that hangs leaves the name of the case it stopped in.
    Under MUTATE_ONLY, a case that cannot print that name does not run."""
    if held_back(case):
        return
    print("case: %s" % case.__name__, flush=True)
    case()


# --------------------------------------------------------------------------- plan pointers
# The guard refuses an Agent or Task spawn by the main session whose brief names a plan the handoff points at, while the
# session has not read that plan since the last compaction, or has read a version of it that has changed since. A Read of
# the plan stamps it as read, and so does a bare `git show <ref>:<path>` or `git -C <dir> show <ref>:<path>` (no pipe, no
# redirect). The reorient print is not a read: it shows the description and title only. A plan that is not on the record
# branch owes no read. A spawn whose payload carries
# agent_id passes. The seams: guard.py through guard_call, one PreToolUse payload per call, for the spawn and the Bash read;
# precompact_handoff.py --reorient for the print. The Bash read's seam is this file's assumption, not the brief's.
PLAN_SPAWN = {"description": "restart", "prompt": "Restart the reread slice. Read %s first." % PLAN_PATH}
# A Task spawn gets the Prior work line by hand: guard_proc adds it to Agent calls only, and without it the
# spawn-searches-existing-builds rule refuses the Task before any plan rule can speak.
PLAN_TASK = dict(PLAN_SPAWN, prompt=PLAN_SPAWN["prompt"] + "\n" + PRIOR_WORK_DEFAULT)
def git_show(root, pipe=""):
    """The bare read of the plan on the record ref, as a session runs it: git show <ref>:<path>, plus any pipe."""
    return "git show origin/%s:%s%s" % (record_name(root), PLAN_PATH, pipe)


def plan_refused(got):
    """'' when the guard refused the spawn and the reason names the plan's slug."""
    if got[0] != "deny":
        return "%s: %s, want a refusal that names %s" % (got[0], got[1][:80], PLAN_SLUG)
    return "" if PLAN_SLUG in got[1] else "the refusal does not name %s: %s" % (PLAN_SLUG, got[1][:80])


def plan_path(c):
    """The checked-out copy of the plan under the session's project folder."""
    return os.path.join(c.proj, PLAN_PATH)


def reorient_at(c, sid):
    """SessionStart after a compaction: the reorient print."""
    return c.run(PRECOMPACT, "--reorient", {"session_id": sid, "hook_event_name": "SessionStart",
                                            "source": "compact", "cwd": c.proj})


def plan_prior_runs():
    """The --prior-work runs the plan cases' spawns rest on: one for the plan's brief, one for the plain brief. Each backs
    its brief's Prior work line (spawn-searches-existing-builds), so the spawns that the cases allow pass that rule."""
    runs = [("pw-plan", "reread slice"), ("pw-plain", "repo tests list")]
    lines = []
    for tu, words in runs:
        lines += prior_run_records(tu, words, "sources searched: 9/9\n0 hits in docs/decisions for %s" % words)
    return lines


def start_plan_case(c, label, precompact=False):
    """The shared opening: an optional PreCompact, a handoff that names the plan, PostCompact, the handoff's Read, and the
    audit's settle (an Audit: spawn, its report written to the transcript, then a call that opens the hold). The plan is the
    caller's to put. True when every step held."""
    if precompact:
        write_transcript_at(c, [rec("user", [{"type": "text", "text": "hello"}])])
        if not step("%s: PreCompact exits 0" % label, exit_why(pre_compact_at(c, SID))):
            return False
    put(c.handoff(SID), full_handoff(work=[PLAN_LINE]))
    post = c.post_compact(SID)
    if not step("%s: --post-compact exits 0" % label, exit_why(post)):
        return False
    rd = c.read(SID, c.handoff(SID))
    if not step("%s: the Read of the handoff exits 0" % label, exit_why(rd)):
        return False
    if not step("%s: the Audit: spawn is allowed" % label, allowed_why(guard_call(c, SID, "Agent", AUDIT_SPAWN))):
        return False
    write_transcript_at(c, plan_prior_runs() + [spawn_call("t1", AUDIT_SPAWN), spawn_result("t1", AUDIT_REPORT)])
    return step("%s: the next call, with the audit's report in the transcript, opens the audit hold" % label,
                allowed_why(guard_call(c, SID, "Bash", BASH)))


def case_plan_unread_refuses_an_agent_or_task_spawn():
    """After a compaction, a plan the handoff points at is owed a read: the main session's Agent or Task spawn that names
    it is refused, and the reason names the plan. A spawn that names no plan is allowed (the scope, checked first)."""
    c = Case("plan-unread")
    try:
        put_record_plan(c.proj)
        if not start_plan_case(c, "plan unread"):
            return
        step("a spawn that names no plan is allowed", allowed_why(guard_call(c, SID, "Agent", PLAIN_SPAWN)))
        step("an Agent spawn that names the unread plan is refused, and the reason names the plan",
             plan_refused(guard_call(c, SID, "Agent", PLAN_SPAWN)))
        step("a Task spawn that names the unread plan is refused, and the reason names the plan",
             plan_refused(guard_call(c, SID, "Task", PLAN_TASK)))
    finally:
        c.cleanup()


def case_plan_read_with_the_read_tool_clears_the_debt():
    """A Read of the plan stamps it as read: the spawn that names it is refused before the Read and allowed after it."""
    c = Case("plan-read")
    try:
        put_record_plan(c.proj)
        if not start_plan_case(c, "plan read"):
            return
        step("before the plan is read, the spawn that names it is refused",
             plan_refused(guard_call(c, SID, "Agent", PLAN_SPAWN)))
        check_out_plan(c.proj)
        rp = c.read(SID, plan_path(c))
        step("the Read of the plan exits 0 and denies nothing",
             "" if read_allowed(rp) else "rc=%r out=%r" % (rp.returncode, tail(rp.stdout)))
        step("after the Read, the spawn that names the plan is allowed", allowed_why(guard_call(c, SID, "Agent", PLAN_SPAWN)))
    finally:
        c.cleanup()


def case_plan_changed_after_its_read_is_refused_again():
    """The stamp is the plan's text: a plan changed after its Read is owed a read again, so the spawn that names it is refused."""
    c = Case("plan-changed")
    try:
        put_record_plan(c.proj)
        if not start_plan_case(c, "plan changed"):
            return
        check_out_plan(c.proj)
        rp = c.read(SID, plan_path(c))
        if not step("the Read of the plan exits 0 and denies nothing",
                    "" if read_allowed(rp) else "rc=%r out=%r" % (rp.returncode, tail(rp.stdout))):
            return
        step("after the Read, the spawn that names the plan is allowed", allowed_why(guard_call(c, SID, "Agent", PLAN_SPAWN)))
        commit_record(c.proj, {PLAN_PATH: "# %s\n\nA changed body the reader has not seen.\n" % PLAN_TITLE}, record_ref(c.proj))
        step("after the plan changed, the spawn that names it is refused", plan_refused(guard_call(c, SID, "Agent", PLAN_SPAWN)))
    finally:
        c.cleanup()


def case_plan_spawn_from_an_agent_passes_and_clears_nothing():
    """A spawn whose payload carries agent_id passes while the main session owes the read; it clears nothing, so the main
    session's spawn that names the plan is still refused after it."""
    c = Case("plan-agent")
    try:
        put_record_plan(c.proj)
        if not start_plan_case(c, "plan agent"):
            return
        step("a spawn whose payload carries agent_id and names the unread plan is allowed",
             allowed_why(guard_call(c, SID, "Agent", PLAN_SPAWN, agent_id=AGENT_ID)))
        step("then the main session's spawn that names the plan is still refused",
             plan_refused(guard_call(c, SID, "Agent", PLAN_SPAWN)))
    finally:
        c.cleanup()


def case_plan_removed_after_the_compaction_clears_the_debt():
    """A plan the handoff names that is no longer on disk owes no read: once it is gone its spawn is allowed (no lock-up)."""
    c = Case("plan-removed")
    try:
        put_record_plan(c.proj)
        if not start_plan_case(c, "plan removed"):
            return
        step("while the plan is on disk, the spawn that names it is refused",
             plan_refused(guard_call(c, SID, "Agent", PLAN_SPAWN)))
        commit_record(c.proj, {PLAN_PATH: None}, record_ref(c.proj))
        step("once the plan is gone, the spawn that names it is allowed", allowed_why(guard_call(c, SID, "Agent", PLAN_SPAWN)))
    finally:
        c.cleanup()


def case_plan_read_before_a_compaction_does_not_count_after_it():
    """A plan read after one compaction is cleared by the next PreCompact, so after the second compaction the spawn that
    names the plan is refused again, though the plan's text has not changed. A GREEN control: before the second compaction
    the same spawn is allowed."""
    c = Case("plan-read-before")
    try:
        put_record_plan(c.proj)
        if not start_plan_case(c, "first compaction"):
            return
        check_out_plan(c.proj)
        rp = c.read(SID, plan_path(c))
        if not step("the Read of the plan after the first compaction exits 0 and denies nothing",
                    "" if read_allowed(rp) else "rc=%r out=%r" % (rp.returncode, tail(rp.stdout))):
            return
        step("before the second compaction, the spawn that names the plan is allowed",
             allowed_why(guard_call(c, SID, "Agent", PLAN_SPAWN)))
        if not start_plan_case(c, "second compaction", precompact=True):
            return
        step("after the second compaction, the spawn that names the plan is refused again",
             plan_refused(guard_call(c, SID, "Agent", PLAN_SPAWN)))
    finally:
        c.cleanup()


def prior_run_records(tu, words, output):
    """A `bin/item-search --prior-work <words>` call and its result, as the session transcript holds them. The spawn check
    reads the run from here, so the spawn's Prior work line rests on it (rule spawn-searches-existing-builds)."""
    call = {"type": "tool_use", "id": tu, "name": "Bash", "input": {"command": "bin/item-search --prior-work " + words}}
    return [rec("assistant", [call]), rec("user", [{"type": "tool_result", "tool_use_id": tu, "content": output}])]


def case_plan_reorient_print_is_not_a_read():
    """The reorient print shows the plan's description and title only, so it is not a read: after the print the spawn that
    names the plan is still refused. A real read, the bare git show of the plan, clears it. The spawn's Prior work line
    rests on a real --prior-work run in the transcript, so the plan alone decides each refusal and each allow."""
    c = Case("plan-print-no-read")
    try:
        put_record_plan(c.proj)
        if not start_plan_case(c, "reorient print", precompact=True):
            return
        write_transcript_at(c, [rec("user", [{"type": "text", "text": "hello"}])]
                            + prior_run_records("pw-plan", "reread slice", "sources searched: 9/9\n0 hits in docs/decisions for reread slice"))
        step("before the reorient print, the spawn that names the plan is refused",
             plan_refused(guard_call(c, SID, "Agent", PLAN_SPAWN)))
        ro = reorient_at(c, SID)
        if not step("--reorient exits 0", exit_why(ro)):
            return
        step("after the reorient print, the spawn that names the plan is still refused",
             plan_refused(guard_call(c, SID, "Agent", PLAN_SPAWN)))
        step("a real read, the bare git show of the plan, is allowed",
             allowed_why(guard_call(c, SID, "Bash", {"command": git_show(c.proj)})))
        step("after the real read, the spawn that names the plan is allowed",
             allowed_why(guard_call(c, SID, "Agent", PLAN_SPAWN)))
    finally:
        c.cleanup()


def case_plan_bare_git_show_counts_as_a_read():
    """A bare `git show <ref>:<path>` is a read of the plan at that ref: the spawn that names the plan is allowed after it."""
    c = Case("plan-gitshow")
    try:
        put_record_plan(c.proj)
        if not start_plan_case(c, "git show"):
            return
        step("before any read, the spawn that names the plan is refused", plan_refused(guard_call(c, SID, "Agent", PLAN_SPAWN)))
        step("the bare git show of the plan is allowed", allowed_why(guard_call(c, SID, "Bash", {"command": git_show(c.proj)})))
        step("after the bare git show, the spawn that names the plan is allowed",
             allowed_why(guard_call(c, SID, "Agent", PLAN_SPAWN)))
    finally:
        c.cleanup()


def case_plan_git_dash_c_show_counts_as_a_read():
    """`git -C <dir> show <ref>:<path>` is a bare read of the plan too: the spawn that names the plan is allowed after it."""
    c = Case("plan-git-c")
    try:
        put_record_plan(c.proj)
        if not start_plan_case(c, "git -C show"):
            return
        step("before any read, the spawn that names the plan is refused", plan_refused(guard_call(c, SID, "Agent", PLAN_SPAWN)))
        command = "git -C %s show origin/%s:%s" % (c.proj, record_name(c.proj), PLAN_PATH)
        step("the git -C show of the plan is allowed", allowed_why(guard_call(c, SID, "Bash", {"command": command})))
        step("after the git -C show, the spawn that names the plan is allowed",
             allowed_why(guard_call(c, SID, "Agent", PLAN_SPAWN)))
    finally:
        c.cleanup()


def case_plan_piped_git_show_counts_as_no_read():
    """A git show with a pipe is not a read: the spawn that names the plan stays refused after it."""
    c = Case("plan-piped")
    try:
        put_record_plan(c.proj)
        if not start_plan_case(c, "piped git show"):
            return
        step("before any read, the spawn that names the plan is refused", plan_refused(guard_call(c, SID, "Agent", PLAN_SPAWN)))
        step("the piped git show is allowed (the guard lets the call run)",
             allowed_why(guard_call(c, SID, "Bash", {"command": git_show(c.proj, " | head -n 3")})))
        step("after the piped git show, the spawn that names the plan is still refused",
             plan_refused(guard_call(c, SID, "Agent", PLAN_SPAWN)))
    finally:
        c.cleanup()


def case_plan_pointer_dropped_by_a_rewrite_is_refused_while_the_plan_exists():
    """A rewrite that drops a plan pointer whose plan is still on disk is refused at Stop, and the block names the plan."""
    c = Case("plan-drop")
    try:
        put_record_plan(c.proj)
        f = rewrite_flow(c, SID, (), reply=NO_LIST, full=True, baseline_text=full_handoff(work=[PLAN_LINE]),
                         rewrite_text=full_handoff(work=[job_line(JOB_NEW)]))
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("a rewrite that drops the plan pointer is refused at Stop, and the block names the plan",
             rewrite_block_why(f["stop"], PLAN_POINTER))
    finally:
        c.cleanup()


def case_plan_pointer_dropped_once_the_plan_is_gone_passes():
    """GREEN control: the same drop passes Stop once the plan has gone from disk before Stop."""
    c = Case("plan-drop-gone")
    try:
        put_record_plan(c.proj)
        f = rewrite_flow(c, SID, (), reply=NO_LIST, full=True, baseline_text=full_handoff(work=[PLAN_LINE]),
                         rewrite_text=full_handoff(work=[job_line(JOB_NEW)]),
                         before_stop=lambda cc: commit_record(cc.proj, {PLAN_PATH: None}, record_ref(cc.proj)))
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("with the plan gone at Stop, the rewrite that drops its pointer passes Stop",
             "" if passes(f["stop"]) else "Stop blocked: %r" % tail(f["stop"].stdout))
    finally:
        c.cleanup()


def case_plan_pointer_is_kept_when_the_git_read_fails():
    """A failed git read proves nothing gone: a rewrite that drops a plan pointer is still refused at Stop when git cannot
    read the record branch. The case makes git fail: the stand-in's real git is a path that is not a program."""
    c = Case("plan-drop-git-fails")
    try:
        put_record_plan(c.proj)
        c.git_real = os.path.join(c.root, "no-such-git")
        f = rewrite_flow(c, SID, (), reply=NO_LIST, full=True, baseline_text=full_handoff(work=[PLAN_LINE]),
                         rewrite_text=full_handoff(work=[job_line(JOB_NEW)]))
        if not step("the compaction, the read, the audit spawn and the guarded rewrite run and are allowed", flow_why(f)):
            return
        step("with git unable to read the record branch, a rewrite that drops the plan pointer is refused at Stop",
             rewrite_block_why(f["stop"], PLAN_POINTER))
    finally:
        c.cleanup()


def case_plan_pointer_line_needs_words_beside_it():
    """A plan pointer with no words beside it is refused by handoff-item-desc at the rewrite's Write. The same line with its
    description is allowed (GREEN control, second)."""
    for label, line, allowed in (("bare", "- `%s`" % PLAN_POINTER, False), ("described", PLAN_LINE, True)):
        c = Case("plan-desc-" + label)
        try:
            put_record_plan(c.proj)
            f = rewrite_flow(c, SID, (), reply=NO_LIST, full=True, baseline_text=full_handoff(work=[PLAN_LINE]),
                             rewrite_text=full_handoff(work=[line, job_line(JOB_NEW)]))
            if not step("%s: the compaction and the Read exit 0" % label, exit_why(f["post"]) or exit_why(f["read"])):
                continue
            verdict = guard_verdict(f["write"])[:2]
            if allowed:
                step("%s: the Write that leaves the line is allowed" % label, allowed_why(verdict))
            else:
                step("%s: the Write that leaves the bare plan line is refused by handoff-item-desc" % label,
                     refused_by(verdict, "handoff-item-desc"))
        finally:
            c.cleanup()


def case_plan_spawn_starts_git_at_most_once():
    """The record's cost line: a spawn that names a pointed plan starts git at most once. The refusal is checked first, so
    the count is the refusal's."""
    c = Case("plan-git-cost")
    try:
        put_record_plan(c.proj)
        if not start_plan_case(c, "git cost"):
            return
        before = git_starts(c)
        refused = guard_call(c, SID, "Agent", PLAN_SPAWN)
        delta = git_starts(c) - before
        if not step("the spawn that names the unread plan is refused", plan_refused(refused)):
            return
        step("the spawn that names a pointed plan starts git at most once",
             "" if delta <= 1 else "%d git starts" % delta)
    finally:
        c.cleanup()


def case_plain_spawn_under_plan_debt_starts_no_git():
    """The record's cost line: with a plan owed a read, a spawn that names no pointed plan starts no git and is allowed."""
    c = Case("plan-git-none")
    try:
        put_record_plan(c.proj)
        if not start_plan_case(c, "git none"):
            return
        before = git_starts(c)
        allowed = guard_call(c, SID, "Agent", PLAIN_SPAWN)
        delta = git_starts(c) - before
        step("the spawn that names no plan is allowed", allowed_why(allowed))
        step("a spawn that names no pointed plan starts no git", "" if delta == 0 else "%d git starts" % delta)
    finally:
        c.cleanup()


# --------------------------------------------------------------------------- cut lines
# decision precompact-handoff, item 22. A handoff write that removes a line records it at the write, so a line added
# and removed between two compactions (in no saved copy) is reported at the next PreCompact. The cases drive the guard
# and PreCompact through one scratch home, so they live here, beside the guard driver they use (test_precompact_handoff.py
# cannot import it: this file imports that one).

CUT_HEAD = ("# Handoff\n\n## Goal\nFix the handoff.\n\n## Working premises\nNone yet.\n\n"
            "## Where things stand\nThe reread check is in review.\n\n## Next steps\n- Go on.\n\n"
            "## Files and commands\nhooks/reread_check.py\n\n## Work in flight\n")
CUT_GONE = "- `lane:gone-for-good` (approved 09:00 CST): retired by the owner"
CUT_GONE_PHRASE = "lane:gone-for-good"
CUT_OTHER = "5b1d7e90-0000-4000-8000-0000000c0b22"   # a second session's id: its handoff is named, not the payload's
CUT_NEW = "5b1d7e90-0000-4000-8000-0000000c0c33"     # the session that a /clear starts
CUT_ROWS = ("write", "edit", "multi_edit", "bash_heredoc", "bash_append")
# The model's answer to the removed line. Each one lets the write through, so the cut is stored all the same.
CUT_MODES = (
    ("kept", {"verdicts": {ASK_PHRASE: "kept"}}),
    ("error", {"exit_code": 1}),
    ("skipped", {"skip": (ASK_PHRASE,)}),
)
# The shared alert a failed lost-ask judge adds to the allow (decision judge-fail-alert). A literal here, so a wording change shows.
CUT_ALERT_HEAD = "Judge call failed"
CUT_ALERT = CUT_ALERT_HEAD + ": lost-ask judge error"
SECTIONS_RULE = "handoff-sections"


def calls_why(stub, want):
    """'' when the model judge was called `want` times since the stub's last reset, else how many it was."""
    got = len(fake_claude.prompts(stub))
    return "" if got == want else "the model was called %d times, want %d" % (got, want)


def cut_flight(lines):
    """A whole handoff: the six sections, with `lines` under Work in flight, the section drops() names."""
    return CUT_HEAD + "".join(line + "\n" for line in lines)


def guard_message(c, sid, tool, tool_input, agent_id=None):
    """guard_call's call, with the systemMessage too: (decision, reason, systemMessage), as guard_verdict reads it. A
    systemMessage with no decision is an allow that carries the message, so a failed judge's alert reads as the allow it is."""
    return guard_verdict(guard_proc(c, sid, tool, tool_input, agent_id=agent_id))


def cut_bash(c, op, text, sid=SID, call=guard_call):
    """A Bash heredoc write of the session handoff: `>` replaces it, `>>` appends. The body is quoted, so no shell expands it."""
    command = "cat %s '%s' <<'EOF'\n%sEOF\n" % (op, c.handoff(sid), text)
    return call(c, sid, "Bash", {"command": command})


def cut_write(c, row, text, adding, sid=SID):
    """One handoff write with the row's tool, which leaves `text` on disk. `adding` is the add step, else the remove step.
    Returns the guard's (decision, reason, systemMessage). The file then holds `text`, as the tool would leave it."""
    pair = KEEP_LINE + "\n" + ASK_LINE
    if row == "write" or (row == "bash_append" and not adding):
        got = write_handoff(c, text, sid=sid, call=guard_message)
    elif row == "edit":
        old, new = (KEEP_LINE, pair) if adding else (pair, KEEP_LINE)
        got = edit_handoff(c, old, new, sid=sid, call=guard_message)
    elif row == "multi_edit":
        edit = {"old_string": KEEP_LINE, "new_string": pair} if adding else {"old_string": pair, "new_string": KEEP_LINE}
        got = multi_edit_handoff(c, [edit], sid=sid, call=guard_message)
    elif row == "bash_heredoc":
        got = cut_bash(c, ">", text, sid, call=guard_message)
    else:   # bash_append, the add step
        got = cut_bash(c, ">>", ASK_LINE + "\n", sid, call=guard_message)
    put(c.handoff(sid), text)
    return got


def cut_state(c, sid=SID):
    """The PreCompact state of `sid`, or None when it is missing or unreadable."""
    try:
        with open(c.state("%s.json" % sid), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def cut_handoff_files(c, before):
    """The files under state/handoff that changed since `before`, relative to the config dir."""
    out = []
    for path in c.changed(before):
        rel = os.path.relpath(path, c.cfg)
        if rel.startswith(os.path.join("state", "handoff")):
            out.append(rel)
    return sorted(out)


def case_handoff_write_cut_is_dropped_at_next_compaction():
    """A line that one handoff write adds and a later write removes, with no compaction between them, is stored as dropped
    at the next PreCompact, under its section. Each row uses one tool for both writes (Write, Edit, MultiEdit, a Bash
    heredoc `>`), or a Bash append `>>` for the add and a Write for the remove. The add calls no model. The remove
    calls the model once, with the removed line and the kept line in its prompt. The model keeps the line, fails, or
    leaves it out of its reply. Each way the remove is allowed and the cut is stored. A failed call's allow carries the
    shared judge alert in its systemMessage; a kept or skipped one carries none. Red on the old code: no model call,
    no list."""
    for row in CUT_ROWS:
        for mode, answer in CUT_MODES:
            c = Case("cut-%s-%s" % (row, mode))
            try:
                stub = judge_stub(c)
                fake_claude.reset(stub)
                fake_claude.configure(stub, **answer)
                put(c.handoff(SID), cut_flight([KEEP_LINE]))
                first = c.pre_compact(SID, c.proj)
                if not step("%s, %s: the first PreCompact exits 0" % (row, mode), exit_why(first)):
                    continue
                got = cut_write(c, row, cut_flight([KEEP_LINE, ASK_LINE]), adding=True)
                if not step("%s, %s: the write that adds the line is allowed" % (row, mode), allowed_why(got[:2])):
                    continue
                if not step("%s, %s: the write that adds the line calls no model" % (row, mode), calls_why(stub, 0)):
                    continue
                got = cut_write(c, row, cut_flight([KEEP_LINE]), adding=False)
                if not step("%s, %s: the write that removes the line is allowed" % (row, mode), allowed_why(got[:2])):
                    continue
                if mode == "error":
                    step("%s, error: the allowed write carries the shared alert for the lost-ask judge" % row,
                         "" if CUT_ALERT in got[2] else "no alert naming the lost-ask judge error: %r" % tail(got[2], 120))
                else:
                    step("%s, %s: the allowed write carries no judge alert, as no judge failed" % (row, mode),
                         "" if CUT_ALERT_HEAD not in got[2] else "an alert with no failed judge: %r" % tail(got[2], 120))
                if not step("%s, %s: the write that removes the line calls the model once" % (row, mode),
                            calls_why(stub, 1)):
                    continue
                prompt = fake_claude.prompts(stub)[0]
                missing = [text for text in (ASK_PHRASE, KEEP_PHRASE) if text not in prompt]
                step("%s, %s: the model is sent the removed line and the kept line" % (row, mode),
                     "" if not missing else "the prompt lacks %r" % missing)
                second = c.pre_compact(SID, c.proj)
                step("%s, %s: the second PreCompact exits 0" % (row, mode), exit_why(second))
                state = cut_state(c)
                step("%s, %s: the line added and then removed between the compactions is stored under its section"
                     % (row, mode), "" if drops(state, ASK_PHRASE) else "dropped: %r" % dropped_of(state))
            finally:
                c.cleanup()


def case_agent_write_cut_is_dropped():
    """An agent's Write that removes a line is recorded as the main session's Write is: the next compaction reports it."""
    c = Case("cut-agent")
    try:
        put(c.handoff(SID), cut_flight([KEEP_LINE]))
        c.pre_compact(SID, c.proj)
        got = write_handoff(c, cut_flight([KEEP_LINE, ASK_LINE]), agent_id=AGENT_ID)
        if not step("the agent's write that adds the line is allowed", allowed_why(got)):
            return
        put(c.handoff(SID), cut_flight([KEEP_LINE, ASK_LINE]))
        got = write_handoff(c, cut_flight([KEEP_LINE]), agent_id=AGENT_ID)
        if not step("the agent's write that removes the line is allowed", allowed_why(got)):
            return
        put(c.handoff(SID), cut_flight([KEEP_LINE]))
        step("the next PreCompact exits 0", exit_why(c.pre_compact(SID, c.proj)))
        step("the line the agent's write removed is stored under its section",
             "" if drops(cut_state(c), ASK_PHRASE) else "dropped: %r" % dropped_of(cut_state(c)))
    finally:
        c.cleanup()


def case_cut_is_keyed_by_the_handoff_file():
    """The cut is filed under the handoff a write names, not under the payload's session id. A write whose payload carries
    SID and whose path is CUT_OTHER's handoff is reported at CUT_OTHER's next compaction, and SID's compaction reports nothing."""
    c = Case("cut-keyed")
    try:
        put(c.handoff(CUT_OTHER), cut_flight([KEEP_LINE]))
        c.pre_compact(CUT_OTHER, c.proj)
        got = guard_call(c, SID, "Write", {"file_path": c.handoff(CUT_OTHER), "content": cut_flight([KEEP_LINE, ASK_LINE])})
        if not step("the write to the other session's handoff that adds the line is allowed", allowed_why(got)):
            return
        put(c.handoff(CUT_OTHER), cut_flight([KEEP_LINE, ASK_LINE]))
        got = guard_call(c, SID, "Write", {"file_path": c.handoff(CUT_OTHER), "content": cut_flight([KEEP_LINE])})
        if not step("the write to the other session's handoff that removes the line is allowed", allowed_why(got)):
            return
        put(c.handoff(CUT_OTHER), cut_flight([KEEP_LINE]))
        step("the other session's next PreCompact exits 0", exit_why(c.pre_compact(CUT_OTHER, c.proj)))
        step("the cut is stored under the handoff the write named",
             "" if drops(cut_state(c, CUT_OTHER), ASK_PHRASE) else "dropped: %r" % dropped_of(cut_state(c, CUT_OTHER)))
        step("the payload's own session, with no handoff of its own, reports no cut of the other handoff",
             "" if not drops(cut_state(c, SID), ASK_PHRASE) else "dropped: %r" % dropped_of(cut_state(c, SID)))
    finally:
        c.cleanup()


def case_cut_before_first_compaction_is_dropped():
    """A line that a write removes before the session's first compaction is stored as dropped there. Control, a separate
    session: a write that only adds a line leaves the first compaction with no dropped list."""
    c = Case("cut-first")
    try:
        put(c.handoff(SID), cut_flight([KEEP_LINE, ASK_LINE]))
        got = write_handoff(c, cut_flight([KEEP_LINE]))
        if not step("the write that removes the line is allowed", allowed_why(got)):
            return
        put(c.handoff(SID), cut_flight([KEEP_LINE]))
        step("the first PreCompact exits 0", exit_why(c.pre_compact(SID, c.proj)))
        step("the line removed before the first compaction is stored under its section",
             "" if drops(cut_state(c), ASK_PHRASE) else "dropped: %r" % dropped_of(cut_state(c)))
    finally:
        c.cleanup()
    c = Case("cut-first-add")
    try:
        put(c.handoff(SID), cut_flight([KEEP_LINE]))
        got = write_handoff(c, cut_flight([KEEP_LINE, ASK_LINE]))
        if not step("the control write that only adds a line is allowed", allowed_why(got)):
            return
        put(c.handoff(SID), cut_flight([KEEP_LINE, ASK_LINE]))
        step("the control's first PreCompact exits 0", exit_why(c.pre_compact(SID, c.proj)))
        step("a first compaction after a write that only adds stores no dropped list",
             "" if not dropped_of(cut_state(c)) else "dropped: %r" % dropped_of(cut_state(c)))
    finally:
        c.cleanup()


def case_cut_added_back_is_not_dropped():
    """A removed line that a later write adds back is not dropped. Positive: a line removed for good is dropped, so the
    case is red until the cut is recorded. Four writes: add two lines, remove GONE, remove ASK, add ASK back."""
    c = Case("cut-back")
    try:
        put(c.handoff(SID), cut_flight([KEEP_LINE]))
        c.pre_compact(SID, c.proj)
        steps = [("add ASK and GONE", [KEEP_LINE, ASK_LINE, CUT_GONE]), ("remove GONE", [KEEP_LINE, ASK_LINE]),
                 ("remove ASK", [KEEP_LINE]), ("add ASK back", [KEEP_LINE, ASK_LINE])]
        for label, lines in steps:
            got = write_handoff(c, cut_flight(lines))
            if not step("the write that will %s is allowed" % label, allowed_why(got)):
                return
            put(c.handoff(SID), cut_flight(lines))
        step("the next PreCompact exits 0", exit_why(c.pre_compact(SID, c.proj)))
        state = cut_state(c)
        step("the line removed for good is stored under its section",
             "" if drops(state, CUT_GONE_PHRASE) else "dropped: %r" % dropped_of(state))
        step("the line added back is not stored as dropped",
             "" if not drops(state, ASK_PHRASE) else "dropped: %r" % dropped_of(state))
    finally:
        c.cleanup()


def case_cut_survives_unreadable_handoff():
    """A compaction that cannot read the handoff keeps the cut recorded by the writes before it, so the next readable
    compaction still reports it."""
    c = Case("cut-unreadable")
    try:
        put(c.handoff(SID), cut_flight([KEEP_LINE]))
        c.pre_compact(SID, c.proj)
        for lines in ([KEEP_LINE, ASK_LINE], [KEEP_LINE]):
            got = write_handoff(c, cut_flight(lines))
            if not step("the write to %d line(s) is allowed" % len(lines), allowed_why(got)):
                return
            put(c.handoff(SID), cut_flight(lines))
        os.remove(c.handoff(SID))
        os.makedirs(c.handoff(SID))
        step("the compaction that cannot read the handoff exits 0", exit_why(c.pre_compact(SID, c.proj)))
        os.rmdir(c.handoff(SID))
        put(c.handoff(SID), cut_flight([KEEP_LINE]))
        step("the next readable compaction exits 0", exit_why(c.pre_compact(SID, c.proj)))
        step("the next readable compaction reports the cut",
             "" if drops(cut_state(c), ASK_PHRASE) else "dropped: %r" % dropped_of(cut_state(c)))
    finally:
        c.cleanup()


def case_cut_survives_plain_exit():
    """A plain exit (no /clear) keeps the session id, so the cut stays for the next compaction of that id."""
    c = Case("cut-exit")
    try:
        put(c.handoff(SID), cut_flight([KEEP_LINE]))
        c.pre_compact(SID, c.proj)
        for lines in ([KEEP_LINE, ASK_LINE], [KEEP_LINE]):
            got = write_handoff(c, cut_flight(lines))
            if not step("the write to %d line(s) is allowed" % len(lines), allowed_why(got)):
                return
            put(c.handoff(SID), cut_flight(lines))
        step("the plain exit exits 0", exit_why(c.session_end(SID, "prompt_input_exit")))
        step("the same id's next compaction exits 0", exit_why(c.pre_compact(SID, c.proj)))
        step("the same id's next compaction reports the cut",
             "" if drops(cut_state(c), ASK_PHRASE) else "dropped: %r" % dropped_of(cut_state(c)))
    finally:
        c.cleanup()


def case_clear_copies_cut_to_new_session():
    """After /clear the new session's reorient copies the old handoff. The copy carries the old session's cut, so the new
    session's first compaction reports it, and the old session's own files stay as they were (a copy, not a move)."""
    c = Case("cut-clear")
    try:
        put(c.handoff(SID), cut_flight([KEEP_LINE]))
        c.pre_compact(SID, c.proj)
        for lines in ([KEEP_LINE, ASK_LINE], [KEEP_LINE]):
            got = write_handoff(c, cut_flight(lines))
            if not step("the write to %d line(s) is allowed" % len(lines), allowed_why(got)):
                return
            put(c.handoff(SID), cut_flight(lines))
        step("the /clear SessionEnd exits 0", exit_why(c.session_end(SID, "clear")))
        before = c.snapshot()
        step("the new session's reorient exits 0", exit_why(c.reorient(CUT_NEW, "clear")))
        after = c.snapshot()
        moved = [os.path.relpath(p, c.cfg) for p in before
                 if SID in os.path.basename(p) and "pointers" not in p and after.get(p) != before[p]]
        step("the old session's own handoff and state files are unchanged by the reorient",
             "" if not moved else "changed: %r" % moved)
        step("the new session's first compaction exits 0", exit_why(c.pre_compact(CUT_NEW, c.proj)))
        state = cut_state(c, CUT_NEW)
        step("the new session's first compaction reports the old session's cut",
             "" if drops(state, ASK_PHRASE) else "dropped: %r" % dropped_of(state))
        step("the reported cut names the old session",
             "" if any(SID in item for item in (dropped_of(state) or [])) else "dropped: %r" % dropped_of(state))
    finally:
        c.cleanup()


def case_cut_cost_refused_and_other_path_writes():
    """The cost of a cut: a handoff write that removes nothing writes no file under state/handoff, and a refused write or a
    write to another file writes none. A write that removes a line writes exactly one new file there, and the next
    compaction reports the line.
    A refused write, and a write to another file, call no model. The removing write calls it once.
    That compaction removes the file, so a later compaction on changed text does not read it
    again: the line stays listed once while the handoff still lacks it."""
    c = Case("cut-cost")
    try:
        stub = judge_stub(c)
        put(c.handoff(SID), cut_flight([KEEP_LINE]))
        c.pre_compact(SID, c.proj)
        before = c.snapshot()
        got = write_handoff(c, cut_flight([KEEP_LINE, ASK_LINE]))
        if not step("the write that adds the line is allowed", allowed_why(got)):
            return
        put(c.handoff(SID), cut_flight([KEEP_LINE, ASK_LINE]))
        step("a handoff write that removes nothing writes no file under state/handoff",
             "" if not cut_handoff_files(c, before) else "changed: %r" % cut_handoff_files(c, before))
        before = c.snapshot()
        big = CUT_HEAD + "Filler: " + "w" * 36000 + "\n"
        fake_claude.reset(stub)
        got = write_handoff(c, big)
        step("a write over the limit is refused by handoff-too-big", refused_by(got, SIZE_RULE))
        step("the refused write over the limit calls no model", calls_why(stub, 0))
        step("the refused write writes no file under state/handoff",
             "" if not cut_handoff_files(c, before) else "changed: %r" % cut_handoff_files(c, before))
        notes = os.path.join(c.proj, "notes.md")
        put(notes, "one\ntwo\n")
        before = c.snapshot()
        fake_claude.reset(stub)
        got = guard_call(c, SID, "Write", {"file_path": notes, "content": "one\n"})
        step("a write to another file that removes a line is allowed", allowed_why(got))
        step("a write to another file calls no model", calls_why(stub, 0))
        step("a write to another file writes no file under state/handoff",
             "" if not cut_handoff_files(c, before) else "changed: %r" % cut_handoff_files(c, before))
        before_drop = c.snapshot()
        fake_claude.reset(stub)
        got = write_handoff(c, CUT_HEAD.replace("## Next steps\n- Go on.\n\n", "") + KEEP_LINE + "\n")
        step("a write that drops the Next steps section and removes a line is refused by handoff-sections",
             refused_by(got, SECTIONS_RULE))
        step("the refused write that drops a section calls no model", calls_why(stub, 0))
        step("the refused write that drops a section writes no file under state/handoff",
             "" if not cut_handoff_files(c, before_drop) else "changed: %r" % cut_handoff_files(c, before_drop))
        before = c.snapshot()
        fake_claude.reset(stub)
        got = write_handoff(c, cut_flight([KEEP_LINE]))
        if not step("the write that removes the line is allowed", allowed_why(got)):
            return
        step("the write that removes the line calls the model once", calls_why(stub, 1))
        put(c.handoff(SID), cut_flight([KEEP_LINE]))
        added = cut_handoff_files(c, before)
        step("the removing write writes exactly one new file under state/handoff, the session's cut file",
             "" if len(added) == 1 and added[0].endswith(".cuts") else "changed: %r" % added)
        step("the next compaction exits 0", exit_why(c.pre_compact(SID, c.proj)))
        step("the next compaction reports the removed line",
             "" if drops(cut_state(c), ASK_PHRASE) else "dropped: %r" % dropped_of(cut_state(c)))
        step("the next compaction removes the cut file once the state holds its lines",
             "" if not os.path.exists(c.state("%s.cuts" % SID)) else "the cut file is still there")
        later = "- `lane:started-later` (approved 10:00 CST): begun after the cut"
        put(c.handoff(SID), cut_flight([KEEP_LINE, later]))
        step("a later compaction on changed text exits 0", exit_why(c.pre_compact(SID, c.proj)))
        step("a later compaction on changed text keeps the removed line listed once, since the handoff still lacks it",
             "" if len([item for item in (dropped_of(cut_state(c)) or []) if ASK_PHRASE in item]) == 1
             else "dropped: %r" % dropped_of(cut_state(c)))
    finally:
        c.cleanup()


def case_removed_line_is_listed_once():
    """A line that a compaction's text diff drops, and that a handoff write removed too, is listed once. The write's cut and
    the text diff both name the line, and the state's dropped list keeps one item for it. Without the merge that keeps one
    item per line, the same line is listed twice."""
    c = Case("cut-once")
    try:
        put(c.handoff(SID), cut_flight([KEEP_LINE, ASK_LINE]))
        c.pre_compact(SID, c.proj)
        got = write_handoff(c, cut_flight([KEEP_LINE]))
        if not step("the write that removes the line after the first compaction is allowed", allowed_why(got)):
            return
        put(c.handoff(SID), cut_flight([KEEP_LINE]))
        step("the next compaction exits 0", exit_why(c.pre_compact(SID, c.proj)))
        listed = [item for item in (dropped_of(cut_state(c)) or []) if ASK_PHRASE in item]
        step("the removed line is listed once in the dropped list",
             "" if len(listed) == 1 else "listed %d times: %r" % (len(listed), listed))
    finally:
        c.cleanup()


def case_cut_overflow_keeps_every_removed_line():
    """Every removed line is stored, however many there are: the cut file has no size cap, and the audit brief names no cut
    line as left out. Three batches of 60 lines are each added and removed before one compaction, so 180 lines are kept."""
    c = Case("cut-overflow")
    try:
        put(c.handoff(SID), cut_flight([KEEP_LINE]))
        c.pre_compact(SID, c.proj)
        for k in range(3):
            batch = ["- `lane:batch-%d-%02d` %s" % (k, i, "filler words " * 40) for i in range(60)]
            got = write_handoff(c, cut_flight([KEEP_LINE] + batch))
            if not step("batch %d: the write that adds 60 lines is allowed" % k, allowed_why(got)):
                return
            put(c.handoff(SID), cut_flight([KEEP_LINE] + batch))
            got = write_handoff(c, cut_flight([KEEP_LINE]))
            if not step("batch %d: the write that removes them is allowed" % k, allowed_why(got)):
                return
            put(c.handoff(SID), cut_flight([KEEP_LINE]))
        step("the next compaction exits 0", exit_why(c.pre_compact(SID, c.proj)))
        stored = [item for item in (dropped_of(cut_state(c)) or []) if "lane:batch-" in item]
        step("the next compaction stores every removed line: 180 of 180",
             "" if len(stored) == 180 else "stored %d of 180" % len(stored))
        proc = c.run(PRECOMPACT, "--audit-brief", {"session_id": SID, "hook_event_name": "PreCompact",
                                                    "transcript_path": SESSION_TRANSCRIPT, "cwd": c.proj})
        step("the audit brief names no cut line as left out",
             "" if not re.search(r"\b\d+ more cut lines?\b", proc.stdout or "")
             else "the brief names an overflow: %r" % tail(proc.stdout, 160))
    finally:
        c.cleanup()


def main() -> int:
    # Line buffering on both streams: each PASS, FAIL and case line reaches the CI log as it prints, so a hang names its case.
    sys.stdout.reconfigure(line_buffering=True)
    sys.stderr.reconfigure(line_buffering=True)
    print("Part 1: SessionEnd pointer, SessionStart reorient (hooks/precompact_handoff.py)")
    run_case(case_session_end_clear_writes_pointer)
    run_case(case_session_end_other_reason_writes_no_pointer)
    run_case(case_reorient_names_newest_pointer_same_dir)
    run_case(case_fork_ignores_stale_pointer)
    run_case(case_quiet_session_found_by_fallback)
    run_case(case_reorient_ignores_pointer_for_other_dir)
    run_case(case_reorient_no_pointer_names_newest_handoff_same_dir)
    run_case(case_reorient_none_says_so)
    run_case(case_cleared_reorient_lists_every_old_premise)
    run_case(case_reorient_matches_either_spelling_of_proj)
    run_case(case_safe_stop_entry_pinned)
    run_case(case_clear_pointer_without_handoff_names_none)
    run_case(case_unusable_pointers_are_removed)
    run_case(case_stale_records_are_swept)
    run_case(case_stale_rewrite_flag_is_swept)
    run_case(case_stale_audit_flag_is_swept)
    run_case(case_stale_checkpoint_flag_is_swept)
    run_case(case_failed_pointer_delete_is_logged)

    print("Part 2: PostCompact flag, Read clears it, Stop blocks (hooks/reread_check.py)")
    check("reread_check: the module exists", os.path.isfile(READ_CHECK),
          "missing: %s" % READ_CHECK)
    run_case(case_post_compact_sets_flag)
    run_case(case_stop_needs_handoff_file)
    run_case(case_read_by_8dot3_spelling_clears_flag)
    run_case(case_read_of_handoff_clears_flag)
    run_case(case_read_of_other_file_keeps_flag)
    run_case(case_agent_read_keeps_flag)
    run_case(case_stop_hook_active_passes)
    run_case(case_stop_no_flag_passes)
    run_case(case_sibling_import_failure_exits_zero)
    run_case(case_unreadable_stdin_reread_exits_zero)

    print("Part 3: bad stdin and live controls, both modules")
    run_case(case_bad_stdin_and_live_control_per_mode)

    print("Part 4: the compaction audit (hooks/guard.py rule compaction-audit, hooks/reread_check.py)")
    run_case(case_compaction_audit_refuses_bash_and_write)
    run_case(case_audit_spawn_clears_flag_and_writes_pass)
    run_case(case_no_compaction_never_refused)
    run_case(case_post_compact_writes_audit_flag)
    run_case(case_quoted_or_plain_spawn_is_refused_and_clears_nothing)
    run_case(case_agent_payload_never_refused_or_clears)
    run_case(case_unread_handoff_is_refused_first)
    run_case(case_stop_blocks_for_audit_after_read)
    run_case(case_stop_quiet_without_compaction)
    run_case(case_audit_marker_after_blank_lines_clears)
    run_case(case_refused_audit_spawn_keeps_flag)
    run_case(case_refused_then_accepted_audit_spawn_clears)
    run_case(case_audit_marker_judged_like_the_home)
    run_case(case_reader_follows_the_home_constant)
    run_case(case_stale_sibling_without_audit_flag_path_exits_zero)
    run_case(case_remedies_name_probe_home)
    run_case(case_remedies_name_unpatched_home)
    run_case(case_stop_remedy_spawn_clears_probe_home)
    run_case(case_refusal_remedy_spawn_clears_probe_home)
    run_case(case_refusal_remedy_spawn_clears_unpatched_home)
    run_case(case_stop_remedy_spawn_clears_unpatched_home)
    run_case(case_f1_printed_helper_command_passes_while_owed)
    run_case(case_f1_refusal_names_session_transcript_while_owed)
    run_case(case_f1_other_commands_stay_refused_while_owed)
    run_case(case_f2_missing_item_with_two_spans_requires_first_only)
    run_case(case_f2_missing_items_each_require_their_own_token)
    run_case(case_remedy_cite_twins_match)

    print("Part 5: owed state is per session, and an agent's compaction owes its parent nothing (hooks/reread_check.py)")
    run_case(case_other_session_compaction_owes_nothing)
    run_case(case_compacting_session_still_owes_read_and_audit)
    run_case(case_own_compaction_owes_read_and_audit)
    run_case(case_stop_checkpoint_owes_nothing)
    run_case(case_main_transcript_compaction_owes_flags)
    run_case(case_agent_handoff_write_keeps_owed_read)
    run_case(case_agent_compaction_owes_nothing)
    run_case(case_agent_transcript_compaction_owes_nothing)
    run_case(case_unkeyed_legacy_flag_owes_nothing)

    print("Part 6: a Read clears the reread flag only when its ranges cover the handoff (hooks/reread_check.py)")
    run_case(case_partial_read_keeps_flag)
    run_case(case_pages_clear_flag_when_covered)
    run_case(case_out_of_order_pages_clear_flag)
    run_case(case_overlapping_pages_clear_flag)
    run_case(case_plain_read_of_small_handoff_clears_flag)
    run_case(case_limit5_read_keeps_flag)
    run_case(case_offset_zero_read_counts_as_line_one)

    print("Part 7: the handoff size limit, HANDOFF_MAX_TOKENS = 10000 (hooks/reread_check.py, hooks/guard.py rule handoff-too-big)")
    run_case(case_size_limit_constant_is_10000_tokens)
    run_case(case_write_over_limit_is_refused)
    run_case(case_write_at_limit_passes)
    run_case(case_write_counts_utf8_bytes_not_characters)
    run_case(case_write_over_limit_to_other_path_passes)
    run_case(case_agent_write_over_limit_is_refused)
    run_case(case_edit_over_limit_is_refused)
    run_case(case_edit_replace_all_counts_every_occurrence)
    run_case(case_over_limit_file_write_shrink_passes_grow_refused)
    run_case(case_over_limit_file_edit_shrink_passes_grow_refused)

    print("Part 8: an agent's write sets the reread flag inside the post-compaction window only, a Read counts only within "
          "the cap, and a text change drops the lines read (hooks/reread_check.py)")
    run_case(case_plain_read_over_cap_keeps_flag)
    run_case(case_range_over_cap_counts_nothing)
    run_case(case_pages_under_cap_clear_flag)
    run_case(case_plain_read_past_2000_lines_keeps_flag)
    run_case(case_range_over_2000_lines_counts_nothing)
    run_case(case_agent_write_sets_read_flag)
    run_case(case_agent_write_outside_window_owes_nothing)
    run_case(case_agent_write_in_rewrite_window_sets_read_flag)
    run_case(case_agent_edit_sets_read_flag)
    run_case(case_agent_multiedit_sets_read_flag)
    run_case(case_main_write_sets_no_flag)
    run_case(case_agent_rewrite_partial_read_keeps_flag_whole_read_clears)
    run_case(case_rewrite_while_owed_drops_read_ranges)
    run_case(case_agent_rewrite_in_window_drops_read_ranges)
    run_case(case_owed_split_read_clears_without_rewrite)

    print("Part 9: the handoff check costs no open of the handoff on a call with no flag (hooks/guard.py, hooks/reread_check.py)")
    run_case(case_no_flag_call_opens_no_handoff)
    run_case(case_flagged_call_opens_the_handoff)

    print("Part 10: the rewrite check, the audit brief and the transcript path (hooks/reread_check.py, hooks/precompact_handoff.py)")
    run_case(case_audit_brief_names_paths)
    run_case(case_foreign_audit_spawn_keeps_flag)
    run_case(case_audit_spawn_sets_rewrite_flag)
    run_case(case_precompact_state_holds_tokens)
    run_case(case_stop_blocks_dropped_pr_or_fb)
    run_case(case_done_or_stale_token_may_be_dropped)
    run_case(case_live_job_id_is_required)
    run_case(case_missing_token_is_required)
    run_case(case_one_word_missing_token_the_handoff_held_is_required)
    run_case(case_done_line_with_landing_frees_quote)
    run_case(case_done_without_landing_keeps_quote_on_id_path)
    run_case(case_stale_without_landing_keeps_quote_on_id_path)
    run_case(case_done_without_landing_keeps_quote_on_gone_path)
    run_case(case_stale_frees_no_quote_on_gone_path)
    run_case(case_short_done_token_frees_no_quote)
    run_case(case_unreadable_audit_falls_back)
    run_case(case_stop_quiet_while_audit_runs)
    run_case(case_failed_precompact_passes_and_clears)
    run_case(case_rewrite_check_cost)
    run_case(case_f1_heading_spellings_start_the_list)
    run_case(case_f2_rewrite_after_earlier_block_is_judged)
    run_case(case_f3_closed_feedback_done_may_be_dropped)
    run_case(case_n1_prose_line_is_not_a_heading)
    run_case(case_n2_heading_count_with_words_is_a_heading)
    run_case(case_n3_f1_spellings_and_fence_lines_are_controls)
    run_case(case_n4_differing_rewrite_is_blocked_again)
    run_case(case_f6_missing_handoff_passes_and_keeps_flag)
    run_case(case_audit_reply_skips_request_blob)

    print("Part 12: the drop check, a proof from REST or the owner-feedback inbox (hooks/guard_handoff.py, hooks/reread_check.py)")
    run_case(case_drop_merged_pr_may_go)
    run_case(case_drop_closed_pr_may_go)
    run_case(case_drop_open_pr_is_kept)
    run_case(case_drop_rest_failure_keeps)
    run_case(case_drop_unknown_pr_keeps)
    run_case(case_drop_other_repo_line_keeps)
    run_case(case_drop_closed_inbox_fb_may_go)
    run_case(case_drop_fb_with_open_twin_is_kept)
    run_case(case_drop_unreadable_inbox_keeps)
    run_case(case_stop_reads_proofs_not_rest)
    run_case(case_stop_without_proof_refuses_with_no_gh_call)
    run_case(case_no_drop_costs_no_gh_call)
    run_case(case_opened_open_pr_is_required)
    run_case(case_opened_unknown_pr_is_required)
    run_case(case_opened_named_pr_passes_with_no_read)
    run_case(case_opened_done_pr_may_go)
    run_case(case_opened_other_repo_pr_is_required)
    run_case(case_opened_api_pr_is_required)
    run_case(case_api_create_forms)
    run_case(case_drop_asks_once_per_distinct_id)
    run_case(case_foreign_bare_name_line_keeps_its_pr)
    run_case(case_foreign_bare_name_past_first_page_keeps_its_pr)
    run_case(case_long_line_name_past_cut_keeps_its_pr)
    run_case(case_long_line_plain_name_may_go)
    run_case(case_unstored_line_keeps_its_pr)
    run_case(case_stored_line_plain_name_may_go)
    run_case(case_names_read_failure_keeps_the_id)
    run_case(case_empty_names_read_keeps_today_rule)
    run_case(case_line_naming_this_repo_keeps_its_pr_provable)
    run_case(case_stand_and_names_reads_are_the_only_calls)
    run_case(case_stand_merged_pr_warns_not_refuses)
    run_case(case_stand_unknown_pr_does_not_warn)
    run_case(case_stand_warning_is_inside_the_window_only)
    run_case(case_step_hyphen_slug_is_not_held_by_its_prefix)
    run_case(case_step_missing_id_is_refused)
    run_case(case_precompact_state_holds_step_and_lane_ids)
    run_case(case_plan_unread_refuses_an_agent_or_task_spawn)
    run_case(case_plan_read_with_the_read_tool_clears_the_debt)
    run_case(case_plan_changed_after_its_read_is_refused_again)
    run_case(case_plan_spawn_from_an_agent_passes_and_clears_nothing)
    run_case(case_plan_removed_after_the_compaction_clears_the_debt)
    run_case(case_plan_read_before_a_compaction_does_not_count_after_it)
    run_case(case_plan_reorient_print_is_not_a_read)
    run_case(case_plan_bare_git_show_counts_as_a_read)
    run_case(case_plan_git_dash_c_show_counts_as_a_read)
    run_case(case_plan_piped_git_show_counts_as_no_read)
    run_case(case_plan_pointer_dropped_by_a_rewrite_is_refused_while_the_plan_exists)
    run_case(case_plan_pointer_dropped_once_the_plan_is_gone_passes)
    run_case(case_plan_pointer_is_kept_when_the_git_read_fails)
    run_case(case_plan_pointer_line_needs_words_beside_it)
    run_case(case_plan_spawn_starts_git_at_most_once)
    run_case(case_plain_spawn_under_plan_debt_starts_no_git)
    run_case(case_audit_brief_asks_for_step_and_lane_ids)
    run_case(case_fb_suffix_holds_its_feedback_id)
    run_case(case_lease_brake_holds_lease_at_stop)
    run_case(case_job_suffix_holds_its_job_id_at_stop)
    run_case(case_cs_step_is_no_step_id_at_compaction)
    run_case(case_cs_step_holds_no_step_id_at_stop)
    run_case(case_look_alike_host_does_not_mark_its_pr_foreign)
    run_case(case_host_path_marks_its_pr_foreign)
    run_case(case_subdomain_host_marks_its_pr_foreign)
    run_case(case_handoff_write_cut_is_dropped_at_next_compaction)
    run_case(case_agent_write_cut_is_dropped)
    run_case(case_cut_is_keyed_by_the_handoff_file)
    run_case(case_cut_before_first_compaction_is_dropped)
    run_case(case_cut_added_back_is_not_dropped)
    run_case(case_cut_survives_unreadable_handoff)
    run_case(case_cut_survives_plain_exit)
    run_case(case_clear_copies_cut_to_new_session)
    run_case(case_cut_cost_refused_and_other_path_writes)
    run_case(case_removed_line_is_listed_once)
    run_case(case_cut_overflow_keeps_every_removed_line)
    run_case(case_audit_pages_are_swept_and_cleared)

    if FAILED:
        print()
        print("test_handoff_wave2 FAIL: %d failing check(s)" % len(FAILED))
        return 1
    print()
    print("test_handoff_wave2 PASS: all checks right")
    return 0


def run_named(names):
    """`python hooks/test_handoff_wave2.py <case> ...`: run only the named cases, so one case can be shown red or green
    without the minutes of the full run."""
    for name in names:
        fn = globals().get(name)
        if not (name.startswith("case_") and callable(fn)):
            check("named case %s exists" % name, False, "this file has no case of that name")
            continue
        run_case(fn)
    if FAILED:
        print()
        print("test_handoff_wave2 FAIL: %d failing check(s)" % len(FAILED))
        return 1
    print()
    print("test_handoff_wave2 PASS: named cases right")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(run_named(sys.argv[1:]) if sys.argv[1:] else main())
    finally:
        shutil.rmtree(RUN_FOLDER, ignore_errors=True)
