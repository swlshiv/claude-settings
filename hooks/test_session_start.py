#!/usr/bin/env python3
"""Session-start notice for agent worktrees. hooks/session_start.sh prints
one notice when more than 50 agent worktrees (`.claude/worktrees/agent-*` and the
Workflow agents' `wf_<run>-<n>`) exist. At exactly 50 it prints
none. Real git repo and real `git worktree add`. The hook runs as the harness runs it: `sh
session_start.sh` with the session payload on stdin. Stdlib only. Exit 0 on PASS, 1 on FAIL.

    python hooks/test_session_start.py
"""
import collections
import hashlib
import importlib.util
import json
import os
import re
import select
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
HOOK = os.path.join(HERE, "session_start.sh")
sys.path.insert(0, os.path.join(HERE, "..", "lint"))
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
RUN_FOLDER = _test_temp.run_folder()
sys.path.insert(0, os.path.join(HERE, "..", "testing"))
import tracked_tree  # noqa: E402  copies the repo's lint folder into the pointer clone (testing/tracked_tree.py)
import capped_tree  # noqa: E402  one home of a fixture tree whose stdout cap is the fixture's (testing/capped_tree.py)
from shards import shard_loader  # noqa: E402  the one shard helper (testing/shards.py)
sys.path.insert(0, os.path.join(HERE, "..", "janitor"))
import sweep  # noqa: E402  the home of the agent worktree name test (janitor/sweep.py)
import test_ruled_store as fixture  # noqa: E402  the one home of a ruled-store fixture (lint/test_ruled_store.py)
import children  # noqa: E402  the one reader of the child list and of the repos a lane merges in (lint/children.py)
import git_reads  # noqa: E402  the one reader of the session records (hooks/git_reads.py)
import own_session  # noqa: E402  the one reader of the roster rows and the created session ids (hooks/own_session.py)
import lease  # noqa: E402  the hat lease records and the hats they name (hooks/lease.py)
import lease_fixture  # noqa: E402  the lease record fixtures, one home (testing/lease_fixture.py)
from shared_names import AGENT_WAITING_TEXT  # noqa: E402  the waiting notice's text (hooks/shared_names.py)
import limits  # noqa: E402  the one reader of the fixed limits, the live hooks/limits.json (hooks/limits.py)
SESSION = "session-start-cases"  # the session id every run_hook payload names
VCS = "g" + "it"  # assembled so this file cannot itself look like the command it tests
IDENT = ["-c", "user.email=session-start-cases@example.invalid", "-c", "user.name=session-start-cases"]
LIMIT = 50  # the notice starts above this many agent worktrees
NOTICE = re.compile(r"agent[ -]worktree", re.IGNORECASE)
# The one printed line whose text starts "session tier: ", quoted in the hook's printf call.
TIER_PRINTF = re.compile(r"'(session tier: .*)'[ \t]*$", re.MULTILINE)
UNKNOWN_LINE = "repo caution: unknown, the level could not be read"  # the hook's line when the caution level is unread
# A hang guard for the cut-off runs. No assert reads it: a hook that never reaches its step ends at EOF.
HOOK_WAIT = 120


def hook_role_line():
    """The tier line's text as the hook file holds it, so a wording change in the hook edits no test."""
    with open(HOOK, encoding="utf-8") as handle:
        found = TIER_PRINTF.findall(handle.read())
    if len(found) != 1:
        sys.exit("fixture setup failed: expected one session tier line in %s, found %d" % (HOOK, len(found)))
    return found[0]


def sentences(line):
    """The line's sentences, cut at each ". " as merge_role_sentence cuts."""
    return re.split(r"(?<=\.) ", line)


def merge_role_sentence(line):
    """The sentence of the tier line that holds `merge --role`: from the ". " before it to the ". " after it, or to the line's ends."""
    at = line.index("merge --role")
    start = line.rfind(". ", 0, at)
    end = line.find(". ", at)
    return line[0 if start < 0 else start + 2:len(line) if end < 0 else end + 1]


def sh_exe(name="sh"):
    """Git's own sh.exe (or bash.exe, with name="bash") on Windows, by full path. A bare name can resolve to the WSL stub."""
    if os.name != "nt":
        return shutil.which(name) or name
    for var in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)"):
        candidate = os.path.join(os.environ.get(var) or "", "Git", "bin", name + ".exe")
        if os.path.isfile(candidate):
            return candidate
    sys.exit("fixture setup failed: Git %s.exe not found" % name)


# Git for Windows' sh.exe is a launcher: before the script runs, it puts its own folders ahead of PATH, so a stub folder
# put first on PATH is no longer first inside sh. sh_argv puts the stub folders first again, inside the shell the launcher
# started. A case may set WINDOWS_LAUNCH to True to run this form on Linux.
WINDOWS_LAUNCH = os.name == "nt"
STUB_FIRST = 'PATH="$1:$PATH"; export PATH; shift; exec sh "$@"'  # $1: the folders as sh reads them, then sh's arguments


def sh_path(native_folders):
    """Native folders joined by os.pathsep, as sh reads a PATH: a drive letter C: becomes /c and each separator a colon.
    Plain string handling, so no cygpath is needed. Git for Windows mounts drives under /c by default."""
    parts = []
    for folder in native_folders.split(os.pathsep):
        match = re.match(r"([A-Za-z]):(.*)$", folder)
        if match:
            folder = "/" + match.group(1).lower() + match.group(2)
        parts.append(folder.replace("\\", "/"))
    return ":".join(parts)


def native_path(sh_folder):
    """One folder as native git reads it: the inverse of sh_path for one folder. On Windows a leading /c/ becomes C:/, since
    git.exe cannot read the /c form that `pwd -P` prints under Git Bash. Every POSIX folder is returned unchanged."""
    match = re.match(r"/([A-Za-z])(/|$)", sh_folder) if os.name == "nt" else None
    if match is None:
        return sh_folder
    return match.group(1).upper() + ":/" + sh_folder[match.end():]


def sh_argv(path_dirs, *sh_args):
    """The argv that runs sh with `sh_args`. With `path_dirs` (native folders joined by os.pathsep), those folders lead PATH
    inside that sh. Off Windows, or with no folders, the argv is the plain one."""
    if path_dirs is None or not WINDOWS_LAUNCH:
        return [sh_exe(), *sh_args]
    return [sh_exe(), "-c", STUB_FIRST, "sh", sh_path(path_dirs), *sh_args]


def vcs(where, *args):
    answer = subprocess.run([VCS, "-C", where, *IDENT, *args], capture_output=True, text=True,
                            timeout=60)
    if answer.returncode != 0:
        sys.exit("fixture setup failed: %s %s: %s" % (VCS, " ".join(args), answer.stderr.strip()))
    return answer


class SessionStartAgentWorktreeNoticeTests(unittest.TestCase):

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="session_start_cases_", dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, self.root, True)
        self.config = os.path.join(self.root, "cfg")
        os.makedirs(self.config)
        # Names the SessionEnd hook, so the disarmed notice stays silent in every run.
        with open(os.path.join(self.config, "settings.json"), "w", encoding="utf-8") as handle:
            handle.write('{"hooks": {"SessionEnd": []}}\n')
        self.primary = os.path.join(self.root, "repo")
        os.makedirs(self.primary)
        vcs(self.primary, "init", "-q", "-b", "main", ".")
        # Ignores the worktree folder, so the dirty count in the hook's first line never moves.
        self.put(os.path.join(self.primary, ".gitignore"), ".claude/\n")
        self.put(os.path.join(self.primary, "f.txt"), "base\n")
        vcs(self.primary, "add", "-A")
        vcs(self.primary, "commit", "-q", "-m", "first")
        self.made = 0

    def put(self, path, text, newline="\n"):
        # LF on every platform. Text mode writes CRLF on Windows, and a CRLF file reads dirty or clean by the reader's core.autocrlf.
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline=newline) as handle:
            handle.write(text)

    def link_to(self, target, link):
        """A symlink at `link` to `target`, or a skip when this account cannot make one. Returns `link`."""
        try:
            os.symlink(target, link)
        except (OSError, NotImplementedError) as error:
            self.skipTest("this account cannot create a symlink: %s" % error)
        return link

    def python_shim(self):
        """A folder whose `python3` logs one line per start and runs the real interpreter. Returns the folder and the log path."""
        folder = os.path.join(self.root, "shim")
        log = os.path.join(self.root, "python-starts.log")
        self.put(os.path.join(folder, "python3"), "#!/bin/sh\necho x >> '%s'\nexec '%s' \"$@\"\n" % (log, sys.executable))
        os.chmod(os.path.join(folder, "python3"), 0o755)
        return folder, log

    def add_agent_worktrees(self, count, name="agent-s%03d"):
        for _ in range(count):
            self.made += 1
            path = os.path.join(self.primary, ".claude", "worktrees", name % self.made)
            vcs(self.primary, "worktree", "add", "-q", "--detach", "--no-checkout", path, "HEAD")

    def mktemp_shim(self, name, tmpdir):
        """A folder whose `mktemp` passes its arguments to the real mktemp and logs the path it hands out. When the caller names no
        template, the shim adds one in `tmpdir`, so a file or a folder (`-d`) lands there: macOS mktemp ignores TMPDIR. A caller's
        own template wins. Returns the folder and the log path. Written LF, with forward-slash paths."""
        folder = os.path.join(self.root, "shim-mktemp-" + name)
        log = os.path.join(self.root, "mktemp-" + name + ".log")
        os.makedirs(folder)
        script = os.path.join(folder, "mktemp")
        with open(script, "w", encoding="utf-8", newline="\n") as handle:
            handle.write("#!/bin/sh\ntpl=; for a; do case $a in -*) ;; *) tpl=1 ;; esac; done\n"
                         "[ -n \"$tpl\" ] || set -- \"$@\" '%s/tmp.XXXXXXXXXX'\n"
                         "out=$('%s' \"$@\") || exit 1\nprintf '%%s\\n' \"$out\" >> '%s'\nprintf '%%s\\n' \"$out\"\n"
                         % (tmpdir.replace("\\", "/"), shutil.which("mktemp").replace("\\", "/"), log.replace("\\", "/")))
        os.chmod(script, 0o755)
        return folder, log

    def point_at(self, layout_json=None, folders=()):
        """A pointer dir with lint/layout.py and layout.json, named by the config's CLAUDE.md. A second call rewrites
        the same files. `folders` copies those repo folders whole, as tracked_tree lists them, so a layout that reads
        hooks/ beside it finds that folder in the pointer too."""
        pointer = os.path.join(self.root, "pointer")
        os.makedirs(os.path.join(pointer, "lint"), exist_ok=True)
        if folders:
            tracked_tree.copy_tracked(pointer, *folders)
        else:
            for name in ("layout.py", "layout.json"):
                shutil.copy(os.path.join(HERE, "..", "lint", name), os.path.join(pointer, "lint", name))
            os.makedirs(os.path.join(pointer, "hooks"), exist_ok=True)  # layout.py switches its streams through it in its main block
            shutil.copy(os.path.join(HERE, "utf8_streams.py"), os.path.join(pointer, "hooks", "utf8_streams.py"))
        if layout_json is not None:
            with open(os.path.join(pointer, "lint", "layout.json"), "w", encoding="utf-8") as handle:
                handle.write(layout_json)
        with open(os.path.join(self.config, "CLAUDE.md"), "w", encoding="utf-8") as handle:
            handle.write("@%s/CLAUDE.md\n" % pointer.replace("\\", "/"))

    def write_extras(self, keys):
        """The repo's extras file holds `keys` as JSON, beside the kinds key every extras file has."""
        os.makedirs(os.path.join(self.primary, ".claude"), exist_ok=True)
        with open(os.path.join(self.primary, ".claude", "layout-extras.json"), "w", encoding="utf-8") as handle:
            json.dump(dict({"kinds": {}}, **keys), handle)

    def hook_launch(self, remote=None, fetch_timeout="30", session_cwd=None, source=None, compact=False,
                    remote_session_id=None, path_dir=None, trace_file=None, ref=None, session_id=SESSION, agent_id=None):
        """The hook's argv, environment, stdin payload and cwd, as the harness starts it. The arguments are run_hook's,
        and run_hook and the cut-off runs both start here, so the environment is built in one place.
        session_id: the payload's session_id, or None to send none. agent_id: the payload's agent_id, or None to send none."""
        where = self.primary if session_cwd is None else session_cwd
        # Forward slashes: the hook reads "cwd" with sed, and a doubled backslash is not a path.
        body = {"cwd": where.replace("\\", "/")}
        if session_id is not None:
            body["session_id"] = session_id
        if agent_id is not None:
            body["agent_id"] = agent_id
        if source is not None:
            body["source"] = source
        payload = json.dumps(body, separators=(",", ":") if compact else None)
        env = dict(os.environ, CLAUDE_CONFIG_DIR=self.config, CLAUDE_SETTINGS_FETCH_TIMEOUT=fetch_timeout)
        env.pop("CLAUDE_ENV_FILE", None)  # a cloud runner's own env file is never written by a case
        env.update(getattr(self, "pinned_env", {}))  # a case may pin git's config, such as an empty global file
        if path_dir is not None:
            env["PATH"] = path_dir + os.pathsep + env.get("PATH", "")
        if trace_file is not None:
            env["GIT_TRACE"] = trace_file.replace("\\", "/")
        # The test runner may itself be a cloud session, so each run sets the variable it means.
        env.pop("CLAUDE_CODE_REMOTE", None)
        env.pop("CLAUDE_CODE_REMOTE_SESSION_ID", None)
        env.pop("CLAUDE_CODE_SESSION_ID", None)
        env.pop("CLAUDE_CODE_HOST_SESSION_ID", None)  # a desktop session's id: the lease reader reads it, so no run keeps one
        env.pop("CLAUDE_SETTINGS_REF", None)
        if ref is not None:
            env["CLAUDE_SETTINGS_REF"] = ref
        if remote is not None:
            env["CLAUDE_CODE_REMOTE"] = remote
        if remote_session_id is not None:
            env["CLAUDE_CODE_REMOTE_SESSION_ID"] = remote_session_id
        return sh_argv(path_dir, getattr(self, "hook", HOOK)), env, payload, where

    def run_hook(self, remote=None, fetch_timeout="30", session_cwd=None, source=None, compact=False,
                 remote_session_id=None, path_dir=None, trace_file=None, ref=None, session_id=SESSION, agent_id=None):
        """The hook's stdout lines. Its stderr lands in self.last_stderr.

        agent_id: the payload's agent_id, as an agent's own SessionStart carries it, or None to send none.
        remote: the CLAUDE_CODE_REMOTE value, or None to unset it as a non-cloud runner does.
        remote_session_id: the CLAUDE_CODE_REMOTE_SESSION_ID value, "" for an empty one, or None to unset it.
        session_cwd: the session's cwd, in the payload and as the process cwd; None means the primary checkout.
        source: the payload's "source" (startup, resume, ...), or None to send none.
        compact: send the payload with no spaces after its separators, the way the hook's sed must also read it.
        path_dir: a folder put first on PATH, such as a git shim's folder, or None for the runner's own PATH.
        trace_file: a file git appends its own trace to (GIT_TRACE), or None for no trace.
        ref: the CLAUDE_SETTINGS_REF value, or None to unset it (the recovery is off unless a case turns it on).
        session_id: the payload's session_id, or None to send none.
        """
        argv, env, payload, where = self.hook_launch(remote=remote, fetch_timeout=fetch_timeout,
                                                     session_cwd=session_cwd, source=source, compact=compact,
                                                     remote_session_id=remote_session_id, path_dir=path_dir,
                                                     trace_file=trace_file, ref=ref, session_id=session_id,
                                                     agent_id=agent_id)
        answer = subprocess.run(argv, input=payload, capture_output=True, text=True, env=env, cwd=where,
                                timeout=120)
        self.last_stderr = answer.stderr
        self.assertEqual(answer.returncode, 0, "the hook exited %d" % answer.returncode)
        return answer.stdout.splitlines()

    def test_no_notice_at_fifty_and_one_notice_at_fifty_one(self):
        baseline = self.run_hook()
        # Control: the hook really ran. Without its first line, "no notice" would pass vacuously.
        self.assertTrue(any(line.startswith("checkout ") for line in baseline),
                        "the hook printed no checkout line: %r" % baseline)
        self.add_agent_worktrees(LIMIT)
        at_limit = self.run_hook()
        with self.subTest(agent_worktrees=LIMIT):
            extra = [line for line in at_limit if line not in baseline]
            self.assertEqual(extra, [], "a notice printed at %d agent worktrees" % LIMIT)
        self.add_agent_worktrees(1, name="wf_0ae5db7a-84e-%d")  # a Workflow script agent's tree counts too
        above = self.run_hook()
        extra = [line for line in above if line not in baseline]
        with self.subTest(agent_worktrees=LIMIT + 1):
            self.assertEqual(len(extra), 1, "expected one notice at %d agent worktrees, got %r"
                             % (LIMIT + 1, extra))
            self.assertIn(str(LIMIT + 1), extra[0], "the notice does not state the count: %r" % extra[0])
            self.assertRegex(extra[0], NOTICE, "the notice does not name agent worktrees: %r" % extra[0])

    def outside_a_git_tree(self):
        """A folder under the run root that is no git tree. The probe proves it, or the case tests nothing."""
        outside = os.path.join(self.root, "outside")
        os.makedirs(outside)
        probe = subprocess.run([VCS, "-C", outside, "rev-parse", "--show-toplevel"], capture_output=True,
                               text=True, timeout=60)
        self.assertNotEqual(probe.returncode, 0, "the folder is inside a git tree, so the case tests nothing: %r"
                            % outside)
        return outside

    def kill_group(self, proc):
        """Kills the process group a case started with start_new_session, so no shim sleep outlives the case."""
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass  # macOS answers EPERM, not ESRCH, for a group with no live members

class SessionStartAgentTreeNameTests(unittest.TestCase):
    """session_start.sh holds a copy of the agent worktree name test (decision `copied-lists-fail`)."""

    def test_the_hook_counts_the_names_the_janitor_takes_as_agent_trees(self):
        with open(HOOK, encoding="utf-8") as handle:
            found = re.findall(r"""grep -E -c '([^']*)' "\$wl_out\"""", handle.read())
        self.assertEqual(len(found), 1, "expected one worktree count pattern in the hook, found %r" % found)
        primary = os.path.join(RUN_FOLDER, "name-test")
        for name, is_agent in (("wf_0ae5db7a-84e-2", True), ("agent-a1b2c3", True), ("agent-", True),
                               ("wf_notes", False), ("wf_", False), ("xwf_1-2", False),
                               ("xwf_0ae5db7a-84e-2", False), ("wf_0ae5db7a-84e-2x", False)):
            with self.subTest(name=name):
                path = "%s/.claude/worktrees/%s" % (primary, name)
                answer = subprocess.run(["grep", "-E", "-c", found[0]], input="worktree %s\n" % path,
                                        capture_output=True, text=True, timeout=60)
                self.assertIn(answer.returncode, (0, 1), "grep could not run: %s" % answer.stderr)
                self.assertEqual((answer.returncode == 0, sweep._is_agent_worktree(primary, path)),
                                 (is_agent, is_agent), "(hook, janitor) disagree with the expected answer")


class SessionStartCautionTests(SessionStartAgentWorktreeNoticeTests):
    """The repo's caution level prints once at session start (decision repo-kind-and-caution)."""

    def assert_unknown_caution(self, lines):
        """The unknown line prints once, never a public line. Layout.py's facts and acts come with it, which
        shows the line came from the layout's own read and not from the hook's fallback."""
        self.assertIn(UNKNOWN_LINE, lines)
        self.assertEqual(len([l for l in lines if l.startswith("repo caution: ")]), 1, lines)
        self.assertFalse(any(line.startswith("repo caution: public") for line in lines), lines)
        self.assertTrue(any(line.startswith("repo fact: ") for line in lines), lines)
        self.assertTrue(any(line.startswith("repo act: ") for line in lines), lines)

    def test_private_visibility_prints_the_private_solo_level(self):
        self.point_at()
        self.write_extras({"visibility": "private"})
        lines = self.run_hook()
        self.assertIn("repo caution: private-solo", lines)
        self.assertTrue(any(line.startswith("repo fact: ") for line in lines))
        self.assertEqual(len([l for l in lines if l.startswith("repo caution: ")]), 1)

    def test_public_visibility_prints_the_public_level(self):
        self.point_at()
        self.write_extras({"visibility": "public"})
        lines = self.run_hook()
        self.assertIn("repo caution: public", lines)
        self.assertEqual(len([l for l in lines if l.startswith("repo caution: ")]), 1)

    def test_no_extras_file_prints_unknown_never_public(self):
        self.point_at()
        self.assert_unknown_caution(self.run_hook())

    def test_an_extras_file_with_no_readable_visibility_prints_unknown_never_public(self):
        self.point_at()
        for keys in ({}, {"visibility": None}, {"visibility": 3}, {"visibility": "default"},
                     {"visibility": "secret-ish"}):
            with self.subTest(keys=keys):
                self.write_extras(keys)
                self.assert_unknown_caution(self.run_hook())

    def test_a_read_that_cannot_run_prints_unknown_never_a_level(self):
        self.point_at(layout_json="{broken")
        lines = self.run_hook()
        self.assertIn(UNKNOWN_LINE, lines)
        self.assertFalse(any(line.startswith("repo caution: public") for line in lines))


class SessionStartTierLineTests(SessionStartAgentWorktreeNoticeTests):
    """The session-tier line prints once, after the checkout line, when CLAUDE_CODE_REMOTE is exactly "true" or
    CLAUDE_CODE_REMOTE_SESSION_ID is non-empty. A local lane session sets only the id, so it still reads its record."""

    # The 51-worktree case builds 51 worktrees; this class does not repeat it.
    test_no_notice_at_fifty_and_one_notice_at_fifty_one = None

    def role_lines(self, lines):
        return [line for line in lines if line.startswith("session tier:")]

    def test_cloud_prints_the_tier_line_once_right_after_the_checkout_line(self):
        expected = hook_role_line()
        lines = self.run_hook(remote="true")
        self.assertTrue(lines and lines[0].startswith("checkout "), "no checkout line first: %r" % lines)
        self.assertEqual(self.role_lines(lines), [expected])
        self.assertEqual(lines.index(expected), 1, "the tier line is not after the checkout line: %r" % lines)

    def test_no_tier_line_unless_the_variable_is_exactly_true(self):
        expected = hook_role_line()
        # None is a runner that never sets it; the rest are values the hook must not treat as cloud.
        for remote in (None, "", "false", "1", "TRUE"):
            with self.subTest(remote=remote):
                lines = self.run_hook(remote=remote)
                self.assertTrue(lines and lines[0].startswith("checkout "), "no checkout line: %r" % lines)
                self.assertEqual(self.role_lines(lines), [])
                self.assertNotIn(expected, lines)

    def test_the_tier_line_prints_with_no_remote_and_a_tiny_fetch_timeout(self):
        # The line needs no network, so a fetch bound too short for the bounded git calls still leaves it.
        lines = self.run_hook(remote="true", fetch_timeout="0.01")
        self.assertEqual(self.role_lines(lines), [hook_role_line()])

    def test_cloud_prints_the_tier_line_once_outside_any_git_tree(self):
        # The line needs no git, so a cloud session whose cwd is no checkout still gets it, with no stderr.
        outside = self.outside_a_git_tree()
        expected = hook_role_line()
        lines = self.run_hook(remote="true", session_cwd=outside)
        self.assertEqual(self.last_stderr, "", "the hook wrote to stderr: %r" % self.last_stderr)
        self.assertEqual(self.role_lines(lines), [expected], "the tier line is not printed once: %r" % lines)

    # A local lane session sets CLAUDE_CODE_REMOTE_SESSION_ID and not CLAUDE_CODE_REMOTE, so the id alone must print the line.
    def test_a_session_id_alone_prints_the_tier_line_in_a_git_tree(self):
        lines = self.run_hook(remote_session_id="cse_abc")
        self.assertTrue(lines and lines[0].startswith("checkout "), "no checkout line first: %r" % lines)
        self.assertEqual(self.role_lines(lines), [hook_role_line()],
                         "no tier line in a git tree with CLAUDE_CODE_REMOTE unset and a session id set: %r" % lines)

    def test_a_session_id_alone_prints_the_tier_line_outside_a_git_tree(self):
        outside = self.outside_a_git_tree()
        lines = self.run_hook(session_cwd=outside, remote_session_id="cse_abc")
        self.assertEqual(self.last_stderr, "", "the hook wrote to stderr: %r" % self.last_stderr)
        self.assertEqual(self.role_lines(lines), [hook_role_line()],
                         "no tier line outside a git tree with CLAUDE_CODE_REMOTE unset and a session id set: %r"
                         % lines)

    # Green controls: with neither variable set, or the id empty, the hook must print no tier line.
    def test_no_tier_line_with_both_variables_unset_in_a_git_tree(self):
        lines = self.run_hook()
        self.assertTrue(lines and lines[0].startswith("checkout "), "no checkout line first: %r" % lines)
        self.assertEqual(self.role_lines(lines), [], "a tier line printed with both variables unset: %r" % lines)

    def test_no_tier_line_with_both_variables_unset_outside_a_git_tree(self):
        outside = self.outside_a_git_tree()
        lines = self.run_hook(session_cwd=outside)
        self.assertEqual(self.last_stderr, "", "the hook wrote to stderr: %r" % self.last_stderr)
        self.assertEqual(self.role_lines(lines), [], "a tier line printed with both variables unset: %r" % lines)

    def test_no_tier_line_with_an_empty_session_id_in_a_git_tree(self):
        lines = self.run_hook(remote_session_id="")
        self.assertTrue(lines and lines[0].startswith("checkout "), "no checkout line first: %r" % lines)
        self.assertEqual(self.role_lines(lines), [], "a tier line printed with an empty session id: %r" % lines)


@unittest.skipIf(os.name == "nt", "a cloud session runs on Linux, and the case sources a POSIX env file")
class SessionStartCloudPathTests(SessionStartAgentWorktreeNoticeTests):
    """In a cloud session the Bash tool finds an installed tool by its short name. The tool runs CLAUDE_ENV_FILE's
    lines before each command, in the same shell (Claude Code docs, env-vars), so the case sources that file in a
    fresh non-interactive bash. The shell reads no rc file, so only the env file can put the tool on PATH."""

    def start(self, remote, session_cwd=None, marker="checkout ", env_file=None):
        """Runs the hook once with a throwaway HOME that holds an installed wait-pid. Returns (the bin folder, the
        env file). marker: the start of a line that shows the hook ran to its report."""
        home = os.path.join(self.root, "cloud-home")
        bin_dir = os.path.join(home, ".claude", "bin")
        os.makedirs(bin_dir)
        tool = os.path.join(bin_dir, "wait-pid")
        with open(tool, "w", encoding="utf-8") as out:
            out.write("#!/bin/sh\nexit 0\n")
        os.chmod(tool, 0o755)
        env_file = env_file or os.path.join(self.root, "session-env.sh")
        self.pinned_env = {"HOME": home, "CLAUDE_CONFIG_DIR": os.path.join(home, ".claude"),
                           "CLAUDE_ENV_FILE": env_file}
        self.start_lines = self.run_start(remote, session_cwd, marker)
        return bin_dir, env_file

    def run_start(self, remote, session_cwd=None, marker="checkout "):
        lines = self.run_hook(remote=remote, source="startup", session_cwd=session_cwd)
        # Control: the hook ran to its report, so an empty env file is its choice and not a run that stopped.
        self.assertTrue(any(line.startswith(marker) for line in lines),
                        "the hook printed no %r line: %r" % (marker, lines))
        return lines

    def env_lines(self, env_file):
        if not os.path.exists(env_file):
            return []
        with open(env_file, encoding="utf-8") as src:
            return [line for line in src.read().splitlines() if line.strip()]

    def assert_fresh_bash_finds_the_tools(self, bin_dir, env_file):
        shell = subprocess.run(
            ["bash", "--noprofile", "--norc", "-c",
             '[ ! -f "$1" ] || . "$1"; command -v wait-pid; printf "%s\\n" "${PATH%%:*}"', "bash", env_file],
            capture_output=True, text=True, timeout=60,
            env={"HOME": self.pinned_env["HOME"], "PATH": "/usr/bin:/bin"})
        self.assertEqual(shell.stdout.splitlines(), [os.path.join(bin_dir, "wait-pid"), bin_dir],
                         "after a cloud start a fresh bash does not find wait-pid first on PATH in the installed bin")

    def test_cloud_start_puts_the_installed_tools_first_on_the_bash_tool_path(self):
        self.assert_fresh_bash_finds_the_tools(*self.start("true"))

    def test_cloud_start_outside_a_git_tree_puts_the_installed_tools_on_the_path(self):
        # The hook leaves early outside a git tree, and a cloud session may start there.
        self.assert_fresh_bash_finds_the_tools(
            *self.start("true", session_cwd=self.outside_a_git_tree(), marker="session tier:"))

    def test_local_start_writes_no_env_line_and_no_rc_file(self):
        _, env_file = self.start(None)
        self.assertEqual(self.env_lines(env_file), [], "a local start wrote to the env file")
        written = [n for n in (".bashrc", ".zshrc", ".profile", ".bash_profile", ".zshenv")
                   if os.path.exists(os.path.join(self.pinned_env["HOME"], n))]
        self.assertEqual(written, [], "a local start wrote an rc file")

    def test_second_cloud_start_adds_no_second_path_line(self):
        _, env_file = self.start("true")
        first = self.env_lines(env_file)
        self.run_start("true")
        self.assertEqual(self.env_lines(env_file), first, "a second cloud start changed the env file")

    def test_unwritable_env_file_prints_one_plain_line_and_no_stderr(self):
        env_file = os.path.join(self.root, "env-file-is-a-folder")
        os.makedirs(env_file)  # a folder cannot be appended to, by any user
        self.start("true", env_file=env_file)
        told = [line for line in self.start_lines if "CLAUDE_ENV_FILE" in line]
        self.assertEqual([line.split(":", 1)[0] for line in told], ["cloud PATH"],
                         "want one cloud PATH line about the env file, got %r" % told)
        self.assertEqual(self.last_stderr, "", "the failed write reached stderr")

    def test_install_and_the_hook_hold_the_same_one_path_line(self):
        found = []
        for path in (os.path.join(HERE, "..", "install.sh"), HOOK):
            with open(path, encoding="utf-8") as src:
                lines = [line for line in src.read().splitlines()
                         if "export PATH" in line and ".claude/bin" in line and not line.lstrip().startswith("#")]
            self.assertEqual(len(lines), 1, "want one export PATH line naming .claude/bin in %s, got %r"
                             % (os.path.basename(path), lines))
            found.append(re.findall(r"'(export PATH=[^']*)'", lines[0]))
        self.assertEqual(len(found[1]), 1, "the hook's PATH line is not one quoted export: %r" % found[1])
        self.assertEqual(found[0], found[1], "install.sh and session_start.sh write different PATH lines")


class SessionStartSelfLineTests(SessionStartAgentWorktreeNoticeTests):
    """The "your own session" line prints once in every session, cloud or local, in a git tree or not, and does not
    depend on the tier line (decision session-self-line)."""

    # The 51-worktree case builds 51 worktrees; this class does not repeat it.
    test_no_notice_at_fifty_and_one_notice_at_fifty_one = None

    def test_every_session_gets_the_self_line_once(self):
        outside = self.outside_a_git_tree()
        for name, kwargs in (("local", {}), ("cloud", {"remote": "true"}),
                             ("local outside git", {"session_cwd": outside}),
                             ("cloud outside git", {"remote": "true", "session_cwd": outside})):
            with self.subTest(name):
                lines = self.run_hook(**kwargs)
                found = [line for line in lines if line.startswith("your own session:")]
                self.assertEqual(len(found), 1, "not printed once: %r" % lines)
                self.assertIn('session_id "self"', found[0])
                self.assertIn("pass get_session no session_id", found[0])
                self.assertEqual(self.last_stderr, "")

    @unittest.skipIf(os.name == "nt", "the PATH without git is built from symlinks")
    def test_a_machine_without_git_still_gets_the_self_line(self):
        tools = os.path.join(self.root, "no-git-path")
        os.makedirs(tools)
        for tool in ("sh", "cat", "sed", "head", "dirname", "basename", "readlink"):
            os.symlink(shutil.which(tool), os.path.join(tools, tool))
        argv, env, payload, where = self.hook_launch()
        env["PATH"] = tools
        answer = subprocess.run(argv, input=payload, capture_output=True, text=True, env=env, cwd=where, timeout=120)
        self.assertEqual((answer.returncode, answer.stderr), (0, ""))
        lines = answer.stdout.splitlines()
        self.assertEqual([line.split(":")[0] for line in lines], ["your own session"], lines)


class SessionStartSessionHomeTests(SessionStartAgentWorktreeNoticeTests):
    """Rule session-home: a resumed session whose recorded worktree is gone gets one line that says
    so and names EnterWorktree, before any write. The record is `<primary>/.git/session-homes/<session_id>`.
    The record is written by hand here: this hook only reads it, and the guard's own write has its cases."""

    # The 51-worktree case builds 51 worktrees; this class does not repeat it.
    test_no_notice_at_fifty_and_one_notice_at_fifty_one = None

    def record_lane(self, name):
        """A worktree at `.claude/worktrees/<name>`, and a record that names it. Returns its path."""
        lane = os.path.join(self.primary, ".claude", "worktrees", name)
        vcs(self.primary, "worktree", "add", "-q", "--detach", "--no-checkout", lane, "HEAD")
        record = os.path.join(self.primary, ".git", "session-homes", SESSION)
        os.makedirs(os.path.dirname(record), exist_ok=True)
        with open(record, "w", encoding="utf-8") as handle:
            handle.write(lane)
        return lane

    def lose_lane(self, lane):
        """The harness removes the worktree's folder."""
        vcs(self.primary, "worktree", "remove", "--force", lane)

    @staticmethod
    def enter_lines(lines):
        return [line for line in lines if "EnterWorktree" in line]

    def test_resume_with_a_gone_worktree_prints_one_enter_worktree_line(self):
        baseline = self.run_hook(source="resume")
        lane = self.record_lane("lane-gone")
        self.lose_lane(lane)
        lines = self.run_hook(source="resume")
        extra = [line for line in lines if line not in baseline]
        self.assertEqual(len(extra), 1, "want one new line for a gone worktree, got %r" % extra)
        self.assertRegex(extra[0], r"gone|missing|removed", "the line does not say the worktree is gone: %r" % extra[0])
        self.assertNotIn(lane, extra[0], "the line names the lost worktree's path: %r" % extra[0])

    def test_the_compact_source_spelling_prints_the_same_line(self):
        lane = self.record_lane("lane-compact")
        self.lose_lane(lane)
        spaced = self.enter_lines(self.run_hook(source="resume"))
        compact = self.enter_lines(self.run_hook(source="resume", compact=True))
        self.assertEqual(len(compact), 1, "the compact payload prints %d lines naming EnterWorktree" % len(compact))
        self.assertEqual(compact, spaced)

    def test_startup_with_a_gone_worktree_prints_nothing_new(self):
        lane = self.record_lane("lane-startup")
        self.lose_lane(lane)
        lines = self.run_hook(source="startup")
        self.assertEqual(self.enter_lines(lines), [], "a startup printed the resume line: %r" % lines)

    def test_resume_with_no_record_prints_nothing_new(self):
        lines = self.run_hook(source="resume")
        self.assertEqual(self.enter_lines(lines), [], "a resume with no record printed the line: %r" % lines)

    def test_resume_with_the_recorded_folder_present_prints_nothing_new(self):
        self.record_lane("lane-present")
        lines = self.run_hook(source="resume")
        self.assertEqual(self.enter_lines(lines), [], "a present folder printed the line: %r" % lines)

    def test_resume_outside_git_prints_nothing_new(self):
        outside = os.path.join(self.root, "outside")
        os.makedirs(outside)
        probe = subprocess.run([VCS, "-C", outside, "rev-parse", "--show-toplevel"], capture_output=True,
                               text=True, timeout=60)
        self.assertNotEqual(probe.returncode, 0, "the folder is inside a git tree, so the case tests nothing: %r"
                            % outside)
        lines = self.run_hook(source="resume", session_cwd=outside)
        self.assertEqual(self.last_stderr, "", "the hook wrote to stderr: %r" % self.last_stderr)
        self.assertEqual(self.enter_lines(lines), [], "a resume outside git printed the line: %r" % lines)


def tearDownModule():
    shutil.rmtree(RUN_FOLDER, ignore_errors=True)  # test-temp-standard: teardown removes the run folder

class SessionStartAgentCompactTests(SessionStartAgentWorktreeNoticeTests):
    """Rule session-start, an agent's compact SessionStart: the hook exits before it prints anything. An agent shares its
    parent's session, so the checkout line, the orders and the records are the parent's and the agent gets none. The agent
    is named by a non-empty agent_id. An empty agent_id is no agent, and a startup is not a compaction, so both print."""

    # The 51-worktree case builds 51 worktrees; this class does not repeat it.
    test_no_notice_at_fifty_and_one_notice_at_fifty_one = None
    AGENT = "a7c133e7ebe87e487"

    def test_an_agent_compact_start_prints_nothing_in_the_compact_spelling(self):
        lines = self.run_hook(source="compact", agent_id=self.AGENT, compact=True)
        self.assertEqual(lines, [], "an agent's compact start printed: %r" % lines)

    def test_an_agent_compact_start_prints_nothing_in_the_spaced_spelling(self):
        lines = self.run_hook(source="compact", agent_id=self.AGENT, compact=False)
        self.assertEqual(lines, [], "an agent's compact start printed: %r" % lines)

    def test_a_compact_start_with_an_empty_agent_id_still_prints_the_checkout_line(self):
        lines = self.run_hook(source="compact", agent_id="")
        self.assertTrue(any(line.startswith("checkout ") for line in lines),
                        "a compact start with an empty agent_id printed no checkout line: %r" % lines)

    def test_an_agent_startup_still_prints_the_checkout_line(self):
        lines = self.run_hook(source="startup", agent_id=self.AGENT)
        self.assertTrue(any(line.startswith("checkout ") for line in lines),
                        "an agent's startup printed no checkout line: %r" % lines)


class SessionStartLaneRouteTests(SessionStartAgentWorktreeNoticeTests):
    """A cloud session in a repo a lane merges in (lint/children.py merge_repos) that is not on a `lane/` branch gets one line on how it becomes a lane that merges its own work
    (owner, 22:48 CST Dec 23, 2026, relayed: "Have part of the cloud sessions purview be mechanizing this"). A session the owner opens starts on another branch."""

    # The 51-worktree case builds 51 worktrees; this class does not repeat it.
    test_no_notice_at_fifty_and_one_notice_at_fifty_one = None
    MARK = "how to merge from here:"
    MAIL = "swlshiv/session-mailbox"  # the name that marks the mail line

    def origin_at(self, name):
        """A local bare origin whose path ends in `name`, so no case reaches GitHub."""
        origin = os.path.join(self.root, *name.split("/"))
        os.makedirs(origin)
        vcs(origin, "init", "-q", "--bare", "-b", "main", ".")
        vcs(self.primary, "remote", "add", "origin", origin.replace("\\", "/"))

    def real_origin(self, url):
        """Sets the origin to a URL as a session holds it. git reads no config but the repo's own, so no rewrite changes the
        URL, and it may use only the file protocol, so no case reaches the host."""
        empty = os.path.join(self.root, "empty.gitconfig")
        with open(empty, "w", encoding="utf-8"):
            pass
        self.pinned_env = dict(getattr(self, "pinned_env", {}), GIT_CONFIG_COUNT="0", GIT_CONFIG_GLOBAL=empty,
                               GIT_CONFIG_NOSYSTEM="1", GIT_ALLOW_PROTOCOL="file")
        if vcs(self.primary, "remote").stdout.split():
            vcs(self.primary, "remote", "remove", "origin")
        vcs(self.primary, "remote", "add", "origin", url)

    # A repo of the owner that no list names, in each form an origin takes. The last is what a cloud session's git proxy serves.
    UNLISTED = ("https://github.com/swlshiv/made-up-unlisted", "https://github.com/SwlShiv/Made-Up-Unlisted.git",
                "git@github.com:swlshiv/made-up-unlisted.git", "ssh://git@github.com/swlshiv/made-up-unlisted",
                "http://local_proxy@127.0.0.1:1/git/swlshiv/made-up-unlisted")

    def route_lines(self, **run):
        lines = self.run_hook(**run)
        self.assertTrue(lines and lines[0].startswith("checkout "), "no checkout line first: %r" % lines)
        return [line for line in lines if line.startswith(self.MARK)]

    # Made-up repos: one of the owner's org, one of another owner. Sorted by name, as the list is.
    CHILD = "swlshiv/made-up-child"
    STRANGER = "someone/made-up-child"

    def listed_clone(self):
        """A claude-settings clone holding this checkout's hooks/ and lint/ and a made-up child list. The config's CLAUDE.md points
        at it and the run's hook is its copy, so the clone beside the hook and the pointer clone are the same. Returns the list's path."""
        self.point_at(folders=("hooks", "lint"))
        clone = os.path.join(self.root, "pointer")
        self.hook = os.path.join(clone, "hooks", "session_start.sh")
        path = os.path.join(clone, "docs", "children.txt")
        rows = sorted((self.CHILD, self.STRANGER) + children.OWN_OUTSIDE_ORG)
        self.put(path, "".join("%s 2026-01-02\n" % name for name in rows))
        return path

    def move_origin(self, name):
        if vcs(self.primary, "remote").stdout.split():
            vcs(self.primary, "remote", "remove", "origin")
        if not os.path.isdir(os.path.join(self.root, *name.split("/"))):
            self.origin_at(name)
        else:
            vcs(self.primary, "remote", "add", "origin", os.path.join(self.root, *name.split("/")).replace("\\", "/"))

    def test_the_route_prints_once_in_each_listed_repo_of_the_owner(self):
        listed = sorted(children.merge_repos(self.listed_clone()) - {children.SELF.casefold()})
        self.assertIn(self.CHILD, listed, "scope: the made-up child is not a merge repo of the fixture list")
        self.assertNotIn(self.STRANGER, listed, "scope: another owner's repo is a merge repo of the fixture list")
        for name in listed + ["SwlShiv/Made-Up-Child"]:
            with self.subTest(origin=name):
                self.move_origin(name)
                self.assertEqual(len(self.route_lines(remote="true")), 1, "no single route line in a listed repo of the owner")
        with self.subTest("a hook with no list in its own tree"):
            own = os.path.join(self.root, "hook-with-no-list")
            tracked_tree.copy_tracked(own, "hooks", "lint")
            self.assertFalse(os.path.exists(os.path.join(own, "docs", "children.txt")), "scope: the hook's own tree holds a list")
            self.hook = os.path.join(own, "hooks", "session_start.sh")
            self.move_origin(self.CHILD)
            self.assertEqual((len(self.route_lines(remote="true")), len(self.mail_lines(remote="true"))), (1, 1),
                             "the list of the clone the global rules file points at was not found")

    def test_the_route_tells_a_lane_to_switch_and_never_to_ask_the_owner_for_the_branch(self):
        self.listed_clone()
        self.move_origin(self.CHILD)
        lines = self.route_lines(remote="true")
        self.assertEqual(len(lines), 1, "control: no single route line")
        self.assertIn("git switch -c lane/<slug>", lines[0], "the route does not say to switch to the lane branch")
        self.assertNotIn("ask the owner", lines[0], "the route sends a lane to the owner about its branch")

    def test_no_route_in_an_unlisted_repo_or_a_listed_one_of_another_owner(self):
        self.listed_clone()
        self.move_origin(self.CHILD)
        self.assertEqual(len(self.route_lines(remote="true")), 1, "control: no route in the listed repo of the owner")
        for cause, name in (("not in the list", "swlshiv/made-up-unlisted"), ("another owner's", self.STRANGER)):
            with self.subTest(cause):
                self.move_origin(name)
                self.assertEqual(self.route_lines(remote="true"), [], "a route in a repo that is %s" % cause)

    def test_no_route_in_a_listed_repo_locally_or_on_a_lane_branch(self):
        self.listed_clone()
        self.move_origin(self.CHILD)
        self.assertEqual(len(self.route_lines(remote="true")), 1, "control: no route in the listed repo of the owner")
        with self.subTest("local"):
            self.assertEqual(self.route_lines(), [])
            self.assertEqual(self.route_lines(remote_session_id="cse_abc"), [])
        with self.subTest("lane branch"):
            vcs(self.primary, "switch", "-q", "-c", "lane/some-step")
            self.assertEqual(self.route_lines(remote="true"), [])

    def test_a_list_that_cannot_be_read_leaves_another_repo_with_no_route(self):
        path = self.listed_clone()
        self.move_origin(self.CHILD)
        self.assertEqual(len(self.route_lines(remote="true")), 1, "control: no route with a readable list")
        for cause, break_it in (("unparsable", lambda: self.put(path, "not a list line\n")), ("missing", lambda: os.remove(path))):
            with self.subTest(cause):
                break_it()
                self.assertEqual(self.route_lines(remote="true"), [], "a route with a list that is %s" % cause)
        with self.subTest("no python3 on PATH"):
            if os.name == "nt":
                self.skipTest("the PATH with no python3 is a folder of symlinks")
            path = self.listed_clone()  # a readable list again, so only the missing python3 can stop a line
            self.assertTrue(os.path.isfile(path), "scope: no list")
            self.real_origin("https://github.com/" + self.CHILD)
            self.pinned_env["PATH"] = self.path_without_python()
            self.assertIsNone(shutil.which("python3", path=self.pinned_env["PATH"]), "scope: python3 is still on PATH")
            self.assertEqual(self.route_lines(remote="true"), [], "a route in another repo with no python3")  # run_hook asserts exit 0
            self.assertEqual(len(self.mail_lines(remote="true")), 1, "no single mail line in a repo of the owner with no python3")

    def path_without_python(self):
        """One folder linking every program on PATH but the pythons, to stand as the whole PATH."""
        folder = os.path.join(self.root, "no-python")
        os.makedirs(folder)
        for source in os.environ["PATH"].split(os.pathsep):
            for name in os.listdir(source) if os.path.isdir(source) else []:
                link = os.path.join(folder, name)
                if not name.startswith("python") and not os.path.lexists(link):
                    os.symlink(os.path.join(source, name), link)
        return folder

    def route_cost(self, **run):
        """The number of python starts of one hook run, its route lines and its mail lines."""
        open(self.python_log, "w").close()
        lines = self.run_hook(path_dir=self.python_folder, **run)
        self.assertTrue(lines and lines[0].startswith("checkout "), "no checkout line first: %r" % lines)
        return (len(log_lines(self.python_log)), [line for line in lines if line.startswith(self.MARK)],
                [line for line in lines if self.MAIL in line])

    def counted_clone(self, origin):
        path = self.listed_clone()
        self.move_origin(origin)
        self.python_folder, self.python_log = self.python_shim()
        self.run_hook()  # the first start may do one-time work
        return path

    def test_claude_settings_keeps_its_route_with_no_list_and_no_added_python_start(self):
        os.remove(self.counted_clone("swlshiv/claude-settings.git"))
        local_off, _, _ = self.route_cost()
        off, found, mail_off = self.route_cost(remote="true")
        self.assertEqual(len(found), 1, "claude-settings lost its route with no child list")
        vcs(self.primary, "switch", "-q", "-c", "lane/some-step")
        local_on, _, _ = self.route_cost()
        on, _, mail_on = self.route_cost(remote="true")
        self.assertGreater(local_on, 0, "control: the shim counted no python start")
        self.assertEqual((off, on), (local_off, local_on), "a claude-settings cloud start added a python start")
        self.assertEqual((len(mail_off), len(mail_on)), (1, 1), "claude-settings has no mail line with no child list")
        vcs(self.primary, "switch", "-q", "main")
        for name, tail in (("swlshiv/claude-settings", "//"), ("swlshiv/claude-settings.git", "//")):
            with self.subTest(origin=name + tail):
                self.move_origin(name)
                url = vcs(self.primary, "remote", "get-url", "origin").stdout.strip()
                vcs(self.primary, "remote", "set-url", "origin", url + tail)
                self.assertTrue(vcs(self.primary, "remote", "get-url", "origin").stdout.strip().endswith(name + tail),
                                "scope: the origin lost its trailing slashes")
                local, _, _ = self.route_cost()
                cloud, found, _ = self.route_cost(remote="true")
                self.assertEqual(len(found), 1, "no single route line for claude-settings with trailing slashes")
                self.assertNotRegex(found[0], self.OWN_HEAD_ONLY, "claude-settings with trailing slashes got another repo's limit")
                self.assertEqual(cloud, local, "claude-settings with trailing slashes added a python start")

    def test_the_route_of_another_repo_costs_at_most_one_python_start(self):
        self.counted_clone("swlshiv/claude-settings.git")
        self_local, _, _ = self.route_cost()  # claude-settings is a constant match, so its local count is the floor
        for name, routes in ((self.CHILD, 1), (self.UNLISTED[0], 0)):
            with self.subTest(origin=name):
                (self.real_origin if "://" in name else self.move_origin)(name)
                vcs(self.primary, "switch", "-q", "main")
                local_off, _, _ = self.route_cost()
                cloud_off, found, mail_off = self.route_cost(remote="true")
                vcs(self.primary, "switch", "-q", "-C", "lane/some-step")
                local_on, _, _ = self.route_cost()
                cloud_on, _, mail_on = self.route_cost(remote="true")
                self.assertEqual((len(found), len(mail_off), len(mail_on)), (routes, 1, 1),
                                 "the counted starts print %d route lines and one mail line each" % routes)
                self.assertGreater(local_on, 0, "control: the shim counted no python start")
                self.assertLessEqual(cloud_off - local_off, 1, "a cloud start off a lane branch added more than one python start")
                self.assertLessEqual(cloud_on - local_on, 1, "a cloud start on a lane branch added more than one python start")
                self.assertEqual((local_off, local_on), (self_local, self_local), "a local start added a python start")

    def test_the_route_opens_the_draft_with_a_typed_boolean_and_a_session_line(self):
        self.origin_at("swlshiv/claude-settings.git")
        found = self.route_lines(remote="true")
        self.assertEqual(len(found), 1, "scope: expected one route line, found %r" % found)
        for text in ("`gh api`", "-F draft=true", "`Session: <url>`"):
            with self.subTest(text=text):
                self.assertIn(text, found[0], "the route does not say %s" % text)
        self.assertNotRegex(found[0], self.OWN_HEAD_ONLY, "claude-settings lanes may merge any pull request")

    def test_outside_claude_settings_the_route_limits_the_merge_to_the_step_branch(self):
        self.listed_clone()
        self.move_origin(self.CHILD)
        found = self.route_lines(remote="true")
        self.assertEqual(len(found), 1, "no single route line in a listed repo of the owner")
        self.assertRegex(found[0], self.OWN_HEAD_ONLY, "the route does not limit the merge to the step branch's pull request")
        for text in ("-F draft=true", "`Session: <url>`"):
            with self.subTest(text=text):
                self.assertIn(text, found[0], "the route does not say %s" % text)

    # "merges only the pull request whose head is its own step branch, from a checkout on that branch"
    OWN_HEAD_ONLY = re.compile(r"only the (?:PR|pull request) whose head[^.]*step branch[^.]*checkout[^.]*branch")

    def mail_lines(self, **run):
        lines = self.run_hook(**run)
        self.assertTrue(lines and lines[0].startswith("checkout "), "no checkout line first: %r" % lines)
        return [line for line in lines if self.MAIL in line]

    def test_the_mail_line_prints_once_in_each_repo_of_the_owner_on_any_branch(self):
        repos = sorted(children.merge_repos(self.listed_clone()))
        self.assertIn(self.CHILD, repos, "scope: the made-up child is not a merge repo of the fixture list")
        self.assertNotIn("swlshiv/made-up-unlisted", repos, "scope: the unlisted repo is a merge repo of the fixture list")
        origins = [(name, self.move_origin) for name in repos + ["SwlShiv/Claude-Settings"]]
        for name, set_origin in origins + [(url, self.real_origin) for url in self.UNLISTED]:
            set_origin(name)
            for branch in ("main", "lane/some-step"):
                with self.subTest(origin=name, branch=branch):
                    vcs(self.primary, "switch", "-q", "-C", branch)
                    found = self.mail_lines(remote="true")
                    self.assertEqual(len(found), 1, "no single mail line in a repo of the owner")
                    self.assertLessEqual(len(found[0]), 600, "the mail line is %d characters" % len(found[0]))
        vcs(self.primary, "switch", "-q", "main")
        for url in self.UNLISTED:
            with self.subTest("no merge route", origin=url):
                self.real_origin(url)
                self.assertEqual(self.route_lines(remote="true"), [], "a merge route in an unlisted repo")

    def test_the_mail_line_names_the_mailbox_the_wait_and_the_triage(self):
        self.origin_at("swlshiv/claude-settings.git")
        found = self.mail_lines(remote="true")
        self.assertEqual(len(found), 1, "scope: expected one mail line, found %r" % found)
        for text in (self.MAIL, "add_repo", "~/.claude/bin/mail wait", "mail take <id>", "~/.claude/bin/lease show triage", "every turn"):
            with self.subTest(text=text):
                self.assertIn(text, found[0], "the mail line does not say %s" % text)
        with self.subTest("write access"):
            self.assertRegex(found[0], r"\bwrite\b", "the mail line does not say the access is write access")
        self.assertNotRegex(found[0], r"(?i)switch|another branch", "the mail line speaks of switching branches")
        with self.subTest("parent first"):
            parent, triage = found[0].find("parent"), found[0].find("lease show triage")
            self.assertNotEqual(parent, -1, "the mail line does not send a question to the parent")
            self.assertLess(parent, triage, "the mail line names the triage before the parent")
        with self.subTest("parent address"):
            self.assertTrue([part for part in re.split(r"\.\s", found[0]) if "parent" in part and re.search(r"\bcloud/<[^>]+>", part)],
                            "the mail line gives no mail address for the parent: %r" % found[0])
        with self.subTest("free lease"):
            self.assertTrue([part for part in re.split(r"\.\s", found[0]) if re.search(r"\bfree\b", part) and re.search(r"\bchat\b", part)],
                            "the mail line does not say to ask in its own chat when the triage lease is free")

    def test_no_mail_line_locally_or_for_an_origin_of_another_owner(self):
        self.listed_clone()
        self.move_origin(self.CHILD)
        self.assertEqual(len(self.mail_lines(remote="true")), 1, "control: no mail line in the listed repo of the owner")
        for url in (None,) + self.UNLISTED:
            with self.subTest("local", origin=url or self.CHILD):
                if url:
                    self.real_origin(url)
                self.assertEqual(self.mail_lines(), [])
                self.assertEqual(self.mail_lines(remote_session_id="cse_abc"), [])
        with self.subTest("another owner's, in the list"):
            self.move_origin(self.STRANGER)
            self.assertEqual(self.mail_lines(remote="true"), [], "a mail line in another owner's repo")
        for url in ("https://github.com/someone/made-up-unlisted", "https://github.com/swlshiv-evil/x",
                    "git@github.com:swlshiv-evil/x.git", "https://github.com/someone/swlshiv",
                    "http://local_proxy@127.0.0.1:1/git/swlshiv-evil/x", "https://example.com/swlshiv/x",
                    "git@example.com:swlshiv/x.git", "https://github.com.example.com/swlshiv/x",
                    "https://example.com/github.com/swlshiv/x"):
            with self.subTest(origin=url):
                self.real_origin(url)
                self.assertEqual(self.mail_lines(remote="true"), [], "a mail line for an origin that is not the owner's")

    def test_a_list_that_cannot_be_read_leaves_the_mail_line_to_each_repo_of_the_owner(self):
        path = self.listed_clone()
        self.move_origin(self.CHILD)
        self.assertEqual(len(self.mail_lines(remote="true")), 1, "control: no mail line with a readable list")
        for cause, break_it in (("unparsable", lambda: self.put(path, "not a list line\n")), ("missing", lambda: os.remove(path))):
            break_it()
            for url in ("https://github.com/" + self.CHILD, self.UNLISTED[2]):
                with self.subTest(cause, origin=url):
                    self.real_origin(url)
                    self.assertEqual(len(self.mail_lines(remote="true")), 1, "no single mail line with a list that is %s" % cause)
                    self.assertEqual(self.route_lines(remote="true"), [], "a route with a list that is %s" % cause)
            with self.subTest(cause, origin="claude-settings"):
                self.move_origin("swlshiv/claude-settings.git")
                self.assertEqual(len(self.mail_lines(remote="true")), 1, "claude-settings lost its mail line")

    def test_a_cloud_session_off_a_lane_branch_gets_the_route_once(self):
        self.origin_at("swlshiv/claude-settings.git")
        found = self.route_lines(remote="true")
        self.assertEqual(len(found), 1, "expected one route line, found %r" % found)
        steps = ("on main", "`git switch -c lane/<slug>`", "draft", "reviewer", "`~/.claude/bin/merge <pr> --review-record --head <sha> --round <round number>:reviewer:<model>:<PASS or FAIL> --post`",
                 "`~/.claude/bin/merge --role lane --step <slug> <pr> --ready`",
                 "`~/.claude/bin/merge <pr> --confirm --head <sha>`")
        at = [found[0].find(step) for step in steps]
        self.assertNotIn(-1, at, "the route misses a step of %r: %r" % (steps, found[0]))
        self.assertEqual(at, sorted(at), "the steps are out of order: %r" % found[0])
        self.assertIn("no tag and no parent", found[0], "the route does not say that no tag is needed: %r" % found[0])

    def test_the_route_prints_for_a_detached_checkout_and_any_case_of_the_repo(self):
        self.origin_at("SwlShiv/Claude-Settings")
        vcs(self.primary, "checkout", "-q", "--detach")
        self.assertEqual(len(self.route_lines(remote="true")), 1)

    def test_the_route_prints_for_an_scp_form_origin(self):
        # A cloud session's git config rewrites this url to https, which would hide the scp form and reach GitHub: the case
        # reads no config but the repo's own. `core.sshCommand false` then ends the hook's own fetch at once.
        empty = os.path.join(self.root, "empty.gitconfig")
        with open(empty, "w", encoding="utf-8"):
            pass
        self.pinned_env = {"GIT_CONFIG_COUNT": "0", "GIT_CONFIG_GLOBAL": empty, "GIT_CONFIG_NOSYSTEM": "1"}
        vcs(self.primary, "config", "core.sshCommand", "false")
        vcs(self.primary, "remote", "add", "origin", "git@github.com:swlshiv/claude-settings.git")
        self.assertEqual(len(self.route_lines(remote="true")), 1)

    def test_no_route_for_the_same_name_under_another_owner(self):
        self.origin_at("someone/claude-settings.git")
        self.assertEqual(self.route_lines(remote="true"), [])

    def test_no_route_on_a_lane_branch(self):
        self.origin_at("swlshiv/claude-settings.git")
        vcs(self.primary, "switch", "-q", "-c", "lane/some-step")
        self.assertEqual(self.route_lines(remote="true"), [])

    def test_no_route_outside_the_cloud(self):
        self.origin_at("swlshiv/claude-settings.git")
        self.assertEqual(self.route_lines(), [])
        self.assertEqual(self.route_lines(remote_session_id="cse_abc"), [])

    def test_no_route_in_another_repo_or_with_no_origin(self):
        self.assertEqual(self.route_lines(remote="true"), [])
        self.origin_at("swlshiv/not-claude-settings.git")
        self.assertEqual(self.route_lines(remote="true"), [])

    def test_the_hook_names_the_lane_merge_repo_of_the_guard(self):
        # A shell hook cannot import the constant, so the hook holds a copy (decision copied-lists-fail).
        import guard_merge
        with open(HOOK, encoding="utf-8") as handle:
            found = re.findall(r"^lane_merge_repo='([^']*)'", handle.read(), re.MULTILINE)
        self.assertEqual(found, [guard_merge.LANE_MERGE_REPO.lower()])


class SessionStartChildRepoTests(SessionStartLaneRouteTests):
    """A child repo says at session start what it lacks (roadmap step c-lag), and names the owner's standing grants, which sit in the
    pointer checkout's .claude/CLAUDE.md and load in no other repo."""

    # The lane route class holds the fixture this class reuses; its own cases run there only.
    test_the_route_prints_once_in_each_listed_repo_of_the_owner = None
    test_no_route_in_an_unlisted_repo_or_a_listed_one_of_another_owner = None
    test_no_route_in_a_listed_repo_locally_or_on_a_lane_branch = None
    test_a_list_that_cannot_be_read_leaves_another_repo_with_no_route = None
    test_claude_settings_keeps_its_route_with_no_list_and_no_added_python_start = None
    test_the_route_of_another_repo_costs_at_most_one_python_start = None
    test_the_route_opens_the_draft_with_a_typed_boolean_and_a_session_line = None
    test_outside_claude_settings_the_route_limits_the_merge_to_the_step_branch = None
    test_the_mail_line_prints_once_in_each_merge_repo_on_any_branch = None
    test_the_mail_line_names_the_mailbox_the_wait_and_the_triage = None
    test_no_mail_line_locally_or_outside_the_merge_repos = None
    test_a_list_that_cannot_be_read_leaves_the_mail_line_to_claude_settings = None
    test_a_cloud_session_off_a_lane_branch_gets_the_route_once = None
    test_the_route_prints_for_a_detached_checkout_and_any_case_of_the_repo = None
    test_the_route_prints_for_an_scp_form_origin = None
    test_no_route_for_the_same_name_under_another_owner = None
    test_no_route_on_a_lane_branch = None
    test_no_route_outside_the_cloud = None
    test_no_route_in_another_repo_or_with_no_origin = None
    test_the_hook_names_the_lane_merge_repo_of_the_guard = None

    LAG = "child repo:"
    GRANTS = ".claude/CLAUDE.md"
    NAMES = ("Made-up grant one", "Made-up grant two", "Made-up grant three")

    def pointer_grants(self):
        """The fixture pointer clone's grants file: three grants with long bodies, and bold text outside that section."""
        path = os.path.join(self.root, "pointer", ".claude", "CLAUDE.md")
        rows = "".join("- **%s** (owner, 2026-01-02; typed: \"yes\"). A session may do this act. %s\n" % (name, "Long body. " * 30)
                       for name in self.NAMES)
        self.put(path, "# This repo\n\n- **Not a grant above** text.\n\n## Standing grants\n\n%s\n## Other\n\n- **Not a grant below**.\n" % rows)
        return path

    def repo_at(self, slug):
        """The primary checkout's origin reads as github.com/<slug>; git reaches a local bare repo through insteadOf."""
        if vcs(self.primary, "remote").stdout.split():
            vcs(self.primary, "remote", "remove", "origin")
        bare = os.path.join(self.root, *slug.split("/"))
        if not os.path.isdir(bare):
            os.makedirs(bare)
            vcs(bare, "init", "-q", "--bare", "-b", "main", ".")
        vcs(self.primary, "config", "url.%s.insteadOf" % bare.replace("\\", "/"), "https://github.com/%s" % slug)
        vcs(self.primary, "remote", "add", "origin", "https://github.com/%s" % slug)

    def make_in_shape(self):
        self.put(os.path.join(self.primary, ".claude", "layout-extras.json"), '{"kinds": {}, "rolled-out": true}\n')
        self.put(os.path.join(self.primary, ".github", "stamp.json"),
                 '{"merge": {"requiredChecks": ["all-jobs-passed"], "readyChecks": ["Unit tests"]}}\n')
        self.put(os.path.join(self.primary, ".github", "workflows", "ci.yml"),
                 "jobs:\n  checks:\n    steps:\n      - name: Unit tests\n        run: true\n")
        vcs(self.primary, "add", "-f", ".claude/layout-extras.json", ".github")
        # A second call may find every file as HEAD has it.
        vcs(self.primary, "commit", "-q", "--allow-empty", "-m", "setup")

    def lag_lines(self, **run):
        lines = self.run_hook(**run)
        self.assertTrue(lines and lines[0].startswith("checkout "), "no checkout line first: %r" % lines)
        return [line for line in lines if line.startswith(self.LAG)]

    def grant_lines(self, **run):
        return [line for line in self.run_hook(**run) if self.GRANTS in line]

    def test_the_details_command_quotes_a_checkout_path_with_a_space(self):
        repo = os.path.join(self.root, "a child")
        os.makedirs(repo)
        vcs(repo, "init", "-q", ".")
        vcs(repo, "remote", "add", "origin", "https://github.com/%s.git" % self.CHILD)
        done = subprocess.run([sys.executable, os.path.join(HERE, "child_start.py"), "", repo], capture_output=True,
                              text=True, timeout=120)
        lines = [line for line in done.stdout.splitlines() if line.startswith(self.LAG)]
        self.assertEqual(len(lines), 1, "no single child repo line: %r %r" % (done.stdout, done.stderr[-300:]))
        named = shlex.split(lines[0].split(" lag ", 1)[1])
        self.assertEqual([os.path.realpath(native_path(p)) for p in named], [os.path.realpath(repo)], lines[0])

    def test_a_lagging_child_gets_one_line_and_an_in_shape_or_foreign_repo_none(self):
        self.listed_clone()
        self.repo_at(self.CHILD)
        lines = self.lag_lines()
        self.assertEqual(len(lines), 1, "no single child repo line in a child with no stamp and no layout mark: %r" % lines)
        found = re.match(r"child repo: (\d+) setup item\(s\) missing: (.+); details: python3 (\S+)/lint/compliance_probes\.py lag (.+)$",
                         lines[0])
        self.assertTrue(found, "the line is not the stated form: %r" % lines[0])
        self.assertEqual(found.group(1), "2", "want the two items, layout mark and stamp: %r" % lines[0])
        self.assertIn("stamp", found.group(2), lines[0])
        self.assertTrue(os.path.isfile(os.path.join(native_path(found.group(3)), "lint", "compliance_probes.py")),
                        "the details command names no script: %r" % lines[0])
        self.assertEqual([os.path.realpath(native_path(p)) for p in shlex.split(found.group(4))],
                         [os.path.realpath(self.primary)], "the command does not name the checkout: %r" % lines[0])
        with self.subTest("another owner's repo"):
            self.repo_at(self.STRANGER)
            self.assertEqual(self.lag_lines(), [])
        with self.subTest("claude-settings itself"):
            self.repo_at(children.SELF)
            self.assertEqual(self.lag_lines(), [])
        with self.subTest("a child in shape"):
            self.make_in_shape()
            self.repo_at(self.CHILD)
            self.assertEqual(self.lag_lines(), [])
        with self.subTest("a stamp that cannot be read"):
            with open(os.path.join(self.primary, ".github", "stamp.json"), "wb") as handle:
                handle.write(b"\xff\xfe{}")
            lines = self.lag_lines()
            self.assertEqual(len(lines), 1, "an unread child is silent: %r" % lines)
            self.assertIn("unknown", lines[0])
        with self.subTest("an installed copy with no child list"):
            os.remove(os.path.join(self.primary, ".github", "stamp.json"))
            os.remove(os.path.join(self.primary, ".claude", "layout-extras.json"))
            self.installed_copy()
            self.repo_at(self.CHILD)
            lines = self.lag_lines()
            self.assertEqual(len(lines), 1, "no single child repo line from an installed copy: %r" % lines)
            found = re.match(r"child repo: 2 setup item\(s\) missing: .+; details: python3 (.+) lag (.+)$", lines[0])
            self.assertTrue(found, "an installed copy does not name the two items: %r" % lines[0])
            env = dict(os.environ, CLAUDE_CONFIG_DIR=self.config)
            below = os.path.join(self.primary, "sub folder")
            os.makedirs(below, exist_ok=True)
            script, folder = (native_path(shlex.split(part)[0]) for part in found.groups())
            details = subprocess.run([sys.executable, script, "lag", folder], capture_output=True, text=True,
                                     cwd=below, env=env, timeout=120)
            self.assertTrue(details.stdout.startswith("lag: out - 2 item(s)"),
                            "the named details command cannot run the check: %r %r" % (details.stdout, details.stderr[-300:]))
            with self.subTest("an installed copy of a child in shape"):
                self.make_in_shape()
                self.assertEqual(self.lag_lines(), [])

    def test_a_child_repo_and_a_folder_with_no_checkout_name_the_grants(self):
        self.listed_clone()
        path = self.pointer_grants()
        outside = self.outside_a_git_tree()
        self.repo_at(self.CHILD)
        for case, run in (("a repo of the owner", {}), ("no checkout", {"session_cwd": outside})):
            with self.subTest(case):
                lines = self.grant_lines(**run)
                self.assertEqual(len(lines), 1, "no single grants line: %r" % lines)
                self.assertIn(path.replace("\\", "/"), lines[0].replace("\\", "/"), "the file is not named by its absolute path")
                for name in self.NAMES:
                    self.assertIn(name, lines[0])
                for other in ("Not a grant", "Long body"):
                    self.assertNotIn(other, lines[0])
                self.assertLess(len(lines[0]), 400, lines[0])
        with self.subTest("the names are read live"):
            self.put(path, "## Standing grants\n\n- **A new grant** (owner). Text.\n")
            self.assertIn("A new grant", " ".join(self.grant_lines()))
        with self.subTest("another owner's repo"):
            self.repo_at(self.STRANGER)
            self.assertEqual(self.grant_lines(), [])
        with self.subTest("claude-settings itself"):
            self.repo_at(children.SELF)
            self.assertEqual(self.grant_lines(), [])
        with self.subTest("the line claims no reach and totals only a cut list"):
            self.pointer_grants()
            self.repo_at(self.CHILD)
            lines = self.grant_lines()
            self.assertEqual(len(lines), 1, lines)
            self.assertNotIn("for every repo", lines[0])
            self.assertIn("which repos it covers", lines[0])
            self.assertNotIn("total:", lines[0], "a list with every name has a total that reads as a grant name")
            with self.subTest("a cut list"):
                self.put(path, "## Standing grants\n\n" + "".join("- **Made-up long grant number %d** (owner).\n" % n
                                                                 for n in range(40)))
                cut = self.grant_lines()
                self.assertEqual(len(cut), 1, cut)
                self.assertIn("total", cut[0])
                self.assertLess(len(cut[0]), 400, cut[0])

    def test_a_grants_file_that_cannot_be_read_is_said(self):
        self.listed_clone()
        path = self.pointer_grants()
        os.remove(path)
        self.repo_at(self.CHILD)
        lines = self.grant_lines()
        self.assertEqual(len(lines), 1, "a pointer checkout whose grants file cannot be read says nothing: %r" % lines)
        self.assertLess(len(lines[0]), 400, lines[0])
        with self.subTest("no pointer checkout"):
            os.remove(os.path.join(self.config, "CLAUDE.md"))
            self.hook = HOOK
            self.assertEqual(self.grant_lines(), [])

    def installed_copy(self):
        """The run's hook becomes a copy of hooks/ and lint/ with no docs/children.txt, as an installed copy is; the config's
        CLAUDE.md still points at the pointer clone, which holds the child list."""
        own = os.path.join(self.root, "installed")
        tracked_tree.copy_tracked(own, "hooks", "lint")
        self.assertFalse(os.path.exists(os.path.join(own, "docs", "children.txt")), "scope: the installed copy holds a list")
        self.hook = os.path.join(own, "hooks", "session_start.sh")

    def child_start_fails(self):
        """A folder whose python3 exits 1 when it is asked to run child_start.py, and else runs the real interpreter."""
        folder = os.path.join(self.root, "shim-child-start")
        self.put(os.path.join(folder, "python3"), "#!/bin/sh\ncase \"$*\" in *child_start.py*) exit 1 ;; esac\n"
                 "exec '%s' \"$@\"\n" % sys.executable.replace("\\", "/"))
        os.chmod(os.path.join(folder, "python3"), 0o755)
        return folder

    def test_a_failed_setup_check_calls_no_foreign_repo_or_claude_settings_a_child(self):
        self.listed_clone()
        shim = self.child_start_fails()
        for case, slug in (("claude-settings itself", children.SELF), ("another owner's repo", self.STRANGER)):
            with self.subTest(case):
                self.repo_at(slug)
                self.assertEqual([line for line in self.run_hook(path_dir=shim) if "child repo" in line], [])
        # The control: a check that hangs in a child repo is still said.
        self.put(os.path.join(self.root, "pointer", "lint", "compliance_probes.py"), "import time\ntime.sleep(60)\n")
        self.repo_at(self.CHILD)
        lines = [line for line in self.run_hook(fetch_timeout="3") if "setup check" in line]
        self.assertEqual(len(lines), 1, "a stopped check is silent in a child repo: %r" % lines)
        self.assertIn("unknown", lines[0])


class SessionStartMergeRoleTests(unittest.TestCase):
    """The tier line tells a cloud session how to prove its merge role: a lane records it with `merge --role lane`, and a batch
    runner or a coordinator proves it with its hat lease (merge/merge.py MERGE_ROLES; decision session-tiers).
    It reads the hook's own text, so no repo fixture is built. The existing SessionStartTierLineTests prove the line prints
    once and only in the cloud."""

    @staticmethod
    def merge_is_negated(sentence):
        """True when the sentence negates a merge: `never merges`, `not merge`, `no merges`."""
        return re.search(r"\b(?:never|not|no)\s+merges?\b", sentence, re.IGNORECASE) is not None

    @staticmethod
    def says_coordinator_merges(sentence):
        """True when the sentence names a coordinator and a merge the sentence does not negate."""
        return ("coordinator" in sentence.lower() and re.search(r"\bmerges?\b", sentence, re.IGNORECASE) is not None
                and not SessionStartMergeRoleTests.merge_is_negated(sentence))

    @staticmethod
    def says_coordinator_never_merges(sentence):
        """True when the sentence names a coordinator and says `never merges`."""
        return "coordinator" in sentence.lower() and re.search(r"\bnever merges\b", sentence, re.IGNORECASE) is not None

    @staticmethod
    def is_no_parent_merge(sentence):
        """True when a session with no parent, or one the owner started, merges its own PR under the merge grant, not negated."""
        return (re.search(r"no parent|owner started", sentence, re.IGNORECASE) is not None and "own PR" in sentence
                and "merge grant" in sentence and not SessionStartMergeRoleTests.merge_is_negated(sentence))

    @staticmethod
    def names_a_lane(sentence):
        """True when the sentence names the lane session, by the words `lane session`."""
        return "lane session" in sentence

    # the heads a term binds to, the clause breaks and the other verbs that end a binding, and the session kinds (for the helpers below)
    SKIP_VERB = r"\bskip\w*"
    NAME_VERB = r"\b(?:names?|naming)\b"
    CLAUSE_BREAK = re.compile(r"[,;:.()]")
    OTHER_VERB = re.compile(r"\b(?:archiv\w*|runs?|names?|naming|reports?)\b", re.IGNORECASE)
    SESSION_KIND = re.compile(r"\b(?:sessions?|tiers?|coordinators?|solo|one-lanes?|lanes?)\b", re.IGNORECASE)

    @staticmethod
    def binds(sentence, head, term):
        """True when the head (a regex) comes before the term (a regex), with no clause break and no other verb between them."""
        found = re.search(term, sentence)
        if found is None:
            return False
        for hit in re.compile(head, re.IGNORECASE).finditer(sentence, 0, found.start()):
            between = sentence[hit.end():found.start()]
            if not SessionStartMergeRoleTests.CLAUSE_BREAK.search(between) and not SessionStartMergeRoleTests.OTHER_VERB.search(between):
                return True
        return False

    @staticmethod
    def archive_follows_get_session(sentence):
        """True when the archive comes after the get_session call: get_session first, or the archive set `after` its get_session."""
        get, archive = sentence.find("get_session"), sentence.find("archive")
        if get < 0 or archive < 0:
            return False
        if get < archive:
            return True
        return re.search(r"archiv\w*[^,;.()]*\bafter\b[^,;.()]*get_session", sentence) is not None

    @staticmethod
    def idle_lanes_sentences(line):
        """The tier line's sentences that name the idle-lanes command, by its verb and flag."""
        return [s for s in sentences(line) if "merge --idle-lanes" in s]

    def idle_lanes_sentence(self):
        """The one sentence that names the idle-lanes command. Asserts that scope before any content."""
        found = self.idle_lanes_sentences(hook_role_line())
        self.assertEqual(len(found), 1, "expected one sentence naming merge --idle-lanes, found %d: %r" % (len(found), found))
        return found[0]

    def test_the_tier_line_names_the_role_writer(self):
        self.assertIn("merge --role", hook_role_line())

    def test_the_merge_role_sentence_names_the_command_by_its_home_path(self):
        # Bare `merge` is not on a cloud session's PATH, so the sentence gives the shim's full path.
        self.assertIn("~/.claude/bin/merge --role", merge_role_sentence(hook_role_line()))

    # ruling 992a (22:16 CST Dec 5, 2026): a cloud session takes its hat lease at start, the same command a local one runs. A tag is
    # no proof. Red on the old role line, which names the batch-runner flag and the tag as proof.
    def test_the_session_role_line_names_the_hat_lease_take_command_word_for_word(self):
        self.assertIn("~/.claude/bin/lease take", hook_role_line(), "the tier line does not name the hat lease take command")

    def test_the_session_role_line_no_longer_names_the_batch_runner_merge_role_flag(self):
        self.assertNotIn("merge --role batch-runner", hook_role_line(), "the tier line still names the batch-runner role flag")

    def test_the_hat_lease_sentence_takes_the_lease_and_names_no_tag_as_proof(self):
        take = [s for s in sentences(hook_role_line()) if "lease take" in s]
        self.assertEqual(len(take), 1, "expected one sentence that takes the hat lease, found %d: %r" % (len(take), take))
        self.assertNotIn("cs-build:batch-runner", take[0], "the hat-lease sentence names a tag as the proof: %r" % take[0])

    # decision session-tiers: no sentence of the tier line says the coordinator never merges
    def test_no_sentence_of_the_role_line_says_the_coordinator_never_merges(self):
        told = [s for s in sentences(hook_role_line()) if self.says_coordinator_never_merges(s)]
        self.assertEqual(told, [], "the tier line says the coordinator never merges: %r" % told)

    # ruling own-tiny-fixes-b (decision standing-merge-grant): the coordinator merges its own PR.
    # Scope first: one sentence of the tier line says a coordinator merges, and each content assert reads that sentence.
    def coordinator_merge_sentence(self):
        """The one sentence of the tier line that says a coordinator merges. Asserts that scope before any content."""
        found = [s for s in sentences(hook_role_line()) if self.says_coordinator_merges(s)]
        self.assertEqual(len(found), 1, "expected one sentence that says the coordinator merges, found %d: %r" % (len(found), found))
        return found[0]

    def test_the_coordinator_merge_sentence_says_it_merges_its_own_pr(self):
        self.assertIn("merges its own PR", self.coordinator_merge_sentence(), "the coordinator merge sentence does not say it merges its own PR")

    def test_the_coordinator_merge_sentence_names_the_standing_merge_grant(self):
        self.assertIn("standing merge grant", self.coordinator_merge_sentence(), "the coordinator merge sentence does not name the standing merge grant")

    def test_the_coordinator_merge_sentence_names_ruling_own_tiny_fixes_b(self):
        self.assertIn("own-tiny-fixes-b", self.coordinator_merge_sentence(), "the coordinator merge sentence does not name ruling own-tiny-fixes-b")

    # decision session-tiers: a session the owner started (no parent) merges its own PR under the merge grant, affirmatively
    def test_a_session_with_no_parent_merges_its_own_pr_under_the_merge_grant(self):
        told = [s for s in sentences(hook_role_line()) if self.is_no_parent_merge(s)]
        self.assertTrue(told, "no affirmative sentence says a session with no parent merges its own PR under the merge grant")

    # Ruling own-lanes-merge-claude-settings-prs (owner, 11:12 CST Nov 15, 2026) and roles-pick-mode-from-request: the session the owner
    # starts with no parent is a coordinator for a standing build, else a lane. A lane marks only its own draft PR ready, once,
    # in the role form (ruling Q2, decision draft-until-reviewed, owner, 12:58 CST Nov 16, 2026).
    def test_the_no_parent_sentence_names_the_coordinator_or_a_lane(self):
        told = [s for s in sentences(hook_role_line()) if "no parent_session_id" in s]
        self.assertEqual(len(told), 1, "expected one sentence naming no parent_session_id, found %d: %r" % (len(told), told))
        sentence = told[0]
        self.assertIn("standing build", sentence, "the no-parent sentence does not name a standing build: %r" % sentence)
        self.assertIn("coordinator", sentence.lower(), "the no-parent sentence names no coordinator: %r" % sentence)
        self.assertIn("lane", sentence, "the no-parent sentence names no lane: %r" % sentence)
        self.assertNotIn("solo", sentence.lower(), "the no-parent sentence still names a solo session: %r" % sentence)
        self.assertNotIn("one-lane", sentence, "the no-parent sentence still names a one-lane session: %r" % sentence)
        self.assertFalse(self.says_coordinator_merges(sentence), "the no-parent sentence says a coordinator merges: %r" % sentence)

    def hand_off_sentence(self):
        """The tier line's one sentence that leaves a lane's merge to another session. Asserts that scope before any content."""
        found = [s for s in sentences(hook_role_line()) if "leaves the merge" in s]
        self.assertEqual(len(found), 1, "expected one hand-off sentence, found %d: %r" % (len(found), found))
        return found[0]

    # decision session-tiers: only a lane (one with a parent_session_id) leaves its merge to another session
    def test_the_hand_off_sentence_names_a_parent_session_id(self):
        self.assertIn("parent_session_id", self.hand_off_sentence(), "the hand-off sentence names no parent_session_id")

    # decision session-tiers: only a lane leaves its merge to another session; a parent_session_id alone is not one
    def test_the_hand_off_sentence_names_the_lane_session(self):
        sentence = self.hand_off_sentence()
        self.assertTrue(self.names_a_lane(sentence), "the hand-off sentence names no lane session: %r" % sentence)

    # decision session-tiers: only a lane leaves its merge to another session
    def test_the_hand_off_sentence_does_not_say_any_other_session(self):
        self.assertNotIn("any other session", self.hand_off_sentence().lower(), "the hand-off sentence says any other session hands off")

    def test_the_hat_lease_sentence_says_a_resumed_session_takes_its_lease_again(self):
        # A resumed session keeps its id, and a resume may follow a fresh container: the take sentence says to take the lease again, so the
        # take is not read as a one-time act. ruling 992a re-points the old role sentence to the take sentence. Scope first: one take sentence.
        take = [s for s in sentences(hook_role_line()) if "lease take" in s]
        self.assertEqual(len(take), 1, "expected one sentence that takes the hat lease, found %d: %r" % (len(take), take))
        self.assertIn("resume", take[0].lower(), take[0])

    # ruling Q2 (decision draft-until-reviewed, owner, 12:58 CST Nov 16, 2026): a lane marks its own draft PR ready once. The role record is
    # still taken again after a resume, so every other "once" in the line stays out.
    def test_the_tier_line_does_not_say_once_except_in_ready_once(self):
        self.assertNotRegex(re.sub(r"(?i)\bready once\b", "", hook_role_line()), r"(?i)\bonce\b")

    def test_the_merge_role_sentence_is_found_by_its_edges(self):
        # The helper cuts at ". ": from the one before `merge --role` to the one after it, or to the line's ends.
        self.assertEqual(merge_role_sentence("A one. B runs `merge --role x` now. C two."), "B runs `merge --role x` now.")
        self.assertEqual(merge_role_sentence("merge --role x. C two."), "merge --role x.")
        self.assertEqual(merge_role_sentence("A one. B runs merge --role x"), "B runs merge --role x")

    # decision session-tiers: the coordinator predicate flags a merging coordinator and passes a negated one (green control)
    def test_the_coordinator_merge_predicate_flags_a_merge_and_passes_a_negated_one(self):
        self.assertTrue(self.says_coordinator_merges("The coordinator merges its own PR."))
        self.assertFalse(self.says_coordinator_merges("The coordinator never merges."))

    # decision session-tiers: the never-merges predicate takes only "never merges" with a coordinator (green control)
    def test_the_coordinator_never_merges_predicate_takes_only_the_negated_coordinator(self):
        self.assertTrue(self.says_coordinator_never_merges("The coordinator never merges."))
        self.assertFalse(self.says_coordinator_never_merges("The coordinator merges its own PR."))
        self.assertFalse(self.says_coordinator_never_merges("A lane session never merges its own PR."))

    # decision session-tiers: the no-parent predicate takes only an affirmative merge, so a negated one never satisfies it (green control)
    def test_the_no_parent_merge_predicate_rejects_a_negated_merge(self):
        self.assertTrue(self.is_no_parent_merge("A solo or one-lane session with no parent_session_id merges its own PR under the repo merge grant."))
        self.assertFalse(self.is_no_parent_merge("A session with no parent_session_id never merges its own PR under the merge grant."))
        self.assertFalse(self.is_no_parent_merge("A session with a parent_session_id merges its own PR under the merge grant."))

    # decision session-tiers: a hand-off that names no lane session does not scope to the lane (green control)
    def test_the_lane_predicate_rejects_a_hand_off_that_names_no_lane(self):
        self.assertFalse(self.names_a_lane("A session with a parent_session_id leaves the merge to the session that started it."))
        self.assertTrue(self.names_a_lane("A lane session leaves the merge to the session that started it."))

    # ---- the lane's own merge (ruling own-lanes-merge-claude-settings-prs, 11:12 CST Nov 15, 2026): a lane runs merge --role lane --step
    # for its own step and may merge a ready PR of the claude-settings repo, whichever session opened it (owner, 13:01 CST Dec 17, 2026,
    # "any PR, correct."). It marks only its own draft PR ready once, in the role form (ruling Q2, decision draft-until-reviewed, owner,
    # 12:58 CST Nov 16, 2026).
    @staticmethod
    def branch_before_lane_role(sentence):
        """True when the branch `lane/<slug>` is named before the lane role command in the sentence."""
        branch, role = sentence.find("`lane/<slug>`"), sentence.find("merge --role lane --step")
        return 0 <= branch < role

    @staticmethod
    def merge_clause(sentence):
        """The sentence's words from `may merge` to the next `;`, or "" with none. The mark-ready words after it stay out."""
        found = re.search(r"\bmay merge\b[^;]*", sentence)
        return found.group(0) if found else ""

    # the pins on the merge clause: what each names, and the words that hold it
    MERGE_PINS = (("a ready PR", r"^may merge (?:a|any|only its own) ready PR\b"),
                  ("the claude-settings repo", r" ready PR in the claude-settings repo,"),
                  ("a PR of whichever session", r", whichever session opened it,"),
                  ("merge <pr> --confirm --head <sha>", r"with `~/\.claude/bin/merge <pr> --confirm --head <sha>`$"))

    @staticmethod
    def lane_never_merges(sentence):
        """True when the sentence names a lane and says it never merges."""
        return SessionStartMergeRoleTests.names_a_lane(sentence) and re.search(r"\bnever merges\b", sentence, re.IGNORECASE) is not None

    @staticmethod
    def ready_form(sentence):
        """True when the sentence holds the lane's own ready mark in the role form, `~/.claude/bin/merge --role lane --step <slug> <pr> --ready` (the slug and
        the pr are one token each), and says the mark is of its own draft, once."""
        return (re.search(r"~/\.claude/bin/merge --role lane --step \S+ \S+ --ready", sentence) is not None
                and re.search(r"\bits own draft PR ready once\b", sentence) is not None)

    def lane_role_sentence(self):
        """The one sentence that names `merge --role lane --step`. Asserts that scope before any content."""
        found = [s for s in sentences(hook_role_line()) if "merge --role lane --step" in s]
        self.assertEqual(len(found), 1, "expected one sentence naming merge --role lane --step, found %d: %r" % (len(found), found))
        return found[0]

    # Ruling own-998-b-lane-branch-proof (13:28 CST Dec 6, 2026): the checkout's branch proves a lane, and no tag does (_lane_branch_proves in guard_merge.py).
    # A cloud session with no tags read the old text as a bar and said it could not merge (22:34 CST Dec 23, 2026).
    def test_the_lane_role_sentence_stands_on_the_lane_branch_first(self):
        self.assertTrue(self.branch_before_lane_role(self.lane_role_sentence()),
                        "the lane role sentence does not name the branch `lane/<slug>` before merge --role lane --step")

    # ruling own-1163-tags-removed-everywhere (16:04 CST Dec 12, 2026): no session sets or reads a session tag
    def test_the_role_line_tells_no_session_to_set_or_read_a_tag(self):
        line = hook_role_line()
        with self.subTest("tag token"):
            self.assertNotRegex(line, r"\bcs-[\w<]", "the tier line still names a cs- session tag")
        with self.subTest("tag tool"):
            self.assertNotIn("set_session_tags", line, "the tier line still tells a session to set a tag")

    def test_the_role_line_says_that_no_tag_proves_a_role(self):
        told = [s for s in sentences(hook_role_line()) if "no tag proves a role" in s]
        self.assertEqual(len(told), 1, "expected one sentence that says no tag proves a role, found %r" % told)
        self.assertIn("`lane/<slug>`", told[0], "it does not name the branch that proves a lane: %r" % told[0])
        self.assertIn("in a claude-settings checkout", told[0], "it does not say in which repo the branch proves a lane: %r" % told[0])
        self.assertIn("hat lease", told[0], "it does not name the lease that proves a standing session: %r" % told[0])

    def test_the_coordinator_check_reads_the_lease(self):
        told = [s for s in sentences(hook_role_line()) if s.startswith("Before you act as coordinator")]
        self.assertEqual(len(told), 1, "expected one sentence on the check before a coordinator acts, found %r" % told)
        self.assertIn("`~/.claude/bin/lease show coordinator`", told[0], "the check reads no lease: %r" % told[0])
        self.assertIn("UNKNOWN", told[0], "the check does not say what a failed read means: %r" % told[0])
        self.assertNotIn("list_sessions", told[0], "the check still searches the session list for a tag: %r" % told[0])

    def test_the_lane_role_sentence_merges_a_ready_pr_of_the_claude_settings_repo_by_any_session(self):
        clause = self.merge_clause(self.lane_role_sentence())
        for name, words in self.MERGE_PINS:
            self.assertRegex(clause, words, "the lane role sentence's merge clause does not say %s: %r" % (name, clause))

    def test_the_lane_role_sentence_marks_its_own_draft_ready_once_in_the_role_form(self):
        sentence = self.lane_role_sentence()
        self.assertTrue(self.ready_form(sentence),
                        "the lane role sentence does not mark its own draft ready once with merge --role lane --step <slug> <pr> --ready: %r" % sentence)
        self.assertFalse(self.binds(sentence, r"\b(?:never|not|no)\b", r"--ready"), "the lane role sentence says a lane never runs --ready: %r" % sentence)

    def test_no_sentence_of_the_role_line_says_a_lane_never_merges(self):
        told = [s for s in sentences(hook_role_line()) if self.lane_never_merges(s)]
        self.assertEqual(told, [], "the tier line still says a lane never merges: %r" % told)

    # green controls (P2): the helpers pass a sentence built like the lane rule, and reject its wrong forms
    def test_the_lane_helpers_pass_the_rule_and_reject_its_wrong_forms(self):
        rule = ("A lane stands on `lane/<slug>`, then runs ~/.claude/bin/merge --role lane --step <slug>, and may merge a ready PR in the claude-settings repo, "
                "whichever session opened it, with `~/.claude/bin/merge <pr> --confirm --head <sha>`; "
                "it marks its own draft PR ready once with ~/.claude/bin/merge --role lane --step <slug> <pr> --ready.")
        self.assertTrue(self.branch_before_lane_role(rule), "the branch order is not read")
        self.assertFalse(self.branch_before_lane_role("A lane runs ~/.claude/bin/merge --role lane --step <slug>, then stands on `lane/<slug>`."),
                         "a branch after the role command is read as first")
        def holds(sentence):
            return [name for name, words in self.MERGE_PINS if re.search(words, self.merge_clause(sentence))]

        self.assertEqual(holds(rule), [name for name, _ in self.MERGE_PINS], "the merge clause of the rule is not read")
        for old, new, lost in (("a ready PR", "a PR", "a ready PR"), ("a ready PR", "a ready or draft PR", "a ready PR"),
                               ("claude-settings repo,", "claude-settings repo or any repo,", "the claude-settings repo"),
                               ("whichever session opened it", "if it opened it", "a PR of whichever session"),
                               (" --head <sha>", "", "merge <pr> --confirm --head <sha>"),
                               ("`~/.claude/bin/merge <pr>", "`merge <pr>", "merge <pr> --confirm --head <sha>")):
            self.assertNotIn(lost, holds(rule.replace(old, new)), "%r for %r is read as %s" % (new, old, lost))
        self.assertFalse(self.ready_form(rule.replace("its own draft PR", "any draft PR")), "a mark of any draft is read as of its own")
        self.assertTrue(self.ready_form(rule), "the role form of the own ready mark is not read")
        self.assertFalse(self.ready_form(rule.replace("once with ~/.claude/bin/merge", "once with merge")), "a bare ready mark is read as the role form")
        self.assertFalse(self.ready_form("A lane runs ~/.claude/bin/merge --role lane --step <slug> <pr> --ready."), "a ready mark with no once is read as the once form")
        self.assertFalse(self.ready_form("A lane marks its own draft PR ready once with merge --confirm <pr>."),
                         "a ready once with no role form is read as the role form")
        self.assertTrue(self.binds("A lane may merge only its own ready PR; never --ready.", r"\b(?:never|not|no)\b", r"--ready"),
                        "the never --ready negation is not read")
        self.assertFalse(self.binds("A lane may run --ready on its own PR.", r"\b(?:never|not|no)\b", r"--ready"),
                         "a permission to run --ready is read as a negation")
        self.assertTrue(self.lane_never_merges("A lane session never merges its own PR."), "a lane that never merges is not read")
        self.assertFalse(self.lane_never_merges("A lane session merges only its own ready PR."), "a lane that merges is read as never merging")

    # batch-runner-start-names-idle-lanes: the scope comes first, so a missing sentence fails the scope, never passes empty
    def test_one_sentence_of_the_role_line_names_the_idle_lanes_command(self):
        found = self.idle_lanes_sentences(hook_role_line())
        self.assertEqual(len(found), 1, "expected one sentence naming merge --idle-lanes, found %d: %r" % (len(found), found))

    def test_the_idle_lanes_sentence_names_no_batch_runner_tag(self):
        sentence = self.idle_lanes_sentence()
        self.assertNotIn("batch-runner", sentence, "the idle-lanes sentence names the removed cs-build:batch-runner tag: %r" % sentence)

    def test_the_idle_lanes_sentence_has_the_merging_session_as_its_subject(self):
        sentence = self.idle_lanes_sentence()
        self.assertEqual(sentence.partition(" runs ")[0], "A session that merges or closes a pull request of a lane",
                         "the words before `runs` are not the session that merges or closes a lane's pull request: %r" % sentence)

    def test_the_idle_lanes_sentence_does_not_name_the_coordinator(self):
        sentence = self.idle_lanes_sentence()
        self.assertNotIn("coordinator", sentence.lower(), "the idle-lanes sentence names the coordinator: %r" % sentence)

    def test_the_idle_lanes_sentence_does_not_name_a_lane(self):
        sentence = self.idle_lanes_sentence()
        self.assertFalse(self.names_a_lane(sentence),
                         "the idle-lanes sentence names a lane session: %r" % sentence)

    def test_the_idle_lanes_command_is_named_by_its_home_path(self):
        # Bare `merge` is not on a cloud session's PATH, so the sentence gives the shim's full path, as the merge role sentence does.
        told = [s for s in sentences(hook_role_line()) if "~/.claude/bin/merge --idle-lanes --live FILE" in s]
        self.assertTrue(told, "no sentence names ~/.claude/bin/merge --idle-lanes --live FILE")

    def test_the_idle_lanes_sentence_puts_get_session_not_the_command_after_each_merge(self):
        # No merge runs or prints the list: the session that merged reads the merged lane; the command is a hand run.
        sentence = self.idle_lanes_sentence()
        self.assertRegex(sentence, r"merges or closes a pull request of a lane runs get_session")
        self.assertNotRegex(sentence, r"after (?:each|every) merge[^(]*merge --idle-lanes")
        self.assertIn("A landed merge prints no lane list.", hook_role_line())

    def test_the_idle_lanes_sentence_says_to_run_get_session_on_each_listed_lane_in_one_message(self):
        told = [s for s in self.idle_lanes_sentences(hook_role_line()) if self.binds(s, r"get_session", r"\bone message\b")]
        self.assertTrue(told, "no sentence says to run get_session on each listed lane in one message")

    def test_the_idle_lanes_sentence_says_to_archive_each_lane_after_its_get_session(self):
        told = [s for s in self.idle_lanes_sentences(hook_role_line()) if self.archive_follows_get_session(s)]
        self.assertTrue(told, "no sentence says to archive each lane after its get_session")

    def test_the_idle_lanes_sentence_says_to_skip_a_lane_with_a_hold_marker(self):
        told = [s for s in self.idle_lanes_sentences(hook_role_line()) if self.binds(s, self.SKIP_VERB, r"\bHOLD\b")]
        self.assertTrue(told, "no sentence says to skip a lane that carries a HOLD marker")

    def test_the_idle_lanes_sentence_says_to_skip_a_lane_that_needs_judgment(self):
        told = [s for s in self.idle_lanes_sentences(hook_role_line()) if self.binds(s, self.SKIP_VERB, r"\bjudgment\b")]
        self.assertTrue(told, "no sentence says to skip a lane that needs judgment")

    def test_the_idle_lanes_sentence_says_to_name_each_skipped_lane_in_its_report(self):
        told = [s for s in self.idle_lanes_sentences(hook_role_line())
                if self.binds(s, self.NAME_VERB, r"\bskipped\b") and self.binds(s, self.NAME_VERB, r"\breport\b")]
        self.assertTrue(told, "no sentence says to name each skipped lane in its report")

    def test_the_idle_lanes_sentence_names_the_livework_readme_that_builds_the_live_file(self):
        told = [s for s in self.idle_lanes_sentences(hook_role_line()) if "roadmap/livework/README.md" in s]
        self.assertTrue(told, "no idle-lanes sentence names roadmap/livework/README.md as the builder of the live file")

    def test_the_livework_readme_is_named_on_the_record_branch(self):
        told = [s for s in self.idle_lanes_sentences(hook_role_line())
                if "roadmap/livework/README.md" in s and "record branch" in s.lower()]
        self.assertTrue(told, "no idle-lanes sentence says roadmap/livework/README.md is on the record branch")

    # green controls (P2): the helpers pass on the current code, so a red above is the sentence, not a broken helper
    def test_the_binding_helper_binds_a_head_to_its_term_only_with_no_clause_break_or_verb_between(self):
        skip, name = self.SKIP_VERB, self.NAME_VERB
        self.assertTrue(self.binds("archives that lane, but skips any lane that shows a HOLD marker.", skip, r"\bHOLD\b"),
                        "a skip verb before HOLD in its clause is not read")
        self.assertFalse(self.binds("archives any lane that shows a HOLD marker, skipping nothing.", skip, r"\bHOLD\b"),
                         "a skip verb after a comma is read as governing HOLD")
        self.assertFalse(self.binds("archives any lane that shows a HOLD marker; skipped lanes are named in its report.", skip, r"\bHOLD\b"),
                         "a skip verb after HOLD is read as governing it")
        self.assertFalse(self.binds("skips any lane that shows a HOLD marker or archives any lane that needs judgment.", skip,
                                    r"\bjudgment\b"), "an archive verb between skip and judgment is not blocked")
        self.assertTrue(self.binds("names each skipped lane in its report.", name, r"\bskipped\b"),
                        "a name verb before skipped is not read")
        self.assertFalse(self.binds("archives each listed lane, but skips each one in its report.", name, r"\breport\b"),
                         "a report with no name verb is read as named")
        self.assertTrue(self.binds("runs get_session alone on each listed lane.", r"get_session", r"\balone\b"),
                        "alone right after get_session is not read")
        self.assertFalse(self.binds("runs get_session on each listed lane, and archives that lane; "
                                    "names each skipped lane alone in its report.", r"get_session", r"\balone\b"),
                         "an alone after a comma in the report is read as the get_session one")

    def test_the_archive_order_helper_takes_both_allowed_wordings_and_rejects_archive_first(self):
        self.assertTrue(self.archive_follows_get_session("runs get_session on each listed lane alone and archives that lane."),
                        "archive after get_session is not read")
        self.assertTrue(self.archive_follows_get_session("archives each lane after its get_session."),
                        "archive set after its get_session is not read")
        self.assertFalse(self.archive_follows_get_session("archives that lane, then runs get_session on it."),
                         "archive before get_session is read as in order")
        self.assertFalse(self.archive_follows_get_session("archives each lane and runs get_session on it."),
                         "archive before get_session with no after is read as in order")


# The SessionStart roster block (decision lease). Its rows are the live hat leases on origin, refs/heads/lease/<hat>. The start
# hook fetches each listed lease into refs/remotes/origin/lease/<hat> (hooks/session_start.sh), and the block reads those refs.
# The roadmap record's Standing sessions section is no roster. The lease records are hand-written here, as lease.take writes
# them, so each fixture holds what a lease holds and no lease module writes it.
ROSTER_REPO_NAME = lease_fixture.REPO  # the origin's owner and name: the repo tag the block prints
ROSTER_COORD_ID = "session_01RosterCoordAa0001"
ROSTER_TRIAGE_ID = "session_01RosterTriageBb0002"
ROSTER_RUNNER_ID = "session_013RosterRunnerCc0003"
ROSTER_LANE_ID = "session_01RosterLaneOutside9"  # a lane's id on a notes line, which is no row
ROSTER_CONSULTANT_ID = "session_01RosterConsultantFf0006"  # the consultant: a hat with a live lease
LOCAL_HOLDER = "6b1d0c2e-93a4-4f7e-8d25-0a4c7e9f1b36"  # a local session's holder: the bare uuid, as a lease records it
# The hats in the order the block prints them.
LEASE_HAT_ORDER = ("coordinator", "triage", "consultant")
# (role word the block must print, the row's id) for each of the three rows the default fixture holds.
ROSTER_ROWS_ASSERTED = (("coordinator", ROSTER_COORD_ID), ("triage", ROSTER_TRIAGE_ID),
                        ("consultant", ROSTER_CONSULTANT_ID))
ROSTER_RECORD_HEAD = ("## Standing sessions\n\nThis roster is the one record of who holds each standing session.\n\n")


def roster_row(role, title, sid):
    return '- %s (a standing session): "%s", %s, since 2026-11-10 14:29 CST.' % (role, title, sid)


def roster_record(rows):
    """CLAUDE.md with a Standing sessions section holding `rows`, then a lane notes section that names a lane's id."""
    return ("# Fixture\n\nThe rules of this repo live beside this file.\n\n" + ROSTER_RECORD_HEAD + "\n".join(rows)
            + "\n\n## Lane notes\n\nThe lane for step roster-at-start is " + ROSTER_LANE_ID + ". It is not on the roster.\n")


DEFAULT_ROSTER_ROWS = [roster_row("Coordinator", "coordinator", ROSTER_COORD_ID),
                       roster_row("Triage", "triage", ROSTER_TRIAGE_ID),
                       roster_row("Consultant", "owner's voice", ROSTER_CONSULTANT_ID)]
# The record writers are the shared helper's (testing/lease_fixture.py): one home for the lines the roster reads.
lease_text = lease_fixture.lease_text
released_text = lease_fixture.released_text


# Full size: every hat holds a live lease.
DEFAULT_LEASES = {"coordinator": lease_text("coordinator", ROSTER_COORD_ID, "coordinator"),
                  "triage": lease_text("triage", ROSTER_TRIAGE_ID, "triage"),
                  "consultant": lease_text("consultant", ROSTER_CONSULTANT_ID, "owner's voice")}
# A lease of the removed hat that a session left on origin (ruling own-eliminate-batch-runner).
STALE_LEASE = lease_text("batch-runner", ROSTER_RUNNER_ID, "batch runner 10")
# The roster render's cut (hooks/own_session.py roster_session_lines, through hooks/hook_text.py fit): a fixture stdout cap.
# A hat holds one lease, so there are at most three rows, and long titles make the cut bite. The rows' ids are numbered.
ROSTER_CAP = 1500
ROSTER_CAP_ID = "session_01RosterCap%04dXy"
# The worst case: every part that can grow, at its largest. Each hat's row carries a long title, and the caution level adds
# about 6,000 more characters, so the parts each fit to the cap alone and the sum still overruns it.
WORST_TITLE = "a long lease title " + "t" * 400  # over the row cut, so each row shows cut
WORST_FACTS = 40
WORST_ROW_ID = "session_01Worst%06d"
WORST_RULINGS = 7  # open ruled-store entries: more than the five the block shows
WORST_REFS = 11  # refs per entry, each over the ruled store's ref cut, so each shows cut
WORST_REF = "lint/test_ruled_store.py::case_" + "x" * 70
WORST_RULING = "r" * 120  # over the ruling cut, so it shows cut
WORST_AT = "2026-11-%02dT09:00:00-06:00"


def worst_facts():
    return ["worst fact %03d: %s" % (number, "x" * 120) for number in range(WORST_FACTS)]


def worst_layout_json():
    """The live layout with the worst case's facts first on the private-solo level, the level a private visibility names."""
    with open(os.path.join(HERE, "..", "lint", "layout.json"), encoding="utf-8") as handle:
        layout = json.load(handle)
    level = layout["cautions"]["private-solo"]
    level["facts"] = worst_facts() + level["facts"]
    return json.dumps(layout)


class LeaseOriginMixin:
    """The fixture origin that holds the hat leases: a bare repo named as the roster repo. Each lease is a commit whose message
    is the record, on refs/heads/lease/<hat>, written inside the bare. The checkout's tracking refs move only on a fetch."""

    def make_origin(self):
        self.origin = os.path.join(self.root, "example-org", "roster-fixture.git")
        os.makedirs(os.path.dirname(self.origin))
        answer = subprocess.run([VCS, "init", "-q", "--bare", self.origin], capture_output=True, text=True, timeout=60)
        if answer.returncode != 0:
            sys.exit("fixture setup failed: git init --bare: %s" % answer.stderr.strip())
        vcs(self.primary, "remote", "add", "origin", self.origin)

    def git_at(self, where, args, text=None):
        # Bytes, not text mode: Windows text mode writes each LF as CRLF, and mktree would read a CR in the name.
        answer = subprocess.run([VCS, "-C", where, *IDENT, *args],
                                input=None if text is None else text.encode("utf-8"), capture_output=True, timeout=60)
        if answer.returncode != 0:
            sys.exit("fixture setup failed: %s %s: %s"
                     % (VCS, " ".join(args), answer.stderr.decode("utf-8", "replace").strip()))
        return answer.stdout.decode("utf-8").strip()

    def put_lease(self, hat, text):
        """Write a lease record on origin as refs/heads/lease/<hat>: a commit with the empty tree and the record as its message."""
        tree = self.git_at(self.origin, ["mktree"], "")
        sha = self.git_at(self.origin, ["commit-tree", tree, "-m", text])
        self.git_at(self.origin, ["update-ref", "refs/heads/lease/" + hat, sha])

    def put_leases(self, leases):
        """Each hat's record in `leases` ({hat: record text}), on origin, in hat order."""
        for hat in LEASE_HAT_ORDER:
            if hat in leases:
                self.put_lease(hat, leases[hat])

    def drop_lease(self, hat):
        """Delete the lease ref on origin, as a hand delete does. The checkout's tracking ref stays until a fetch."""
        vcs(self.origin, "update-ref", "-d", "refs/heads/lease/" + hat)


held_line = lease_fixture.held_line


class SessionStartHeldHatTests(LeaseOriginMixin, SessionStartAgentWorktreeNoticeTests):
    """After a resume, a session that holds a hat lease reads one line that says to take it again (role overhaul, lane A).
    A session that holds none reads none. A compaction also runs `swlshiv_precompaction.py --reorient`, which owns the line
    there (test_precompact_handoff.py), so this hook prints none on compact and the holder reads it once."""
    test_no_notice_at_fifty_and_one_notice_at_fifty_one = None  # the parent class runs it

    def setUp(self):
        super().setUp()
        self.make_origin()
        patch = mock.patch.dict(os.environ)
        patch.start()
        self.addCleanup(patch.stop)
        for name in ("CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_REMOTE_SESSION_ID", "CLAUDE_CODE_HOST_SESSION_ID"):
            os.environ.pop(name, None)

    def held_lines(self, lines):
        return [line.strip() for line in lines if "you hold `" in line]

    def test_a_resumed_holder_reads_one_take_line_per_hat_it_holds_and_a_compacted_one_none_here(self):
        for hat in LEASE_HAT_ORDER:
            others = {other: lease_text(other, ROSTER_COORD_ID, other) for other in LEASE_HAT_ORDER if other != hat}
            self.put_leases(dict(others, **{hat: lease_text(hat, SESSION, hat)}))
            with self.subTest(hat=hat, source="resume"):
                self.assertEqual(self.held_lines(self.run_hook(source="resume")), [held_line(hat)],
                                 "the resume of the %s holder" % hat)
            with self.subTest(hat=hat, source="compact"):
                self.assertEqual(self.held_lines(self.run_hook(source="compact")), [],
                                 "a compaction's line is --reorient's, so a second one printed here")

    def test_a_resumed_cloud_holder_reads_the_line_by_its_session_id(self):
        self.put_leases({"triage": lease_text("triage", "session_01HeldCloudAa0001", "triage")})
        lines = self.run_hook(source="resume", remote_session_id="cse_01HeldCloudAa0001")
        self.assertEqual(self.held_lines(lines), [held_line("triage")], "the resume of the cloud holder")

    def test_only_a_live_holder_reads_the_line_and_only_after_a_resume(self):
        self.put_leases({"coordinator": lease_text("coordinator", SESSION, "coordinator")})
        self.assertEqual(self.held_lines(self.run_hook(source="resume")), [held_line("coordinator")],
                         "control: the holder's resume")
        with self.subTest("a plain start of the holder"):
            self.assertEqual(self.held_lines(self.run_hook(source="startup")), [])
        for cause, text in (("another session holds it", lease_text("coordinator", ROSTER_COORD_ID, "coordinator")),
                            ("the lease was given back", released_text("coordinator"))):
            self.put_lease("coordinator", text)
            with self.subTest(cause=cause):
                self.assertEqual(self.held_lines(self.run_hook(source="resume")), [], cause)
        self.drop_lease("coordinator")
        with self.subTest("no lease ref"):
            self.assertEqual(self.held_lines(self.run_hook(source="resume")), [])
        self.put_lease("coordinator", lease_text("coordinator", SESSION, "coordinator"))
        self.assertEqual(self.held_lines(self.run_hook(source="resume")), [held_line("coordinator")],
                         "control: the resume that fetches the ref")
        vcs(self.primary, "remote", "set-url", "origin", self.origin + "-gone")
        stale = vcs(self.primary, "log", "-1", "--format=%B", lease_fixture.lease_ref("coordinator")).stdout
        self.assertIn("holder: " + SESSION, stale, "scope: no stale tracking ref names this session")
        with self.subTest("a failed fetch and a stale held ref"):
            self.assertEqual(self.held_lines(self.run_hook(source="resume")), [], "a line from refs not just fetched")

    def test_the_take_line_adds_one_git_read_and_no_python_start_to_a_resumed_start(self):
        self.put_leases({"coordinator": lease_text("coordinator", SESSION, "coordinator")})
        # Git starts come from git's own trace: on Windows the hook's python runs git.exe, which a PATH shim never sees.
        folder, log = self.python_shim()
        git_log = os.path.join(self.root, GIT_TRACE_LOG)

        def starts(source, session_id=SESSION):
            for path in (log, git_log):
                open(path, "w").close()
            lines = self.run_hook(source=source, path_dir=folder, session_id=session_id, trace_file=git_log)
            # The temp file of one run has another name in the next, so it reads as one word.
            git = collections.Counter(re.sub(r"\S*/tmp\.\S+", "TMP", line) for line in trace_starts(git_log))
            return lines, len(log_lines(log)), git

        self.run_hook()  # the first start may do one-time work
        _, plain, plain_git = starts("startup")
        self.assertGreater(plain, 0, "control: the shim counted no python start")
        lines, count, git = starts("resume")
        self.assertEqual(self.held_lines(lines), [held_line("coordinator")], "scope: the counted start prints the line")
        self.assertLessEqual(count, plain, "a resume of a holder starts more python than a plain start")
        added, dropped = git - plain_git, plain_git - git
        self.assertEqual((sum(added.values()), dict(dropped)), (1, {}), "a resume's git starts over a plain start: %r" % dict(added))
        self.assertRegex(next(iter(added)), r"^for-each-ref .*refs/remotes/origin/lease/", "the added start is not the lease ref read")
        with self.subTest("a resume with no session id"):
            lines, _, bare = starts("resume", session_id=None)
            self.assertEqual((self.held_lines(lines), dict(bare - plain_git)), ([], {}), "a session with no id read the refs")


class SessionStartRosterTests(LeaseOriginMixin, SessionStartAgentWorktreeNoticeTests):
    """The roster block prints each hat that holds a live lease on origin, with its role, the repo tag, its id, and the source.
    Status is from the lease records, not live, and the block names list_sessions for the live status. A hat with no live
    lease prints no row. No live lease prints one line that says so. The roadmap record's Standing sessions rows are no roster.
    The read uses no network and starts no process but the git read."""

    def setUp(self):
        super().setUp()
        self.make_origin()

    def git_in(self, args, text=None):
        return self.git_at(self.primary, args, text)

    def record_commit(self, text):
        """The commit of a record whose only file is CLAUDE.md `text`. No ref moves."""
        blob = self.git_in(["hash-object", "-w", "--stdin"], text)
        tree = self.git_in(["mktree"], "100644 blob %s\tCLAUDE.md\n" % blob)
        return self.git_in(["commit-tree", tree, "-m", "roster record"])

    def put_record(self, text):
        """Point refs/remotes/origin/roadmap at a commit whose only file is CLAUDE.md `text`. The checkout's branch and
        files stay as they were: the record is read, never checked out."""
        vcs(self.primary, "update-ref", "refs/remotes/origin/roadmap", self.record_commit(text))

    def block_lines(self, lines):
        """The lines that name the default fixture's first row, so a block with none fails here, not later."""
        return [line for line in lines if ROSTER_COORD_ID in line]

    def assert_one_roster_line_saying_none(self, lines):
        named = [line for line in lines if re.search(r"roster", line, re.IGNORECASE)]
        self.assertEqual(len(named), 1, "expected one roster line when no hat holds a live lease, got %r" % named)
        self.assertRegex(named[0], r"\b(no|not|none|missing)\b",
                         "the roster line does not say no hat holds a live lease: %r" % named[0])

    def test_the_block_prints_one_line_per_row_with_its_role_repo_tag_and_id(self):
        self.put_leases(DEFAULT_LEASES)
        lines = self.run_hook()
        self.assertEqual(self.last_stderr, "", "the hook printed on stderr: %r" % self.last_stderr)
        for role, sid in ROSTER_ROWS_ASSERTED:
            with self.subTest(row=sid):
                named = [line for line in lines if sid in line]
                self.assertEqual(len(named), 1, "expected one line that names %s, got %r" % (sid, named))
                self.assertIn(ROSTER_REPO_NAME, named[0], "the row's line lacks the repo tag: %r" % named[0])
                self.assertIn(role, named[0].lower(), "the row's line lacks its role %r: %r" % (role, named[0]))

    def test_a_lane_id_on_a_lane_notes_line_is_not_printed_as_a_row(self):
        self.put_record(roster_record([]))  # the roadmap record names the lane on a notes line, and holds no roster rows
        self.put_leases(DEFAULT_LEASES)
        lines = self.run_hook()
        self.assertTrue(self.block_lines(lines), "the roster block is not printed, so no row can be judged")
        self.assertEqual([line for line in lines if ROSTER_LANE_ID in line], [],
                         "a lane's notes-line id is printed as a roster row")

    def test_the_block_names_the_lease_refs_as_its_source(self):
        self.put_leases(DEFAULT_LEASES)
        lines = self.run_hook()
        self.assertTrue(self.block_lines(lines), "the roster block is not printed, so no source line can be judged")
        header = [line for line in lines if "standing sessions" in line.lower()]
        self.assertTrue(header, "scope: the roster block has no header line: %r" % lines)
        self.assertTrue(any("lease" in line.lower() for line in header),
                        "the roster header does not name the lease refs as its source: %r" % header)
        self.assertFalse(any("CLAUDE.md" in line for line in header),
                         "the roster header names the roadmap CLAUDE.md as its source: %r" % header)

    def test_the_block_says_status_is_from_the_record_and_not_live(self):
        self.put_leases(DEFAULT_LEASES)
        lines = self.run_hook()
        self.assertTrue(self.block_lines(lines), "the roster block is not printed, so no status line can be judged")
        self.assertTrue(any(re.search(r"status", line, re.IGNORECASE) and re.search(r"record", line, re.IGNORECASE)
                            and re.search(r"not\s+live", line, re.IGNORECASE) for line in lines),
                        "no line says the status is from the record and not live: %r" % lines)

    def test_the_block_tells_the_session_to_run_list_sessions_for_live_status(self):
        self.put_leases(DEFAULT_LEASES)
        lines = self.run_hook()
        self.assertTrue(self.block_lines(lines), "the roster block is not printed, so no list_sessions line can be judged")
        self.assertTrue(any("list_sessions" in line and "live" in line.lower() for line in lines),
                        "no line tells the session to run list_sessions for live status: %r" % lines)

    def test_no_live_lease_prints_one_line_that_says_so_and_exits_zero(self):
        lines = self.run_hook()
        self.assertEqual(self.last_stderr, "", "the hook printed on stderr: %r" % self.last_stderr)
        self.assert_one_roster_line_saying_none(lines)

    def test_a_roadmap_record_with_standing_rows_and_no_live_lease_prints_the_one_line(self):
        # The roadmap record's Standing sessions rows are no roster: the block reads the leases on origin, so no row prints.
        self.put_record(roster_record(DEFAULT_ROSTER_ROWS))
        lines = self.run_hook()
        self.assertEqual(self.last_stderr, "", "the hook printed on stderr: %r" % self.last_stderr)
        self.assertEqual([line for line in lines if ROSTER_COORD_ID in line], [],
                         "a roadmap record's Standing sessions row is printed as a roster row with no lease behind it")
        self.assert_one_roster_line_saying_none(lines)

    def test_a_record_with_no_standing_sessions_section_still_prints_the_leases_rows(self):
        self.put_record("# Notes\n\nNo roster is kept in this repo yet.\n")
        self.put_leases(DEFAULT_LEASES)
        lines = self.run_hook()
        self.assertEqual(self.last_stderr, "", "the hook printed on stderr: %r" % self.last_stderr)
        self.assertTrue(self.block_lines(lines), "the leases' rows are not printed when the roadmap record has no roster section")

    def test_a_full_roster_prints_one_line_per_hat_in_hat_order(self):
        self.put_leases(DEFAULT_LEASES)
        self.put_lease("batch-runner", STALE_LEASE)
        lines = self.run_hook()
        self.assertEqual(self.last_stderr, "", "the hook printed on stderr: %r" % self.last_stderr)
        self.assertEqual([line for line in lines if ROSTER_RUNNER_ID in line], [], "a lease of the removed batch-runner hat prints a row")
        at = []
        for sid in (ROSTER_COORD_ID, ROSTER_TRIAGE_ID, ROSTER_CONSULTANT_ID):
            with self.subTest(row=sid):
                named = [index for index, line in enumerate(lines) if sid in line]
                self.assertEqual(len(named), 1, "expected one line that names %s, got %r" % (sid, [lines[i] for i in named]))
                at.append(named[0])
        self.assertEqual(at, sorted(at), "the rows do not print in hat order coordinator, triage, consultant")

    def test_a_released_lease_prints_no_row(self):
        self.put_lease("coordinator", released_text("coordinator"))
        self.put_lease("triage", DEFAULT_LEASES["triage"])
        lines = self.run_hook()
        self.assertTrue([line for line in lines if ROSTER_TRIAGE_ID in line], "control: the live triage lease prints no row")
        self.assertEqual([line for line in lines if re.search(r"^\s*Coordinator\b", line)], [],
                         "a released coordinator lease prints a row")

    def test_a_lease_with_no_usable_id_prints_its_hat_and_says_the_id_is_not_recorded(self):
        self.put_leases({"coordinator": DEFAULT_LEASES["coordinator"],
                         "triage": lease_text("triage", LOCAL_HOLDER, "triage")})
        lines = self.run_hook()
        self.assertTrue(self.block_lines(lines), "control: the coordinator row is not printed")
        held = [line for line in lines if re.search(r"^\s*Triage\b", line)]
        self.assertEqual(len(held), 1, "the triage hat with no usable id prints no line of its own: %r" % lines)
        self.assertIn("not recorded", held[0], "the line does not say the hat's id is not recorded: %r" % held[0])
        self.assertNotIn(LOCAL_HOLDER, "\n".join(lines), "the bare holder uuid is printed as the hat's id")

    def test_a_hand_deleted_lease_ref_drops_its_row(self):
        self.put_leases(DEFAULT_LEASES)
        lines = self.run_hook()
        self.assertTrue([line for line in lines if ROSTER_TRIAGE_ID in line],
                        "control: the triage lease row is not printed before the delete")
        self.drop_lease("triage")
        lines = self.run_hook()
        self.assertEqual([line for line in lines if ROSTER_TRIAGE_ID in line], [], "the triage row survives a deleted lease ref")
        self.assertTrue(self.block_lines(lines), "control: the coordinator row is not printed after the delete")

    def test_the_block_names_the_lease_take_command_for_a_standing_session(self):
        self.put_leases(DEFAULT_LEASES)
        lines = self.run_hook()
        self.assertTrue(self.block_lines(lines), "the roster block is not printed, so no lease take line can be judged")
        self.assertTrue(any("lease take" in line for line in lines),
                        "no roster line tells a standing session to take its hat lease to appear: %r" % lines)

    def test_the_start_prints_the_local_id_of_a_lease_and_not_the_stale_row_id(self):
        # The proof of done: a stale Triage row on the roadmap record, and a triage lease on origin whose local line names the
        # session that holds the hat now. The start prints the lease's local id and never the stale row's id.
        self.put_record(roster_record([roster_row("Triage", "triage", ROSTER_TRIAGE_ID)]))
        self.put_lease("triage", lease_text("triage", LOCAL_HOLDER, "triage", local=LOCAL_ROSTER_ID))
        lines = self.run_hook()
        self.assertTrue(any(ROSTER_REPO_NAME in line for line in lines), "scope: the roster block is not printed: %r" % lines)
        self.assertTrue(any(LOCAL_ROSTER_ID in line for line in lines),
                        "the start hook does not print the lease's local id: %r" % lines)
        self.assertEqual([line for line in lines if ROSTER_TRIAGE_ID in line], [],
                         "the start hook prints the stale roadmap row's id: %r" % lines)

    def net_shims(self):
        """A folder of gh and curl stubs, each of which appends its name to a marker file and fails, and the marker's path.
        A hook run with the folder first on PATH shows any call to either in the marker."""
        shims = os.path.join(self.root, "netshims")
        marker = os.path.join(self.root, "network-calls.txt")
        os.makedirs(shims)
        for name in ("gh", "curl"):
            path = os.path.join(shims, name)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("#!/bin/sh\necho %s >> '%s'\nexit 1\n" % (name, marker))
            os.chmod(path, 0o755)
        return shims, marker

    def test_the_roster_read_calls_no_gh_or_curl(self):
        self.put_leases(DEFAULT_LEASES)
        shims, marker = self.net_shims()
        lines = self.run_hook(path_dir=shims)
        self.assertTrue(self.block_lines(lines), "the roster block is not printed, so the network check proves nothing")
        self.assertFalse(os.path.exists(marker), "the roster read started gh or curl")

    def test_worst_case_render_stays_under_the_stdout_cap(self):
        # The largest session start these fixtures build: the cloud tier line, four hat leases with long titles, a caution level
        # with WORST_FACTS more facts, the ruled-store block of WORST_RULINGS entries with WORST_REFS refs each, and each
        # warning this fixture can fire. Fitting each part to the cap cannot bound their sum, so this case measures the whole
        # stdout against field_cap("stdout") on the live limits file.
        cap = limits.field_cap("stdout")
        self.assertIsNotNone(cap, "scope: no enforced, verified row in hooks/limits.json caps the stdout field")
        for number, hat in enumerate(LEASE_HAT_ORDER):
            self.put_lease(hat, lease_text(hat, WORST_ROW_ID % number, WORST_TITLE))
        # The rulings share the roadmap ref the hook reads, so they go in one commit with the record.
        files = {"CLAUDE.md": roster_record([])}
        files.update(fixture.ruling_files({
            "worst-%d" % day: fixture.entry("worst-%d" % day, at=WORST_AT % day, ruling=WORST_RULING,
                                            supersedes=[{"kind": "test", "ref": WORST_REF} for _ in range(WORST_REFS)])
            for day in range(1, WORST_RULINGS + 1)}))
        fixture.point_ref(self.primary, fixture.STORE_REF, files, self.root)
        self.add_agent_worktrees(51)  # more than 50: the agent worktree notice
        vcs(self.primary, "config", "--local", "core.worktree", self.primary)  # after the worktrees: the core.worktree warning
        with open(os.path.join(self.config, "settings.json"), "w", encoding="utf-8") as handle:
            handle.write('{"hooks": {}}\n')  # no SessionEnd hook: the disarmed notice
        self.write_extras({"visibility": "private"})
        self.point_at(layout_json=worst_layout_json(), folders=("lint", "hooks"))
        lines = self.run_hook(remote="true", source="startup")
        text = "\n".join(lines) + "\n"
        printed = {
            "the cloud tier line": any(line.startswith("session tier:") for line in lines),
            "the first roster row": WORST_ROW_ID % 0 in text,
            "the private caution level": "repo caution: private-solo" in lines,
            "the first caution fact": "repo fact: " + worst_facts()[0] in text,
            "the core.worktree warning": any("core.worktree is set" in line for line in lines),
            "the disarmed SessionEnd notice": any("SessionEnd sweep is DISARMED" in line for line in lines),
            "the agent worktree notice": any("agent worktrees exist" in line for line in lines),
            "the ruled-store header": any(line.startswith("rulings not on main: ") for line in lines),
            "a ruled-store entry": any(line.startswith("  worst-") for line in lines),
        }
        for part, found in printed.items():
            with self.subTest(part=part):
                self.assertTrue(found, "scope: the worst case does not print %s, so its size proves nothing" % part)
        size = len(text.encode("utf-16-le")) // 2
        self.assertLessEqual(size, cap, "session start prints %d characters of stdout, over the stdout cap of %d" % (size, cap))

    def roster_stdin_shim(self, stdin_file, stdout_file):
        """A folder with a python3 stub first on PATH. Each `roster-lines` call (its argument 2) keeps its stdin in stdin_file
        and its stdout in stdout_file, then prints that stdout. Every other call runs the real interpreter unchanged. The stub
        is written with LF endings: a CR left on a line would break its exec line."""
        shims = os.path.join(self.root, "roster-python")
        os.makedirs(shims)
        script = ("#!/bin/sh\n"
                  "if [ \"$2\" = roster-lines ]; then\n"
                  "  cat > '%(stdin)s'\n"
                  "  '%(real)s' \"$@\" < '%(stdin)s' > '%(stdout)s'\n"
                  "  rc=$?\n"
                  "  cat '%(stdout)s'\n"
                  "  exit $rc\n"
                  "fi\n"
                  "exec '%(real)s' \"$@\"\n") % {"stdin": sh_path(stdin_file), "stdout": sh_path(stdout_file),
                                                 "real": sh_path(sys.executable)}
        path = os.path.join(shims, "python3")
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(script)
        os.chmod(path, 0o755)
        return shims

    def test_the_roster_call_gets_at_least_the_stdout_printed_before_it(self):
        """ss_seen, the shadow printf's record of the hook's stdout (hooks/session_start.sh), is the text the roster call gets
        on stdin. It is never shorter than the stdout printed before that call, so the roster's cut is taken from the true
        room. The tier line is the print checked: a print that skips the shadow shortens ss_seen by its whole length."""
        self.put_leases(DEFAULT_LEASES)
        stdin_file = os.path.join(self.root, "roster-stdin.txt")
        stdout_file = os.path.join(self.root, "roster-stdout.txt")
        shims = self.roster_stdin_shim(stdin_file, stdout_file)
        lines = self.run_hook(remote="true", source="startup", path_dir=shims)
        # Scope first: the roster call ran and printed, and the tier line printed before it.
        self.assertTrue(os.path.isfile(stdin_file), "scope: the roster call did not run, so its stdin is unproven")
        self.assertTrue(self.block_lines(lines), "scope: the roster block is not printed, so the stdin is unjudged")
        self.assertTrue(any(line.startswith("session tier:") for line in lines),
                        "scope: the tier line is not printed, so the print under test is absent")
        with open(stdin_file, encoding="utf-8") as handle:
            stdin = handle.read()
        with open(stdout_file, encoding="utf-8") as handle:
            roster = [line for line in handle.read().splitlines() if line.strip()]
        self.assertTrue(roster, "scope: the roster call printed no lines")
        stdout = "\n".join(lines) + "\n"
        at = stdout.find(roster[0])
        self.assertGreaterEqual(at, 0, "scope: the roster's first line is not in the hook's stdout")
        before = stdout[:at]
        self.assertTrue(before, "scope: nothing is printed before the roster call")
        printed = len(before.encode("utf-16-le")) // 2
        seen = len(stdin.encode("utf-16-le")) // 2
        self.assertGreaterEqual(seen, printed,
                                "ss_seen is %d units, but %d units of stdout print before the roster call: "
                                "a print skips the shadow printf" % (seen, printed))

    def test_the_roster_and_the_caution_print_before_the_first_slow_step_output(self):
        """The roster block and the caution line print before the output of the first slow step, the waiting-page line
        (wp) or the rulings lines (rs), whichever prints first. The fixture makes each part: hat leases on origin and open
        rulings on the roadmap ref, a waiting-page key in the extras with no page stamp, and a private visibility
        for the caution. The hook runs to its end; no kill harness, so it runs on every platform."""
        self.point_at()
        self.write_extras({"visibility": "private", "waiting-page": WAITING_URL})
        self.put_leases(DEFAULT_LEASES)
        files = {"CLAUDE.md": roster_record([])}
        files.update(fixture.ruling_files({"ruled-apps-keep": fixture.entry("ruled-apps-keep"),
                                           "ruled-pending": fixture.entry("ruled-pending")}))
        fixture.point_ref(self.primary, fixture.STORE_REF, files, self.root)
        lines = self.run_hook()
        self.assertTrue(any(line.startswith("checkout ") for line in lines),
                        "control: the hook printed no checkout line: %r" % lines)
        roster = [i for i, line in enumerate(lines) if line.startswith("standing sessions of ")
                  or any(sid in line for _role, sid in ROSTER_ROWS_ASSERTED)]
        caution = [i for i, line in enumerate(lines) if line.startswith("repo caution: ")]
        slow = [i for i, line in enumerate(lines) if re.search("waiting page", line, re.IGNORECASE)
                or line.startswith("rulings not on main: ") or line.startswith("  ruled-")]
        # Scope first: each part printed, so the order below compares real lines.
        self.assertTrue(roster, "scope: the roster block is not printed: %r" % lines)
        self.assertEqual(len(caution), 1, "scope: want one caution line, got %r" % lines)
        self.assertTrue(slow, "scope: no slow step printed, so the order is unproven: %r" % lines)
        first = min(slow)
        self.assertLess(max(roster), first, "the roster block prints after the first slow step's output: %r" % lines)
        self.assertLess(caution[0], first, "the caution line prints after the first slow step's output: %r" % lines)


# ---- Local ids. A Mac desktop session's id is `local_<uuid>`, and the roster reads it as a cloud `session_<id>` is read,
# so no reader depends on one form of session id. The uuids here are made up.
LOCAL_ROSTER_ID = "local_6b1d0c2e-93a4-4f7e-8d25-0a4c7e9f1b36"  # a local hat holder's id, on the lease's `local:` line
LOCAL_LANE_ID = "local_c04e7a19-2f6d-4b8e-9a31-5d7b2e8c4f60"  # a lane's local id, on a lane notes line only


class RosterLocalIdTests(unittest.TestCase):
    """_created_session_id reads a local id as it reads a cloud one (hooks/own_session.py, the one reader). The roster's
    local ids come from the lease records (LeaseRowsTests), not from a roadmap row."""

    def test_a_created_line_names_a_local_id(self):
        self.assertEqual(own_session._created_session_id("Created session " + LOCAL_LANE_ID), LOCAL_LANE_ID,
                         "_created_session_id reads no id from a 'Created session local_<uuid>' line")

    def test_a_json_create_result_names_a_local_id(self):
        self.assertEqual(own_session._created_session_id(json.dumps({"id": LOCAL_LANE_ID})), LOCAL_LANE_ID,
                         "_created_session_id reads no id from a create result whose id is local_<uuid>")

    def test_a_created_line_with_no_uuid_names_no_session(self):
        self.assertIsNone(own_session._created_session_id("Created session local_foo"),
                          "_created_session_id reads local_foo, which has no uuid, as a created session id")


class RosterRenderCapTests(unittest.TestCase):
    """roster_session_lines fits its rows to the stdout cap at its source (hooks/own_session.py, through hooks/hook_text.py).
    The fixture tree (testing/capped_tree.py) caps stdout at ROSTER_CAP characters, so the live limits file is never read.
    The rows come from lease_roster_rows, one per hat. The render keeps the first rows and ends with the showing line;
    short rows print whole under the same cap."""

    # The cut roster's last line: how many rows show, of how many, then the pointer to list_sessions.
    POINTER = re.compile(r"^showing (\d+) of (\d+): run list_sessions")

    def setUp(self):
        self.tree = capped_tree.make_tree(RUN_FOLDER, [capped_tree.stdout_row(ROSTER_CAP)], self.addCleanup)
        capped_tree.install(self.tree, self.addCleanup)
        self.own = capped_tree.load(self.tree, "hooks/own_session.py", "own_session_capped")

    def render(self, rows):
        """The roster lines for `rows`, (role, title) pairs in hat order. lease_roster_rows is the one seam the read goes
        through, so it is replaced; each row takes a numbered id."""
        self.assertTrue(hasattr(self.own, "lease_roster_rows"),
                        "scope: own_session has no lease_roster_rows, so the render is unmeasured")
        found = [(role, title, ROSTER_CAP_ID % number) for number, (role, title) in enumerate(rows)]
        with mock.patch.object(self.own, "lease_roster_rows", return_value=found):
            return self.own.roster_session_lines(self.tree)

    def assert_cut(self, rows):
        """A roster over the cap is cut: the render is under the cap, the first rows show in order, and the last line says
        how many rows show and how many the roster has."""
        lines = self.render(rows)
        text = "\n".join(lines)
        self.assertLessEqual(len(text), ROSTER_CAP,
                             "the roster render is %d characters, over the stdout cap of %d" % (len(text), ROSTER_CAP))
        ids = [ROSTER_CAP_ID % number for number in range(len(rows))]
        kept = [sid for sid in ids if any(sid in line for line in lines)]
        self.assertTrue(kept, "the roster render names no row")
        self.assertEqual(kept, ids[:len(kept)], "the roster render keeps rows that are not the first rows, in order")
        self.assertLess(len(kept), len(rows), "the cap left out no roster row")
        found = self.POINTER.match(lines[-1])
        self.assertIsNotNone(found, "the roster render does not end with the showing line: %r" % lines[-1])
        self.assertEqual(len(kept), int(found.group(1)), "the showing line does not count the rows kept")
        self.assertEqual(int(found.group(2)), len(rows), "the showing line does not give the total of rows")

    def assert_whole(self, rows):
        """A roster under the cap prints whole: no cut line, the render is under the cap, and every row's id is in it."""
        lines = self.render(rows)
        text = "\n".join(lines)
        ids = [ROSTER_CAP_ID % number for number in range(len(rows))]
        # Any cut line ends with the pointer's tail, "for the rest"; the head never holds it.
        self.assertFalse(any("for the rest" in line for line in lines),
                         "control: a %d-row roster prints a cut line: %r" % (len(rows), lines))
        self.assertLessEqual(len(text), ROSTER_CAP, "control: a %d-row roster render is over the cap" % len(rows))
        for sid in ids:
            self.assertIn(sid, text, "control: a %d-row roster does not print row %s whole" % (len(rows), sid))

    def test_forty_rows_are_cut_to_the_cap_and_the_render_ends_with_the_showing_line(self):
        rows = [("Batch runner", "batch runner %d %s" % (number, "x" * 50)) for number in range(40)]
        self.assertGreater(sum(len(title) for _role, title in rows), ROSTER_CAP,
                           "scope: the fixture rows alone are under the cap, so no cut is due")
        self.assert_cut(rows)

    def test_long_rows_are_cut_to_the_cap_and_the_render_ends_with_the_showing_line(self):
        rows = [("Coordinator", "c" * 400), ("Triage", "t" * 400), ("Consultant", "k" * 400), ("Batch runner", "b" * 400)]
        self.assertGreater(sum(len(title) for _role, title in rows), ROSTER_CAP,
                           "scope: the fixture rows alone are under the cap, so no cut is due")
        self.assert_cut(rows)

    def test_three_rows_print_whole_under_the_same_cap(self):
        rows = [("Batch runner", "batch runner %d" % number) for number in range(3)]
        self.assertLess(sum(len(title) for _role, title in rows), ROSTER_CAP,
                        "scope: three fixture rows are not under the cap")
        self.assert_whole(rows)

    def test_two_short_rows_print_whole_under_the_same_cap(self):
        self.assert_whole([("Coordinator", "coordinator"), ("Triage", "triage")])


# ---- Lease rows (decision lease). The roster and the send check read the hat leases through one reader, hooks/own_session.py.
class LeaseRowsTests(unittest.TestCase):
    """own_session.lease_roster_rows and lease_send_id read each hat's lease ref in a checkout (refs/remotes/origin/lease/<hat>)
    and judge the record as lease.live does. No network: the refs are made here with update-ref. Each case names one behaviour.
    A scope line first proves the function exists, so a missing name fails as an assert, not as a crash."""

    def setUp(self):
        self.repo = tempfile.mkdtemp(prefix="lease-rows-", dir=RUN_FOLDER)
        self.addCleanup(shutil.rmtree, self.repo, True)
        vcs(self.repo, "init", "-q", "-b", "main", ".")
        self.empty_tree = subprocess.run([VCS, "-C", self.repo, "mktree"], input="", capture_output=True, text=True,
                                         timeout=60).stdout.strip()

    def put(self, hat, text):
        sha = vcs(self.repo, "commit-tree", self.empty_tree, "-m", text).stdout.strip()
        vcs(self.repo, "update-ref", "refs/remotes/origin/lease/" + hat, sha)

    def scope(self, name):
        self.assertTrue(hasattr(own_session, name), "scope: own_session has no %s, so the case tests nothing" % name)

    def test_a_local_line_gives_the_hat_row_its_local_id(self):
        self.scope("lease_roster_rows")
        self.put("triage", lease_text("triage", LOCAL_HOLDER, "triage", local=LOCAL_ROSTER_ID))
        self.assertEqual(own_session.lease_roster_rows(self.repo), [("Triage", "triage", LOCAL_ROSTER_ID)],
                         "lease_roster_rows does not give the lease's local line as the hat's id")

    def test_a_session_holder_with_no_local_line_gives_the_holder_as_its_id(self):
        self.scope("lease_roster_rows")
        self.put("triage", lease_text("triage", ROSTER_TRIAGE_ID, "triage"))
        self.assertEqual(own_session.lease_roster_rows(self.repo), [("Triage", "triage", ROSTER_TRIAGE_ID)],
                         "lease_roster_rows does not give a session_ holder as the hat's id")

    def test_a_local_line_beats_a_session_holder(self):
        self.scope("lease_roster_rows")
        self.put("triage", lease_text("triage", ROSTER_TRIAGE_ID, "triage", local=LOCAL_ROSTER_ID))
        self.assertEqual(own_session.lease_roster_rows(self.repo), [("Triage", "triage", LOCAL_ROSTER_ID)],
                         "lease_roster_rows gives the session_ holder where the lease has a usable local line")

    def test_a_malformed_local_line_falls_back_to_a_session_holder(self):
        self.scope("lease_roster_rows")
        self.put("triage", lease_text("triage", ROSTER_TRIAGE_ID, "triage", local="local_foo"))
        self.assertEqual(own_session.lease_roster_rows(self.repo), [("Triage", "triage", ROSTER_TRIAGE_ID)],
                         "lease_roster_rows does not fall back to the session_ holder past a malformed local line")

    def test_a_bare_holder_with_no_usable_local_line_gives_the_hat_no_id(self):
        self.scope("lease_roster_rows")
        self.put("triage", lease_text("triage", LOCAL_HOLDER, "triage", local="local_foo"))
        rows = own_session.lease_roster_rows(self.repo)
        self.assertEqual(len(rows), 1, "the hat with no usable id is dropped from the rows: %r" % rows)
        self.assertFalse(rows[0][2], "the bare holder uuid is given as the hat's id: %r" % rows)

    def test_a_released_lease_gives_no_row(self):
        self.scope("lease_roster_rows")
        self.put("triage", released_text("triage"))
        self.put("coordinator", lease_text("coordinator", ROSTER_COORD_ID, "coordinator"))
        self.assertEqual(own_session.lease_roster_rows(self.repo), [("Coordinator", "coordinator", ROSTER_COORD_ID)],
                         "a released triage lease is a row, or the live coordinator lease is not the only row")

    def test_a_pid_on_another_host_is_unreadable_and_gives_no_row(self):
        self.scope("lease_roster_rows")
        self.put("triage", "lease triage\nholder: " + ROSTER_TRIAGE_ID + "\npid: 4242\nhost: other-host.invalid")
        self.put("coordinator", lease_text("coordinator", ROSTER_COORD_ID, "coordinator"))
        self.assertEqual(own_session.lease_roster_rows(self.repo), [("Coordinator", "coordinator", ROSTER_COORD_ID)],
                         "a lease whose pid lives on another host is read as a row, not as unreadable")

    def test_a_hat_with_no_ref_gives_no_row(self):
        self.scope("lease_roster_rows")
        self.put("triage", lease_text("triage", ROSTER_TRIAGE_ID, "triage"))
        self.assertEqual([row[0] for row in own_session.lease_roster_rows(self.repo)], ["Triage"],
                         "a hat with no lease ref prints a row")

    def test_rows_come_in_hat_order_whatever_the_ref_order(self):
        self.scope("lease_roster_rows")
        for hat, sid in (("batch-runner", ROSTER_RUNNER_ID), ("consultant", ROSTER_CONSULTANT_ID),
                         ("triage", ROSTER_TRIAGE_ID), ("coordinator", ROSTER_COORD_ID)):
            self.put(hat, lease_text(hat, sid, hat))
        self.assertEqual([row[0] for row in own_session.lease_roster_rows(self.repo)],
                         ["Coordinator", "Triage", "Consultant"],
                         "the rows are not coordinator, triage, consultant in hat order, with none for the removed batch-runner hat")

    def test_the_send_id_of_a_live_lease_is_its_local_line(self):
        self.scope("lease_send_id")
        self.put("triage", lease_text("triage", LOCAL_HOLDER, "triage", local=LOCAL_ROSTER_ID))
        self.assertEqual(own_session.lease_send_id(self.repo, "triage"), LOCAL_ROSTER_ID,
                         "lease_send_id does not give the live lease's local id")

    def test_the_send_id_falls_back_to_a_session_holder(self):
        self.scope("lease_send_id")
        self.put("triage", lease_text("triage", ROSTER_TRIAGE_ID, "triage"))
        self.assertEqual(own_session.lease_send_id(self.repo, "triage"), ROSTER_TRIAGE_ID,
                         "lease_send_id does not give a live lease's session_ holder when it has no local line")

    def test_the_send_id_is_none_with_no_ref_a_released_lease_or_no_usable_id(self):
        self.scope("lease_send_id")
        self.assertIsNone(own_session.lease_send_id(self.repo, "triage"), "lease_send_id names an id with no lease ref")
        self.put("triage", released_text("triage"))
        self.assertIsNone(own_session.lease_send_id(self.repo, "triage"), "lease_send_id names an id for a released lease")
        self.put("triage", lease_text("triage", LOCAL_HOLDER, "triage", local="local_foo"))
        self.assertIsNone(own_session.lease_send_id(self.repo, "triage"), "lease_send_id names the bare holder uuid as an id")


class LeaseFetchTests(LeaseOriginMixin, SessionStartAgentWorktreeNoticeTests):
    """The start hook fetches the hat lease refs from origin (hooks/session_start.sh, bounded_fetch): one ls-remote lists the
    lease refs, and the fetch names the lease refs that listing holds into refs/remotes/origin/lease/<hat>. A hat the listing
    does not hold loses its tracking ref. A failed ls-remote keeps the lease refs the checkout has."""

    def setUp(self):
        super().setUp()
        self.make_origin()

    def tracking_ref(self, hat):
        """The sha of the checkout's tracking ref for `hat`'s lease, or None when it has none."""
        answer = subprocess.run([VCS, "-C", self.primary, "rev-parse", "-q", "--verify", "refs/remotes/origin/lease/" + hat],
                                capture_output=True, text=True, timeout=60)
        return answer.stdout.strip() or None

    def test_the_start_fetches_the_lease_ref_of_each_hat_the_listing_holds(self):
        self.put_leases({"coordinator": DEFAULT_LEASES["coordinator"], "triage": DEFAULT_LEASES["triage"]})
        self.run_hook()
        self.assertEqual(self.last_stderr, "", "the hook printed on stderr: %r" % self.last_stderr)
        for hat in ("coordinator", "triage"):
            with self.subTest(hat=hat):
                self.assertIsNotNone(self.tracking_ref(hat), "the start hook did not fetch refs/remotes/origin/lease/%s" % hat)
        self.assertIsNone(self.tracking_ref("consultant"), "control: a hat with no lease ref on origin has a tracking ref")

    def test_a_hat_the_listing_does_not_hold_loses_its_tracking_ref(self):
        self.put_leases({"triage": DEFAULT_LEASES["triage"]})
        stale = vcs(self.primary, "rev-parse", "HEAD").stdout.strip()
        vcs(self.primary, "update-ref", "refs/remotes/origin/lease/consultant", stale)  # a hat's tracking ref the listing no longer holds
        # A compile cell's tracking ref is no hat's, so the same listing that drops the consultant's keeps it (hooks/session_start.sh).
        vcs(self.primary, "update-ref", "refs/remotes/origin/lease/compile-x", stale)  # a compile lease origin does not hold
        self.run_hook()
        self.assertIsNotNone(self.tracking_ref("triage"), "scope: the triage lease ref is not fetched, so the deletion is unproven")
        self.assertIsNone(self.tracking_ref("consultant"), "the consultant tracking ref survives a listing that does not hold it")
        self.assertIsNotNone(self.tracking_ref("compile-x"),
                             "a compile lease's tracking ref must stay when a listing does not hold it: it is no hat's, "
                             "so the stale-ref loop must not delete it")

    def test_a_failed_ls_remote_keeps_the_lease_refs_the_checkout_has(self):
        self.put_lease("triage", DEFAULT_LEASES["triage"])
        vcs(self.primary, "fetch", "-q", "origin", "refs/heads/lease/triage:refs/remotes/origin/lease/triage")  # an earlier fetch
        vcs(self.primary, "remote", "set-url", "origin", os.path.join(self.root, "no-such-origin.git"))  # ls-remote now fails
        lines = self.run_hook()
        self.assertIsNotNone(self.tracking_ref("triage"), "scope: the earlier fetch did not place the triage lease ref")
        self.assertTrue([line for line in lines if ROSTER_TRIAGE_ID in line],
                        "a failed ls-remote drops the triage row that the checkout's kept lease ref holds: %r" % lines)

    def test_the_hook_lists_the_lease_ref_of_every_hat_in_lease_HATS(self):
        with open(HOOK, encoding="utf-8") as handle:
            lines = handle.read().splitlines()
        # The hat names live once, in the fetch_hats global that bounded_fetch reads for its ls-remote and its stale-ref case.
        hat_line = re.compile(r'^fetch_hats="([a-z -]+)"$')
        hat_lines = [line for line in lines if hat_line.match(line)]
        self.assertEqual(len(hat_lines), 1, "scope: want one fetch_hats=\"...\" line that names the hats, got %r" % hat_lines)
        names = hat_line.match(hat_lines[0]).group(1).split()
        self.assertEqual(sorted(names), sorted(lease.HATS),
                         "the hook's fetch_hats names the hats %r, not lease.HATS %r" % (sorted(names), sorted(lease.HATS)))
        starts = [i for i, line in enumerate(lines) if line == "bounded_fetch() {"]
        self.assertEqual(len(starts), 1, "scope: want one bounded_fetch() definition, got %d" % len(starts))
        ends = [i for i in range(starts[0] + 1, len(lines)) if lines[i] == "}"]
        self.assertTrue(ends, "scope: bounded_fetch has no closing line")
        # A comment line may name the hats; only code lines count.
        body = [line for line in lines[starts[0]:ends[0]] if not line.lstrip().startswith("#")]
        literal = [(hat, line) for hat in lease.HATS for line in body
                   if re.search(r"(?<![A-Za-z-])%s(?![A-Za-z-])" % re.escape(hat), line)]
        self.assertEqual(literal, [], "bounded_fetch names a hat as a literal, not through $fetch_hats (hat, line): %r" % literal)
        uses = sum(line.count("$fetch_hats") for line in body)
        self.assertGreaterEqual(uses, 2, "bounded_fetch reads $fetch_hats %d times, want at least two: "
                                         "the ls-remote refs and the stale-ref case" % uses)


class SessionStartLivePinNoticeTests(SessionStartAgentWorktreeNoticeTests):
    """A cwd inside a claude-settings live pin prints one line that names the pin, the words "live pin", and the
    clone to cd to. The pin is the linked worktree <clone>-live-<12 hex>, or the <clone>-live link to it. A pin
    counts only when the clone beside it holds merge/install_from_main.sh, the install script that makes the pin
    (the scope guard_frozen.py uses). Folders that only look like one print no such line."""

    # The 51-worktree case builds 51 worktrees; this class does not repeat it.
    test_no_notice_at_fifty_and_one_notice_at_fifty_one = None

    def setUp(self):
        super().setUp()
        # The clone holds the install script before the pin is made, so the pin carries it too.
        os.makedirs(os.path.join(self.primary, "merge"))
        with open(os.path.join(self.primary, "merge", "install_from_main.sh"), "w", encoding="utf-8") as handle:
            handle.write("# stub: the install script that makes the live pin\n")
        vcs(self.primary, "add", "-A")
        vcs(self.primary, "commit", "-q", "-m", "install script")
        # The pin's name is <clone>-live-<12 hex>, the short sha install_from_main.sh makes it with.
        short = vcs(self.primary, "rev-parse", "--short=12", "HEAD").stdout.strip()
        self.pin = self.primary + "-live-" + short
        self.link = self.primary + "-live"
        vcs(self.primary, "worktree", "add", "-q", "--detach", self.pin, "HEAD")

    @staticmethod
    def phys(path):
        return os.path.realpath(path).replace("\\", "/")

    @staticmethod
    def names(line, path):
        """True when the line holds PATH as a whole path, not as the front of a longer one such as <clone>-live."""
        return re.search(re.escape(path) + r"(?![\w-]|\.\w)", line) is not None

    def make_link(self):
        return self.link_to(self.pin, self.link)

    @staticmethod
    def live_pin_lines(lines):
        return [line for line in lines if "live pin" in line]

    def assert_one_live_pin_line(self, lines, pin_paths):
        found = self.live_pin_lines(lines)
        self.assertEqual(len(found), 1, "want one live pin line, got %r" % lines)
        line = found[0].replace("\\", "/")
        self.assertTrue(any(self.names(line, path) for path in pin_paths),
                        "the line does not name the pin: %r" % found[0])
        self.assertTrue(self.names(line, self.phys(self.primary)),
                        "the line does not name the clone to cd to: %r" % found[0])

    def assert_no_live_pin_line(self, session_cwd=None):
        lines = self.run_hook(session_cwd=session_cwd)
        # Control: the hook really ran. Without its checkout line, "no line" would pass vacuously.
        self.assertTrue(any(line.startswith("checkout ") for line in lines),
                        "the hook printed no checkout line: %r" % lines)
        self.assertEqual(self.live_pin_lines(lines), [],
                         "a live pin line printed for a folder that is not a live pin: %r" % lines)

    def test_a_cwd_in_the_pin_by_its_hex_path_prints_one_live_pin_line(self):
        lines = self.run_hook(session_cwd=self.pin)
        self.assert_one_live_pin_line(lines, [self.phys(self.pin)])

    def test_a_cwd_in_the_pin_through_the_live_link_prints_one_live_pin_line(self):
        link = self.make_link()
        lines = self.run_hook(session_cwd=link)
        # The hook reads the resolved path (git's toplevel), so the pin's own path is the expected one;
        # the link's text is accepted too, since it names the same pin.
        link_text = self.phys(os.path.dirname(link)) + "/" + os.path.basename(link)
        self.assert_one_live_pin_line(lines, [self.phys(self.pin), link_text])

    def test_a_subfolder_of_the_pin_prints_the_same_line(self):
        sub = os.path.join(self.pin, "nested")
        os.makedirs(sub)
        lines = self.run_hook(session_cwd=sub)
        self.assert_one_live_pin_line(lines, [self.phys(self.pin)])

    def test_the_clone_prints_no_live_pin_line(self):
        self.assert_no_live_pin_line()

    def test_an_agent_worktree_of_the_clone_prints_no_live_pin_line(self):
        agent = os.path.join(self.primary, ".claude", "worktrees", "agent-x")
        vcs(self.primary, "worktree", "add", "-q", "--detach", agent, "HEAD")
        self.assert_no_live_pin_line(session_cwd=agent)

    def test_a_standalone_repo_named_like_a_pin_prints_no_live_pin_line(self):
        # Not a worktree of the clone: a name-only check would fire on it.
        plain = os.path.join(self.root, "plain-live")
        os.makedirs(plain)
        vcs(plain, "init", "-q", "-b", "main", ".")
        with open(os.path.join(plain, "f.txt"), "w", encoding="utf-8") as handle:
            handle.write("plain\n")
        vcs(plain, "add", "-A")
        vcs(plain, "commit", "-q", "-m", "plain")
        self.assert_no_live_pin_line(session_cwd=plain)

    def test_a_linked_worktree_named_livex_prints_no_live_pin_line(self):
        livex = self.primary + "-livex"
        vcs(self.primary, "worktree", "add", "-q", "--detach", livex, "HEAD")
        self.assert_no_live_pin_line(session_cwd=livex)

    def pin_beside_a_clone_without_the_script(self):
        """A clone that holds no merge/install_from_main.sh, and a pin made beside it the way install.sh makes one."""
        unscripted = os.path.join(self.root, "unscripted")
        os.makedirs(unscripted)
        vcs(unscripted, "init", "-q", "-b", "main", ".")
        with open(os.path.join(unscripted, "f.txt"), "w", encoding="utf-8") as handle:
            handle.write("unscripted\n")
        vcs(unscripted, "add", "-A")
        vcs(unscripted, "commit", "-q", "-m", "unscripted")
        short = vcs(unscripted, "rev-parse", "--short=12", "HEAD").stdout.strip()
        pin = unscripted + "-live-" + short
        vcs(unscripted, "worktree", "add", "-q", "--detach", pin, "HEAD")
        self.assertFalse(os.path.exists(os.path.join(unscripted, "merge", "install_from_main.sh")),
                         "the fixture clone holds the install script, so the control tests nothing")
        return unscripted, pin

    def test_a_pin_beside_a_clone_without_the_install_script_prints_no_live_pin_line(self):
        unscripted, pin = self.pin_beside_a_clone_without_the_script()
        self.assert_no_live_pin_line(session_cwd=pin)

    def test_a_link_to_a_pin_beside_a_clone_without_the_install_script_prints_no_live_pin_line(self):
        unscripted, pin = self.pin_beside_a_clone_without_the_script()
        link = self.link_to(pin, unscripted + "-live")
        self.assert_no_live_pin_line(session_cwd=link)


# The waiting page behind main (rule page-stale). A repo whose extras name a waiting page prints one line when a stamp
# exists and none equals main's page.html blob sha. The stamps are the record file on origin/roadmap and the local stamp
# <git common dir>/waiting-page-built, which alone counts while the record file is missing or unreadable. A stamp equal
# to main's blob prints nothing. No stamp at all prints the freshness-unknown line, which names the page's url.
# Main is origin/main of the claude-settings clone that the config's CLAUDE.md names, the
# checkout the guard's stale_pages reads, not the session's own repo. The page text here is a stand-in: the
# hook compares blob shas and never reads the text.
WAITING_URL = "https://claude.ai/artifact/sspage"
WAITING_PAGE_REL = "skills/waiting-page/page.html"
WAITING_STAMP = "waiting-page-built"
MAIN_PAGE = "<!doctype html>\n<title>Queue</title>\n"
OLDER_PAGE = "<!doctype html>\n<title>Queue, older</title>\n"


def freshness_unknown_line(url):
    """The line session start prints for a page with neither stamp, from the one constant in the skill's script."""
    path = os.path.join(HERE, "..", "skills", "waiting-page", "stale_pages.py")
    folder = os.path.dirname(path)
    if folder not in sys.path:
        sys.path.insert(0, folder)  # the script imports splice from its own folder
    spec = importlib.util.spec_from_file_location("stale_pages_for_session_start", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.FRESHNESS_UNKNOWN_LINE % url


class SessionStartWaitingPageTests(SessionStartAgentWorktreeNoticeTests):
    """The session-start line for a waiting page built from a page other than main's (rule page-stale)."""

    # The 51-worktree case builds 51 worktrees; this class does not repeat it.
    test_no_notice_at_fifty_and_one_notice_at_fifty_one = None

    def setUp(self):
        super().setUp()
        # The claude-settings clone stands in: a checkout whose origin/main holds the skill's page.
        self.pointer = os.path.join(self.root, "claude-settings")
        self.put(os.path.join(self.pointer, WAITING_PAGE_REL), MAIN_PAGE)
        vcs(self.pointer, "init", "-q", "-b", "main", ".")
        vcs(self.pointer, "add", "-A")
        vcs(self.pointer, "commit", "-q", "-m", "main")
        vcs(self.pointer, "update-ref", "refs/remotes/origin/main", "HEAD")
        self.main_sha = vcs(self.pointer, "rev-parse", "origin/main:" + WAITING_PAGE_REL).stdout.strip()
        older = os.path.join(self.root, "older.html")
        self.put(older, OLDER_PAGE)
        self.older_sha = vcs(self.pointer, "hash-object", older).stdout.strip()
        self.put(os.path.join(self.config, "CLAUDE.md"), "@%s/CLAUDE.md\n" % self.pointer.replace("\\", "/"))
        self.waiting_extras(self.primary)

    def waiting_extras(self, checkout):
        """The checkout's extras file names the waiting page, as lint/layout.py reads it."""
        self.put(os.path.join(checkout, ".claude", "layout-extras.json"),
                 json.dumps({"kinds": {}, "waiting-page": WAITING_URL}))

    def stamp(self, sha):
        """Write the stamp into the common git dir of the primary checkout, where an allowed publish puts it."""
        self.put(os.path.join(self.primary, ".git", WAITING_STAMP), sha + "\n")

    def waiting_lines(self, lines):
        return [line for line in lines if re.search("waiting page", line, re.IGNORECASE)]

    def run_checked(self, session_cwd=None):
        """The hook's lines. A control first: the hook ran and printed its checkout line, so an empty
        waiting-page answer is not an empty run."""
        lines = self.run_hook(session_cwd=session_cwd)
        self.assertTrue(any(line.startswith("checkout ") for line in lines),
                        "the hook printed no checkout line: %r" % lines)
        return lines

    def test_a_stamp_that_is_not_main_blob_prints_one_behind_line(self):
        self.stamp(self.older_sha)
        hits = self.waiting_lines(self.run_checked())
        self.assertEqual(len(hits), 1, "expected one waiting page line, got %r" % hits)
        self.assertIn("behind", hits[0], "the waiting page line does not say behind: %r" % hits[0])

    def test_a_stamp_equal_to_main_blob_prints_no_line(self):
        self.stamp(self.main_sha)
        self.assertEqual(self.waiting_lines(self.run_checked()), [])

    def test_no_page_built_record_prints_freshness_unknown_line_with_the_url(self):
        hits = self.waiting_lines(self.run_checked())
        self.assertEqual(len(hits), 1, "expected one waiting page line, got %r" % hits)
        self.assertEqual(hits[0], freshness_unknown_line(WAITING_URL),
                         "the waiting page line is not the freshness-unknown line: %r" % hits[0])

    def test_no_page_built_record_and_no_page_url_prints_no_page_line(self):
        os.remove(os.path.join(self.primary, ".claude", "layout-extras.json"))
        self.assertEqual(self.waiting_lines(self.run_checked()), [])

    def test_main_unreadable_prints_no_line_even_with_a_stale_stamp(self):
        self.stamp(self.older_sha)
        vcs(self.pointer, "update-ref", "-d", "refs/remotes/origin/main")
        self.assertEqual(self.waiting_lines(self.run_checked()), [])

    def test_a_repo_whose_extras_name_no_waiting_page_prints_no_line(self):
        self.stamp(self.older_sha)
        os.remove(os.path.join(self.primary, ".claude", "layout-extras.json"))
        self.assertEqual(self.waiting_lines(self.run_checked()), [])

    def test_a_linked_worktree_reads_the_stamp_of_the_common_dir(self):
        linked = os.path.join(self.root, "linked")
        vcs(self.primary, "worktree", "add", "-q", "--detach", linked, "HEAD")
        self.waiting_extras(linked)
        self.stamp(self.older_sha)
        hits = self.waiting_lines(self.run_checked(session_cwd=linked))
        self.assertEqual(len(hits), 1, "expected one waiting page line from the linked worktree, got %r" % hits)
        self.assertIn("behind", hits[0], "the waiting page line does not say behind: %r" % hits[0])


# The standing-grant check (rule grants-read-from-main). The hook compares the committed blobs of CLAUDE.md and
# .claude/CLAUDE.md at HEAD with origin/main's, and prints the lines these tests pin. The texts are stand-ins: the
# hook compares blob shas and never reads the words.
GRANT_FILES = ("CLAUDE.md", ".claude/CLAUDE.md")
GRANT_STALE = "# stale grants: the acts an old checkout held\n"
GRANT_FRESH = "# fresh grants: the acts origin/main holds\n"
GRANT_STALE_DOT = "# stale copy under .claude\n"
GRANT_FRESH_DOT = "# fresh copy under .claude\n"
GRANT_TRUNK = "# trunk grants: the acts origin/trunk holds\n"
GRANT_WORD = re.compile(r"standing grant")
GRANT_UNKNOWN = re.compile(r"^checkout .+: standing grant check unknown, neither origin/main nor origin/HEAD "
                           r"could be read$")
GIT_STARTS_LOG = "git-starts.log"
GIT_TRACE_LOG = "git-trace.log"
STUB_LOG = "stub-calls.log"  # each git call a PATH stub received, written by the stub before it acts


def log_lines(path):
    """The non-blank lines of a log a stub or a shim wrote, or [] when no log exists because nothing ran."""
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as handle:
        return [entry.strip() for entry in handle if entry.strip()]


def trace_starts(path):
    """Each git start in git's own trace (GIT_TRACE) at `path`, as its argv after `git`; the -C and -c options are gone
    from it. [] when no trace exists."""
    return [line.split("built-in: git ", 1)[1] for line in log_lines(path) if "built-in: git " in line]


def grant_text(tag, count):
    """A grant file of `count` lines: the full-size state."""
    return "".join("%s grant line %d\n" % (tag, number) for number in range(count))


def differ_line(rel, ref):
    """The one line a grant file prints when it differs from `ref`. Group 1 is the ref's short sha."""
    return re.compile(r"^checkout .+: %s differs from %s at ([0-9a-f]{7,40}); read the standing grants with git show "
                      r"%s:%s$" % (re.escape(rel), re.escape(ref), re.escape(ref), re.escape(rel)))


# The ruled store's reads (lint/ruled_store.py) start `git -C <repo> ls-tree ... roadmap/rulings` and `git -C <repo>
# cat-file --batch`. The grant check's starts never carry -C, so a -C ls-tree or cat-file is the store's, not the check's.
STORE_READ = re.compile(r"^-C .* (ls-tree|cat-file)\b")
# The roster's hat-lease read (own_session.lease_roster_rows) is one for-each-ref of refs/remotes/origin/lease/<hat>. It names
# origin, but it reads the roster, not the grant, so it is no grant-check start (decision lease).
LEASE_READ = re.compile(r"\bfor-each-ref\b.* refs/remotes/origin/lease/")


def names_the_grant_check(argv):
    """True when a git start is one the grant check makes: it names a grant file, an origin ref, or a stdin read.
    The hook's own default-branch read (symbolic-ref, which names origin/HEAD) runs before the check, so it is not
    counted. Neither is a ruled-store read (STORE_READ) or a hat-lease read (LEASE_READ)."""
    if argv.split()[0] == "symbolic-ref" or STORE_READ.match(argv) or LEASE_READ.search(argv):
        return False
    return any(part in argv for part in ("CLAUDE.md", "origin", "--batch", "--stdin"))


class GrantFilterTests(unittest.TestCase):
    """names_the_grant_check counts the grant check's git starts only. The ruled store's reads (lint/ruled_store.py, run
    as git -C <repo>) and the roster's hat-lease reads are not the grant check's, so they are not counted."""

    def test_a_ruled_store_or_lease_read_is_not_a_grant_check_start(self):
        for start in ("-C /tmp/repo ls-tree -z --name-only origin/roadmap roadmap/rulings/",
                      "-C /tmp/repo cat-file --batch",
                      "-C /tmp/repo for-each-ref --format=%(refname)%00%(objectname)%00%(contents)%00 "
                      "refs/remotes/origin/lease/coordinator refs/remotes/origin/lease/triage"):
            with self.subTest(start=start):
                self.assertFalse(names_the_grant_check(start),
                                 "a ruled-store or lease read is counted as a grant-check start: %r" % start)

    def test_a_grant_read_is_still_a_grant_check_start(self):
        for start in ("show origin/main:CLAUDE.md",
                      "rev-list --left-right --count refs/heads/main...refs/remotes/origin/main"):
            with self.subTest(start=start):
                self.assertTrue(names_the_grant_check(start),
                                "a grant-check read is not counted: %r" % start)


class GitFixtureMixin:
    """Fixture helpers for a checkout with a local origin: refs, grant files, the hook run, the git starts the run
    makes (read from a PATH shim's log), and the checkout's file snapshot. The grant and fetch classes share them."""

    # Fixture helpers. Every ref and commit lives in self.primary, the checkout the hook reads.

    def head_sha(self):
        return vcs(self.primary, "rev-parse", "HEAD").stdout.strip()

    def resolve(self, rev):
        """The sha `rev` names, or None when it does not resolve."""
        answer = subprocess.run([VCS, "-C", self.primary, "rev-parse", "-q", "--verify", rev],
                                capture_output=True, text=True, timeout=60)
        return answer.stdout.strip() if answer.returncode == 0 else None

    def blob(self, rev, rel):
        """The blob sha of `rel` at `rev`, or None when the path is absent there."""
        return self.resolve("%s:%s" % (rev, rel))

    def set_grants(self, claude_md, dot_claude_md):
        """Writes each grant file in the primary checkout and stages it past .gitignore. None removes the file."""
        for rel, text in zip(GRANT_FILES, (claude_md, dot_claude_md)):
            path = os.path.join(self.primary, *rel.split("/"))
            if text is None:
                if os.path.exists(path):
                    os.remove(path)
                vcs(self.primary, "rm", "-q", "--cached", "--ignore-unmatch", "--", rel)
            else:
                self.put(path, text)
                vcs(self.primary, "add", "-f", "--", rel)

    def commit(self, message):
        vcs(self.primary, "commit", "-q", "--allow-empty", "-m", message)

    def tip_with(self, claude_md, dot_claude_md):
        """The sha of a commit on top of HEAD that holds these grant files and a changed f.txt. It is made on a side
        branch, so HEAD and the checkout end where they began."""
        side = "grants-side-tip"
        vcs(self.primary, "checkout", "-q", "-b", side)
        try:
            self.put(os.path.join(self.primary, "f.txt"), "tip\n")
            vcs(self.primary, "add", "--", "f.txt")
            self.set_grants(claude_md, dot_claude_md)
            self.commit("grants at the tip")
            return self.head_sha()
        finally:
            vcs(self.primary, "checkout", "-q", "main")
            vcs(self.primary, "branch", "-q", "-D", side)

    def point_origin_main(self, sha):
        vcs(self.primary, "update-ref", "refs/remotes/origin/main", sha)

    def point_origin_head_at(self, sha):
        """origin/HEAD names origin/trunk, which sits at `sha`. origin/main is left as it was."""
        vcs(self.primary, "update-ref", "refs/remotes/origin/trunk", sha)
        vcs(self.primary, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/trunk")

    def make_origin(self):
        """A bare origin that holds the checkout's main, with the stale grant files committed."""
        self.origin_repo = os.path.join(self.root, "origin.git")
        vcs(self.root, "init", "-q", "--bare", "-b", "main", "origin.git")
        vcs(self.primary, "remote", "add", "origin", self.origin_repo)
        self.set_grants(GRANT_STALE, GRANT_STALE_DOT)
        self.commit("stale grants")
        vcs(self.primary, "push", "-q", "origin", "main")

    def advance_origin_main(self, commits=1, added=()):
        """Another clone pushes `commits` commits to origin's main; the first carries fresh grants. The primary checkout
        does not fetch them. `added` names more files the first commit adds, ignored ones too. Returns the new tip's sha."""
        other = os.path.join(self.root, "other")
        vcs(self.root, "clone", "-q", self.origin_repo, other)
        self.put(os.path.join(other, "CLAUDE.md"), GRANT_FRESH)
        self.put(os.path.join(other, ".claude", "CLAUDE.md"), GRANT_STALE_DOT)
        for rel in added:
            self.put(os.path.join(other, *rel.split("/")), "from origin\n")
        vcs(other, "add", "-f", "--", "CLAUDE.md", ".claude/CLAUDE.md", *added)
        vcs(other, "commit", "-q", "-m", "fresh grants at origin")
        for number in range(2, commits + 1):
            vcs(other, "commit", "-q", "--allow-empty", "-m", "origin commit %d" % number)
        vcs(other, "push", "-q", "origin", "HEAD:main")
        return vcs(other, "rev-parse", "HEAD").stdout.strip()

    def run_checked(self, session_cwd=None, path_dir=None, fetch_timeout="30", trace_file=None):
        """The hook's lines, after a control: the hook ran and printed its checkout line."""
        lines = self.run_hook(session_cwd=session_cwd, path_dir=path_dir, fetch_timeout=fetch_timeout,
                              trace_file=trace_file)
        self.assertTrue(any(line.startswith("checkout ") for line in lines),
                        "the hook printed no checkout line: %r" % lines)
        return lines

    @staticmethod
    def grant_lines_of(lines):
        return [line for line in lines if GRANT_WORD.search(line)]

    def assert_one_differ_line(self, lines, rel, ref, tip):
        """Exactly one grant line: the line for `rel` against `ref`, whose short sha is a prefix of `tip`."""
        grant = self.grant_lines_of(lines)
        self.assertEqual(len(grant), 1, "want one grant line for %s, got %r" % (rel, grant))
        found = differ_line(rel, ref).match(grant[0])
        self.assertIsNotNone(found, "the grant line is not the %s line against %s: %r" % (rel, ref, grant[0]))
        self.assertTrue(tip.startswith(found.group(1)),
                        "the line's sha %s is not a prefix of %s, the tip of %s: %r"
                        % (found.group(1), tip, ref, grant[0]))

    def make_git_shim(self):
        """A folder whose `git` appends its arguments to git-starts.log under the run root, then runs the real git."""
        real = shutil.which("git")
        folder = os.path.join(self.root, "shim")
        os.makedirs(folder)
        log = os.path.join(self.root, GIT_STARTS_LOG)
        script = os.path.join(folder, "git")
        with open(script, "w", encoding="utf-8") as handle:
            handle.write("#!/bin/sh\nprintf '%%s\\n' \"$*\" >> \"%s\"\nexec \"%s\" \"$@\"\n" % (log, real))
        os.chmod(script, 0o755)
        return folder

    def run_logged(self, session_cwd=None):
        """The hook's lines, and each git start it made, read back from the log of the shim on its PATH."""
        if getattr(self, "shim_folder", None) is None:
            self.shim_folder = self.make_git_shim()
        log = os.path.join(self.root, GIT_STARTS_LOG)
        if os.path.exists(log):
            os.remove(log)
        lines = self.run_checked(session_cwd=session_cwd, path_dir=self.shim_folder)
        return lines, log_lines(log)

    def run_traced(self, session_cwd=None, fetch_timeout="30"):
        """The hook's lines, and each git start the run made, read from git's own trace (GIT_TRACE). A PATH shim does not
        run on every platform; git writes its trace itself, the same way everywhere. Each start is git's argv without
        the leading `git`, so the fetch checks read it as they read a shim's log."""
        trace = os.path.join(self.root, GIT_TRACE_LOG)
        if os.path.exists(trace):
            os.remove(trace)
        lines = self.run_checked(session_cwd=session_cwd, fetch_timeout=fetch_timeout, trace_file=trace)
        return lines, trace_starts(trace)

    def make_git_stub(self, name, body):
        """A folder, named `name` under the run root, whose `git` logs its arguments to STUB_LOG in that folder, runs the
        shell `body` and then the real git with the same arguments. A body that exits ends the call with its status.
        Every git stub on PATH is built here. The file is written LF, with forward-slash paths, so sh reads it on Windows."""
        real = shutil.which("git").replace("\\", "/")
        folder = os.path.join(self.root, name)
        os.makedirs(folder)
        log = os.path.join(folder, STUB_LOG).replace("\\", "/")
        script = os.path.join(folder, "git")
        with open(script, "w", encoding="utf-8", newline="\n") as handle:
            handle.write('#!/bin/sh\nprintf "%%s\\n" "$*" >> "%s"\n%s\nexec "%s" "$@"\n' % (log, body, real))
        os.chmod(script, 0o755)
        return folder

    def stub_starts(self, folder):
        """Each git call the stub in `folder` received, as its argv without the leading git. Empty when it never ran."""
        return log_lines(os.path.join(folder, STUB_LOG))

    def assert_stub_reached(self, folder, command, must_name=""):
        """Scope before subject: the stub in `folder` ran for git `command`, with `must_name` in its argv when given. The
        assertions after this one test the stub's effect, so a bypassed stub fails here, as this one cause, never as a
        wrong count. How sh resolves git is read only when the check fails."""
        starts = self.stub_starts(folder)
        if any(start.split()[0] == command and must_name in start for start in starts):
            return
        _argv, env, _payload, where = self.hook_launch(path_dir=folder)
        # The same launch as the hook's, so a stub that is still bypassed shows here.
        answer = subprocess.run(sh_argv(folder, "-c", 'command -v git; printf "%s\\n" "$PATH"'), capture_output=True,
                                text=True, env=env, cwd=where, timeout=60)
        wanted = " ".join(part for part in (command, must_name) if part)
        self.fail("the git stub was not reached: no logged call matches git %s (logged: %r); sh with this PATH "
                  "resolves git to: %r" % (wanted, starts, (answer.stdout + answer.stderr).strip()))

    def make_fetch_killed_shim(self):
        """A folder whose `git` exits 143 for `fetch`, the status of a git that SIGTERM ended, and runs the real git for
        every other call. The refresh fails as a killed refresh does, with no timer involved."""
        return self.make_git_stub("fetch-killed-shim", 'if [ "$1" = fetch ]; then exit 143; fi')

    def run_to_slow_step(self, path_dir=None, stop=None, tmpdir=None):
        """The hook's stdout lines kept when its slow step is cut off, and whether the step was reached.

        The slow step is the caution call. The hook makes it after the grant block and before the wp and rs steps. The hook's
        exit status is kept in self.last_returncode.
        A shim stands in for python3: at that call it writes one line down a pipe the hook inherits, then execs sleep, so no fork is left for a group TERM to miss. This
        reads the line, then signals the hook's own process group with `stop`. The output printed before the step is kept and the
        rest is dropped, as a killed hook loses its later output. No clock decides the cut: it lands at the step. EOF
        before the line means the hook ended without reaching the step, so reached is False. `tmpdir` is the hook's TMPDIR,
        or None for the runner's own. The call returns once the hook has exited.
        """
        stop = signal.SIGKILL if stop is None else stop  # resolved here: Windows has no SIGKILL at class definition
        self.point_at()
        folder = os.path.join(self.root, "slow-step")
        os.makedirs(folder)
        marker_read, marker_write = os.pipe()
        shim = os.path.join(folder, "python3")
        with open(shim, "w", encoding="utf-8") as handle:
            handle.write("\n".join([
                "#!/bin/sh",
                'case "$*" in',
                "  */lint/layout.py\\ caution*)",
                "    printf 'reached\\n' >&%d" % marker_write,
                "    exec sleep 600",
                "    ;;",
                '  *) exec "%s" "$@" ;;' % sys.executable,
                "esac",
            ]) + "\n")
        os.chmod(shim, 0o755)
        search = folder if path_dir is None else os.pathsep.join([folder, path_dir])
        argv, env, payload, where = self.hook_launch(path_dir=search)
        if tmpdir is not None:
            env["TMPDIR"] = tmpdir
        proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                env=env, cwd=where, start_new_session=True, pass_fds=(marker_write,), text=True)
        os.close(marker_write)
        marker = os.fdopen(marker_read, encoding="utf-8")
        reached = False
        try:
            proc.stdin.write(payload)
            proc.stdin.close()
            # Python 3.11 and 3.12 flush stdin inside communicate() without guarding a closed file, so the drain
            # below must not see it. None skips that flush; the drain reads only stdout and stderr.
            proc.stdin = None
            if select.select([marker], [], [], HOOK_WAIT)[0]:
                reached = marker.readline() == "reached\n"
        finally:
            marker.close()
            try:
                os.killpg(proc.pid, stop)
            except (ProcessLookupError, PermissionError):
                pass
        try:
            out, err = proc.communicate(timeout=HOOK_WAIT)
        except subprocess.TimeoutExpired:
            self.kill_group(proc)
            proc.communicate()
            self.fail("the hook did not end within %d s of its stop: a process it started still holds its output" % HOOK_WAIT)
        self.kill_group(proc)  # reaps any process the hook left in its group
        self.last_stderr = err
        self.last_returncode = proc.returncode
        return out.splitlines(), reached

    def assert_grant_check_is_cheap(self):
        """The grant check starts at most two git processes that name a grant or origin, and no git fetch runs.
        The notice is asserted first, so the count is taken on a run that made the check."""
        lines, starts = self.run_logged()
        self.assertTrue(self.grant_lines_of(lines), "no grant line, so the check did not run: %r" % lines)
        named = [start for start in starts if names_the_grant_check(start)]
        self.assertLessEqual(len(named), 2, "the grant check starts %d git processes, want at most 2; all git starts: %r"
                             % (len(named), starts))
        fetches = [start for start in starts if start.split()[0] == "fetch"]
        self.assertEqual(fetches, [], "the hook starts git fetch: %r" % fetches)

    def snapshot(self):
        """Each file under the primary checkout, .git included, as (size, mtime_ns, sha-256), keyed by its path.
        .git/index is left out: git status rewrites its stat cache on its own while an entry is racy (written in the
        same second as the file), which is git's bookkeeping, not a write the grant check makes."""
        found = {}
        for dirpath, _dirs, names in os.walk(self.primary):
            for name in names:
                path = os.path.join(dirpath, name)
                rel = os.path.relpath(path, self.primary)
                if rel == os.path.join(".git", "index"):
                    continue
                with open(path, "rb") as handle:
                    body = handle.read()
                info = os.stat(path)
                found[rel] = (info.st_size, info.st_mtime_ns, hashlib.sha256(body).hexdigest())
        return found


class SessionStartGrantsFromMainTests(GitFixtureMixin, SessionStartAgentWorktreeNoticeTests):
    """Rule grants-read-from-main. A session that cites a standing grant reads it from origin/main. The hook prints one
    line per grant file whose HEAD blob differs from origin/main's, or that sits on one side only. origin/HEAD's target
    stands in when origin/main is absent. One unknown line prints when neither ref can be read. Otherwise silent.
    Incident: a coordinator read the grants from a stale checkout."""

    # The 51-worktree case builds 51 worktrees; this class does not repeat it.
    test_no_notice_at_fifty_and_one_notice_at_fifty_one = None

    def setUp(self):
        super().setUp()
        # HEAD starts on the stale grants, as the incident's checkout did. No origin ref exists until a test makes one.
        self.set_grants(GRANT_STALE, GRANT_STALE_DOT)
        self.commit("stale grants")
        self.shim_folder = None

    # Blob comparison. A grant file that differs, or sits on one side only, prints its line.

    def test_equal_blobs_on_a_newer_commit_print_no_grant_line(self):
        # Control: origin/main is a newer commit whose grant blobs equal HEAD's, so only a blob compare stays silent.
        origin = self.tip_with(GRANT_STALE, GRANT_STALE_DOT)
        self.point_origin_main(origin)
        self.assertNotEqual(self.head_sha(), origin, "scope: origin/main is HEAD itself")
        for rel in GRANT_FILES:
            self.assertIsNotNone(self.blob("HEAD", rel), "scope: HEAD has no %s" % rel)
            self.assertEqual(self.blob("HEAD", rel), self.blob("origin/main", rel), "scope: %s differs" % rel)
        self.assertEqual(self.grant_lines_of(self.run_checked()), [], "a grant line printed for equal blobs")

    def test_a_stale_root_claude_md_prints_one_line_naming_it(self):
        self.point_origin_main(self.tip_with(GRANT_FRESH, GRANT_STALE_DOT))
        self.assertNotEqual(self.blob("HEAD", "CLAUDE.md"), self.blob("origin/main", "CLAUDE.md"),
                            "scope: the root CLAUDE.md does not differ")
        self.assertEqual(self.blob("HEAD", ".claude/CLAUDE.md"), self.blob("origin/main", ".claude/CLAUDE.md"),
                         "scope: the .claude copy differs")
        self.assert_one_differ_line(self.run_checked(), "CLAUDE.md", "origin/main", self.resolve("origin/main"))

    def test_a_stale_dot_claude_md_prints_one_line_naming_it(self):
        self.point_origin_main(self.tip_with(GRANT_STALE, GRANT_FRESH_DOT))
        self.assertNotEqual(self.blob("HEAD", ".claude/CLAUDE.md"), self.blob("origin/main", ".claude/CLAUDE.md"),
                            "scope: the .claude copy does not differ")
        self.assertEqual(self.blob("HEAD", "CLAUDE.md"), self.blob("origin/main", "CLAUDE.md"),
                         "scope: the root CLAUDE.md differs")
        self.assert_one_differ_line(self.run_checked(), ".claude/CLAUDE.md", "origin/main", self.resolve("origin/main"))

    def test_both_files_differing_at_full_size_print_one_line_each(self):
        big = grant_text("stale", 2000)
        self.set_grants(big, big)
        self.commit("full-size grants")
        fresh = grant_text("fresh", 2000)
        self.point_origin_main(self.tip_with(fresh, fresh))
        for rel in GRANT_FILES:
            self.assertNotEqual(self.blob("HEAD", rel), self.blob("origin/main", rel), "scope: %s does not differ" % rel)
        grant = self.grant_lines_of(self.run_checked())
        self.assertEqual(len(grant), 2, "want one grant line per file, got %r" % grant)
        for rel in GRANT_FILES:
            matched = [line for line in grant if differ_line(rel, "origin/main").match(line)]
            self.assertEqual(len(matched), 1, "want one line for %s, got %r" % (rel, grant))

    def test_a_root_claude_md_missing_on_origin_main_prints_its_line(self):
        self.point_origin_main(self.tip_with(None, GRANT_STALE_DOT))
        self.assertIsNotNone(self.blob("HEAD", "CLAUDE.md"), "scope: HEAD has no CLAUDE.md")
        self.assertIsNone(self.blob("origin/main", "CLAUDE.md"), "scope: origin/main still has CLAUDE.md")
        self.assert_one_differ_line(self.run_checked(), "CLAUDE.md", "origin/main", self.resolve("origin/main"))

    def test_a_root_claude_md_missing_at_head_prints_its_line(self):
        self.set_grants(None, GRANT_STALE_DOT)
        self.commit("no root grants")
        self.point_origin_main(self.tip_with(GRANT_FRESH, GRANT_STALE_DOT))
        self.assertIsNone(self.blob("HEAD", "CLAUDE.md"), "scope: HEAD still has CLAUDE.md")
        self.assertIsNotNone(self.blob("origin/main", "CLAUDE.md"), "scope: origin/main has no CLAUDE.md")
        self.assert_one_differ_line(self.run_checked(), "CLAUDE.md", "origin/main", self.resolve("origin/main"))

    def test_neither_file_on_either_side_prints_no_grant_line(self):
        self.set_grants(None, None)
        self.commit("no grants")
        self.point_origin_main(self.tip_with(None, None))
        self.assertIsNotNone(self.resolve("origin/main"), "scope: origin/main does not resolve")
        for rel in GRANT_FILES:
            self.assertIsNone(self.blob("HEAD", rel), "scope: HEAD has %s" % rel)
            self.assertIsNone(self.blob("origin/main", rel), "scope: origin/main has %s" % rel)
        self.assertEqual(self.grant_lines_of(self.run_checked()), [], "a grant line printed with neither file present")

    def test_uncommitted_grant_edits_print_no_grant_line(self):
        self.point_origin_main(self.head_sha())
        self.put(os.path.join(self.primary, "CLAUDE.md"), GRANT_FRESH)
        with open(os.path.join(self.primary, "CLAUDE.md"), encoding="utf-8") as handle:
            self.assertEqual(handle.read(), GRANT_FRESH, "scope: the working copy was not edited")
        self.assertEqual(self.blob("HEAD", "CLAUDE.md"), self.blob("origin/main", "CLAUDE.md"),
                         "scope: the committed CLAUDE.md differs")
        self.assertEqual(self.grant_lines_of(self.run_checked()), [], "a grant line printed for an uncommitted edit")

    # Refs. The ref the check reads, origin/main or origin/HEAD's target, and what it says when neither reads.

    def test_no_origin_main_and_no_origin_head_prints_one_unknown_line(self):
        # A grant file at HEAD is something to cite, and no ref is there to read it against: the one unknown case.
        self.assertIsNone(self.resolve("origin/main"), "scope: origin/main resolves")
        self.assertIsNone(self.resolve("origin/HEAD"), "scope: origin/HEAD resolves")
        self.assertTrue(any(self.blob("HEAD", rel) for rel in GRANT_FILES), "scope: HEAD holds no grant file")
        grant = self.grant_lines_of(self.run_checked())
        self.assertEqual(len(grant), 1, "want one unknown line, got %r" % grant)
        self.assertRegex(grant[0], GRANT_UNKNOWN, "the line is not the unknown line: %r" % grant[0])

    def test_no_grant_file_at_head_and_no_origin_ref_prints_no_grant_line(self):
        # Control: nothing to cite and no ref to read it against, so the check stays silent rather than unknown.
        self.set_grants(None, None)
        self.commit("no grants")
        self.assertIsNone(self.resolve("origin/main"), "scope: origin/main resolves")
        self.assertIsNone(self.resolve("origin/HEAD"), "scope: origin/HEAD resolves")
        for rel in GRANT_FILES:
            self.assertIsNone(self.blob("HEAD", rel), "scope: HEAD has %s" % rel)
        self.assertEqual(self.grant_lines_of(self.run_checked()), [],
                         "an unknown line printed with no grant file at HEAD")

    def test_origin_head_target_is_read_when_origin_main_is_absent(self):
        trunk = self.tip_with(GRANT_FRESH, GRANT_STALE_DOT)
        self.point_origin_head_at(trunk)
        self.assertIsNone(self.resolve("origin/main"), "scope: origin/main resolves")
        self.assertEqual(self.resolve("origin/HEAD"), trunk, "scope: origin/HEAD is not the trunk tip")
        self.assertNotEqual(self.blob("HEAD", "CLAUDE.md"), self.blob("origin/HEAD", "CLAUDE.md"),
                            "scope: CLAUDE.md does not differ from the trunk tip")
        self.assert_one_differ_line(self.run_checked(), "CLAUDE.md", "origin/trunk", trunk)

    def test_origin_main_is_read_before_origin_head(self):
        main = self.tip_with(GRANT_FRESH, GRANT_STALE_DOT)
        self.point_origin_main(main)
        self.point_origin_head_at(self.head_sha())
        self.assertEqual(self.blob("HEAD", "CLAUDE.md"), self.blob("origin/HEAD", "CLAUDE.md"),
                         "scope: origin/HEAD's CLAUDE.md differs from HEAD")
        self.assertNotEqual(self.blob("HEAD", "CLAUDE.md"), self.blob("origin/main", "CLAUDE.md"),
                            "scope: origin/main's CLAUDE.md does not differ")
        self.assert_one_differ_line(self.run_checked(), "CLAUDE.md", "origin/main", main)

    def test_origin_head_alone_prints_no_grant_line_while_origin_main_matches(self):
        self.point_origin_main(self.head_sha())
        self.point_origin_head_at(self.tip_with(GRANT_FRESH, GRANT_FRESH_DOT))
        self.assertNotEqual(self.blob("HEAD", "CLAUDE.md"), self.blob("origin/HEAD", "CLAUDE.md"),
                            "scope: origin/HEAD's CLAUDE.md does not differ")
        for rel in GRANT_FILES:
            self.assertEqual(self.blob("HEAD", rel), self.blob("origin/main", rel), "scope: origin/main's %s differs" % rel)
        self.assertEqual(self.grant_lines_of(self.run_checked()), [],
                         "origin/HEAD's target was read while origin/main matched")

    # Where the check runs, and the line's sha.

    def test_a_session_in_a_subfolder_reads_the_toplevel_grants(self):
        self.point_origin_main(self.tip_with(GRANT_FRESH, GRANT_STALE_DOT))
        sub = os.path.join(self.primary, "sub")
        os.makedirs(sub)
        self.assert_one_differ_line(self.run_checked(session_cwd=sub), "CLAUDE.md", "origin/main",
                                    self.resolve("origin/main"))

    def test_a_linked_worktree_session_compares_its_own_head(self):
        self.point_origin_main(self.tip_with(GRANT_FRESH, GRANT_STALE_DOT))
        linked = os.path.join(self.primary, ".claude", "worktrees", "agent-grants")
        vcs(self.primary, "worktree", "add", "-q", "--detach", linked, "HEAD")
        self.assertEqual(vcs(linked, "rev-parse", "HEAD").stdout.strip(), self.head_sha(),
                         "scope: the linked worktree is not at HEAD")
        self.assert_one_differ_line(self.run_checked(session_cwd=linked), "CLAUDE.md", "origin/main",
                                    self.resolve("origin/main"))

    # Cost: at most two git starts for the check, no fetch, no file written. Each cost case first asserts its
    # grant line, so a run that never made the check cannot pass on a low count.

    @unittest.skipIf(os.name == "nt", "the git shim is a POSIX sh script")
    def test_the_grant_check_starts_at_most_two_git_processes_when_origin_main_differs(self):
        self.point_origin_main(self.tip_with(GRANT_FRESH, GRANT_STALE_DOT))
        self.assert_grant_check_is_cheap()

    @unittest.skipIf(os.name == "nt", "the git shim is a POSIX sh script")
    def test_the_grant_check_starts_at_most_two_git_processes_when_only_origin_head_is_readable(self):
        self.point_origin_head_at(self.tip_with(GRANT_FRESH, GRANT_STALE_DOT))
        self.assert_grant_check_is_cheap()

    @unittest.skipIf(os.name == "nt", "the git shim is a POSIX sh script")
    def test_the_grant_check_starts_at_most_two_git_processes_when_no_origin_ref_is_readable(self):
        self.assert_grant_check_is_cheap()

    def test_the_grant_check_writes_no_file_in_the_checkout_or_git_dir(self):
        self.point_origin_main(self.tip_with(GRANT_FRESH, GRANT_STALE_DOT))
        before = self.snapshot()
        lines = self.run_checked()
        after = self.snapshot()
        self.assertTrue(self.grant_lines_of(lines), "no grant line, so the check did not run: %r" % lines)
        changed = sorted(name for name in set(before) | set(after) if before.get(name) != after.get(name))
        self.assertEqual(changed, [], "the hook wrote or changed files: %r" % changed)


# The fetch half of rule grants-read-from-main. A refresh that fails leaves its grant line marked unrefreshed; the
# local main line counts behind and ahead against origin/main; a refresh that did not run says so.
REFRESH_FAILED = re.compile(r"^checkout .+: the origin fetch did not run, so origin refs may be stale; freshness unknown$")
UNREFRESHED = re.compile(r"^checkout .+: CLAUDE\.md differs from origin/main at ([0-9a-f]{7,40}); read the standing "
                         r"grants with git show origin/main:CLAUDE\.md; origin/main is unrefreshed$")
LOCAL_MAIN = re.compile(r"^checkout .+: local main is (\d+) commits? behind origin/main(?: and (\d+) commits? ahead)?$")
DEFAULT_BEHIND = re.compile(r"^checkout .+: main is (\d+) commits behind origin/main; pull before you read it$")
# A checkout on another branch (a lane, or an agent worktree, which is detached): its base is behind origin/main. The line is
# neutral, since a lane is behind by design, and it tells the reader to read code outside its own diff from origin/main.
LANE_BEHIND = re.compile(r"^checkout .+: .+ is (\d+) commits? behind origin/main")


def neutral_base_lines(lines):
    """The lines that count a checkout's base behind origin/main on a branch other than the default one: the local main line
    and the default branch's pull line are left out."""
    return [line for line in lines if LANE_BEHIND.match(line) and not LOCAL_MAIN.match(line) and not DEFAULT_BEHIND.match(line)]


class SessionStartFetchTests(GitFixtureMixin, SessionStartAgentWorktreeNoticeTests):
    """Rule grants-read-from-main, fetch half. The session start refreshes origin/main with one `git fetch --quiet
    --no-tags origin` whose refspecs name that ref, and origin/HEAD's target when that is another branch. It runs on
    any branch, before the grants compare, and never prunes all of origin. A refresh that fails says so. Local main is
    compared with origin/main and never moved. Incident: a lane read a stale origin/main, so two stale copies of main
    were compared."""

    # The 51-worktree case builds 51 worktrees; this class does not repeat it.
    test_no_notice_at_fifty_and_one_notice_at_fifty_one = None

    def setUp(self):
        super().setUp()
        self.make_origin()

    def checkout_lane(self):
        vcs(self.primary, "checkout", "-q", "-b", "lane-x")

    @staticmethod
    def fetch_starts(starts):
        return [start for start in starts if start.split()[0] == "fetch"]

    @staticmethod
    def ls_remote_starts(starts):
        return [start for start in starts if start.split()[0] == "ls-remote"]

    # One store is one git common dir. A linked worktree and the clone it was made from share one store, so a start that
    # refreshes both fetches that store once. WHERE_LOG is what make_store_stub writes: "<command> <folder>" for each fetch
    # and ls-remote, the folder git ran in.
    WHERE_LOG = "fetch-where.log"
    # The rev-parse starts of one start on the shared-store fixture of this row's test,
    # test_a_start_makes_two_fewer_rev_parse_calls_and_no_new_git_command_than_origin_main, counted from git's trace on the code
    # before the store key. The key reads the common dir in the calls the start already makes, and it drops the two common-dir
    # reads of the local-main check, so the count falls by two.
    RP_MAIN = 7
    # The git command names one start runs on the fixture of this row's test. They are counted from git's trace on the code
    # before the store key (the hook of main at that point), under git 2.56.1. The names are the start's own calls and the
    # children of its fetch (upload-pack, pack-objects, unpack-objects). A newer git may add or drop one: measure again then,
    # do not widen the set.
    BASE_GIT_NAMES = frozenset({"cat-file", "config", "fetch", "ls-remote", "ls-tree", "maintenance", "pack-objects", "remote",
                                "rev-list", "rev-parse", "status", "symbolic-ref", "unpack-objects", "upload-pack", "worktree"})

    def point_pin_at(self, folder):
        """The config's CLAUDE.md names `folder` as the pinned clone, so the start refreshes it too."""
        self.put(os.path.join(self.config, "CLAUDE.md"), "@%s/CLAUDE.md\n" % folder.replace("\\", "/"))

    def add_lane_worktree(self):
        """A linked worktree of the primary checkout, on a new branch lane-x. It shares the primary's store."""
        path = os.path.join(self.root, "lane-wt")
        vcs(self.primary, "worktree", "add", "-q", "-b", "lane-x", path, "HEAD")
        return path

    def make_lane_clone(self):
        """A clone of origin, on a new branch lane-x. It has a store of its own."""
        path = os.path.join(self.root, "lane-clone")
        vcs(self.root, "clone", "-q", self.origin_repo, path)
        vcs(path, "checkout", "-q", "-b", "lane-x")
        return path

    def make_live_pin(self):
        """The live pin's shape: a detached linked worktree of the primary at its HEAD, named <clone>-live-<12 hex>, and the
        link <clone>-live that names it. Returns the pin's path and the link's path."""
        short = vcs(self.primary, "rev-parse", "--short=12", "HEAD").stdout.strip()
        pin = self.primary + "-live-" + short
        vcs(self.primary, "worktree", "add", "-q", "--detach", pin, "HEAD")
        return pin, self.link_to(pin, self.primary + "-live")

    def store_of(self, folder):
        """The realpath of the store (the git common dir) of the checkout at `folder`, read from git outside the hook run.
        The folder resolves first: Windows collapses `..` lexically, so a join through a link would land in the wrong place."""
        common = vcs(folder, "rev-parse", "--git-common-dir").stdout.strip()
        return os.path.realpath(os.path.normpath(os.path.join(os.path.realpath(folder), common)))

    def make_store_stub(self, name, broken=False):
        """A PATH stub, named `name` under the run root, that logs each fetch and ls-remote as "<command> <folder>" to WHERE_LOG,
        with the folder git ran in. With broken=True it also answers `rev-parse --git-common-dir` with that line stripped and
        exits 0, so the key read prints nothing while the rest of the call prints as usual."""
        where = os.path.join(self.root, name, self.WHERE_LOG).replace("\\", "/")
        body = 'case "$1" in fetch|ls-remote) printf "%%s %%s\\n" "$1" "$(pwd -P)" >> "%s" ;; esac' % where
        if broken:
            real = shutil.which("git").replace("\\", "/")
            body += ('\ncase "$*" in *rev-parse*git-common-dir*) "%s" "$@" 2>/dev/null | sed -E \'/(^|\\/)\\.git$/d\'; exit 0 ;; esac'
                     % real)
        return self.make_git_stub(name, body)

    def where_lines(self, folder):
        return log_lines(os.path.join(folder, self.WHERE_LOG))

    def store_counts(self, folder, command):
        """How many git `command` calls the stub in `folder` logged, per store. The stub logs each folder as sh prints it."""
        counts = {}
        for entry in self.where_lines(folder):
            name, _, path = entry.partition(" ")
            if name == command:
                store = self.store_of(native_path(path))
                counts[store] = counts.get(store, 0) + 1
        return counts

    def assert_once_per_store(self, folder, checkouts, command):
        """Each store that `checkouts` names gets exactly one git `command` from the stub in `folder`, and no other store does.
        The stub must have run first."""
        want = {}
        for path in checkouts:
            want[self.store_of(path)] = 1
        got = self.store_counts(folder, command)
        self.assertEqual(got, want, "git %s calls per store are %r, want one each for %r; logged: %r"
                         % (command, got, want, self.where_lines(folder)))

    def assert_one_origin_main_fetch(self, starts, branch=None, record=None):
        """Exactly one git fetch: quiet and untagged, origin first among its names, and refspecs for origin/main alone,
        plus one for `branch` when origin/HEAD names another branch, and one for `record` when the repo's record branch
        is one origin lists. It never prunes and names no wildcard. Flag order is not pinned."""
        fetches = self.fetch_starts(starts)
        self.assertEqual(len(fetches), 1, "want one git fetch at session start, got %r" % starts)
        tokens = fetches[0].split()
        flags = {token for token in tokens[1:] if token.startswith("-")}
        names = [token for token in tokens[1:] if not token.startswith("-")]
        self.assertNotIn("--prune", flags, "the fetch prunes all of origin: %r" % fetches[0])
        self.assertEqual(flags, {"--quiet", "--no-tags"},
                         "the fetch's flags are not --quiet and --no-tags: %r" % fetches[0])
        self.assertEqual(names[:1], ["origin"], "the fetch does not name origin first: %r" % fetches[0])
        refspecs = names[1:]
        self.assertEqual([token for token in refspecs if "*" in token], [],
                         "the fetch names a wildcard refspec: %r" % fetches[0])
        want = ["+refs/heads/main:refs/remotes/origin/main"]
        if branch is not None:
            want.append("+refs/heads/%s:refs/remotes/origin/%s" % (branch, branch))
        if record is not None:
            want.append("+refs/heads/%s:refs/remotes/origin/%s" % (record, record))
        self.assertEqual(sorted(refspecs), sorted(want),
                         "the fetch's refspecs are not the one-ref set: %r" % fetches[0])

    def assert_local_main_line(self, lines, behind, ahead):
        found = [line for line in lines if LOCAL_MAIN.match(line)]
        self.assertEqual(len(found), 1, "want one local main line, got %r" % lines)
        match = LOCAL_MAIN.match(found[0])
        self.assertEqual(match.group(1), behind, "the behind count is wrong: %r" % found[0])
        self.assertEqual(match.group(2), ahead, "the ahead count is wrong: %r" % found[0])

    def assert_one_neutral_base_line(self, lines, behind):
        """Exactly one neutral line for a checkout on another branch: it counts the base `behind` commits behind origin/main,
        it says no pull, and it tells the reader to read code outside its own diff from origin/main."""
        found = neutral_base_lines(lines)
        self.assertEqual(len(found), 1, "want one neutral base line for a checkout on another branch, got %r" % lines)
        self.assertEqual(LANE_BEHIND.match(found[0]).group(1), behind, "the base line counts the wrong commits: %r" % found[0])
        self.assertNotIn("pull before", found[0], "a checkout on another branch is told to pull: %r" % found[0])
        self.assertRegex(found[0], r"outside.*diff.*origin/main",
                         "the base line does not tell the reader to read code outside its own diff from origin/main: %r" % found[0])

    # The refresh, on any branch and in any checkout.

    def test_a_lane_branch_fetches_origin_before_the_grants_compare(self):
        fresh = self.advance_origin_main()
        self.checkout_lane()
        self.assertNotEqual(self.resolve("origin/main"), fresh, "scope: origin/main is already fresh")
        self.assertEqual(self.blob("HEAD", "CLAUDE.md"), self.blob("origin/main", "CLAUDE.md"),
                         "scope: the lane's CLAUDE.md differs before the refresh")
        lines = self.run_checked()
        self.assert_one_differ_line(lines, "CLAUDE.md", "origin/main", fresh)

    def test_a_lane_branch_runs_one_fetch_of_origin_main(self):
        self.advance_origin_main()
        self.checkout_lane()
        _, starts = self.run_traced()
        self.assert_one_origin_main_fetch(starts)

    def test_a_detached_head_fetches_origin_before_the_grants_compare(self):
        fresh = self.advance_origin_main()
        vcs(self.primary, "checkout", "-q", "--detach")
        self.assertNotEqual(self.resolve("origin/main"), fresh, "scope: origin/main is already fresh")
        self.assertEqual(self.blob("HEAD", "CLAUDE.md"), self.blob("origin/main", "CLAUDE.md"),
                         "scope: the detached CLAUDE.md differs before the refresh")
        lines = self.run_checked()
        self.assert_one_differ_line(lines, "CLAUDE.md", "origin/main", fresh)

    def test_a_detached_head_runs_one_fetch_of_origin_main(self):
        self.advance_origin_main()
        vcs(self.primary, "checkout", "-q", "--detach")
        _, starts = self.run_traced()
        self.assert_one_origin_main_fetch(starts)

    def test_the_refresh_is_one_fetch_of_origin_main(self):
        self.checkout_lane()
        _, starts = self.run_traced()
        self.assert_one_origin_main_fetch(starts)

    def test_the_claude_settings_clone_refreshes_with_one_fetch_of_origin_main(self):
        # The checkout is the claude-settings clone: its own freshness check and the session's refresh are one fetch.
        self.point_pin_at(self.primary)
        self.assertEqual(vcs(self.primary, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip(), "main",
                         "scope: the clone is not on main")
        _, starts = self.run_traced()
        self.assert_one_origin_main_fetch(starts)

    # The two variables that stop a git credential prompt from waiting with no window. The session start's ls-remote and fetch
    # must both carry them, as the merge tool's git calls do.
    UNATTENDED_VARS = {"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}
    UNATTENDED_LOG = "unattended-env.log"

    def unattended_env_run(self, caller=None):
        """One session start with a git stub first on PATH. For each ls-remote and fetch the stub logs "<command>
        <GIT_TERMINAL_PROMPT> <GCM_INTERACTIVE>", "unset" for a variable that is absent. `caller` sets those variables in
        the test's own environment for the run; None removes them, so only the hook can set them. Returns the stub's
        folder and the log's lines."""
        name = "unattended-env-shim"
        log = os.path.join(self.root, name, self.UNATTENDED_LOG).replace("\\", "/")
        body = ('case "$1" in ls-remote|fetch) printf "%s %s %s\\n" "$1" "${GIT_TERMINAL_PROMPT-unset}" '
                '"${GCM_INTERACTIVE-unset}" >> "' + log + '" ;; esac')
        folder = self.make_git_stub(name, body)
        with mock.patch.dict(os.environ):
            for var in self.UNATTENDED_VARS:
                os.environ.pop(var, None)
            os.environ.update(caller or {})
            self.run_checked(path_dir=folder)
        return folder, log_lines(log)

    def assert_unattended_env(self, lines, command):
        """Every `command` start the run logged carries both variables at their values."""
        starts = [line for line in lines if line.split()[0] == command]
        self.assertTrue(starts, "the run logged no git %s start: %r" % (command, lines))
        wrong = [line for line in starts if line != "%s 0 never" % command]
        self.assertEqual(wrong, [], "git %s ran without GIT_TERMINAL_PROMPT=0 and GCM_INTERACTIVE=never: %r"
                         % (command, wrong))

    def test_session_start_ls_remote_carries_both_unattended_git_variables(self):
        folder, lines = self.unattended_env_run()
        self.assert_stub_reached(folder, "ls-remote")
        self.assert_unattended_env(lines, "ls-remote")

    def test_session_start_fetch_carries_both_unattended_git_variables(self):
        folder, lines = self.unattended_env_run()
        self.assert_stub_reached(folder, "fetch")
        self.assert_unattended_env(lines, "fetch")

    def test_control_the_env_stub_logs_the_variables_the_caller_sets(self):
        # Control, green on the old code: with the caller's variables set, the hook passes them on, so the stub's log shows
        # the stub reads them. A red above then means the hook did not set them.
        folder, lines = self.unattended_env_run(caller=self.UNATTENDED_VARS)
        self.assert_stub_reached(folder, "ls-remote")
        self.assert_unattended_env(lines, "ls-remote")
        self.assert_unattended_env(lines, "fetch")

    def test_a_caller_value_does_not_reach_the_hook_git_at_ls_remote_or_fetch(self):
        # bounded_git's env prefix overrides a caller's values for its git child: a caller that sets GCM_INTERACTIVE=always
        # (and GIT_TERMINAL_PROMPT=1) still gives ls-remote and fetch the forced values.
        folder, lines = self.unattended_env_run(caller={"GIT_TERMINAL_PROMPT": "1", "GCM_INTERACTIVE": "always"})
        self.assert_stub_reached(folder, "ls-remote")
        self.assert_stub_reached(folder, "fetch")
        self.assert_unattended_env(lines, "ls-remote")
        self.assert_unattended_env(lines, "fetch")

    def test_a_session_worktree_and_its_pin_share_one_store_and_one_fetch(self):
        # The session is a linked worktree of the pinned clone: both name one store, so the start refreshes it once.
        lane = self.add_lane_worktree()
        self.point_pin_at(self.primary)
        self.assertEqual(self.store_of(lane), self.store_of(self.primary),
                         "scope: the worktree and the pin do not share a store")
        folder = self.make_store_stub("store-keep")
        self.run_checked(session_cwd=lane, path_dir=folder)
        self.assert_stub_reached(folder, "fetch")
        self.assert_once_per_store(folder, [self.primary], "fetch")
        self.assert_once_per_store(folder, [self.primary], "ls-remote")

    def test_a_session_reached_through_a_symlink_shares_one_fetch_with_its_pin(self):
        # The session's cwd is a symlink to a linked worktree of the pin. The store key must match through the link.
        lane = self.add_lane_worktree()
        link = self.link_to(lane, os.path.join(self.root, "lane-link"))
        self.point_pin_at(self.primary)
        self.assertTrue(os.path.islink(link), "scope: the session path is not a symlink")
        self.assertEqual(self.store_of(link), self.store_of(self.primary),
                         "scope: the symlinked session does not share the pin's store")
        folder = self.make_store_stub("store-keep-symlink")
        self.run_checked(session_cwd=link, path_dir=folder)
        self.assert_stub_reached(folder, "fetch")
        self.assert_once_per_store(folder, [self.primary], "fetch")
        self.assert_once_per_store(folder, [self.primary], "ls-remote")

    def test_a_live_pin_link_and_a_worktree_share_one_fetch(self):
        # The pin is the live link: <clone>-live names a detached worktree of the clone. The session is another worktree.
        pin, link = self.make_live_pin()
        lane = self.add_lane_worktree()
        self.point_pin_at(link)
        self.assertTrue(os.path.islink(link), "scope: the pin path is not a symlink")
        self.assertEqual(self.store_of(pin), self.store_of(lane), "scope: the pin and the session do not share a store")
        folder = self.make_store_stub("store-keep-live")
        self.run_checked(session_cwd=lane, path_dir=folder)
        self.assert_stub_reached(folder, "fetch")
        self.assert_once_per_store(folder, [lane], "fetch")
        self.assert_once_per_store(folder, [lane], "ls-remote")

    def test_two_clones_with_two_stores_fetch_each_store_once(self):
        # The control: a session clone with a store of its own and the pin keep one fetch each.
        lane = self.make_lane_clone()
        self.point_pin_at(self.primary)
        self.assertNotEqual(self.store_of(lane), self.store_of(self.primary), "scope: the two clones share a store")
        folder = self.make_store_stub("store-keep-clones")
        self.run_checked(session_cwd=lane, path_dir=folder)
        self.assert_stub_reached(folder, "fetch")
        self.assert_once_per_store(folder, [lane, self.primary], "fetch")
        self.assert_once_per_store(folder, [lane, self.primary], "ls-remote")

    def make_deep_link(self, checkout, link):
        """A symlink at `link` to sub/deep under `checkout`. From that folder git prints a relative common dir, so the hook's
        lexical `..` walk from the link lands where the link sits, not where its target does."""
        deep = os.path.join(checkout, "sub", "deep")
        os.makedirs(deep, exist_ok=True)
        os.makedirs(os.path.dirname(link), exist_ok=True)
        return self.link_to(deep, link)

    def test_a_session_linked_into_a_clone_fetches_both_stores_and_prints_the_pointer_behind_line(self):
        # The session is a symlink to sub/deep of a clone of its own, and the pointer holds that link two folders deep. The
        # walk from the link, through git's relative common dir (../../.git), lands on the pointer's store. A key read that way
        # matches the pointer's, so the pointer's fetch is dropped and its behind line with it.
        self.advance_origin_main()
        clone = self.make_lane_clone()
        link = self.make_deep_link(clone, os.path.join(self.primary, ".claude", "deep-link"))
        self.point_pin_at(self.primary)
        raw = vcs(os.path.join(clone, "sub", "deep"), "rev-parse", "--git-common-dir").stdout.strip()
        self.assertFalse(os.path.isabs(raw), "scope: git prints an absolute common dir from the deep folder, so the walk "
                         "cannot reach the bug: %r" % raw)
        self.assertEqual(os.path.realpath(os.path.normpath(os.path.join(link, raw))), self.store_of(self.primary),
                         "scope: the lexical walk from the link does not land on the pointer's store")
        self.assertEqual(self.store_of(link), self.store_of(clone), "scope: the link does not reach the clone's store")
        self.assertNotEqual(self.store_of(clone), self.store_of(self.primary), "scope: the clone shares the pointer's store")
        folder = self.make_store_stub("store-keep-deep")
        lines = self.run_checked(session_cwd=link, path_dir=folder)
        self.assert_stub_reached(folder, "fetch")
        self.assert_once_per_store(folder, [clone, self.primary], "fetch")
        self.assert_once_per_store(folder, [clone, self.primary], "ls-remote")
        behind = [line for line in lines if line.startswith("claude-settings: ") and "commits behind origin/main" in line]
        self.assertEqual(len(behind), 1, "the pointer's behind line does not print: %r" % lines)

    def test_a_session_linked_into_the_pointers_store_fetches_that_store_once(self):
        # The session is a symlink to sub/deep of the pointer's own clone, from a folder outside every store. The walk from the
        # link finds no store, so the session's key is empty and it is kept by folder, while the pointer is kept by store: the
        # one store is fetched twice. A key that resolves the link once fetches it once.
        link = self.make_deep_link(self.primary, os.path.join(self.root, "away", "link"))
        self.point_pin_at(self.primary)
        raw = vcs(os.path.join(self.primary, "sub", "deep"), "rev-parse", "--git-common-dir").stdout.strip()
        self.assertEqual(self.store_of(link), self.store_of(self.primary), "scope: the link does not reach the pointer's store")
        self.assertNotEqual(os.path.realpath(os.path.normpath(os.path.join(link, raw))), self.store_of(self.primary),
                            "scope: the lexical walk from the link lands on the store, so the key is not empty")
        folder = self.make_store_stub("store-keep-outside")
        self.run_checked(session_cwd=link, path_dir=folder)
        self.assert_stub_reached(folder, "fetch")
        self.assert_once_per_store(folder, [self.primary], "fetch")
        self.assert_once_per_store(folder, [self.primary], "ls-remote")

    def test_a_start_makes_two_fewer_rev_parse_calls_and_no_new_git_command_than_origin_main(self):
        # The session and its pin share a store, and the pin is behind origin/main, so origin/main runs the local-main check's
        # two common-dir reads. The store key reads the common dir in the calls the start already makes. Counted from git's own
        # trace, by command name: the rev-parse count is at most two under origin/main's, and no command name is one origin/main
        # does not run.
        self.advance_origin_main()
        lane = self.add_lane_worktree()
        self.point_pin_at(self.primary)
        lines, starts = self.run_traced(session_cwd=lane)
        behind = [line for line in lines if line.startswith("claude-settings: ") and "commits behind origin/main" in line]
        self.assertEqual(len(behind), 1, "scope: the pin is not behind origin/main, so the local-main reads do not run: %r"
                         % lines)
        names = [start.split()[0] for start in starts]
        # The one command a start adds is the roster's read of the hat lease refs (decision lease): one `for-each-ref`.
        self.assertEqual(sorted(set(names) - self.BASE_GIT_NAMES - {"for-each-ref"}), [],
                         "a start runs a git command that origin/main does not: %r" % starts)
        self.assertLessEqual(names.count("for-each-ref"), 2,
                             "a start reads the hat lease refs at most twice (the roster read and the tracking-ref drop): %r" % starts)
        self.assertLessEqual(names.count("rev-parse"), self.RP_MAIN - 2,
                             "one start makes %d rev-parse calls, want at most %d (origin/main makes %d): %r"
                             % (names.count("rev-parse"), self.RP_MAIN - 2, self.RP_MAIN, starts))
        self.assertEqual([line for line in lines if LOCAL_MAIN.match(line)], [],
                         "a local main line prints: the shared store must skip it, not the reads: %r" % lines)

    def test_a_key_read_that_prints_nothing_still_fetches_each_store_once(self):
        # The key read answers nothing and the other fields print. Each store still gets its own fetch: an empty key must
        # not match another checkout's memo entry. The fixture brings the pin's origin/main to the new tip itself, so the pin
        # reads as behind before the hook runs. A mutant that skips the pin's fetch then fails on the fetch count, not on the
        # stub scope below.
        fresh = self.advance_origin_main()
        vcs(self.primary, "fetch", "-q", "--no-tags", "origin", "+refs/heads/main:refs/remotes/origin/main")
        self.assertEqual(self.resolve("origin/main"), fresh, "scope: the pin's origin/main is not the new tip")
        lane = self.make_lane_clone()
        self.point_pin_at(self.primary)
        folder = self.make_store_stub("store-keep-broken", broken=True)
        lines = self.run_checked(session_cwd=lane, path_dir=folder)
        self.assert_stub_reached(folder, "rev-parse", "--git-common-dir")
        self.assertEqual([line for line in lines if "did not run" in line], [],
                         "a refresh did not run with the key read empty: %r" % lines)
        self.assert_once_per_store(folder, [lane, self.primary], "fetch")
        self.assert_once_per_store(folder, [lane, self.primary], "ls-remote")

    def test_the_default_branch_refreshes_with_one_fetch_of_origin_main(self):
        vcs(self.primary, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
        self.assertEqual(self.resolve("origin/HEAD"), self.resolve("origin/main"),
                         "scope: origin/HEAD does not name origin/main")
        _, starts = self.run_traced()
        self.assert_one_origin_main_fetch(starts)

    def test_an_origin_head_on_another_branch_adds_that_branch_to_the_same_fetch(self):
        vcs(self.primary, "push", "-q", "origin", "HEAD:refs/heads/trunk")
        # The refresh reads origin's default with ls-remote, so origin's own HEAD must name trunk too.
        vcs(self.origin_repo, "symbolic-ref", "HEAD", "refs/heads/trunk")
        vcs(self.primary, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/trunk")
        self.assertEqual(vcs(self.origin_repo, "symbolic-ref", "--short", "HEAD").stdout.strip(), "trunk",
                         "scope: origin's HEAD does not name trunk")
        self.assertEqual(vcs(self.primary, "symbolic-ref", "--short", "refs/remotes/origin/HEAD").stdout.strip(),
                         "origin/trunk", "scope: origin/HEAD does not name origin/trunk")
        _, starts = self.run_traced()
        self.assertEqual(len(self.ls_remote_starts(starts)), 1, "want one ls-remote, got %r" % starts)
        self.assert_one_origin_main_fetch(starts, branch="trunk")
        order = [start.split()[0] for start in starts]
        self.assertLess(order.index("ls-remote"), order.index("fetch"),
                        "the fetch ran before the ls-remote that reads origin's default: %r" % starts)

    def test_a_remote_with_no_main_refreshes_its_default_branch_and_reads_its_grants(self):
        # origin's default branch is master and origin has no main: the refresh must ask only for master.
        fresh = self.tip_with(GRANT_FRESH, GRANT_STALE_DOT)
        vcs(self.primary, "push", "-q", "origin", "%s:refs/heads/master" % fresh)
        vcs(self.origin_repo, "symbolic-ref", "HEAD", "refs/heads/master")
        vcs(self.origin_repo, "branch", "-q", "-D", "main")
        vcs(self.primary, "update-ref", "-d", "refs/remotes/origin/main")
        vcs(self.primary, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/master")
        self.assertEqual(self.resolve("origin/master"), fresh, "scope: origin/master is not the fresh tip")
        self.assertIsNone(self.resolve("origin/main"), "scope: origin/main still resolves")
        self.assertNotEqual(self.blob("HEAD", "CLAUDE.md"), self.blob("origin/master", "CLAUDE.md"),
                            "scope: the checkout's CLAUDE.md does not differ from origin/master")
        lines = self.run_checked()
        self.assertEqual([line for line in lines if "did not run" in line], [],
                         "the refresh failed on a remote with no main, so it asked for main: %r" % lines)
        self.assert_one_differ_line(lines, "CLAUDE.md", "origin/master", fresh)

    def remote_has_ref(self, name):
        """True when origin, the bare repo the tests share, holds the ref `name`."""
        answer = subprocess.run([VCS, "-C", self.origin_repo, "rev-parse", "-q", "--verify", name],
                                capture_output=True, text=True, timeout=60)
        return answer.returncode == 0

    def test_a_remote_whose_main_was_deleted_refreshes_trunk_and_drops_the_stale_main(self):
        # origin/HEAD names trunk, origin has no main, and this checkout still holds a stale origin/main.
        stale = self.head_sha()
        remote_tip = self.tip_with(GRANT_TRUNK, GRANT_STALE_DOT)
        vcs(self.primary, "push", "-q", "origin", "%s:refs/heads/trunk" % remote_tip)
        vcs(self.primary, "update-ref", "refs/remotes/origin/trunk", stale)
        vcs(self.primary, "update-ref", "refs/remotes/origin/main", self.tip_with(GRANT_FRESH, GRANT_STALE_DOT))
        vcs(self.origin_repo, "symbolic-ref", "HEAD", "refs/heads/trunk")
        vcs(self.origin_repo, "branch", "-q", "-D", "main")
        vcs(self.primary, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/trunk")
        self.assertFalse(self.remote_has_ref("refs/heads/main"), "scope: origin still has main")
        self.assertEqual(self.resolve("origin/trunk"), stale, "scope: origin/trunk is not the stale tip")
        self.assertNotEqual(self.resolve("origin/main"), self.resolve("origin/trunk"),
                            "scope: origin/main is not a different stale tip")
        lines = self.run_checked()
        self.assertEqual([line for line in lines if "did not run" in line], [],
                         "the refresh printed did-not-run although trunk can be fetched: %r" % lines)
        self.assertEqual(self.resolve("origin/trunk"), remote_tip, "origin/trunk was not refreshed to the remote tip")
        self.assertIsNone(self.resolve("origin/main"), "the stale origin/main survived the refresh")
        # One grant line, for origin/trunk: a line that cites the stale origin/main would fail this too.
        self.assert_one_differ_line(lines, "CLAUDE.md", "origin/trunk", remote_tip)

    def test_a_trunk_default_with_no_local_main_still_reads_the_remote_main_grants(self):
        # origin/HEAD names trunk, this checkout holds no origin/main, and origin's main differs from HEAD.
        vcs(self.primary, "push", "-q", "origin", "HEAD:refs/heads/trunk")
        vcs(self.primary, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/trunk")
        vcs(self.primary, "update-ref", "-d", "refs/remotes/origin/main")
        self.assertIsNone(self.resolve("origin/main"), "scope: origin/main still resolves")
        self.assertEqual(self.head_sha(), self.resolve("origin/trunk"), "scope: HEAD is not trunk's tip")
        fresh = self.advance_origin_main()
        self.assertNotEqual(fresh, self.head_sha(), "scope: origin's main is HEAD itself")
        self.assert_one_differ_line(self.run_checked(), "CLAUDE.md", "origin/main", fresh)

    def test_an_unreachable_origin_with_trunk_as_default_prints_one_did_not_run_line(self):
        # Control: the refresh fails once, and its one line prints once, not once per check that reads freshness.
        vcs(self.primary, "push", "-q", "origin", "HEAD:refs/heads/trunk")
        vcs(self.primary, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/trunk")
        vcs(self.primary, "checkout", "-q", "-b", "trunk")
        vcs(self.primary, "remote", "set-url", "origin", os.path.join(self.root, "missing.git"))
        self.assertEqual(vcs(self.primary, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip(), "trunk",
                         "scope: the checkout is not on the default branch")
        lines = self.run_checked()
        refresh = [line for line in lines if "did not run" in line]
        self.assertEqual(len(refresh), 1, "want one did-not-run line, got %r" % refresh)
        self.assertIsNotNone(REFRESH_FAILED.match(refresh[0]), "the line is not the refresh line: %r" % refresh[0])

    def test_a_default_renamed_from_master_to_main_refreshes_main_with_no_did_not_run_line(self):
        # origin's default was master and is now main. origin/HEAD still names origin/master, and origin's main moved on.
        stale = self.head_sha()
        vcs(self.origin_repo, "update-ref", "refs/heads/master", stale)
        vcs(self.origin_repo, "symbolic-ref", "HEAD", "refs/heads/master")
        fresh = self.advance_origin_main()
        vcs(self.origin_repo, "symbolic-ref", "HEAD", "refs/heads/main")
        vcs(self.origin_repo, "branch", "-q", "-D", "master")
        vcs(self.primary, "update-ref", "refs/remotes/origin/master", stale)
        vcs(self.primary, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/master")
        self.assertFalse(self.remote_has_ref("refs/heads/master"), "scope: origin still has master")
        self.assertEqual(self.resolve("origin/main"), stale, "scope: origin/main is not the stale tip")
        self.assertEqual(vcs(self.primary, "symbolic-ref", "--short", "refs/remotes/origin/HEAD").stdout.strip(),
                         "origin/master", "scope: origin/HEAD does not name origin/master")
        self.assertNotEqual(self.blob("HEAD", "CLAUDE.md"), self.blob(fresh, "CLAUDE.md"),
                            "scope: the checkout's CLAUDE.md does not differ from the renamed main")
        lines = self.run_checked()
        self.assertEqual([line for line in lines if "did not run" in line], [],
                         "the refresh asked for master, which origin no longer has: %r" % lines)
        self.assertEqual(self.resolve("origin/main"), fresh, "origin/main was not refreshed to the renamed main's tip")
        self.assert_one_differ_line(lines, "CLAUDE.md", "origin/main", fresh)

    def test_a_remote_with_no_main_and_no_origin_head_prints_no_did_not_run_line(self):
        # origin's default is master and origin has no main. origin/HEAD is unset, so the refresh must learn the default
        # from origin and must not ask for main.
        fresh = self.tip_with(GRANT_FRESH, GRANT_STALE_DOT)
        vcs(self.primary, "push", "-q", "origin", "%s:refs/heads/master" % fresh)
        vcs(self.origin_repo, "symbolic-ref", "HEAD", "refs/heads/master")
        vcs(self.origin_repo, "branch", "-q", "-D", "main")
        vcs(self.primary, "update-ref", "-d", "refs/remotes/origin/main")
        self.assertEqual(self.resolve("origin/master"), fresh, "scope: origin/master is not the fresh tip")
        self.assertIsNone(self.resolve("origin/HEAD"), "scope: origin/HEAD is set")
        self.assertFalse(self.remote_has_ref("refs/heads/main"), "scope: origin still has main")
        self.assertNotEqual(self.blob("HEAD", "CLAUDE.md"), self.blob("origin/master", "CLAUDE.md"),
                            "scope: the checkout's CLAUDE.md does not differ from origin/master")
        lines = self.run_checked()
        self.assertEqual([line for line in lines if "did not run" in line], [],
                         "the refresh asked for main on a remote with no main: %r" % lines)
        self.assert_one_differ_line(lines, "CLAUDE.md", "origin/master", fresh)

    def test_a_refused_main_fetch_on_a_remote_with_main_keeps_origin_main_and_prints_one_line(self):
        # origin has main and trunk, and origin/HEAD names trunk. Every fetch that asks for main is refused with an exit
        # status, not a kill. The stale origin/main must survive a refused fetch, and one line says the refresh did not run.
        vcs(self.primary, "push", "-q", "origin", "HEAD:refs/heads/trunk")
        vcs(self.primary, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/trunk")
        fresh = self.advance_origin_main()
        stale = self.resolve("origin/main")
        self.assertNotEqual(stale, fresh, "scope: origin/main is already fresh")
        self.assertTrue(self.remote_has_ref("refs/heads/main"), "scope: origin has no main")
        folder = self.make_git_stub("refused-main-shim", 'case "$*" in fetch*refs/heads/main*) exit 1;; esac')
        lines = self.run_checked(path_dir=folder)
        self.assert_stub_reached(folder, "fetch", "refs/heads/main")
        self.assertEqual(self.resolve("origin/main"), stale, "a refused fetch of main moved or deleted origin/main")
        refresh = [line for line in lines if REFRESH_FAILED.match(line)]
        self.assertEqual(len(refresh), 1, "want one did-not-run line, got %r" % lines)

    def test_no_origin_remote_starts_no_fetch_and_prints_no_refresh_line(self):
        vcs(self.primary, "remote", "remove", "origin")
        self.assertEqual(vcs(self.primary, "remote").stdout.strip(), "", "scope: a remote is still configured")
        lines, starts = self.run_traced()
        self.assertEqual(self.fetch_starts(starts), [], "a fetch ran with no origin: %r" % starts)
        self.assertEqual([line for line in lines if REFRESH_FAILED.match(line)], [],
                         "a refresh line printed with no origin: %r" % lines)

    # A refresh that fails: one line says so, and the grant line it leaves is marked unrefreshed.

    def stage_a_lane_grant(self):
        """A lane whose CLAUDE.md differs from origin/main. Returns origin/main's tip, the sha the grant line names when
        no refresh lands."""
        self.checkout_lane()
        self.set_grants(GRANT_FRESH, GRANT_STALE_DOT)
        self.commit("lane grants")
        stale = self.resolve("origin/main")
        self.assertNotEqual(self.blob("HEAD", "CLAUDE.md"), self.blob("origin/main", "CLAUDE.md"),
                            "scope: the lane's CLAUDE.md does not differ")
        return stale

    def stage_a_lane_grant_against_a_missing_origin(self):
        """stage_a_lane_grant, with origin set to a path that does not exist. Returns origin/main's tip, which the grant
        line names once the refresh fails."""
        stale = self.stage_a_lane_grant()
        vcs(self.primary, "remote", "set-url", "origin", os.path.join(self.root, "missing.git"))
        return stale

    def test_a_failed_fetch_is_one_refresh_attempt(self):
        # The one attempt is the ls-remote that reads origin's default. Once it fails, no fetch starts.
        self.stage_a_lane_grant_against_a_missing_origin()
        lines, starts = self.run_traced()
        self.assertEqual(len(self.ls_remote_starts(starts)), 1,
                         "want one refresh attempt, an ls-remote, got %r" % starts)
        self.assertEqual(self.fetch_starts(starts), [], "a fetch ran after the ls-remote failed: %r" % starts)
        refresh = [line for line in lines if REFRESH_FAILED.match(line)]
        self.assertEqual(len(refresh), 1, "want one did-not-run line, got %r" % lines)

    def test_a_failed_fetch_prints_one_refresh_line_and_marks_the_grant_line_unrefreshed(self):
        stale = self.stage_a_lane_grant_against_a_missing_origin()
        lines = self.run_checked()
        refresh = [line for line in lines if REFRESH_FAILED.match(line)]
        self.assertEqual(len(refresh), 1, "want one refresh line, got %r" % lines)
        grant = self.grant_lines_of(lines)
        self.assertEqual(len(grant), 1, "want one grant line, got %r" % grant)
        found = UNREFRESHED.match(grant[0])
        self.assertIsNotNone(found, "the grant line is not marked unrefreshed: %r" % grant[0])
        self.assertTrue(stale.startswith(found.group(1)), "the line's sha is not origin/main's old tip: %r" % grant[0])

    def test_a_grant_line_after_a_good_refresh_is_not_marked_unrefreshed(self):
        self.checkout_lane()
        self.set_grants(GRANT_FRESH, GRANT_STALE_DOT)
        self.commit("lane grants")
        stale = self.resolve("origin/main")
        lines = self.run_checked()
        self.assert_one_differ_line(lines, "CLAUDE.md", "origin/main", stale)

    def assert_a_hung_refresh_keeps_origin_main(self, command):
        """With origin ahead of origin/main, a `git <command>` that hangs past the bound leaves the refresh not run: one
        did-not-run line, a grant line marked unrefreshed, and origin/main at its old tip. The bound is one second, so
        the watchdog ends the hang; the stub's sleep only has to outlast it."""
        fresh = self.advance_origin_main()
        stale = self.stage_a_lane_grant()
        self.assertNotEqual(stale, fresh, "scope: origin/main is already fresh")
        folder = self.make_git_stub("hung-%s-shim" % command, 'if [ "$1" = %s ]; then sleep 20; fi' % command)
        lines = self.run_checked(path_dir=folder, fetch_timeout="1")
        self.assert_stub_reached(folder, command)
        refresh = [line for line in lines if REFRESH_FAILED.match(line)]
        self.assertEqual(len(refresh), 1, "want one did-not-run line for a hung %s, got %r" % (command, lines))
        self.assertEqual(self.resolve("origin/main"), stale, "origin/main moved in a run where git %s hangs" % command)
        grant = self.grant_lines_of(lines)
        self.assertEqual(len(grant), 1, "want one grant line, got %r" % grant)
        found = UNREFRESHED.match(grant[0])
        self.assertIsNotNone(found, "the grant line is not marked unrefreshed: %r" % grant[0])
        self.assertTrue(stale.startswith(found.group(1)), "the line's sha is not origin/main's kept tip: %r" % grant[0])

    def test_an_ls_remote_that_hangs_prints_one_did_not_run_line_and_keeps_origin_main(self):
        self.assert_a_hung_refresh_keeps_origin_main("ls-remote")

    def test_a_fetch_that_hangs_prints_one_did_not_run_line_and_keeps_origin_main(self):
        self.assert_a_hung_refresh_keeps_origin_main("fetch")

    def run_under_windows_form(self, folder, git_first):
        """The hook's lines, run through the Windows form with `folder` first on PATH. With git_first, the folder of the
        real git goes ahead of it, as Git for Windows' sh launcher leaves PATH; the form must put the stub back first."""
        with mock.patch.dict(globals(), {"WINDOWS_LAUNCH": True}):
            argv, env, payload, where = self.hook_launch(path_dir=folder)
        if git_first:
            env["PATH"] = os.pathsep.join([os.path.dirname(shutil.which("git")), env["PATH"]])
        answer = subprocess.run(argv, input=payload, capture_output=True, text=True, env=env, cwd=where, timeout=120)
        self.assertEqual(answer.returncode, 0, "the hook exited %d" % answer.returncode)
        return answer.stdout.splitlines()

    def assert_windows_form_reaches_the_stub(self, git_first):
        folder = self.make_git_stub("windows-form-shim", "")
        lines = self.run_under_windows_form(folder, git_first)
        self.assertTrue(any(line.startswith("checkout ") for line in lines),
                        "the hook printed no checkout line: %r" % lines)
        self.assertTrue(self.stub_starts(folder), "the git stub was not reached: the hook logged no git call to it")

    def test_the_windows_form_reaches_a_stub_that_the_launcher_left_behind_git(self):
        self.assert_windows_form_reaches_the_stub(git_first=True)

    def test_the_windows_form_reaches_a_stub_first_on_path_as_a_control(self):
        self.assert_windows_form_reaches_the_stub(git_first=False)

    # The grant line prints before a slow step, even when the refresh fails or is killed. The slow step is the caution
    # call, which runs after the grant block and before the wp and rs steps. run_to_slow_step cuts the run there.

    def assert_refresh_lines_before_the_cut(self, path_dir=None):
        """A refresh that failed or was killed: its did-not-run line and the unrefreshed grant line print before
        the cut."""
        lines, reached = self.run_to_slow_step(path_dir=path_dir)
        self.assertTrue(reached, "scope: the slow step was never reached, so the cut proves nothing: %r" % lines)
        refresh = [line for line in lines if REFRESH_FAILED.match(line)]
        self.assertEqual(len(refresh), 1, "the did-not-run line did not print before the slow step: %r" % lines)
        grant = self.grant_lines_of(lines)
        self.assertEqual(len(grant), 1, "the grant line did not print before the slow step: %r" % lines)
        self.assertIsNotNone(UNREFRESHED.match(grant[0]),
                             "the grant line before the slow step is not marked unrefreshed: %r" % grant[0])

    @unittest.skipIf(os.name == "nt", "the slow step is a POSIX sh shim with a pipe fd and a process group")
    def test_the_grant_line_prints_before_a_slow_step_is_cut_off(self):
        fresh = self.advance_origin_main()
        self.checkout_lane()
        self.assertNotEqual(self.resolve("origin/main"), fresh, "scope: origin/main is already fresh")
        self.assertEqual(self.blob("HEAD", "CLAUDE.md"), self.blob("origin/main", "CLAUDE.md"),
                         "scope: the lane's CLAUDE.md differs before the refresh")
        # Control: with no cut, the refresh lands and the grant line prints after the caution call.
        self.point_at()
        self.assert_one_differ_line(self.run_checked(), "CLAUDE.md", "origin/main", fresh)
        self.assertNotEqual(self.blob("HEAD", "CLAUDE.md"), self.blob("origin/main", "CLAUDE.md"),
                            "scope: the lane's CLAUDE.md does not differ from origin/main after the refresh")
        lines, reached = self.run_to_slow_step()
        self.assertTrue(reached, "scope: the slow step was never reached, so the cut proves nothing: %r" % lines)
        self.assertTrue(any(line.startswith("checkout ") for line in lines),
                        "the checkout line did not print before the cut: %r" % lines)
        self.assert_one_differ_line(lines, "CLAUDE.md", "origin/main", fresh)

    @unittest.skipIf(os.name == "nt", "the slow step is a POSIX sh shim with a pipe fd and a process group")
    def test_a_failed_fetch_prints_its_lines_before_a_slow_step_is_cut_off(self):
        self.stage_a_lane_grant_against_a_missing_origin()
        self.assert_refresh_lines_before_the_cut()

    @unittest.skipIf(os.name == "nt", "the slow step is a POSIX sh shim with a pipe fd and a process group")
    def test_a_killed_fetch_prints_its_lines_before_a_slow_step_is_cut_off(self):
        self.stage_a_lane_grant()
        self.assert_refresh_lines_before_the_cut(path_dir=self.make_fetch_killed_shim())

    @unittest.skipIf(os.name == "nt", "the slow step is a POSIX sh shim with a pipe fd and a process group")
    def test_a_run_stopped_by_term_at_its_slow_step_leaves_no_file_in_the_temp_dir(self):
        """The stop the harness and the watchdog send is TERM, which the hook can trap. The hook is stopped by TERM at its slow
        step, with its temp files made in the run's own TMPDIR. The hook must exit 0, the TERM trap's exit, and that folder must
        be empty once it has exited. A KILL cannot be trapped, so it is no case here."""
        tmpdir = tempfile.mkdtemp(prefix="tmpdir-", dir=self.root)
        folder, log = self.mktemp_shim("term-stop", tmpdir)
        lines, reached = self.run_to_slow_step(path_dir=folder, stop=signal.SIGTERM, tmpdir=tmpdir)
        self.assertTrue(reached, "scope: the slow step was never reached, so the stop proves nothing: %r" % lines)
        self.assertTrue(log_lines(log), "scope: the hook made no temp file before the stop, so the folder check proves nothing")
        self.assertEqual(self.last_returncode, 0, "a run stopped by TERM exited %r, not 0: its TERM trap did not end it"
                         % self.last_returncode)
        left = temp_leftovers(tmpdir)
        self.assertEqual(left, [], "a run stopped by TERM at its slow step left %d path(s) in its temp folder: %r"
                         % (len(left), left))

    # Local main: counted against origin/main, never moved.

    def test_local_main_behind_origin_main_prints_the_behind_count_and_moves_nothing(self):
        self.advance_origin_main()
        self.checkout_lane()
        main_before = self.resolve("refs/heads/main")
        self.assertEqual(main_before, self.resolve("origin/main"), "scope: local main is not at the stale origin/main")
        lines = self.run_checked()
        self.assertEqual(self.resolve("refs/heads/main"), main_before, "the session start moved local main")
        self.assert_local_main_line(lines, "1", None)

    def test_local_main_ahead_of_origin_main_prints_the_ahead_count(self):
        self.commit("local only")
        self.checkout_lane()
        main_before = self.resolve("refs/heads/main")
        self.assertNotEqual(main_before, self.resolve("origin/main"), "scope: local main equals origin/main")
        lines = self.run_checked()
        self.assertEqual(self.resolve("refs/heads/main"), main_before, "the session start moved local main")
        self.assert_local_main_line(lines, "0", "1")

    def test_local_main_diverged_from_origin_main_prints_both_counts(self):
        self.commit("local only")
        self.advance_origin_main()
        self.checkout_lane()
        main_before = self.resolve("refs/heads/main")
        lines = self.run_checked()
        self.assertEqual(self.resolve("refs/heads/main"), main_before, "the session start moved local main")
        self.assert_local_main_line(lines, "1", "1")

    def test_local_main_equal_to_origin_main_prints_no_local_main_line(self):
        self.checkout_lane()
        self.assertEqual(self.resolve("refs/heads/main"), self.resolve("origin/main"),
                         "scope: local main differs from origin/main")
        # The lane sits at origin/main's tip, zero commits behind: the base line prints nothing, not "0 commits behind".
        self.assertEqual(self.head_sha(), self.resolve("origin/main"), "scope: the lane is not at origin/main's tip")
        lines = self.run_checked()
        self.assertEqual([line for line in lines if LOCAL_MAIN.match(line)], [],
                         "a local main line printed for equal refs: %r" % lines)
        self.assertEqual(neutral_base_lines(lines), [],
                         "a base line printed for a lane at origin/main's tip: %r" % lines)

    def test_no_local_main_prints_no_local_main_line(self):
        self.advance_origin_main()
        self.checkout_lane()
        vcs(self.primary, "branch", "-q", "-D", "main")
        self.assertIsNone(self.resolve("refs/heads/main"), "scope: local main still exists")
        self.assertIsNotNone(self.resolve("origin/main"), "scope: origin/main is gone")
        lines = self.run_checked()
        self.assertEqual([line for line in lines if LOCAL_MAIN.match(line)], [],
                         "a local main line printed with no local main: %r" % lines)

    def test_a_default_branch_behind_origin_prints_the_pull_line_and_no_local_main_line(self):
        self.advance_origin_main(commits=2)
        vcs(self.primary, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
        main_before = self.resolve("refs/heads/main")
        self.assertEqual(vcs(self.primary, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip(), "main",
                         "scope: the primary checkout is not on main")
        self.assertEqual(self.resolve("origin/HEAD"), main_before, "scope: origin/HEAD does not name the stale origin/main")
        lines = self.run_checked()
        behind = [found.group(1) for found in map(DEFAULT_BEHIND.match, lines) if found]
        self.assertEqual(behind, ["2"], "want one pull line saying main is 2 commits behind origin/main, got %r" % lines)
        self.assertEqual([line for line in lines if LOCAL_MAIN.match(line)], [],
                         "a local main line printed beside the pull line for the same branch: %r" % lines)
        # The default branch gets its pull line and no neutral base line: the neutral line is for another branch only.
        behind_lines = [line for line in lines if "behind origin/main" in line]
        self.assertEqual(len(behind_lines), 1, "the default branch prints more than its pull line: %r" % behind_lines)
        self.assertEqual(self.resolve("refs/heads/main"), main_before, "the session start moved local main")

    def test_a_lane_checkout_behind_origin_main_prints_one_neutral_base_line(self):
        self.advance_origin_main(commits=2)
        self.checkout_lane()
        self.assertEqual(self.resolve("origin/main"), self.head_sha(), "scope: the lane is not at origin/main's stale tip")
        lines = self.run_checked()
        self.assert_one_neutral_base_line(lines, "2")

    def test_a_detached_checkout_behind_origin_main_prints_one_neutral_base_line(self):
        # An agent worktree is detached, so its checkout is not on the default branch: it gets the same neutral line.
        self.advance_origin_main(commits=2)
        vcs(self.primary, "checkout", "-q", "--detach")
        self.assertEqual(self.resolve("origin/main"), self.head_sha(), "scope: the detached checkout is not at origin/main's stale tip")
        lines = self.run_checked()
        self.assert_one_neutral_base_line(lines, "2")

    def test_a_lane_checkout_whose_fetch_fails_prints_no_neutral_base_line(self):
        # Control: an earlier fetch put origin/main ahead of the lane, then this refresh fails. A count against that ref
        # would read as fresh, so no base line may print. The refresh's own did-not-run line may print.
        self.advance_origin_main(commits=2)
        self.checkout_lane()
        vcs(self.primary, "fetch", "-q", "origin")
        self.assertNotEqual(self.resolve("origin/main"), self.head_sha(), "scope: origin/main is not ahead of the lane")
        vcs(self.primary, "remote", "set-url", "origin", os.path.join(self.root, "missing.git"))
        lines = self.run_checked()
        self.assertEqual(neutral_base_lines(lines), [], "a base line printed although the refresh failed: %r" % lines)

    # The watchdog: when the fetch returns first, the hook's TERM must end the watchdog's sleep.

    def make_fetch_stall_shim(self, witness, seconds):
        """A folder whose `git fetch` waits, up to 10 seconds, until a `sleep <seconds>` process runs, writes that process's pid
        to `witness`, and returns 0 at once. The fetch returns first, so the hook's TERM is what must end the sleep.
        Every other git call runs the real git."""
        real = shutil.which("git")
        folder = os.path.join(self.root, "stall-shim")
        os.makedirs(folder)
        script = os.path.join(folder, "git")
        lines = [
            "#!/bin/sh",
            'if [ "$1" = fetch ]; then',
            "  i=0",
            "  while [ $i -lt 200 ]; do",
            "    found=$(ps -eo pid=,args= | awk '$2 == \"sleep\" && $3 == \"%d\" && NF == 3 { print $1 }')" % seconds,
            '    if [ -n "$found" ]; then printf \'%s\\n\' "$found" > "' + witness + '"; exit 0; fi',
            "    i=$((i + 1))",
            "    sleep 0.05",
            "  done",
            "  exit 0",
            "fi",
            'exec "' + real + '" "$@"',
        ]
        with open(script, "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
        os.chmod(script, 0o755)
        return folder

    @staticmethod
    def sleep_pids(seconds):
        """The pids of the processes whose command line is exactly `sleep <seconds>`, as ps lists them now."""
        answer = subprocess.run(["ps", "-eo", "pid=,args="], capture_output=True, text=True, timeout=60)
        return [fields[0] for fields in (line.split() for line in answer.stdout.splitlines())
                if fields[1:] == ["sleep", str(seconds)]]

    @unittest.skipIf(os.name == "nt", "the reap check reads POSIX ps and the sh git stub, which Windows does not run")
    def test_the_watchdog_sleep_is_gone_when_the_fetch_returns_first(self):
        """The watchdog's sleep is longer than the hang guard, so a sleep the hook did not end would still run when the guard
        ends the wait. The wait is on that pid's exit (still_running polls until it is gone), not on a fixed pause."""
        seconds = HANG_GUARD * 3
        witness = os.path.join(self.root, "sleep-seen")
        folder = self.make_fetch_stall_shim(witness, seconds)
        self.run_checked(path_dir=folder, fetch_timeout=str(seconds))
        self.assertTrue(os.path.exists(witness),
                        "scope: the watchdog's sleep %d never ran while the fetch held, so the case proves nothing" % seconds)
        with open(witness, encoding="utf-8") as handle:
            pids = handle.read().split()
        self.assertTrue(pids, "scope: the witness names no pid")
        self.addCleanup(self.stop_sleeps, pids, seconds)
        left = still_running(pids)
        self.assertEqual(left, [], "the watchdog's sleep %d still runs %d s after the hook returned: pid %r"
                         % (seconds, HANG_GUARD, left))

    @staticmethod
    def stop_sleeps(pids, seconds):
        """Ends any of the given pids that still run `sleep <seconds>`, so a red run leaves no sleep behind."""
        for pid in sorted(set(pids) & set(SessionStartFetchTests.sleep_pids(seconds))):
            os.kill(int(pid), signal.SIGTERM)

    # No prune: the refresh fetches origin/main alone, so every other remote-tracking ref stays as it was.

    def test_the_refresh_keeps_the_remote_ref_of_a_branch_deleted_on_origin(self):
        vcs(self.primary, "branch", "-q", "feature")
        vcs(self.primary, "push", "-q", "origin", "feature")
        vcs(self.origin_repo, "branch", "-q", "-D", "feature")
        self.checkout_lane()
        self.assertIsNotNone(self.resolve("origin/feature"), "scope: origin/feature is not set")
        self.assertIsNotNone(self.resolve("refs/heads/feature"), "scope: local feature is not set")
        self.run_checked()
        self.assertIsNotNone(self.resolve("origin/feature"),
                             "the refresh pruned origin/feature: it ran a whole-origin prune")
        self.assertIsNotNone(self.resolve("refs/heads/feature"), "the refresh removed the local branch")

    # Cost: the refresh writes only git's own refs, objects and FETCH_HEAD; the hook is wired at session start only.

    def test_the_refresh_writes_only_git_s_own_refs_objects_and_fetch_head(self):
        fresh = self.advance_origin_main()
        self.checkout_lane()
        before = self.snapshot()
        self.run_checked()
        after = self.snapshot()
        self.assertEqual(self.resolve("origin/main"), fresh, "scope: the refresh did not run")
        changed = sorted(name.replace(os.sep, "/") for name in set(before) | set(after)
                         if before.get(name) != after.get(name))
        allowed = (".git/FETCH_HEAD", ".git/packed-refs", ".git/refs/", ".git/objects/", ".git/logs/refs/remotes/")
        stray = [name for name in changed if not name.startswith(allowed)]
        self.assertEqual(stray, [], "the refresh wrote files other than git's refs, objects and FETCH_HEAD: %r" % stray)

    def test_session_start_is_wired_to_session_start_only(self):
        with open(os.path.join(HERE, "..", "settings.json"), encoding="utf-8") as handle:
            hooks = json.load(handle)["hooks"]

        def commands(node):
            if isinstance(node, dict):
                for key, value in node.items():
                    if key == "command" and isinstance(value, str):
                        yield value
                    else:
                        yield from commands(value)
            elif isinstance(node, list):
                for value in node:
                    yield from commands(value)

        def wired(event):
            return [text for text in commands(hooks.get(event, [])) if "session_start" in text]

        self.assertTrue(wired("SessionStart"), "scope: SessionStart runs no session_start hook")
        for event in ("UserPromptSubmit", "PreToolUse"):
            self.assertEqual(wired(event), [], "session_start is wired to %s" % event)

    # The repo's record branch (lint/layout.py record_branch): the extras key "record-branch" names it, else "roadmap". The
    # start names it in the same ls-remote and fetch as origin/main, and only when origin lists it.
    RECORD_KEY = "record-branch"
    RECORD_DEFAULT = "roadmap"

    def put_origin_branch(self, name, message):
        """A commit on origin's `name`, made inside the bare, so this checkout's tracking refs move only on a fetch. Its tree
        and its parent are origin's main, so `name` may be main itself, moved on by one commit. Returns its sha."""
        tree = vcs(self.origin_repo, "rev-parse", "main^{tree}").stdout.strip()
        parent = vcs(self.origin_repo, "rev-parse", "refs/heads/main").stdout.strip()
        made = vcs(self.origin_repo, "commit-tree", tree, "-p", parent, "-m", message).stdout.strip()
        vcs(self.origin_repo, "update-ref", "refs/heads/" + name, made)
        return made

    def test_the_default_record_branch_rides_the_one_fetch_when_origin_lists_it(self):
        self.write_extras({})
        made = self.put_origin_branch(self.RECORD_DEFAULT, "default record")
        self.assertIsNone(self.resolve("refs/remotes/origin/" + self.RECORD_DEFAULT),
                          "scope: this checkout already tracks origin/%s" % self.RECORD_DEFAULT)
        _, starts = self.run_traced()
        self.assertEqual(self.resolve("refs/remotes/origin/" + self.RECORD_DEFAULT), made,
                         "the start did not fetch origin/roadmap, the record branch of a repo with no extras key")
        self.assertEqual(len(self.ls_remote_starts(starts)), 1, "want one ls-remote, got %r" % starts)
        self.assert_one_origin_main_fetch(starts, record=self.RECORD_DEFAULT)

    def test_the_record_branch_key_names_the_branch_fetched_and_not_roadmap(self):
        self.write_extras({self.RECORD_KEY: "records-x"})
        made = self.put_origin_branch("records-x", "record")
        self.put_origin_branch(self.RECORD_DEFAULT, "default record, which the key does not name")
        self.assertIsNone(self.resolve("refs/remotes/origin/records-x"),
                          "scope: this checkout already tracks origin/records-x")
        _, starts = self.run_traced()
        self.assertEqual(self.resolve("refs/remotes/origin/records-x"), made,
                         "the start did not fetch origin/records-x, the branch the record-branch key names")
        self.assertIsNone(self.resolve("refs/remotes/origin/" + self.RECORD_DEFAULT),
                          "the start fetched roadmap, though the record-branch key names records-x")
        self.assertEqual(len(self.ls_remote_starts(starts)), 1, "want one ls-remote, got %r" % starts)
        self.assert_one_origin_main_fetch(starts, record="records-x")

    def test_a_record_branch_origin_lacks_never_fails_the_fetch_or_falls_back_to_roadmap(self):
        self.write_extras({self.RECORD_KEY: "records-x"})
        self.put_origin_branch(self.RECORD_DEFAULT, "default record, which the key does not name")
        main_tip = self.put_origin_branch("main", "origin main moves on")
        self.assertNotEqual(self.resolve("refs/remotes/origin/main"), main_tip,
                            "scope: this checkout already tracks origin's new main")
        lines, starts = self.run_traced()
        self.assertEqual(self.resolve("refs/remotes/origin/main"), main_tip,
                         "the start did not refresh origin/main, though origin lacks the record branch the key names")
        self.assertEqual([line for line in lines if "did not run" in line], [],
                         "the refresh did not run when origin lacks the record branch: %r" % lines)
        self.assertIsNone(self.resolve("refs/remotes/origin/records-x"),
                          "the start made a tracking ref for records-x, which origin lacks")
        self.assertIsNone(self.resolve("refs/remotes/origin/" + self.RECORD_DEFAULT),
                          "the start fetched roadmap, though the record-branch key names records-x")
        self.assertEqual(len(self.ls_remote_starts(starts)), 1, "want one ls-remote, got %r" % starts)
        self.assert_one_origin_main_fetch(starts)

    def test_an_extras_key_that_is_no_branch_name_refreshes_main_and_stable_and_fetches_no_record_branch(self):
        self.write_extras({self.RECORD_KEY: "roadmap fork"})
        stable = self.put_origin_branch("stable", "stable")
        self.put_origin_branch(self.RECORD_DEFAULT, "default record")
        main_tip = self.put_origin_branch("main", "origin main moves on")
        self.assertNotEqual(self.resolve("refs/remotes/origin/main"), main_tip,
                            "scope: this checkout already tracks origin's new main")
        self.assertIsNone(self.resolve("refs/remotes/origin/stable"), "scope: this checkout already tracks origin/stable")
        lines, starts = self.run_traced()
        self.assertEqual(self.resolve("refs/remotes/origin/main"), main_tip,
                         "the start did not refresh origin/main when the record-branch key is no branch name")
        self.assertEqual(self.resolve("refs/remotes/origin/stable"), stable,
                         "the start did not refresh origin/stable when the record-branch key is no branch name")
        self.assertIsNone(self.resolve("refs/remotes/origin/" + self.RECORD_DEFAULT),
                          "the start fetched roadmap for a record-branch key that names no branch")
        self.assertEqual([line for line in lines if "did not run" in line], [],
                         "the refresh did not run for a record-branch key that is no branch name: %r" % lines)
        fetches = self.fetch_starts(starts)
        self.assertEqual(len(fetches), 1, "want one git fetch, got %r" % starts)
        names = [token for token in fetches[0].split()[1:] if not token.startswith("-")]
        self.assertEqual(sorted(names[1:]), sorted(["+refs/heads/main:refs/remotes/origin/main",
                                                    "+refs/heads/stable:refs/remotes/origin/stable"]),
                         "the fetch names a refspec the record-branch key does not allow: %r" % fetches[0])

    def test_an_unreadable_extras_file_refreshes_main_and_fetches_no_record_branch(self):
        self.put(os.path.join(self.primary, ".claude", "layout-extras.json"), "{broken\n")
        self.put_origin_branch(self.RECORD_DEFAULT, "default record")
        main_tip = self.put_origin_branch("main", "origin main moves on")
        self.assertNotEqual(self.resolve("refs/remotes/origin/main"), main_tip,
                            "scope: this checkout already tracks origin's new main")
        lines, starts = self.run_traced()
        self.assertEqual(self.resolve("refs/remotes/origin/main"), main_tip,
                         "the start did not refresh origin/main when the extras file is unreadable")
        self.assertIsNone(self.resolve("refs/remotes/origin/" + self.RECORD_DEFAULT),
                          "the start fetched roadmap from an extras file it cannot read")
        self.assertEqual([line for line in lines if "did not run" in line], [],
                         "the refresh did not run when the extras file is unreadable: %r" % lines)
        self.assert_one_origin_main_fetch(starts)

    # The record branch never stops the refresh of main and stable. A failed combined fetch is retried once without the
    # record refspec, and only a retry that also fails is a refresh that did not run. Each case below makes the combined
    # fetch fail on the record ref alone.

    def test_a_stale_nested_record_ref_does_not_stop_the_main_refresh(self):
        self.write_extras({self.RECORD_KEY: "records-x"})
        self.put_origin_branch("records-x", "record")
        main_tip = self.put_origin_branch("main", "origin main moves on")
        stable_tip = self.put_origin_branch("stable", "origin stable")
        vcs(self.primary, "update-ref", "refs/remotes/origin/records-x/x", self.head_sha())
        self.assertNotEqual(self.resolve("refs/remotes/origin/main"), main_tip,
                            "scope: this checkout already tracks origin's new main")
        self.assertIsNone(self.resolve("refs/remotes/origin/stable"), "scope: this checkout already tracks origin/stable")
        self.assertIsNotNone(self.resolve("refs/remotes/origin/records-x/x"), "scope: the stale nested ref is not set")
        lines = self.run_checked()
        self.assertEqual(self.resolve("refs/remotes/origin/main"), main_tip,
                         "a stale refs/remotes/origin/records-x/x stopped the refresh of origin/main: %r" % lines)
        self.assertEqual(self.resolve("refs/remotes/origin/stable"), stable_tip,
                         "a stale refs/remotes/origin/records-x/x stopped the refresh of origin/stable: %r" % lines)
        self.assertEqual([line for line in lines if "did not run" in line], [],
                         "a stale refs/remotes/origin/records-x/x made the refresh print did-not-run: %r" % lines)

    def test_a_record_fetch_killed_by_the_time_bound_still_refreshes_main_and_stable(self):
        self.write_extras({self.RECORD_KEY: "records-x"})
        self.put_origin_branch("records-x", "record")
        main_tip = self.put_origin_branch("main", "origin main moves on")
        stable_tip = self.put_origin_branch("stable", "origin stable")
        self.assertNotEqual(self.resolve("refs/remotes/origin/main"), main_tip,
                            "scope: this checkout already tracks origin's new main")
        self.assertIsNone(self.resolve("refs/remotes/origin/stable"), "scope: this checkout already tracks origin/stable")
        # Only the fetch that names records-x sleeps past the bound. The ls-remote and the retry name no records-x refspec.
        folder = self.make_git_stub("record-hung-shim", 'case "$*" in fetch*refs/heads/records-x*) sleep 30 ;; esac')
        lines = self.run_checked(path_dir=folder, fetch_timeout="5")
        self.assert_stub_reached(folder, "fetch", "refs/heads/records-x")
        self.assertEqual(self.resolve("refs/remotes/origin/main"), main_tip,
                         "a record fetch killed by the time bound stopped the refresh of origin/main: %r" % lines)
        self.assertEqual(self.resolve("refs/remotes/origin/stable"), stable_tip,
                         "a record fetch killed by the time bound stopped the refresh of origin/stable: %r" % lines)
        self.assertEqual([line for line in lines if "did not run" in line], [],
                         "a record fetch killed by the time bound made the refresh print did-not-run: %r" % lines)

    def test_a_local_record_ref_origin_lacks_is_kept_when_the_refresh_runs(self):
        self.write_extras({self.RECORD_KEY: "records-x"})
        main_tip = self.put_origin_branch("main", "origin main moves on")
        kept = self.head_sha()
        vcs(self.primary, "update-ref", "refs/remotes/origin/records-x", kept)
        self.assertFalse(self.remote_has_ref("refs/heads/records-x"), "scope: origin has records-x")
        self.assertNotEqual(self.resolve("refs/remotes/origin/main"), main_tip,
                            "scope: this checkout already tracks origin's new main")
        lines = self.run_checked()
        self.assertEqual(self.resolve("refs/remotes/origin/main"), main_tip,
                         "scope: the refresh did not run, so a kept ref proves nothing: %r" % lines)
        self.assertEqual(self.resolve("refs/remotes/origin/records-x"), kept,
                         "the refresh dropped the local origin/records-x that origin lacks: %r" % lines)


# The platform's Stop-hook script, trimmed to what the stop-push cases need. The anchor line and the two lines around it
# are verbatim from the platform text (~/.claude/stop-hook-git-check.sh, lines 172-175); the rest is cut.
PLATFORM_ANCHOR = '  unpushed=$(git rev-list "$upstream..HEAD" --count 2>/dev/null) || unpushed=0'
PLATFORM_TEXT = """#!/bin/bash

input=$(cat)

if ! git rev-parse --git-dir >/dev/null 2>&1; then
  exit 0
fi

if [[ -z "$(git remote)" ]]; then
  exit 0
fi

if ! git diff --quiet || ! git diff --cached --quiet; then
  echo "There are uncommitted changes in the repository. Please commit and push these changes to the remote branch." >&2
  exit 2
fi

untracked_files=$(git ls-files --others --exclude-standard)
if [[ -n "$untracked_files" ]]; then
  echo "There are untracked files in the repository. Please commit and push these changes to the remote branch." >&2
  exit 2
fi

current_branch=$(git branch --show-current)
if [[ -n "$current_branch" ]]; then
  if git rev-parse "origin/$current_branch" >/dev/null 2>&1; then
    upstream="origin/$current_branch"
  else
    upstream="origin/HEAD"
  fi

  unpushed=$(git rev-list "$upstream..HEAD" --count 2>/dev/null) || unpushed=0
  if [[ "$unpushed" -gt 0 ]]; then
    if [[ "$upstream" == "origin/$current_branch" ]]; then
      echo "There are $unpushed unpushed commit(s) on branch '$current_branch'. Please push these changes to the remote repository." >&2
    else
      echo "Branch '$current_branch' has $unpushed unpushed commit(s) and no remote branch. Please push these changes to the remote repository." >&2
    fi
    exit 2
  fi
fi

exit 0
"""
STOP_MARKER = "# claude-settings: skip-merged"  # the marker the patch leaves; the platform script holds it once
STOP_CITATION = "owner, page item 464 b, 2026-11-09 13:09 CST"  # the ruling the patch cites


def full_size_text():
    """The trimmed text with 150 comment lines after the shebang, about the size of the platform's own script."""
    filler = "".join("# filler line %03d: the platform script carries its own comment block here\n" % number
                     for number in range(150))
    return PLATFORM_TEXT.replace("#!/bin/bash\n", "#!/bin/bash\n" + filler, 1)


class SessionStartRulingLinesTests(SessionStartAgentWorktreeNoticeTests):
    """The owner's open rulings print once at session start: the hook runs lint/ruled_store.py --session-line on the
    claude-settings clone that the config's pointer names. That clone is a second checkout, with no origin remote (so the
    hook's fetch never runs in it) and with lint/ copied from this repo. The session's own checkout holds no store, so a
    hook that reads the session checkout instead of the clone prints nothing."""

    def make_clone(self, store, main=None):
        """The pointer clone, with origin/roadmap at `store` and, when given, origin/main at `main`. The config's CLAUDE.md
        names it. lint/ is copied from this repo, as tracked_tree lists it."""
        clone = os.path.join(self.root, "clone")
        os.makedirs(clone)
        vcs(clone, "init", "-q", "-b", "main", ".")
        tracked_tree.copy_tracked(clone, "lint")
        # lint/_transcript.py loads hooks/shared_names.py by path; without it an import warns on stderr.
        os.makedirs(os.path.join(clone, "hooks"))
        shutil.copy(os.path.join(HERE, "shared_names.py"), os.path.join(clone, "hooks"))
        shutil.copy(os.path.join(HERE, "utf8_streams.py"), os.path.join(clone, "hooks"))  # the lint tools it runs switch their streams through it in their main block
        vcs(clone, "add", "-A")
        vcs(clone, "commit", "-q", "-m", "claude-settings clone")
        fixture.point_ref(clone, fixture.STORE_REF, store, self.root)
        if main is not None:
            fixture.point_ref(clone, fixture.MAIN_REF, main, self.root)
        with open(os.path.join(self.config, "CLAUDE.md"), "w", encoding="utf-8") as handle:
            handle.write("@%s/CLAUDE.md\n" % clone.replace("\\", "/"))

    def open_store_lines(self):
        """The hook's lines for a store with two open entries and one entry that main's text closes."""
        self.make_clone(
            fixture.ruling_files({
                "ruled-apps-keep": fixture.entry("ruled-apps-keep"),
                "ruled-pending": fixture.entry("ruled-pending", lands_in={"path": "docs/rules.md",
                                                                          "contains": "Rule two: keep the apps."}),
                "ruled-landed": fixture.entry("ruled-landed", lands_in={"path": "docs/rules.md",
                                                                        "contains": "Rule one: keep the apps."}),
            }),
            main={"docs/rules.md": "Rule one: keep the apps.\n"},
        )
        return self.run_hook(source="startup")

    def test_open_entries_print_the_header_at_start(self):
        lines = self.open_store_lines()
        self.assertTrue(any(line.startswith("checkout ") for line in lines),
                        "control: the hook printed no checkout line: %r" % lines)
        heads = [line for line in lines if line.startswith("rulings not on main: ")]
        self.assertEqual(heads, ["rulings not on main: 2 open (0 with no supersedes read yet), newest first"],
                         "the ruled header line is not the one for two open entries: %r" % heads)

    def test_each_open_entry_prints_one_line_and_the_entry_main_closes_does_not(self):
        lines = self.open_store_lines()
        self.assertTrue(any(line.startswith("checkout ") for line in lines),
                        "control: the hook printed no checkout line: %r" % lines)
        listed = sorted(line.split()[0] for line in lines if line.startswith("  ruled-"))
        self.assertEqual(listed, ["ruled-apps-keep", "ruled-pending"],
                         "the entry lines name %r, want the two open entries and not the one closed on main" % listed)

    def test_nothing_prints_when_no_entry_is_open(self):
        self.make_clone(
            fixture.ruling_files({
                "ruled-shut": fixture.entry("ruled-shut", status="closed"),
                "ruled-landed": fixture.entry("ruled-landed", lands_in={"path": "docs/rules.md",
                                                                        "contains": "Rule one: keep the apps."}),
            }),
            main={"docs/rules.md": "Rule one: keep the apps.\n"},
        )
        lines = self.run_hook(source="startup")
        self.assertTrue(any(line.startswith("checkout ") for line in lines),
                        "control: the hook printed no checkout line: %r" % lines)
        noise = [line for line in lines if line.startswith("rulings not on main") or line.startswith("  ruled-")]
        self.assertEqual(noise, [], "the hook printed a ruled line with no open entry: %r" % noise)


class SessionStartStopHookPatchTests(SessionStartAgentWorktreeNoticeTests):
    """The session-start hook patches the platform Stop-hook script once, so its unpushed-commits check skips a
    branch already merged into origin/main. Real git repos, the hook run as the harness runs it. The platform
    script is a fixture file in the config folder, never the live one."""

    def setUp(self):
        super().setUp()
        self.platform = os.path.join(self.config, "stop-hook-git-check.sh")

    def write_platform(self, text):
        with open(self.platform, "wb") as handle:
            handle.write(text.encode("utf-8"))
        os.chmod(self.platform, 0o755)

    def read_platform(self):
        with open(self.platform, "rb") as handle:
            return handle.read()

    def commit_file(self, where, name, text, message):
        self.put(os.path.join(where, name), text)
        vcs(where, "add", "--", name)
        vcs(where, "commit", "-q", "-m", message)
        return vcs(where, "rev-parse", "HEAD").stdout.strip()

    def make_work(self, local_commit=False):
        """A clone whose origin/main holds the feature commit, with origin/HEAD stale at the base commit and no
        origin/feat. The branch `feat` is checked out at that feature commit, which origin/main contains. Returns the
        clone's path."""
        seed = os.path.join(self.root, "seed")
        origin = os.path.join(self.root, "origin.git")
        work = os.path.join(self.root, "work")
        vcs(self.root, "init", "-q", "-b", "main", seed)
        base = self.commit_file(seed, "f.txt", "base\n", "base")
        feature = self.commit_file(seed, "g.txt", "feature\n", "feature work")
        self.commit_file(seed, "h.txt", "main moves on\n", "main moves on")
        vcs(self.root, "clone", "-q", "--bare", seed, origin)
        vcs(self.root, "clone", "-q", origin, work)
        vcs(work, "update-ref", "--no-deref", "refs/remotes/origin/HEAD", base)
        vcs(work, "checkout", "-q", "-b", "feat", feature)
        if local_commit:
            self.commit_file(work, "k.txt", "local work\n", "local work")
        return work

    def run_stop(self, work):
        """The platform script's exit code and stderr, run as the harness runs it: bash, the payload on stdin, in the clone."""
        answer = subprocess.run([sh_exe("bash"), self.platform], input="{}", capture_output=True, text=True,
                                cwd=work, timeout=120)
        return answer.returncode, answer.stderr

    def test_patch_adds_one_block_after_the_anchor(self):
        """One hook run puts one block right after the anchor: the is-ancestor line, the marker, the citation. The lines
        above and below keep their order, and the file keeps its mode."""
        for label, text in (("trimmed", PLATFORM_TEXT), ("full-size", full_size_text())):
            with self.subTest(text=label):
                self.write_platform(text)
                self.run_hook()
                self.assertEqual(self.last_stderr, "", "the hook wrote to stderr: %r" % self.last_stderr)
                patched = self.read_platform().decode("utf-8")
                count = patched.count(STOP_MARKER)
                self.assertEqual(count, 1, "one hook run leaves the skip-merged marker %d times in the platform script, want 1"
                                 % count)
                old, new = text.splitlines(), patched.splitlines()
                at = old.index(PLATFORM_ANCHOR)
                grown = len(new) - len(old)
                self.assertEqual(new[:at + 1], old[:at + 1], "the lines above the anchor changed")
                self.assertEqual(new[at + 1 + grown:], old[at + 1:], "the lines below the inserted block changed")
                block = new[at + 1:at + 1 + grown]
                ancestor = [line for line in block
                            if "unpushed=0" in line and "merge-base --is-ancestor HEAD origin/main" in line]
                self.assertEqual(len(ancestor), 1, "the block holds %d lines that set unpushed=0 on the is-ancestor check, "
                                 "want 1: %r" % (len(ancestor), block))
                self.assertTrue(any(STOP_MARKER in line for line in block), "the block holds no marker line: %r" % block)
                self.assertTrue(any(STOP_CITATION in line for line in block),
                                "the block does not cite the owner ruling: %r" % block)
                if os.name != "nt":
                    self.assertEqual(os.stat(self.platform).st_mode & 0o777, 0o755,
                                     "the patch changed the platform script's mode")

    def test_second_run_inserts_nothing(self):
        """Idempotent: the first run leaves one marker, and a second run leaves the bytes it found."""
        self.write_platform(PLATFORM_TEXT)
        self.run_hook()
        self.assertEqual(self.last_stderr, "", "the first run wrote to stderr: %r" % self.last_stderr)
        first = self.read_platform()
        count = first.decode("utf-8").count(STOP_MARKER)
        self.assertEqual(count, 1, "one hook run leaves the skip-merged marker %d times, want 1" % count)
        self.run_hook()
        self.assertEqual(self.last_stderr, "", "the second run wrote to stderr: %r" % self.last_stderr)
        self.assertEqual(self.read_platform(), first, "a second hook run changed the platform script")

    def test_merged_branch_without_a_remote_branch_exits_zero_after_the_patch(self):
        """A branch whose head origin/main contains, with no origin/feat: the patched check exits 0, not 2."""
        work = self.make_work()
        self.write_platform(PLATFORM_TEXT)
        rc, err = self.run_stop(work)
        # Control: the unpatched text names the merged branch as unpushed, so this fixture reaches the defect.
        self.assertEqual(rc, 2, "control: the unpatched check exits %d for the merged branch, want 2" % rc)
        self.assertIn("has 1 unpushed commit(s) and no remote branch", err,
                      "control: the unpatched check gave another message: %r" % err)
        self.run_hook()
        rc, err = self.run_stop(work)
        self.assertEqual(rc, 0, "after the hook ran, the check exits %d for a branch merged into origin/main, want 0: %r"
                         % (rc, err))
        self.assertEqual(err, "", "after the hook ran, the check still names a merged branch: %r" % err)

    def test_branch_with_a_real_unpushed_commit_still_exits_two_after_the_patch(self):
        """A branch with a commit origin/main lacks: the patch is applied, and the check still exits 2 with its nudge."""
        work = self.make_work(local_commit=True)
        self.write_platform(PLATFORM_TEXT)
        self.run_hook()
        count = self.read_platform().decode("utf-8").count(STOP_MARKER)
        self.assertEqual(count, 1, "the patch is not applied, so the skip-merged marker count is %d, want 1" % count)
        rc, err = self.run_stop(work)
        self.assertEqual(rc, 2, "a branch with a real unpushed commit exits %d after the patch, want 2" % rc)
        self.assertIn("has 2 unpushed commit(s) and no remote branch", err,
                      "the check did not print its unpushed nudge: %r" % err)

    def test_changed_platform_text_is_left_alone_and_one_line_says_so(self):
        """The anchor changed or doubled, or the file is empty: the file stays byte-identical, and the hook prints one
        line saying the patch was not applied because the platform text changed."""
        self.assertEqual(PLATFORM_TEXT.count(PLATFORM_ANCHOR), 1,
                         "fixture setup failed: the anchor is not once in the trimmed text")
        baseline = self.run_hook()  # no platform file yet, so these are the baseline lines
        self.assertTrue(any(line.startswith("checkout ") for line in baseline),
                        "the hook printed no checkout line: %r" % baseline)
        variants = (
            ("anchor token changed", PLATFORM_TEXT.replace("--count ", "--number ", 1)),
            ("anchor twice", PLATFORM_TEXT.replace(PLATFORM_ANCHOR + "\n", PLATFORM_ANCHOR + "\n" + PLATFORM_ANCHOR + "\n", 1)),
            ("empty file", ""),
        )
        for label, text in variants:
            with self.subTest(variant=label):
                self.write_platform(text)
                before = self.read_platform()
                lines = self.run_hook()
                self.assertEqual(self.read_platform(), before, "the hook changed the platform script (%s)" % label)
                extra = [line for line in lines if line not in baseline]
                self.assertEqual(len(extra), 1, "want one line saying the patch was not applied (%s), got %r" % (label, extra))
                self.assertIn("not applied", extra[0], "the line does not say the patch was not applied: %r" % extra[0])
                self.assertIn("changed", extra[0], "the line does not say the platform text changed: %r" % extra[0])
                self.assertEqual(self.last_stderr, "", "the hook wrote to stderr (%s): %r" % (label, self.last_stderr))

    def test_control_missing_platform_file_stays_silent(self):
        """Control: with no platform file the hook writes nothing, prints nothing about the
        patch and exits 0. It guards the new step's silence."""
        lines = self.run_hook()
        self.assertFalse(os.path.exists(self.platform), "the hook created the platform script")
        noise = [line for line in lines if STOP_MARKER in line or "not applied" in line or "stop-hook" in line]
        self.assertEqual(noise, [], "the hook printed about a missing platform script: %r" % noise)
        self.assertEqual(self.last_stderr, "", "the hook wrote to stderr: %r" % self.last_stderr)


# The freshness line for the pointer checkout, once origin has a stable branch (the pin follows it; decision
# merge-reinstalls-from-main). A pin behind origin/stable is counted against it. A pin at its tip counts as on main.
# With no origin/stable the count stays against origin/main, as before stable existed.
STALE_LINE = re.compile(r"^claude-settings: .+ is (\d+) commits behind (origin/\S+); global rules and hooks are stale$")


class SessionStartStableFreshnessTests(GitFixtureMixin, SessionStartAgentWorktreeNoticeTests):
    """The primary checkout is the pointer, detached or on main, with a local origin. Each case fixes what origin's
    main and stable hold, then runs the hook once and reads its stale line."""

    # The 51-worktree case builds 51 worktrees; this class does not repeat it.
    test_no_notice_at_fifty_and_one_notice_at_fifty_one = None

    def setUp(self):
        super().setUp()
        self.origin_repo = os.path.join(self.root, "origin.git")
        vcs(self.root, "init", "-q", "--bare", "-b", "main", "origin.git")
        vcs(self.primary, "remote", "add", "origin", self.origin_repo)
        vcs(self.primary, "push", "-q", "origin", "main")
        self.put(os.path.join(self.config, "CLAUDE.md"), "@%s/CLAUDE.md\n" % self.primary.replace("\\", "/"))

    def other_commit(self, message, refspec):
        """Another clone commits once and pushes HEAD to `refspec` on origin. Returns the new commit's sha."""
        other = os.path.join(self.root, "other")
        if not os.path.isdir(other):
            vcs(self.root, "clone", "-q", self.origin_repo, other)
        vcs(other, "commit", "-q", "--allow-empty", "-m", message)
        vcs(other, "push", "-q", "origin", "HEAD:%s" % refspec)
        return vcs(other, "rev-parse", "HEAD").stdout.strip()

    def stale_lines(self, lines):
        return [(found.group(1), found.group(2)) for found in map(STALE_LINE.match, lines) if found]

    def test_a_pin_behind_origin_stable_prints_the_count_against_origin_stable(self):
        stable = self.other_commit("stable", "stable")
        self.other_commit("main moves on", "main")
        vcs(self.primary, "checkout", "-q", "--detach")
        self.assertIsNone(self.resolve("origin/stable"), "scope: the primary already holds origin/stable")
        self.assertEqual(self.resolve("origin/main"), self.resolve("main"), "scope: the hook's fetch already moved origin/main")
        lines = self.run_hook()
        self.assertEqual(self.resolve("origin/stable"), stable, "the hook did not fetch origin's stable")
        self.assertEqual(self.stale_lines(lines), [("1", "origin/stable")],
                         "want one stale line counting the pin 1 behind origin/stable, got %r" % lines)

    def test_a_pin_at_origin_stable_tip_counts_as_main_and_prints_no_stale_line(self):
        stable = self.other_commit("stable", "stable")
        self.other_commit("main moves on", "main")
        vcs(self.primary, "fetch", "-q", "origin", "stable")
        vcs(self.primary, "checkout", "-q", "--detach", stable)
        self.assertEqual(self.head_sha(), self.resolve("origin/stable"), "scope: the pin is not at origin/stable")
        self.assertEqual(self.resolve("origin/main"), self.resolve("main"), "scope: the hook's fetch already moved origin/main")
        lines = self.run_hook()
        self.assert_hook_ran(lines)
        self.assertEqual(vcs(self.primary, "rev-list", "--count", "HEAD..origin/main").stdout.strip(), "1",
                         "scope: origin/main is not one commit past the pin after the hook's fetch")
        self.assertEqual([line for line in lines if "not main" in line], [],
                         "the pin at origin/stable's tip printed a pointer-not-main line: %r" % lines)
        self.assertEqual(self.stale_lines(lines), [],
                         "the pin at origin/stable's tip printed a stale line: %r" % lines)
        # The pin follows origin/stable and counts as main, so origin/main being ahead of it is no reason for a base line.
        self.assertEqual(neutral_base_lines(lines), [],
                         "the pin at origin/stable's tip printed a base line against origin/main: %r" % lines)

    def test_no_origin_stable_counts_the_pin_behind_origin_main(self):
        # Characterization of the fallback (the builder's; a reviewer rules on it): with no origin/stable the stale
        # line counts main..origin/main, as it did before stable existed.
        self.other_commit("main one", "main")
        self.other_commit("main two", "main")
        self.assertIsNone(self.resolve("origin/stable"), "scope: origin has a stable branch")
        self.assertEqual(self.resolve("origin/main"), self.resolve("main"), "scope: the hook's fetch already moved origin/main")
        lines = self.run_hook()
        self.assertEqual(self.stale_lines(lines), [("2", "origin/main")],
                         "want one stale line counting main 2 behind origin/main, got %r" % lines)

    def test_under_ref_main_the_stale_line_counts_against_origin_main_though_stable_exists(self):
        # CLAUDE_SETTINGS_REF=main, the recovery, makes main the ref the pin follows, so the count is against origin/main,
        # even though origin has a stable branch that the pin sits at.
        vcs(self.primary, "push", "-q", "origin", "main:refs/heads/stable")
        vcs(self.primary, "checkout", "-q", "--detach")
        pin = self.head_sha()
        self.assertEqual(self.resolve("origin/stable"), pin, "scope: origin/stable is not the pin's commit")
        main_next = self.other_commit("main moves on", "main")
        self.assertNotEqual(main_next, pin, "scope: origin's main did not move past the pin")
        lines = self.run_hook(ref="main")
        self.assertEqual(self.resolve("origin/main"), main_next, "scope: the hook did not fetch origin's main")
        self.assertEqual(self.stale_lines(lines), [("1", "origin/main")],
                         "under CLAUDE_SETTINGS_REF=main want one stale line counting the pin 1 behind origin/main, got %r" % lines)

    # A pin detached at an ancestor of origin/stable's tip is a stalled pin, not an off-main checkout. The cause is usually a
    # settings.json the app rewrote, which blocks the move, so its line says so. These cases build that pin: it is neither
    # local main, origin/main nor origin/stable, and the hook has origin/stable already (the line runs no fetch of its own).

    def track_settings(self, text):
        """A settings.json with `text` in main and on origin, before any stable commit is made from it."""
        self.put(os.path.join(self.primary, "settings.json"), text)
        vcs(self.primary, "add", "--", "settings.json")
        self.commit("settings.json")
        vcs(self.primary, "push", "-q", "origin", "main")

    def stalled_pin(self, behind, settings=None):
        """Detaches the primary `behind` commits before origin/stable's tip, at a commit that is not on main. With `settings`,
        a tracked settings.json with that text is in the tree, clean. Checks the fixture itself, so a bad setup never reads
        as a hook result."""
        if settings is not None:
            self.track_settings(settings)
        pin = self.other_commit("stalled pin", "stable")
        for step in range(behind):
            self.other_commit("stable moves on %d" % step, "stable")
        vcs(self.primary, "fetch", "-q", "origin", "stable")
        vcs(self.primary, "checkout", "-q", "--detach", pin)
        self.assertEqual(self.head_sha(), pin, "scope: the primary is not at the pin")
        self.assertNotIn(pin, (self.resolve("main"), self.resolve("origin/main"), self.resolve("origin/stable")),
                         "scope: the pin is local main, origin/main or origin/stable's tip")
        self.assertEqual(vcs(self.primary, "rev-list", "--count", "HEAD..origin/stable").stdout.strip(), str(behind),
                         "scope: origin/stable is not %d commits past the pin" % behind)
        self.assertEqual(vcs(self.primary, "rev-list", "--count", "origin/stable..HEAD").stdout.strip(), "0",
                         "scope: the pin is not an ancestor of origin/stable")
        self.assertEqual(vcs(self.primary, "status", "--porcelain", "--untracked-files=no").stdout, "",
                         "scope: the pin is not clean")
        return pin

    def behind_lines(self, lines):
        return [line for line in lines if "behind stable" in line]

    def assert_hook_ran(self, lines):
        # Without the checkout line, "prints nothing" would pass for a hook that never ran.
        self.assertTrue(any(line.startswith("checkout ") for line in lines), "the hook printed no checkout line: %r" % lines)

    def test_a_pin_behind_origin_stable_with_a_clean_settings_json_says_how_far_behind_and_names_no_file(self):
        self.stalled_pin(3, settings='{"a": 1}\n')
        # A changed file other than settings.json is no reason for the settings.json note.
        self.put(os.path.join(self.primary, "f.txt"), "edited\n")
        lines = self.run_hook()
        self.assert_hook_ran(lines)
        found = self.behind_lines(lines)
        self.assertEqual(len(found), 1, "want one behind-stable line for a pin 3 commits behind origin/stable, got %r" % lines)
        self.assertRegex(found[0], r"^claude-settings: .+ is behind stable by 3 commits; global rules and hooks are stale$")
        self.assertEqual([line for line in lines if "not main" in line], [], "the stalled pin also printed an off-main line: %r" % lines)
        self.assertEqual(self.stale_lines(lines), [], "the stalled pin also printed a stale line against origin: %r" % lines)

    def test_a_pin_behind_origin_stable_with_a_modified_settings_json_names_the_file(self):
        self.stalled_pin(1, settings='{"a": 1}\n')
        self.put(os.path.join(self.primary, "settings.json"), '{"a": 2}\n')
        self.assertEqual(vcs(self.primary, "status", "--porcelain", "--untracked-files=no").stdout, " M settings.json\n",
                         "scope: settings.json is not the one modified file")
        lines = self.run_hook()
        self.assert_hook_ran(lines)
        found = self.behind_lines(lines)
        self.assertEqual(len(found), 1, "want one behind-stable line for a pin 1 commit behind origin/stable, got %r" % lines)
        self.assertRegex(found[0], r"^claude-settings: .+ is behind stable by 1 commits")
        self.assertIn("settings.json", found[0], "the line does not name the modified settings.json: %r" % found[0])
        self.assertEqual([line for line in lines if "not main" in line], [], "the stalled pin also printed an off-main line: %r" % lines)

    # A save that only reordered the keys is restored by merge/install_from_main.sh, so the line has nothing to name. The line
    # reads the file with python3, as the helper does; a host without it prints the note, so these two cases skip there.

    @unittest.skipUnless(shutil.which("python3"), "the hook compares the saved file with python3")
    def test_a_pin_behind_origin_stable_with_a_reordered_settings_json_names_no_file(self):
        self.stalled_pin(2, settings='{"a": 1, "b": [1, 2]}\n')
        self.put(os.path.join(self.primary, "settings.json"), '{"b": [1, 2], "a": 1}\n')
        self.assertEqual(vcs(self.primary, "status", "--porcelain", "--untracked-files=no").stdout, " M settings.json\n",
                         "scope: settings.json is not the one modified file")
        lines = self.run_hook()
        self.assert_hook_ran(lines)
        found = self.behind_lines(lines)
        self.assertEqual(len(found), 1, "want one behind-stable line for a pin 2 commits behind origin/stable, got %r" % lines)
        self.assertRegex(found[0], r"^claude-settings: .+ is behind stable by 2 commits; global rules and hooks are stale$",
                         "a settings.json that only reordered its keys is named in the line: %r" % found[0])

    @unittest.skipUnless(shutil.which("python3"), "the hook compares the saved file with python3")
    def test_a_pin_behind_origin_stable_with_a_reordered_settings_json_and_another_change_names_the_file(self):
        # The control: the helper restores a reordered file only when it is the pin's one change, so with a second
        # modified file the move is refused and settings.json is still worth naming.
        self.stalled_pin(2, settings='{"a": 1, "b": [1, 2]}\n')
        self.put(os.path.join(self.primary, "settings.json"), '{"b": [1, 2], "a": 1}\n')
        self.put(os.path.join(self.primary, "f.txt"), "edited\n")
        self.assertEqual(vcs(self.primary, "status", "--porcelain", "--untracked-files=no").stdout, " M f.txt\n M settings.json\n",
                         "scope: the pin is not modified in settings.json and f.txt only")
        lines = self.run_hook()
        self.assert_hook_ran(lines)
        found = self.behind_lines(lines)
        self.assertEqual(len(found), 1, "want one behind-stable line for a pin 2 commits behind origin/stable, got %r" % lines)
        self.assertIn("settings.json", found[0], "the line does not name the modified settings.json: %r" % found[0])

    def test_a_pin_at_origin_stable_tip_with_a_modified_settings_json_prints_nothing_about_stable(self):
        self.track_settings('{"a": 1}\n')
        stable = self.other_commit("stable", "stable")
        vcs(self.primary, "fetch", "-q", "origin", "stable")
        vcs(self.primary, "checkout", "-q", "--detach", stable)
        self.put(os.path.join(self.primary, "settings.json"), '{"a": 2}\n')
        self.assertEqual(self.head_sha(), self.resolve("origin/stable"), "scope: the pin is not at origin/stable's tip")
        self.assertNotEqual(self.head_sha(), self.resolve("main"), "scope: the pin is local main, so the stable test is not the one that matches")
        self.assertEqual(vcs(self.primary, "status", "--porcelain", "--untracked-files=no").stdout, " M settings.json\n",
                         "scope: settings.json is not the one modified file")
        lines = self.run_hook()
        self.assert_hook_ran(lines)
        self.assertEqual(self.behind_lines(lines), [], "the pin at origin/stable's tip printed a behind-stable line: %r" % lines)
        self.assertEqual([line for line in lines if "not main" in line], [], "the pin at origin/stable's tip printed an off-main line: %r" % lines)

    def test_a_pin_off_origin_stables_history_still_prints_the_off_main_line(self):
        # The control for the stalled-pin line: a commit that origin/stable does not hold is off main, as before.
        self.other_commit("stable", "stable")
        vcs(self.primary, "fetch", "-q", "origin", "stable")
        vcs(self.primary, "checkout", "-q", "--detach")
        self.commit("local only")
        pin = self.head_sha()
        self.assertEqual(vcs(self.primary, "rev-list", "--count", "origin/stable..HEAD").stdout.strip(), "1",
                         "scope: the pin is an ancestor of origin/stable")
        self.assertNotIn(pin, (self.resolve("main"), self.resolve("origin/main"), self.resolve("origin/stable")),
                         "scope: the pin is local main, origin/main or origin/stable's tip")
        lines = self.run_hook()
        self.assert_hook_ran(lines)
        self.assertEqual(self.behind_lines(lines), [], "a pin that origin/stable does not hold printed a behind-stable line: %r" % lines)
        self.assertTrue(any("is on a detached HEAD, not main" in line for line in lines), "no off-main line for it: %r" % lines)

    def test_under_ref_main_a_pin_behind_origin_stable_still_prints_the_off_main_line(self):
        # CLAUDE_SETTINGS_REF=main makes main the ref the pin follows, so a pin behind stable is behind nothing it follows.
        self.stalled_pin(2)
        lines = self.run_hook(ref="main")
        self.assert_hook_ran(lines)
        self.assertEqual(self.behind_lines(lines), [], "under CLAUDE_SETTINGS_REF=main the pin got a behind-stable line: %r" % lines)
        self.assertTrue(any("is on a detached HEAD, not main" in line for line in lines), "no off-main line under CLAUDE_SETTINGS_REF=main: %r" % lines)


class SessionStartEntryTests(SessionStartAgentWorktreeNoticeTests):
    """The SessionStart entry that runs session_start.sh fires on a clear."""

    def test_the_entry_that_runs_the_hook_fires_on_clear(self):
        with open(os.path.join(HERE, "..", "settings.json"), encoding="utf-8") as handle:
            entries = json.load(handle)["hooks"]["SessionStart"]
        runs = [e for e in entries if any("session_start" in h.get("command", "") for h in e.get("hooks", []))]
        self.assertTrue(runs, "scope: no SessionStart entry runs session_start.sh")
        matchers = [e.get("matcher", "") for e in runs]
        self.assertTrue(any(re.fullmatch(m or ".*", "clear") for m in matchers),
                        "no SessionStart entry that runs session_start.sh fires on clear: matchers %r" % (matchers,))


class SessionStartRolePickTests(unittest.TestCase):
    """The tier line's "No parent" sentence tells a session with no parent which role to pick: lane for one line of work,
    coordinator for a standing build (rule roles-pick-mode-from-request; decision session-tiers, the session roles). Solo and
    one lane collapsed into lane, so that sentence names neither, and the Session roles bullet of that record names each role
    word the sentence names. It reads the hook's text and the record's text, so no repo fixture is built."""

    SESSION_ROLES_RECORD = os.path.join(HERE, "..", "docs", "decisions", "session-tiers.md")
    ROLE_BULLET = "- **Session roles**"  # the bullet that opens the session roles in that record
    ROLE_WORDS = ("coordinator", "lane")  # the role words the No parent sentence is checked for
    SOLO_SHAPES = (("solo", r"\bsolo\b"), ("one lane", r"\bone[ -]lane\b"))  # the shapes that collapsed into lane

    @staticmethod
    def names(text, pattern):
        """True when the regex matches the text, ignoring case. The pattern carries its own word edges."""
        return re.search(pattern, text, re.IGNORECASE) is not None

    @staticmethod
    def no_parent_sentences(line):
        """The sentences of the line that start with "No parent". A sentence that only contains those words does not count."""
        return [s for s in sentences(line) if re.match(r"No parent\b", s) is not None]

    @staticmethod
    def session_roles_bullets(text):
        """The lines of the text that start with the Session roles bullet. An indented sub-bullet does not start with it."""
        return [line for line in text.splitlines() if line.startswith(SessionStartRolePickTests.ROLE_BULLET)]

    def no_parent_sentence(self):
        """The one sentence of the tier line that starts "No parent". Asserts that scope before any content."""
        found = self.no_parent_sentences(hook_role_line())
        self.assertEqual(len(found), 1, "expected one sentence starting No parent, found %d: %r" % (len(found), found))
        return found[0]

    def session_roles_bullet(self):
        """The one Session roles bullet of the session roles record. Asserts that scope before any content."""
        with open(self.SESSION_ROLES_RECORD, encoding="utf-8") as handle:
            found = self.session_roles_bullets(handle.read())
        self.assertEqual(len(found), 1, "expected one Session roles bullet in the session roles record, found %d: %r" % (len(found), found))
        return found[0]

    # decision session-tiers (the session roles): solo and one lane collapsed into lane, so the No parent sentence names neither
    def test_the_no_parent_sentence_names_neither_solo_nor_one_lane(self):
        sentence = self.no_parent_sentence()
        for word, pattern in self.SOLO_SHAPES:
            with self.subTest(word=word):
                self.assertFalse(self.names(sentence, pattern), "the No parent sentence names %r: %r" % (word, sentence))

    # rule roles-pick-mode-from-request: a standing build picks coordinator, else lane
    def test_the_no_parent_sentence_names_coordinator_lane_and_standing_build(self):
        sentence = self.no_parent_sentence()
        for word in ("coordinator", "lane", "standing build"):
            with self.subTest(word=word):
                self.assertTrue(self.names(sentence, r"\b%s\b" % word), "the No parent sentence does not name %r: %r" % (word, sentence))

    # decision session-tiers (the session roles): each role word the sentence names is one the record's bullet names too
    def test_every_role_word_the_no_parent_sentence_names_is_in_the_session_roles_bullet(self):
        bullet = self.session_roles_bullet()
        sentence = self.no_parent_sentence()
        named = [word for word in self.ROLE_WORDS if self.names(sentence, r"\b%s\b" % word)]
        self.assertTrue(named, "the No parent sentence names no role word: %r" % sentence)
        for word in named:
            with self.subTest(word=word):
                self.assertTrue(self.names(bullet, r"\b%s\b" % word), "the Session roles bullet does not name %r" % word)

    # green control for the scope the cases above share: exactly one sentence of the real tier line starts No parent
    def test_one_sentence_of_the_role_pick_line_starts_no_parent(self):
        found = self.no_parent_sentences(hook_role_line())
        self.assertEqual(len(found), 1, "expected one sentence starting No parent, found %d: %r" % (len(found), found))

    # green control: the anchor takes the sentence that starts with the words, not one that only contains them
    def test_the_no_parent_finder_takes_only_a_sentence_that_starts_with_no_parent(self):
        line = "A x. No parent: pick lane. A solo session with no parent_session_id merges."
        self.assertEqual(self.no_parent_sentences(line), ["No parent: pick lane."])

    # green control: the bullet finder takes the top-level bullet and not an indented sub-bullet with the same words
    def test_the_bullet_finder_takes_only_a_top_level_session_roles_bullet(self):
        self.assertEqual(self.session_roles_bullets("- **Other** text.\n"), [])
        self.assertEqual(self.session_roles_bullets("- **Session roles** (owner) text.\n  - **Session roles** sub.\n"),
                         ["- **Session roles** (owner) text."])

    # green control: the word predicate flags each shape and passes a sentence that names lane for one line of work
    def test_the_names_predicate_flags_each_shape_and_passes_a_lane_sentence(self):
        self.assertTrue(self.names("Pick SOLO.", r"\bsolo\b"))
        self.assertTrue(self.names("A one-lane session.", r"\bone[ -]lane\b"))
        lane = "Pick lane for one line of work, or coordinator for a standing build."
        self.assertFalse(self.names(lane, r"\bone[ -]lane\b"))
        self.assertFalse(self.names(lane, r"\bsolo\b"))


# The main-ref installer and the hook it arms, as the claude-settings checkout ships them. A fixture copies them at run time,
# so the installer it runs is the real one, never a copy kept here.
MAIN_REF_SRC = os.path.join(HERE, "..", "githooks", "main-ref")
# The installer from before --check. Run with --check it would arm the copy, so session start must never run it. Read from its home.
OLD_INSTALLER = os.path.join(HERE, "..", "githooks", "test_fixtures", "main-ref-install-no-check.sh")
# The pre-commit hook, which arms a copy on any line that holds its marker text as a substring.
PRE_COMMIT = os.path.join(HERE, "..", "githooks", "pre-commit", "pre-commit")
# The hang guard for a hung installer. The hook's bound is one second, so a run that ends has ended well inside this.
HANG_GUARD = 20
# A fixed old modification time for a fixture's files, so no tracked file shares a second with git's index.
OLD_MTIME = 1000000000
# The dash binary, where the runner has one. The dash cases run the hook and its installer under it, as the CI runner's sh is dash.
# A case that finds none skips; it never installs one.
DASH = shutil.which("dash")
DASH_SKIP = "no dash binary on PATH; the case never installs one"
# Why a case that needs the sh shim is skipped on Windows: Git's sh launcher puts its own folders ahead of PATH, so the
# shim logs no call (the probe in assert_shim_is_live shows it). Each such case names this one reason.
SH_SHIM_SKIP = ("the sh shim does not stand in for Git Bash's sh on Windows: Git's sh launcher puts its own folders "
                "ahead of PATH, so the shim logs no call")


def still_running(pids):
    """The pids that stay a live process (not gone, not a zombie). Polls until none is left or HANG_GUARD runs out, so a
    pid that dies at once costs no wait; the cap is the hang guard, well above one run. This is the wait on a child's exit:
    no fixed sleep ends it."""
    deadline = time.monotonic() + HANG_GUARD
    while True:
        alive = []
        for pid in pids:
            state = process_state(pid)
            if state and not state.startswith("Z"):
                alive.append(pid)
        if not alive or time.monotonic() >= deadline:
            return alive
        time.sleep(0.05)


def temp_leftovers(folder):
    """Every path under `folder`, files and folders both, as paths relative to it. [] when the folder is empty."""
    found = []
    for dirpath, dirnames, names in os.walk(folder):
        for name in dirnames + names:
            found.append(os.path.relpath(os.path.join(dirpath, name), folder))
    return sorted(found)


def process_state(pid):
    """The ps state of a pid: '' when no process has it, 'Z...' for a zombie no parent has reaped."""
    answer = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True, timeout=60)
    return answer.stdout.strip()


def process_command(pid):
    """The command line of a pid, so a failure message names what is still running."""
    answer = subprocess.run(["ps", "-o", "command=", "-p", str(pid)], capture_output=True, text=True, timeout=60)
    return answer.stdout.strip()


def pre_commit_marker():
    """The marker text the pre-commit hook matches, read from its file so no copy of it is kept here."""
    with open(PRE_COMMIT, encoding="utf-8") as handle:
        found = re.findall(r'^MAIN_REF_MARKER = "(.*)"$', handle.read(), re.MULTILINE)
    if len(found) != 1:
        sys.exit("fixture setup failed: expected one MAIN_REF_MARKER in %s, found %d" % (PRE_COMMIT, len(found)))
    return found[0]


class SessionStartMainRefTests(SessionStartAgentWorktreeNoticeTests):
    """Session start prints one line when the main-ref installer's --check finds the armed copy missing or behind main.
    It also prints one line with the installer's own text when --check says unknown or exits some other way. The words
    come from --check itself. A healthy copy prints nothing, and a repo with no installer prints nothing."""

    def setUp(self):
        super().setUp()
        # An empty global git config, so a core.hooksPath set on this machine cannot move where --check looks.
        self.empty_global = os.path.join(self.root, "gitconfig")
        open(self.empty_global, "w", encoding="utf-8").close()
        self.pinned_env = {"GIT_CONFIG_GLOBAL": self.empty_global, "GIT_CONFIG_NOSYSTEM": "1"}

    def make_repo(self, name, branch="main"):
        """A checkout on `branch` (main, as the base setUp makes its own), with no remote. The installer is not shipped yet."""
        where = os.path.join(self.root, name)
        os.makedirs(where)
        vcs(where, "init", "-q", "-b", branch, ".")
        self.put(os.path.join(where, ".gitignore"), ".claude/\n")
        self.put(os.path.join(where, "f.txt"), "base\n")
        vcs(where, "add", "-A")
        vcs(where, "commit", "-q", "-m", "first")
        return where

    def ship(self, where, installer=os.path.join(MAIN_REF_SRC, "install.sh")):
        """Commits githooks/main-ref on main: the installer given, and the hook it copies."""
        folder = os.path.join(where, "githooks", "main-ref")
        os.makedirs(folder, exist_ok=True)
        shutil.copy(installer, os.path.join(folder, "install.sh"))
        shutil.copy(os.path.join(MAIN_REF_SRC, "reference-transaction"), os.path.join(folder, "reference-transaction"))
        vcs(where, "add", "-A")
        vcs(where, "commit", "-q", "-m", "ship main-ref")

    def installer(self, where):
        return os.path.join(where, "githooks", "main-ref", "install.sh")

    def arm(self, where):
        """The installer's own install mode, so the armed copy is the one it writes."""
        answer = subprocess.run([sh_exe(), self.installer(where)], cwd=where, capture_output=True, text=True,
                                env=dict(os.environ, **self.pinned_env), timeout=60)
        if answer.returncode != 0 or not os.path.isfile(os.path.join(where, ".git", "hooks", "reference-transaction")):
            sys.exit("fixture setup failed: the installer did not arm %s: %s" % (where, answer.stderr.strip()))

    def check(self, where):
        """The installer's --check, run in `where`: (exit code, stdout, stderr)."""
        answer = subprocess.run([sh_exe(), self.installer(where), "--check"], cwd=where, capture_output=True, text=True,
                                env=dict(os.environ, **self.pinned_env), timeout=60)
        return answer.returncode, answer.stdout, answer.stderr

    def session(self, where, path_dir=None, remote=None):
        """Session start in `where`, as the harness runs it: (exit code, raw stdout). Its stderr lands in self.last_stderr."""
        argv, env, payload, cwd = self.hook_launch(remote=remote, session_cwd=where, path_dir=path_dir)
        answer = subprocess.run(argv, input=payload, capture_output=True, text=True, env=env, cwd=cwd, timeout=120)
        self.last_stderr = answer.stderr
        return answer.returncode, answer.stdout

    def normal(self, text, where):
        """The output with the fixture's own path named <repo>: the checkout line prints that path, and each fixture has its own.
        Git prints forward slashes on Windows, where the fixture's paths are backslash ones, so both forms are named.
        The longer form goes first: a short /var/... path is a piece of the /private/var/... form git prints."""
        paths = {where, os.path.realpath(where)}
        paths |= {path.replace("\\", "/") for path in paths}
        for path in sorted(paths, key=len, reverse=True):
            text = text.replace(path, "<repo>")
        return text

    def control(self):
        """Session start in the checkout with no main-ref folder: the output the hook gives with nothing to report from main-ref."""
        code, text = self.session(self.primary)
        self.assertEqual(code, 0, "the control run exited %d" % code)
        return self.normal(text, self.primary)

    def files_under(self, *folders):
        """Every file path under the folders, so a case names the files it added."""
        found = set()
        for folder in folders:
            for dirpath, _, names in os.walk(folder):
                found.update(os.path.join(dirpath, name) for name in names)
        return found

    def sh_shim(self, name, target=None):
        """A folder whose `sh` logs each call that names main-ref/install.sh to a log outside the fixtures, then runs `target`
        (the real sh when none is given). Returns the folder and the log path. Written LF, with forward-slash paths, as
        make_git_stub writes its git stub, so sh reads it under Git for Windows."""
        folder = os.path.join(self.root, "shim-" + name)
        log = os.path.join(self.root, "sh-starts-" + name + ".log")
        os.makedirs(folder)
        script = os.path.join(folder, "sh")
        with open(script, "w", encoding="utf-8", newline="\n") as handle:
            handle.write("#!/bin/sh\ncase \"$*\" in *main-ref/install.sh*) printf '%%s\\n' \"$*\" >> '%s' ;; esac\nexec '%s' \"$@\"\n"
                         % (log.replace("\\", "/"), (target or sh_exe()).replace("\\", "/")))
        os.chmod(script, 0o755)
        return folder, log

    def installer_starts(self, log):
        """How many calls to the installer the shim logged; 0 when no log exists because nothing ran."""
        return len([line for line in log_lines(log) if "main-ref/install.sh" in line])

    def run_as(self, where, shell=None, path_dir=None, tmpdir=None, fetch_timeout="30"):
        """Session start in `where`, run by `shell` (the harness's sh when None), with `path_dir` first on PATH and `tmpdir` as
        TMPDIR. Returns (exit code, stdout, stderr)."""
        argv, env, payload, cwd = self.hook_launch(session_cwd=where, path_dir=path_dir, fetch_timeout=fetch_timeout)
        if shell is not None:
            argv[0] = shell
        if tmpdir is not None:
            env["TMPDIR"] = tmpdir
        answer = subprocess.run(argv, input=payload, capture_output=True, text=True, env=env, cwd=cwd, timeout=120)
        return answer.returncode, answer.stdout, answer.stderr

    def recorded_pids(self, pidfile):
        """The pids a case's installer wrote to its pid file, in the order written."""
        with open(pidfile, encoding="utf-8") as handle:
            return [int(text) for text in handle.read().split()]

    def kill_recorded(self, pidfile):
        """Kills the pids a case's own installer recorded, so no sleep the case started outlives it."""
        if not os.path.isfile(pidfile):
            return
        for pid in self.recorded_pids(pidfile):
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass

    def snapshot(self, *folders):
        """Every file path under the folders with its modification time, so a case proves a file was not added, removed or touched."""
        return {path: os.stat(path).st_mtime_ns for path in self.files_under(*folders)}

    def settle_index(self, where):
        """One unshimmed session, after every file in the checkout gets one old fixed mtime. A git read rewrites an index whose
        entries share its second (racily clean), which a later session would show as a touched .git/index. An old mtime keeps
        every entry out of that race, so the one write the index can get lands here, before a snapshot."""
        for dirpath, dirnames, names in os.walk(where):
            dirnames[:] = [name for name in dirnames if name != ".git"]
            for name in names:
                os.utime(os.path.join(dirpath, name), (OLD_MTIME, OLD_MTIME))
        self.session(where)

    def heredoc_installer(self, name, body_line):
        """The real installer with its marker line taken out, then a no-op heredoc at its end whose body is `body_line`.
        The marker text is in that heredoc and nowhere else, so the heredoc is the only text that can arm the check."""
        with open(os.path.join(MAIN_REF_SRC, "install.sh"), encoding="utf-8") as handle:
            base, count = re.subn(r"^# main-ref-check: 1[^\n]*\n", "", handle.read(), flags=re.MULTILINE)
        self.assertEqual(count, 1, "scope: the installer has %d marker lines, want 1" % count)
        self.assertNotIn(pre_commit_marker(), base, "scope: the marker text is already in the installer outside the heredoc")
        path = os.path.join(self.root, name)
        # LF, as the checked-in installer is (eol=lf), so the copy shipped here has the bytes the missing-copy case ships.
        self.put(path, base + "\n: <<'NOTE'\n%s\nNOTE\n" % body_line, newline="\n")
        return path

    def assert_one_missing_copy_line(self, where, control):
        """The missing-copy assertions: one main-ref line that opens with the remedy --check gives and names the hook, the rest
        unchanged. `where` is a repo that carries an installer --check finds unarmed, and `control` is the output with nothing
        to report."""
        code, _, err = self.check(where)
        self.assertEqual(code, 1, "--check should report the missing copy, exit %d: %r" % (code, err))
        err_lines = err.splitlines()
        self.assertTrue(err_lines, "--check printed nothing for the missing copy")
        remedy = [line.strip()[len("Remedy:"):].strip() for line in err_lines if line.strip().startswith("Remedy:")]
        self.assertEqual(len(remedy), 1, "--check printed no remedy line: %r" % err)
        hook = os.path.basename(err_lines[0].split()[-1])
        code, text = self.session(where)
        self.assertEqual(code, 0, "the hook exited %d" % code)
        lines = self.normal(text, where).splitlines()
        extra = [line for line in lines if line not in control.splitlines()]
        self.assertEqual(len(extra), 1, "expected one main-ref line for the missing copy, got %r" % extra)
        self.assertEqual([line for line in lines if line != extra[0]], control.splitlines(),
                         "the other lines changed: %r" % lines)
        self.assertTrue(extra[0].startswith("Remedy: " + remedy[0]),
                        "the main-ref line does not open with the remedy --check gives: %r" % extra[0])
        self.assertIn(hook, extra[0], "the line does not name the missing hook %r: %r" % (hook, extra[0]))
        self.assertEqual(self.last_stderr, "", "the hook wrote to stderr: %r" % self.last_stderr)

    def assert_shim_is_live(self, folder, log):
        """Before a case counts starts, the shim must log one call the hook's own way. A probe script runs with sh_argv and
        `folder` first on PATH, as the hook runs, and calls `sh` by name. A shim that is dead, or that sh does not reach, fails
        here with that cause, not as a zero count. The probe's logged line is then removed, so the case counts from zero."""
        probe = os.path.join(folder, "probe.sh")
        with open(probe, "w", encoding="utf-8", newline="\n") as handle:
            handle.write("sh -c 'exit 0' main-ref/install.sh\n")
        _argv, env, _payload, where = self.hook_launch(path_dir=folder)
        answer = subprocess.run(sh_argv(folder, probe), capture_output=True, text=True, env=env, cwd=where, timeout=60)
        self.assertEqual(self.installer_starts(log), 1,
                         "the shim did not log a probe's call to sh, the way the hook runs it: exit %d, stderr %r"
                         % (answer.returncode, answer.stderr.strip()))
        self.assertEqual(answer.returncode, 0, "the probe run exited %d: %r" % (answer.returncode, answer.stderr.strip()))
        os.remove(log)

    def assert_installer_is_not_run(self, label, installer):
        """Session start, in a repo that ships `installer`, starts no installer and writes no file."""
        where = self.make_repo(label)
        self.ship(where, installer=installer)
        folder, log = self.sh_shim(label)
        self.assert_shim_is_live(folder, log)
        watched = (self.config, self.primary, where)
        before = self.files_under(*watched)
        code, _ = self.session(where, path_dir=folder)
        self.assertEqual(code, 0, "the hook exited %d" % code)
        self.assertEqual(self.installer_starts(log), 0, "session start ran the installer in case %s, which it must not run" % label)
        self.assertEqual(self.files_under(*watched) - before, set(),
                         "session start wrote a file for the installer in case %s, which it must not run" % label)

    def test_a_missing_copy_prints_one_line_that_names_the_hook_and_the_remedy(self):
        control = self.control()
        where = self.make_repo("missing")
        self.ship(where)
        self.assert_one_missing_copy_line(where, control)

    def test_a_copy_in_place_prints_no_main_ref_line_and_nothing_else_changes(self):
        control = self.control()
        where = self.make_repo("armed")
        self.ship(where)
        self.arm(where)
        # Scope: the installer itself says the copy is in place, so silence is the right answer here.
        self.assertEqual(self.check(where), (0, "", ""), "--check should be silent when the copy is in place")
        code, text = self.session(where)
        self.assertEqual(code, 0, "the hook exited %d" % code)
        self.assertEqual(self.last_stderr, "", "the hook wrote to stderr: %r" % self.last_stderr)
        self.assertEqual([line for line in text.splitlines() if "main-ref" in line], [],
                         "a main-ref line printed with the copy in place")
        self.assertEqual(self.normal(text, where), control, "the other output changed for a healthy copy")

    def test_outside_a_git_repo_prints_no_main_ref_line(self):
        outside = os.path.join(self.root, "outside")
        os.makedirs(outside)
        # A remote session prints the tier line, so the line proves the hook ran; without it, silence proves nothing.
        code, text = self.session(outside, remote="true")
        self.assertEqual(code, 0, "the hook exited %d" % code)
        self.assertEqual(self.last_stderr, "", "the hook wrote to stderr: %r" % self.last_stderr)
        lines = text.splitlines()
        self.assertIn(hook_role_line(), lines, "control: the hook did not run: %r" % lines)
        self.assertEqual([line for line in lines if "main-ref" in line], [], "a main-ref line printed outside git")

    def test_a_repo_without_the_installer_prints_no_main_ref_line(self):
        code, text = self.session(self.primary)
        self.assertEqual(code, 0, "the hook exited %d" % code)
        self.assertEqual(self.last_stderr, "", "the hook wrote to stderr: %r" % self.last_stderr)
        lines = text.splitlines()
        self.assertTrue(any(line.startswith("checkout ") for line in lines), "control: no checkout line: %r" % lines)
        self.assertEqual([line for line in lines if "main-ref" in line], [], "a main-ref line printed with no installer")

    @unittest.skipIf(os.name == "nt", SH_SHIM_SKIP)
    def test_an_installer_from_before_check_is_never_run(self):
        self.assert_installer_is_not_run("old", OLD_INSTALLER)

    @unittest.skipIf(os.name == "nt", SH_SHIM_SKIP)
    def test_the_check_starts_once_and_writes_no_file(self):
        control = self.control()
        for state in ("missing", "armed"):
            with self.subTest(state=state):
                where = self.make_repo(state)
                self.ship(where)
                if state == "armed":
                    self.arm(where)
                folder, log = self.sh_shim(state)
                self.assert_shim_is_live(folder, log)
                watched = (self.config, self.primary, where)
                self.settle_index(where)
                before = self.snapshot(*watched)
                code, text = self.session(where, path_dir=folder)
                self.assertEqual(code, 0, "the hook exited %d" % code)
                after = self.snapshot(*watched)
                changed = sorted(path for path in set(before) | set(after) if before.get(path) != after.get(path))
                self.assertEqual(changed, [], "session start added, removed or touched a file in the %s state: %r" % (state, changed))
                self.assertEqual(self.installer_starts(log), 1,
                                 "expected one start of the installer's --check, got %d" % self.installer_starts(log))
                if state == "armed":
                    self.assertEqual(self.normal(text, where), control, "the other output changed for a healthy copy")

    def test_an_unknown_check_prints_one_line_with_the_installers_own_text(self):
        """A repo whose default branch is not main: --check has no main to compare with, so it exits 2 and says unknown."""
        where = self.make_repo("no-main", branch="master")
        self.ship(where)
        code, _, err = self.check(where)
        self.assertEqual(code, 2, "scope: --check should exit 2 with no main to compare, exit %d: %r" % (code, err))
        unknown = [line for line in err.splitlines() if line.startswith("main-ref check: unknown:")]
        self.assertEqual(len(unknown), 1, "scope: --check printed no unknown line: %r" % err)
        code, text = self.session(where)
        self.assertEqual(code, 0, "the hook exited %d" % code)
        self.assertEqual(self.last_stderr, "", "the hook wrote to stderr: %r" % self.last_stderr)
        found = [line for line in self.normal(text, where).splitlines() if "main-ref" in line]
        self.assertEqual(len(found), 1, "expected one main-ref line for an unknown check, got %r" % found)
        self.assertIn(unknown[0], found[0], "the line does not carry the installer's unknown text: %r" % found[0])

    def test_an_installer_that_exits_three_prints_one_line_with_its_text(self):
        """A marked installer whose --check exits 3, which is neither a finding (1) nor an unknown (2)."""
        installer = os.path.join(self.root, "exit-three-install.sh")
        self.put(installer, "#!/bin/sh\n# main-ref-check: 1\n"
                            "echo 'main-ref check: unknown: the fixture read failed' >&2\nexit 3\n", newline="\n")
        where = self.make_repo("exit-three")
        self.ship(where, installer=installer)
        code, _, err = self.check(where)
        self.assertEqual(code, 3, "scope: the fixture should exit 3, exit %d: %r" % (code, err))
        self.assertEqual(len(err.splitlines()), 1, "scope: the fixture should print one stderr line: %r" % err)
        code, text = self.session(where)
        self.assertEqual(code, 0, "the hook exited %d" % code)
        self.assertEqual(self.last_stderr, "", "the hook wrote to stderr: %r" % self.last_stderr)
        found = [line for line in self.normal(text, where).splitlines() if "main-ref" in line]
        self.assertEqual(len(found), 1, "expected one main-ref line for exit 3, got %r" % found)
        self.assertIn(err.splitlines()[0], found[0], "the line does not carry the installer's own text: %r" % found[0])

    def test_a_list_line_over_400_characters_is_cut_to_400_and_the_remedy_prints_whole(self):
        """The installer's stderr: one list line over 400 characters, then a Remedy line. The 400-character cap is on the list
        part only, so the printed line is the whole Remedy line, one space, then the list's first 400 characters."""
        list_text = "main-ref copy is behind main: " + " ".join("item-%03d" % number for number in range(120))
        remedy = "Remedy: sh githooks/main-ref/install.sh"
        self.assertGreater(len(list_text), 400, "scope: the list line is not over 400 characters")
        installer = os.path.join(self.root, "long-list-install.sh")
        self.put(installer, "#!/bin/sh\n# main-ref-check: 1\necho '%s' >&2\necho '%s' >&2\nexit 1\n" % (list_text, remedy),
                 newline="\n")
        where = self.make_repo("long-list")
        self.ship(where, installer=installer)
        code, _, err = self.check(where)
        self.assertEqual(code, 1, "scope: the fixture should exit 1, exit %d: %r" % (code, err))
        self.assertEqual(err.splitlines(), [list_text, remedy], "scope: the fixture did not print its list and Remedy lines: %r" % err)
        code, text = self.session(where)
        self.assertEqual(code, 0, "the hook exited %d" % code)
        self.assertEqual(self.last_stderr, "", "the hook wrote to stderr: %r" % self.last_stderr)
        found = [line for line in self.normal(text, where).splitlines() if "main-ref" in line]
        self.assertEqual(len(found), 1, "expected one main-ref line for the long list, got %r" % found)
        line = found[0]
        self.assertTrue(line.startswith(remedy + " "), "the Remedy line is not printed whole before the list: %r" % line)
        listed = line[len(remedy + " "):]
        self.assertEqual(listed, list_text[:400], "the list part is %d characters, want its first 400: %r" % (len(listed), listed))

    def test_main_ref_remedy_first(self):
        """The installer's stderr: a short list line, then a Remedy line. The printed line opens with the Remedy line, one space,
        then the list, so the line the reader acts on comes first. Under the cap, so the list prints whole."""
        list_text = "main-ref copy is behind main: item-001 item-002"
        remedy = "Remedy: sh githooks/main-ref/install.sh"
        installer = os.path.join(self.root, "remedy-first-install.sh")
        self.put(installer, "#!/bin/sh\n# main-ref-check: 1\necho '%s' >&2\necho '%s' >&2\nexit 1\n" % (list_text, remedy),
                 newline="\n")
        where = self.make_repo("remedy-first")
        self.ship(where, installer=installer)
        code, _, err = self.check(where)
        self.assertEqual(code, 1, "scope: the fixture should exit 1, exit %d: %r" % (code, err))
        self.assertEqual(err.splitlines(), [list_text, remedy], "scope: the fixture did not print its list and Remedy lines: %r" % err)
        code, text = self.session(where)
        self.assertEqual(code, 0, "the hook exited %d" % code)
        self.assertEqual(self.last_stderr, "", "the hook wrote to stderr: %r" % self.last_stderr)
        found = [line for line in self.normal(text, where).splitlines() if "main-ref" in line]
        self.assertEqual(len(found), 1, "expected one main-ref line, got %r" % found)
        self.assertEqual(found[0], remedy + " " + list_text, "the main-ref line does not open with the Remedy line: %r" % found[0])

    @unittest.skipIf(DASH is None, DASH_SKIP)
    @unittest.skipIf(os.name == "nt", SH_SHIM_SKIP)
    def test_the_hook_run_by_dash_prints_what_the_sh_run_prints_and_no_stderr(self):
        """Under dash, bounded_run's `set -m` has no tty to act on and prints a line to stderr on each call. The hook and its
        installer run under dash here, as on the CI runner, where sh is dash. The sh run is the control."""
        where = self.make_repo("dash-run")
        self.ship(where)
        folder, log = self.sh_shim("dash-run", target=DASH)
        sh_code, sh_text, sh_err = self.run_as(where)
        self.assertEqual(sh_err, "", "control: the sh run wrote to stderr: %r" % sh_err)
        code, text, err = self.run_as(where, shell=DASH, path_dir=folder)
        self.assertEqual(self.installer_starts(log), 1,
                         "scope: the dash run never started the installer's --check, so it proves nothing")
        self.assertEqual(err, "", "the hook run by dash wrote to stderr: %r" % err)
        self.assertEqual(code, sh_code, "the hook exited %d under dash and %d under sh" % (code, sh_code))
        self.assertEqual(self.normal(text, where), self.normal(sh_text, where),
                         "the stdout under dash differs from the sh run's stdout")

    @unittest.skipIf(DASH is None, DASH_SKIP)
    @unittest.skipIf(os.name == "nt", "the hung installer is a POSIX sh script in its own process group")
    def test_a_hung_check_under_dash_is_stopped_within_the_bound_with_no_child_left(self):
        """Under dash the hook's group kill does nothing, since dash's kill rejects `--`, so the bound must end the installer's
        own children too. The installer writes its own pid and its sleep's pid; both must be gone once the hook has ended."""
        pids = os.path.join(self.root, "dash-hung-pids")
        installer = os.path.join(self.root, "dash-hung-install.sh")
        self.put(installer, "#!/bin/sh\n# main-ref-check: 1\necho $$ > '%s'\nsleep 40 &\necho $! >> '%s'\nwait\n" % (pids, pids))
        where = self.make_repo("dash-hung")
        self.ship(where, installer=installer)
        folder, log = self.sh_shim("dash-hung", target=DASH)
        self.addCleanup(self.kill_recorded, pids)
        argv, env, payload, cwd = self.hook_launch(session_cwd=where, path_dir=folder, fetch_timeout="2")
        argv[0] = DASH
        proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                env=env, cwd=cwd, start_new_session=True, text=True)
        self.addCleanup(self.kill_group, proc)
        try:
            out, err = proc.communicate(payload, timeout=HANG_GUARD)
        except subprocess.TimeoutExpired:
            self.kill_group(proc)
            proc.communicate()
            self.fail("session start did not end within %d s of a hung --check under dash; the bound did not end it" % HANG_GUARD)
        self.assertEqual(proc.returncode, 0, "the hook exited %d: %r" % (proc.returncode, err))
        self.assertEqual(self.installer_starts(log), 1, "scope: the hung installer never started under dash, so the bound proves nothing")
        self.assertTrue(os.path.isfile(pids), "scope: the hung installer wrote no pid file, so the check proves nothing")
        found = self.recorded_pids(pids)
        self.assertEqual(len(found), 2, "scope: the installer wrote %d pids, want its own and its sleep's" % len(found))
        left = still_running(found)
        self.assertEqual(left, [], "the hook ended, but these of its hung check are still running: %r"
                         % [(pid, process_command(pid)) for pid in left])

    def test_a_session_start_leaves_no_file_in_the_temp_dir(self):
        """The temp folder stays empty after session start, files and folders both: a clean run, a run whose main-ref check
        the watchdog kills, and a run outside any git tree, which makes no temp call at all. Each run has its own TMPDIR. The main-ref step makes a stderr file, removes it, and keeps its path
        in a variable set by a prefix assignment. In sh's POSIX mode that assignment outlives the function call, so each later
        git call in the hook recreates the file. macOS mktemp ignores TMPDIR, so the shim sets the folder in its template."""
        for label, hung in (("clean", False), ("watchdog-kills-check", True)):
            with self.subTest(run=label):
                name = "temp-" + label
                where = self.make_repo(name)
                fetch_timeout = "30"
                if hung:
                    installer = os.path.join(self.root, "temp-hung-install.sh")
                    self.put(installer, "#!/bin/sh\n# main-ref-check: 1\nsleep 40\n", newline="\n")
                    self.ship(where, installer=installer)
                    fetch_timeout = "2"
                else:
                    self.ship(where)
                tmpdir = tempfile.mkdtemp(prefix="tmpdir-", dir=self.root)
                folder, log = self.mktemp_shim(name, tmpdir)
                code, text, err = self.run_as(where, path_dir=folder, tmpdir=tmpdir, fetch_timeout=fetch_timeout)
                self.assertEqual(code, 0, "the hook exited %d" % code)
                found = [line for line in self.normal(text, where).splitlines() if "main-ref" in line]
                self.assertEqual(len(found), 1, "scope: expected one main-ref line, got %r" % found)
                if hung:
                    self.assertIn("did not finish", found[0], "scope: the watchdog did not end the check: %r" % found[0])
                self.assertTrue(log_lines(log), "scope: the hook made no temp file, so the folder check proves nothing")
                left = temp_leftovers(tmpdir)
                self.assertEqual(left, [], "session start left %d path(s) in the temp folder: %r" % (len(left), left))
        with self.subTest(run="outside-git"):
            # Outside any git tree the hook must stop before it makes a temp file: no mktemp call, so no folder either.
            outside = self.outside_a_git_tree()
            tmpdir = tempfile.mkdtemp(prefix="tmpdir-", dir=self.root)
            folder, log = self.mktemp_shim("temp-outside-git", tmpdir)
            code, text, err = self.run_as(outside, path_dir=folder, tmpdir=tmpdir)
            self.assertEqual(code, 0, "the hook exited %d outside git" % code)
            calls = log_lines(log)
            self.assertEqual(calls, [], "a session start outside a git tree made %d mktemp call(s): %r" % (len(calls), calls))
            left = temp_leftovers(tmpdir)
            self.assertEqual(left, [], "a session start outside a git tree left %d path(s) in the temp folder: %r"
                             % (len(left), left))

    @unittest.skipIf(os.name == "nt", "the hung installer is a POSIX sh script in its own process group")
    def test_a_hung_check_does_not_hold_session_start(self):
        """A marked installer whose --check sleeps past the hang guard. The hook's bound is one second, so it must end the
        hang and print one line that says the check did not finish; the guard is the assert, not the wait."""
        installer = os.path.join(self.root, "hung-install.sh")
        self.put(installer, "#!/bin/sh\n# main-ref-check: 1\nsleep 40\n")
        where = self.make_repo("hung")
        self.ship(where, installer=installer)
        folder, log = self.sh_shim("hung")
        argv, env, payload, cwd = self.hook_launch(session_cwd=where, path_dir=folder, fetch_timeout="1")
        proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                env=env, cwd=cwd, start_new_session=True, text=True)
        self.addCleanup(self.kill_group, proc)
        try:
            out, err = proc.communicate(payload, timeout=HANG_GUARD)
        except subprocess.TimeoutExpired:
            self.kill_group(proc)
            proc.communicate()
            self.fail("session start did not end within %d s of a hung --check; the one-second bound did not end it" % HANG_GUARD)
        self.assertEqual(proc.returncode, 0, "the hook exited %d: %r" % (proc.returncode, err))
        self.assertEqual(err, "", "the hook wrote to stderr: %r" % err)
        self.assertEqual(self.installer_starts(log), 1, "scope: the hung installer never started, so the bound proves nothing")
        found = [line for line in self.normal(out, where).splitlines() if "main-ref" in line]
        self.assertEqual(len(found), 1, "expected one line that says the check did not finish, got %r" % found)
        self.assertIn("unknown", found[0], "the line does not say unknown: %r" % found[0])

    def test_an_indented_marker_arms_the_check_as_the_pre_commit_hook_does(self):
        """The pre-commit hook arms on any line that holds its marker text. Session start must arm on the same indented line."""
        with open(os.path.join(MAIN_REF_SRC, "install.sh"), encoding="utf-8") as handle:
            indented, count = re.subn(r"^# main-ref-check:", "  # main-ref-check:", handle.read(), flags=re.MULTILINE)
        self.assertEqual(count, 1, "scope: the installer has %d marker lines, want 1" % count)
        self.assertIn(pre_commit_marker(), indented, "scope: the pre-commit marker is not in the indented installer")
        installer = os.path.join(self.root, "indented-install.sh")
        self.put(installer, indented, newline="\n")
        control = self.control()
        where = self.make_repo("indented")
        self.ship(where, installer=installer)
        self.assert_one_missing_copy_line(where, control)

    def test_a_marker_line_in_a_heredoc_arms_the_check_as_the_pre_commit_hook_does(self):
        """One marker rule: the pre-commit hook arms on the marker text anywhere in the installer, a heredoc body included.
        Session start reads the same text, so a column-zero marker line inside a heredoc arms the check."""
        installer = self.heredoc_installer("heredoc-column-zero-install.sh", "# " + pre_commit_marker())
        control = self.control()
        where = self.make_repo("heredoc-column-zero")
        self.ship(where, installer=installer)
        self.assert_one_missing_copy_line(where, control)

    def test_an_indented_marker_line_in_a_heredoc_arms_the_check_as_the_pre_commit_hook_does(self):
        """One marker rule, as above: an indented marker line inside a heredoc also arms the check, since the match is a substring."""
        installer = self.heredoc_installer("heredoc-indented-install.sh", "  # " + pre_commit_marker())
        control = self.control()
        where = self.make_repo("heredoc-indented")
        self.ship(where, installer=installer)
        self.assert_one_missing_copy_line(where, control)

    def test_marker_text_mid_line_in_a_heredoc_arms_the_check_as_the_pre_commit_hook_does(self):
        """One marker rule, as above: the marker text anywhere on a heredoc line arms the check, not only at a line start."""
        installer = self.heredoc_installer("heredoc-mid-line-install.sh", "set the marker as # " + pre_commit_marker())
        control = self.control()
        where = self.make_repo("heredoc-mid-line")
        self.ship(where, installer=installer)
        self.assert_one_missing_copy_line(where, control)


# The shared stdout cap (hooks/session_start.sh, ss_parts). A part that grows takes a share of the room left, from fit's
# share= argument; the typed count ss_parts starts at the number of such parts, and each part but the last takes one share off it.
SHARE_START = re.compile(r"^ss_parts=(\d+)$")
SHARE_CALL = "$((ss_parts + 1))"
SHARE_TAKE = "ss_parts=$((ss_parts - 1))"


def share_steps(text):
    """The hook's share steps in order: ("start", n) for the typed count, ("call", None) for a part that takes a share, and
    ("take", None) for its decrement. A line whose first non-blank character is # is a comment and is no step. Each step
    is read from its own line, since the hook writes one share step per line."""
    steps = []
    for line in text.splitlines():
        if line.lstrip().startswith("#"):
            continue
        start = SHARE_START.match(line)
        if start:
            steps.append(("start", int(start.group(1))))
        if SHARE_CALL in line:
            steps.append(("call", None))
        if SHARE_TAKE in line:
            steps.append(("take", None))
    return steps


# The line a start or an owner prompt prints when it moved the checkout: "moved X to Y, N commits".
MOVED = re.compile(r"moved ([0-9a-f]{7,40}) to ([0-9a-f]{7,40}), (\d+) commits?")
OWNER_PROMPT = "what is next?"
# A git subcommand that reaches a remote, as GIT_TRACE writes it.
NETWORK_GIT = re.compile(r"trace: built-in: git (?:fetch|fetch-pack|ls-remote|pull|push|clone|remote update|remote show)\b.*")
# Prompts a tool or another session sends. None of them is the owner's.
MACHINE_PROMPTS = (
    "<task-notification>\n<task-id>z9</task-id>\n<status>completed</status>\n</task-notification>",
    '<cross-session-message from="local_0">\ndone\n</cross-session-message>',
)


class SessionStartMovesCleanCheckoutTests(GitFixtureMixin, SessionStartAgentWorktreeNoticeTests):
    """Ruling fast-forward-clean-start and card 1383 option a. At a session start or an owner prompt, a session
    fast-forwards its own clean checkout to origin/main, on the default branch or on a branch with no commits of its
    own, and prints one "moved X to Y, N commits" line. A start fetches origin/main first. A prompt makes no network
    call (decision stale-install-cost): it moves only to the origin/main already fetched. Each case that holds the checkout still ends with its control:
    with the one blocker gone, the same checkout moves."""

    # The 51-worktree case builds 51 worktrees; this class does not repeat it.
    test_no_notice_at_fifty_and_one_notice_at_fifty_one = None

    def setUp(self):
        super().setUp()
        # The fixture's git and the hook's git read one config: the machine's system config and an empty global one.
        # With two configs, core.autocrlf in one of them makes a checkout that the other wrote look changed.
        empty = os.path.join(self.root, "gitconfig-empty")
        self.put(empty, "")
        pinned = mock.patch.dict(os.environ, GIT_CONFIG_GLOBAL=empty)
        pinned.start()
        self.addCleanup(pinned.stop)
        self.make_origin()

    def fall_behind(self, fetched=False, **kwargs):
        """Origin's main gains two commits, which the checkout has fetched only with `fetched`. Returns (the checkout's
        HEAD, origin's new tip)."""
        old = self.head_sha()
        new = self.advance_origin_main(commits=2, **kwargs)
        self.assertNotEqual(old, new, "scope: origin did not move")
        if fetched:
            vcs(self.primary, "fetch", "-q", "origin")
        return old, new

    def branch_now(self):
        return vcs(self.primary, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()

    def start(self, source="startup"):
        return "\n".join(self.run_hook(source=source))

    def fire(self, event, session_id=SESSION, reason=None, trace_file=None, **fields):
        """The output of every command of this repo's settings.json for `event`, run as the harness runs them, with the
        config folder's hooks and lint folders linked to this tree. The case names no script, so the behaviour may live
        in any of them. `reason` is what a matcher of the event is tested against, such as "clear"."""
        for name in ("hooks", "lint"):
            link = os.path.join(self.config, name)
            if not os.path.islink(link):
                self.link_to(os.path.join(HERE, "..", name), link)
        home = os.path.join(self.root, "home")
        os.makedirs(home, exist_ok=True)
        _argv, env, _payload, where = self.hook_launch(trace_file=trace_file)
        env.update(HOME=home)
        env.pop("MAILBOX_REPO", None)  # the mail poll has its own network call, and the caller's mailbox is real
        env.pop("CLAUDE_CODE_SESSION_ID", None)  # the caller's own session
        body = dict({"hook_event_name": event, "session_id": session_id, "cwd": where.replace("\\", "/")},
                    **{key: value for key, value in fields.items() if value is not None})
        if "transcript_path" in body:
            body["transcript_path"] = body["transcript_path"].replace("\\", "/")
        with open(os.path.join(HERE, "..", "settings.json"), encoding="utf-8") as handle:
            groups = json.load(handle)["hooks"][event]
        commands = [hook["command"] for group in groups for hook in group["hooks"]
                    if not group.get("matcher") or (reason and re.fullmatch(group["matcher"], reason))]
        self.assertTrue(commands, "scope: settings.json has no %s command" % event)
        out = []
        for command in commands:
            answer = subprocess.run([sh_exe(), "-c", command], input=json.dumps(body), capture_output=True, text=True,
                                    env=env, cwd=where, timeout=120)
            out.append(answer.stdout)
        return "\n".join(out)

    def prompt(self, text=OWNER_PROMPT, transcript=None, trace_file=None, session_id=SESSION):
        return self.fire("UserPromptSubmit", session_id=session_id, trace_file=trace_file, prompt=text,
                         transcript_path=transcript)

    def write_records(self, transcript, records):
        self.put(transcript, "".join(
            json.dumps(dict(record, timestamp="2026-01-01T00:00:%02d.000Z" % number)) + "\n"
            for number, record in enumerate(records)))

    @staticmethod
    def launch_records(tool, given, result, said):
        """The two transcript records of one tool call that starts a job."""
        return [{"type": "assistant", "message": {"role": "assistant", "content": [
                    {"type": "tool_use", "id": "t1", "name": tool, "input": given}]}},
                {"type": "user", "toolUseResult": result, "message": {"role": "user", "content": [
                    {"type": "tool_result", "tool_use_id": "t1", "content": said}]}}]

    @staticmethod
    def ended_notice(job, summary=None):
        """A completed notice as the transcript queues it, with `summary` when given."""
        return {"type": "queue-operation", "operation": "enqueue", "content":
                "<task-notification>\n<task-id>%s</task-id>\n<status>completed</status>\n%s</task-notification>"
                % (job, "<summary>%s</summary>\n" % summary if summary else "")}

    def assert_held(self, output, old, why):
        self.assertEqual(self.head_sha(), old, "the checkout moved %s" % why)
        self.assertIsNone(MOVED.search(output), "a moved line printed %s: %r" % (why, output))

    def assert_moved(self, output, old, new, why):
        self.assertEqual(self.head_sha(), new, "the checkout did not move to origin/main %s" % why)
        found = MOVED.findall(output)
        self.assertEqual(len(found), 1, "want one moved line %s, got %r" % (why, output))
        before, after, count = found[0]
        self.assertTrue(old.startswith(before) and new.startswith(after), "the line names %s to %s, not %s to %s"
                        % (before, after, old, new))
        self.assertEqual(count, "2", "the line's commit count")

    def session_record(self, session_id, cwd):
        """A session record of the platform for a live process in `cwd`. Returns the call that ends that session."""
        proc = subprocess.Popen([sys.executable, "-c", "import sys; sys.stdin.read()"], stdin=subprocess.PIPE)
        record = {"pid": proc.pid, "sessionId": session_id, "cwd": cwd, "startedAt": int(time.time() * 1000)}
        path = os.path.join(self.config, "sessions", "%d.json" % proc.pid)
        self.put(path, json.dumps(record))

        def end():
            proc.stdin.close()
            proc.wait(timeout=60)

        self.addCleanup(end)
        self.assertIs(git_reads.session_is_live(record), True, "scope: the fixture's session does not read as live")
        return end

    def test_a_clean_default_branch_behind_origin_moves_at_startup(self):
        # Also the allowed neighbours: this session's own record, and a live session in a linked worktree under the
        # checkout, which has a checkout of its own.
        nested = os.path.join(self.primary, ".claude", "worktrees", "agent-other")
        vcs(self.primary, "worktree", "add", "-q", "--detach", nested, "HEAD")
        self.session_record(SESSION, self.primary)
        self.session_record("another-session", nested)
        # An agent's own worktree is left. Its control is a linked worktree with another name.
        trees = os.path.join(self.primary, ".claude", "worktrees")
        agent, plain = os.path.join(trees, "agent-a1"), os.path.join(trees, "plain")
        vcs(self.primary, "worktree", "add", "-q", "-b", "agent-branch", agent, "HEAD")
        vcs(self.primary, "worktree", "add", "-q", "-b", "plain-branch", plain, "HEAD")
        old, new = self.fall_behind()
        self.assert_moved(self.start(), old, new, "at a startup start")
        self.assertEqual(self.branch_now(), "main", "the move left its branch")

        def head(tree):
            return vcs(tree, "rev-parse", "HEAD").stdout.strip()

        output = "\n".join(self.run_hook(source="startup", session_cwd=agent))
        self.assertEqual(head(agent), old, "an agent's worktree moved")
        self.assertIsNone(MOVED.search(output), "a moved line printed in an agent's worktree: %r" % output)
        output = "\n".join(self.run_hook(source="startup", session_cwd=plain))
        self.assertEqual(head(plain), new, "a linked worktree that is no agent's did not move: %r" % output)

    def test_a_branch_with_no_commits_of_its_own_moves_and_stays_on_its_branch(self):
        vcs(self.primary, "checkout", "-q", "-b", "idle")
        old, new = self.fall_behind()
        self.assert_moved(self.start(), old, new, "on a branch with no commits of its own")
        self.assertEqual(self.branch_now(), "idle", "the move left its branch")

    def test_a_branch_with_a_commit_of_its_own_is_left(self):
        base = self.head_sha()
        vcs(self.primary, "checkout", "-q", "-b", "lane-x")
        self.commit("work of its own")
        old, new = self.fall_behind()
        self.assert_held(self.start(), old, "with a commit of its own")
        vcs(self.primary, "checkout", "-q", "-b", "idle", base)
        self.assert_moved(self.start(), base, new, "on an idle branch at the same base")
        # The local branch has no commit of its own: only its remote branch does.
        for remote in ("same-name", "other-name"):
            vcs(self.primary, "push", "-q", "origin", "lane-x:refs/heads/" + remote)
        for local, remote, track in (("same-name", "same-name", False), ("renamed", "other-name", True)):
            with self.subTest(remote_branch="its upstream" if track else "origin/<branch>"):
                vcs(self.primary, "checkout", "-q", "-b", local, base)
                if track:
                    vcs(self.primary, "branch", "-q", "--set-upstream-to=origin/" + remote)
                self.assert_held(self.start(), base, "under a remote branch with commits origin/main lacks")
                vcs(self.primary, "checkout", "-q", "-B", local, base)
                # Control: the remote branch holds nothing that main lacks.
                vcs(self.primary, "push", "-q", "-f", "origin", base + ":refs/heads/" + remote)
                self.assert_moved(self.start(), base, new, "once the remote branch held nothing of its own")

    def test_a_detached_head_is_left(self):
        vcs(self.primary, "checkout", "-q", "--detach")
        old, new = self.fall_behind()
        self.assert_held(self.start(), old, "on a detached HEAD")
        vcs(self.primary, "checkout", "-q", "main")
        self.assert_moved(self.start(), old, new, "on main")

    def test_an_uncommitted_or_untracked_file_holds_the_checkout(self):
        old, new = self.fall_behind()
        edited = os.path.join(self.primary, "f.txt")
        self.put(edited, "edited\n")
        self.assert_held(self.start(), old, "with an uncommitted edit")
        self.put(edited, "base\n")
        stray = os.path.join(self.primary, "stray.txt")
        self.put(stray, "stray\n")
        self.assert_held(self.start(), old, "with an untracked file")
        os.remove(stray)
        self.assert_moved(self.start(), old, new, "once the tree was clean")

    def test_an_ignored_file_at_a_path_origin_adds_is_not_overwritten(self):
        # Also an ignored file under a folder that origin replaces with a file, and an ignored symlink that is a parent
        # of an added path.
        old, new = self.fall_behind(added=(".claude/notes.txt", ".claude/box", ".claude/link/added.txt"))
        claude = os.path.join(self.primary, ".claude")
        target = os.path.join(self.root, "outside")
        os.makedirs(target)
        link = os.path.join(claude, "link")

        def content(path):
            if not os.path.isfile(path):
                return None
            with open(path, encoding="utf-8") as handle:
                return handle.read()

        for name, mine in (("a file at an added path", os.path.join(claude, "notes.txt")),
                           ("a folder origin replaces with a file", os.path.join(claude, "box", "notes.txt")),
                           ("a symlink that is a parent of an added path", link)):
            with self.subTest(ignored=name):
                vcs(self.primary, "checkout", "-q", "-B", "main", old)  # each state starts from the same place
                os.makedirs(claude, exist_ok=True)
                if mine == link:
                    self.link_to(target, link)
                else:
                    self.put(mine, "mine\n")
                output = self.start()
                if mine == link:
                    self.assertTrue(os.path.islink(link), "the move replaced an ignored symlink: %r" % output)
                else:
                    self.assertEqual(content(mine), "mine\n", "the move destroyed an ignored file: %r" % output)
                self.assert_held(output, old, "over %s" % name)
                os.remove(mine)
                if os.path.dirname(mine) != claude:
                    os.rmdir(os.path.dirname(mine))
                self.assert_moved(self.start(), old, new, "once %s was gone" % name)

    def test_a_merge_or_am_in_progress_holds_the_checkout(self):
        base = self.head_sha()
        vcs(self.primary, "checkout", "-q", "-b", "side")
        self.commit("side work")
        vcs(self.primary, "checkout", "-q", "main")
        old, new = self.fall_behind()
        self.assertEqual(base, old, "scope: main moved")
        vcs(self.primary, "merge", "-q", "--no-ff", "--no-commit", "-s", "ours", "side")
        self.assertEqual(vcs(self.primary, "status", "--porcelain").stdout, "", "scope: the merge left the tree dirty")
        self.assert_held(self.start(), old, "during a merge")
        vcs(self.primary, "merge", "--abort")
        patch = os.path.join(self.root, "bad.patch")
        self.put(patch, "From: a <a@example.invalid>\nSubject: x\n\n---\ndiff --git a/f.txt b/f.txt\n"
                        "--- a/f.txt\n+++ b/f.txt\n@@ -1 +1 @@\n-absent\n+new\n")
        am = subprocess.run([VCS, "-C", self.primary, *IDENT, "am", patch], capture_output=True, text=True, timeout=60)
        self.assertNotEqual(am.returncode, 0, "scope: the patch applied")
        self.assertTrue(os.path.isdir(os.path.join(self.primary, ".git", "rebase-apply")), "scope: no am in progress")
        self.assertEqual(vcs(self.primary, "status", "--porcelain").stdout, "", "scope: the am left the tree dirty")
        self.assert_held(self.start(), old, "during an am")
        vcs(self.primary, "am", "--abort")
        self.assert_moved(self.start(), old, new, "once nothing was in progress")

    def test_a_checkout_another_live_session_shares_is_left_until_that_session_ends(self):
        sub = os.path.join(self.primary, "sub")
        os.makedirs(sub)
        old, new = self.fall_behind()
        end = self.session_record("another-session", sub)
        self.assert_held(self.start(), old, "under another live session")
        end()
        self.assert_moved(self.start(), old, new, "once the other session had ended")

    def test_a_compact_start_leaves_the_checkout_and_a_startup_moves_it(self):
        old, new = self.fall_behind()
        self.assert_held(self.start(source="compact"), old, "at a compact start")
        self.assert_moved(self.start(), old, new, "at a startup start")

    def test_an_owner_prompt_moves_the_checkout_and_a_machine_prompt_does_not(self):
        old, new = self.fall_behind(fetched=True)
        # Origin gains one more commit that the checkout has not fetched.
        other = os.path.join(self.root, "other")
        vcs(other, "commit", "-q", "--allow-empty", "-m", "not fetched")
        vcs(other, "push", "-q", "origin", "HEAD:main")
        for text in MACHINE_PROMPTS:
            with self.subTest(prompt=text.split(">")[0]):
                self.assert_held(self.prompt(text), old, "on a prompt the owner did not send")
        trace = os.path.join(self.root, "git-trace.log")
        output = self.prompt(trace_file=trace)
        with open(trace, encoding="utf-8", errors="replace") as handle:
            calls = handle.read()
        self.assertIn("trace: built-in: git ", calls, "scope: the trace recorded no git call of the prompt")
        self.assertEqual(NETWORK_GIT.findall(calls), [], "an owner prompt ran a network git call")
        self.assert_moved(output, old, new, "on an owner prompt")

    def test_an_owner_prompt_waits_while_an_agent_or_a_background_command_runs(self):
        # Each kind of job the harness starts, with the result it writes to a session's transcript.
        old, new = self.fall_behind(fetched=True)
        transcript = os.path.join(self.root, "transcript.jsonl")
        output = os.path.join(self.root, "tasks", "shell2.output")
        jobs = (
            ("a background command", "shell1", "Bash", {"backgroundTaskId": "shell1"}, "launched"),
            ("a background command with an output file", "shell2", "Bash",
             {"backgroundTaskId": "shell2", "backgroundOutputPath": output},
             "Command running in background with ID: shell2. Output is being written to: %s. You will be notified "
             "when it completes." % output),
            ("an agent", "agent1", "Agent", {"isAsync": True, "status": "async_launched", "agentId": "agent1"},
             "launched"),
            ("a Monitor", "monitor1", "Monitor", {"taskId": "monitor1", "timeoutMs": 300000, "persistent": False},
             "Monitor started (task monitor1, expires in 300s unless the source ends first)."),
            ("a Workflow", "wflow1", "Workflow",
             {"status": "async_launched", "taskId": "wflow1", "taskType": "local_workflow", "runId": "wf_1"},
             "Workflow launched in background. Task ID: wflow1"),
        )

        # A foreground agent that completed, then a SendMessage that resumes it: it now runs in the background. The
        # resume has the shape of resume_records in test_stall_watch_stop.py.
        resume = {"success": True, "message": "Resuming agent agent2", "resumedAgentId": "agent2",
                  "pin": {"id": "agent2", "name": "agent2", "ref": "10a5fe"}}
        send = [{"type": "assistant", "message": {"role": "assistant", "content": [
                    {"type": "tool_use", "id": "t2", "name": "SendMessage",
                     "input": {"to": "agent2", "summary": "Continue", "message": "Continue and report again."}}]}},
                {"type": "user", "toolUseResult": resume, "message": {"role": "user", "content": [
                    {"type": "tool_result", "tool_use_id": "t2",
                     "content": [{"type": "text", "text": json.dumps(resume)}]}]}}]
        jobs = [(name, job, tool, {"run_in_background": True}, result, said, [])
                for name, job, tool, result, said in jobs]
        jobs.append(("a resumed foreground agent", "agent2", "Agent", {},
                     {"status": "completed", "agentId": "agent2"}, "done", send))

        for name, job, tool, given, result, said, later in jobs:
            with self.subTest(job=name):
                vcs(self.primary, "checkout", "-q", "-B", "main", old)  # each job starts from the same place
                self.put(output, "still working\n")
                records = self.launch_records(tool, given, result, said) + later
                self.write_records(transcript, records)
                self.assert_held(self.prompt(transcript=transcript), old, "while %s runs" % name)
                if "agent" in name:
                    # The agent ended its turn, but its own background work still runs.
                    records.append(self.ended_notice(job, 'Agent "x" %s' % AGENT_WAITING_TEXT))
                    self.write_records(transcript, records)
                    self.assert_held(self.prompt(transcript=transcript), old,
                                     "while %s waits on its own background work" % name)
                self.write_records(transcript, records + [self.ended_notice(job)])
                self.assert_moved(self.prompt(transcript=transcript), old, new, "once %s had ended" % name)

    def test_after_a_clear_an_owner_prompt_waits_for_a_job_the_same_process_still_runs(self):
        # /clear gives the same process a new session id and a new transcript, which holds no launch record.
        old, new = self.fall_behind(fetched=True)
        project = os.path.join(self.config, "projects", "p")
        output = os.path.join(self.root, "tasks", "shell2.output")
        record_path = os.path.join(self.config, "sessions", "%d.json" % os.getpid())
        started = git_reads._process_start_ms(os.getpid())  # this process stands for the session's process

        def process_runs(session_id):
            record = {"pid": os.getpid(), "sessionId": session_id, "cwd": self.primary, "startedAt": started}
            self.put(record_path, json.dumps(record))
            self.assertIs(git_reads.session_is_live(record), True, "scope: the session does not read as live")

        jobs = (
            ("a background command", "shell2", self.launch_records(
                "Bash", {"run_in_background": True}, {"backgroundTaskId": "shell2", "backgroundOutputPath": output},
                "Command running in background with ID: shell2. Output is being written to: %s. You will be notified "
                "when it completes." % output)),
            ("an agent", "agent1", self.launch_records(
                "Agent", {"run_in_background": True},
                {"isAsync": True, "status": "async_launched", "agentId": "agent1"}, "launched")),
        )
        for number, (name, job, records) in enumerate(jobs):
            with self.subTest(job=name):
                vcs(self.primary, "checkout", "-q", "-B", "main", old)  # each job starts from the same place
                before, after = "before-clear-%d" % number, "after-clear-%d" % number
                first, second = (os.path.join(project, sid + ".jsonl") for sid in (before, after))
                self.put(output, "still working\n")
                process_runs(before)
                self.write_records(first, records)
                self.fire("SessionEnd", session_id=before, reason="clear", transcript_path=first)
                process_runs(after)
                cleared = {"type": "user", "message": {"role": "user", "content": "/clear"}}
                self.write_records(second, [cleared])
                self.fire("SessionStart", session_id=after, reason="clear", source="clear", transcript_path=second)
                self.assert_held(self.prompt(transcript=second, session_id=after), old,
                                 "after a clear, while %s runs" % name)
                # Control: the job ends. The notice stands in both transcripts, and the output file says so.
                self.put(output, "done\n[exited with code 0]\n")
                self.write_records(first, records + [self.ended_notice(job)])
                self.write_records(second, [cleared, self.ended_notice(job)])
                self.assert_moved(self.prompt(transcript=second, session_id=after), old, new,
                                  "once %s had ended" % name)


class SessionStartSharedCapCountTests(unittest.TestCase):
    """The typed count ss_parts matches the parts that take a share of the stdout cap, and its decrements. Static: the counts
    are read from the hook text, so a part added or dropped without its count fails here. The count is a pin on the hook as
    it stands: a mutant that changes the typed count fails it."""

    def test_the_parts_that_take_a_share_match_ss_parts_and_its_decrements(self):
        with open(HOOK, encoding="utf-8") as handle:
            steps = share_steps(handle.read())
        kinds = [kind for kind, _ in steps]
        starts = [value for kind, value in steps if kind == "start"]
        self.assertEqual(len(starts), 1, "expected one typed ss_parts count, found %d" % len(starts))
        parts = kinds.count("call")
        self.assertGreater(parts, 0, "scope: no part takes a share, so the count proves nothing")
        self.assertEqual(parts, 3, "%d parts take a share of the stdout cap, want 3" % parts)
        self.assertEqual(starts[0], 3, "ss_parts starts at %d, want 3: the parts that take a share" % starts[0])
        self.assertEqual(kinds, ["start"] + ["call", "take"] * (parts - 1) + ["call"],
                         "the share steps are not one take between each pair of parts: %r" % kinds)

    def test_a_comment_line_that_names_a_share_is_no_step(self):
        text = "ss_parts=3\n# a part takes $((ss_parts + 1)); it's the last one, $((ss_parts - 1)) is not run\n"
        self.assertEqual(share_steps(text), [("start", 3)])

    def test_a_hash_inside_a_string_on_a_code_line_still_counts_the_share_call(self):
        text = "ss_parts=3\nout=$(printf '#%s' \"$((ss_parts + 1))\")\n"
        self.assertEqual([kind for kind, _ in share_steps(text)], ["start", "call"])


class ShardWiring(unittest.TestCase):
    """SESSION_START_SHARD=<i>/<n> is read by this file's entry point, so two Windows jobs each run half. The split itself is
    testing/shards.py's; a bad value fails loudly and runs nothing."""

    def test_a_bad_shard_value_fails_loudly_and_runs_nothing(self):
        # Named failure: the entry point ignores SESSION_START_SHARD, so 2/1 runs the file and prints a "Ran " line. The child names no
        # case, so the loader reads the variable.
        if os.environ.get("SESSION_START_SHARD") == "2/1":  # the child of this case: a file that ignores the variable must not recurse
            self.skipTest("this run is the child of this case")
        env = {**os.environ, "SESSION_START_SHARD": "2/1"}
        r = subprocess.run([sys.executable, os.path.abspath(__file__)], capture_output=True, text=True, env=env)
        self.assertNotIn("Ran ", r.stdout + r.stderr, "SESSION_START_SHARD=2/1 ran tests")
        self.assertNotEqual(r.returncode, 0, "SESSION_START_SHARD=2/1 exited 0")
        self.assertIn("SESSION_START_SHARD", r.stdout + r.stderr, "the shard error does not name SESSION_START_SHARD")


if __name__ == "__main__":
    unittest.main(verbosity=2, testLoader=shard_loader("SESSION_START_SHARD"))
