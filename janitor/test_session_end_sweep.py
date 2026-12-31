#!/usr/bin/env python3
"""Cases for janitor/session_end_sweep.py. Standard library only, `unittest`, no pytest.

Run it from the repository root:

    python3 janitor/test_session_end_sweep.py -v

Every arm that proves the hook FAILS OPEN runs the real script as `janitor/sweep.py`'s own
subprocess grandchild would: `python3 session_end_sweep.py` with a JSON payload on stdin,
asserting the PROCESS exits 0 -- not just that some inner function returns without raising.
Claude Code only sees the process's own exit code, so that is the fact each arm has to prove
(plan, "the hook always fails open").

Every fixture repository is a REAL git repository built with real git calls, the same way
janitor/test_sweep.py's own fixtures are: a fake or mocked git would prove nothing about
`git_reads.primary_checkout`, which reads the checkout's files and shells out to git only where they do not answer.
"""
import atexit
import contextlib
import fnmatch
import io
import json
import os
import re
import runpy
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
import uuid
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(HERE)
HOOK = os.path.join(HERE, "session_end_sweep.py")
REAL_SWEEP = os.path.join(HERE, "sweep.py")
sys.path.insert(0, os.path.join(REPO_ROOT, "hooks"))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "lint"))
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _test_temp  # noqa: E402,F401  drops the caller's MAILBOX_REPO, so no run reaches the real mail repo
import guard  # noqa: E402
from guard_env import names_env_file, names_secret_file  # noqa: E402  the one predicate every form of the env rule reads, and the secret-name list the dirty-tree archive asks

VCS = "g" + "it"
IDENT = ["-c", "user.email=session-end-cases@example.invalid", "-c", "user.name=session-end-cases"]

# test-temp-standard (decisions/test-temp-standard.md): this run's folder is `<pid>-<UUID>` under the
# one temp root this repo shares with hooks/test_guard.py. The first request of a run sweeps the
# sibling run folders older than one day, and the run removes its own folder at exit.
TEMP_ROOT = os.path.join(tempfile.gettempdir(), "claude-settings-test-temp")
RUN_FOLDER_RE = re.compile(r"[0-9]+-[0-9a-f]{32}")
RUN_FOLDER_MAX_AGE = 24 * 60 * 60


def sweep_run_folders(temp_root, own, now=None):
    """Remove each sibling run folder under `temp_root` whose mtime is over a day old. `own` stays."""
    now = time.time() if now is None else now
    try:
        names = os.listdir(temp_root)
    except OSError:
        return
    for name in names:
        path = os.path.join(temp_root, name)
        if (path != own and RUN_FOLDER_RE.fullmatch(name) and os.path.isdir(path)
                and now - os.path.getmtime(path) > RUN_FOLDER_MAX_AGE):
            shutil.rmtree(path, ignore_errors=True)


os.makedirs(TEMP_ROOT, exist_ok=True)
ROOT = os.path.join(TEMP_ROOT, "%d-%s" % (os.getpid(), uuid.uuid4().hex))
os.makedirs(ROOT)
sweep_run_folders(TEMP_ROOT, ROOT)
atexit.register(shutil.rmtree, ROOT, True)


START_CAP_SECONDS = 120


def run_capped(argv, timeout, input_text="", cwd=None, env=None, start_after=None):
    """Run `argv`; return a CompletedProcess with its text output. Its output goes to files in ROOT,
    never to pipes, and the wait has a cap that fails by name.

    Why: on Windows, subprocess.run reads its pipes with no cap after a timeout kill. A grandchild that
    inherited a pipe keeps that read open for as long as the grandchild lives, so the call waits. A
    file has no such read. A process still running at `timeout` is killed, and the run raises
    AssertionError naming it, so a hang reads as a FAIL and never as a skip.

    With `start_after`, the `timeout` cap starts only when that file exists, so a slow host cannot spend
    the cap before the process reaches the point the case judges. The wait for the file has its own cap,
    START_CAP_SECONDS, and fails as a start guard, never as a hang guard.
    """
    stem = os.path.join(ROOT, uuid.uuid4().hex)
    stdin_path, out_path, err_path = stem + ".in", stem + ".out", stem + ".err"
    write(stdin_path, input_text)
    with open(stdin_path, encoding="utf-8") as stdin, \
            open(out_path, "w+", encoding="utf-8", errors="replace") as out, \
            open(err_path, "w+", encoding="utf-8", errors="replace") as err:
        proc = subprocess.Popen(argv, stdin=stdin, stdout=out, stderr=err, cwd=cwd, env=env)
        start_by = time.time() + START_CAP_SECONDS
        while start_after is not None and not os.path.exists(start_after) and proc.poll() is None:
            if time.time() > start_by:
                proc.kill()
                proc.wait(timeout=30)
                raise AssertionError("%s did not write %s in %s s, so it was killed (a start guard)"
                                     % (argv[0], start_after, START_CAP_SECONDS))
            time.sleep(0.05)  # poll step: the start wait is a condition, and START_CAP_SECONDS above caps it
        try:
            code = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=30)
            raise AssertionError("%s did not finish in %s s, so it was killed (a hang guard)"
                                 % (argv[0], timeout))
        out.seek(0)
        err.seek(0)
        return subprocess.CompletedProcess(argv, code, out.read(), err.read())


def run_vcs(where, *args):
    return run_capped([VCS, "-C", where, *args], timeout=120)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def require(condition, message):
    if not condition:
        sys.exit("fixture setup failed: " + message)


def make_repo(where, branch="main"):
    os.makedirs(where, exist_ok=True)
    require(run_vcs(where, "init", "-q", "-b", branch, ".").returncode == 0, "init %r" % where)
    write(os.path.join(where, "README.md"), "hello\n")
    require(run_vcs(where, "add", "-A").returncode == 0, "add %r" % where)
    require(run_vcs(where, *IDENT, "commit", "-q", "-m", "first").returncode == 0,
            "first commit in %r" % where)


def add_reapable_branch(where, name):
    """A branch that is a plain ancestor of `main`: the cheapest REAP shape, and not checked
    out, not protected, not the only copy anywhere."""
    require(run_vcs(where, "branch", name).returncode == 0, "branch %s in %r" % (name, where))


def local_branches(where):
    answer = run_vcs(where, "for-each-ref", "--format=%(refname:short)", "refs/heads")
    require(answer.returncode == 0, "for-each-ref in %r" % where)
    return [line.strip() for line in answer.stdout.splitlines() if line.strip()]


def run_hook(hook_payload, env_extra=None, cwd=None, timeout=120, start_after=None):
    env = dict(os.environ)
    if env_extra:
        env.update(env_extra)
    return run_capped(
        [sys.executable, HOOK],
        input_text=json.dumps(hook_payload) if hook_payload is not None else "",
        timeout=timeout, cwd=cwd, env=env, start_after=start_after,
    )


class BadInputFailsOpen(unittest.TestCase):
    """Arm 1 of 4: stdin that is not a usable JSON object. Each row is one input; each must exit 0."""

    def test_garbage_stdin_still_exits_0(self):
        # Rows: not JSON at all; empty stdin (json.loads("") raises); a JSON array, not an object.
        for stdin in ("{not json at all", "", "[1, 2, 3]"):
            with self.subTest(stdin=stdin):
                result = run_capped([sys.executable, HOOK], input_text=stdin, timeout=15)
                self.assertEqual(result.returncode, 0, result.stderr)


class NoRepositoryFailsOpen(unittest.TestCase):
    """Arm 3 of 4: `cwd` names a real directory that holds no git repository at all."""

    def test_directory_in_no_repository_still_exits_0(self):
        empty_dir = tempfile.mkdtemp(prefix="no_repo_", dir=ROOT)
        result = run_hook({"hook_event_name": "SessionEnd", "cwd": empty_dir})
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_directory_in_no_repository_sweeps_nothing(self):
        """Not just exit 0: the real sweep must never have run at all, proven by no restore
        log and no tombstone appearing anywhere `guard.config_dir()` could have pointed."""
        empty_dir = tempfile.mkdtemp(prefix="no_repo_sweep_", dir=ROOT)
        cfg = os.path.join(ROOT, "cfg_no_repo")
        result = run_hook(
            {"hook_event_name": "SessionEnd", "cwd": empty_dir},
            env_extra={"CLAUDE_CONFIG_DIR": cfg},
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(os.path.exists(os.path.join(cfg, "janitor", "restore-log.jsonl")))


class MissingSweepFailsOpen(unittest.TestCase):
    """Arm 2 of 4: janitor/sweep.py, as this hook would find it, does not exist."""

    def test_missing_sweep_still_exits_0(self):
        repo = os.path.join(ROOT, "missing_sweep_repo")
        make_repo(repo)
        result = run_hook(
            {"hook_event_name": "SessionEnd", "cwd": repo},
            env_extra={"JANITOR_SWEEP_PATH": os.path.join(ROOT, "no-such-sweep.py")},
        )
        self.assertEqual(result.returncode, 0, result.stderr)


class RaisingOrHangingSweepFailsOpen(unittest.TestCase):
    """Arm 4 of 4, two sub-cases: the sweep this hook calls raises, or hangs past the hook's own
    timeout. Both must still let the hook process itself exit 0."""

    @classmethod
    def setUpClass(cls):
        cls.repo = os.path.join(ROOT, "raising_hanging_repo")
        make_repo(cls.repo)

        cls.raising_sweep = os.path.join(ROOT, "fake_sweep_raises.py")
        write(cls.raising_sweep, textwrap.dedent("""\
            import sys
            raise RuntimeError("this fake sweep always raises")
        """))

    def test_raising_sweep_still_exits_0(self):
        result = run_hook(
            {"hook_event_name": "SessionEnd", "cwd": self.repo},
            env_extra={"JANITOR_SWEEP_PATH": self.raising_sweep},
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_hanging_sweep_still_exits_0_and_does_not_wait_out_the_hang(self):
        """The hook is called in-process with 10 s of its ceiling left, and its sweep hangs. The clock is
        synthetic: the hook reads time only through the module's `time`, so that name is replaced, and no real
        time passes. The sweep's run is replaced too. It takes the timeout the hook hands it, moves the clock
        by that much (the kill comes at the timeout) and raises TimeoutExpired, as subprocess.run does. The
        claims: the hook starts the sweep once, with a number for its timeout, and it returns inside the time
        it had left on that clock. A timeout that is None, or that reaches past the time left, fails the case.
        The kill itself is pinned in hooks/test_nowindow.py. The case names no margin: the time left is what
        the hook itself reads."""
        import session_end_sweep
        time_left = 10.0
        now = [1000.0]
        clock = mock.Mock(monotonic=lambda: now[0])
        real_run = session_end_sweep._nowindow.run
        sweep_timeouts = []

        def run_or_hang(argv, *args, **kwargs):
            if argv[1:2] != [session_end_sweep.SWEEP_PATH]:
                return real_run(argv, *args, **kwargs)  # the scratchpad's `ps` read: a real call, unchanged
            timeout = kwargs.get("timeout")
            sweep_timeouts.append(timeout)
            if isinstance(timeout, (int, float)):
                now[0] += timeout  # the hang runs until its timeout, and the kill comes then
            raise subprocess.TimeoutExpired(argv, timeout)

        hook = {"hook_event_name": "SessionEnd", "cwd": self.repo}
        cfg = tempfile.mkdtemp(prefix="hang_cfg_", dir=ROOT)
        self.addCleanup(shutil.rmtree, cfg, True)
        started = now[0]
        with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": cfg}), \
                mock.patch.object(session_end_sweep, "time", clock), \
                mock.patch.object(session_end_sweep, "_nowindow", mock.Mock(run=run_or_hang)):
            try:
                session_end_sweep.handle(
                    hook, elapsed_seconds=session_end_sweep.SESSION_END_CEILING_SECONDS - time_left)
            except Exception as error:  # the hook never raises: a raise past it is the claim failing
                self.fail("the hook raised %r instead of returning inside its time" % (error,))
        self.assertEqual(len(sweep_timeouts), 1,
                         "the hook started the sweep %d times, want once: the hang was not tested" % len(sweep_timeouts))
        self.assertIsInstance(sweep_timeouts[0], (int, float),
                              "the sweep got timeout %r, not a bound, so the hang would run on" % (sweep_timeouts[0],))
        spent = now[0] - started
        self.assertLessEqual(spent, time_left,
                             "the hook returned %.2f s after it started, with %.1f s left: it waited out the hang"
                             % (spent, time_left))


class SweepsOnlyTheEndingSessionsRepository(unittest.TestCase):
    """Sweeps the ending session's OWN repository, and no other one on disk."""

    def test_sweeps_repo_a_leaves_repo_b_untouched(self):
        repo_a = os.path.join(ROOT, "repo_a")
        repo_b = os.path.join(ROOT, "repo_b")
        make_repo(repo_a)
        make_repo(repo_b)
        add_reapable_branch(repo_a, "reap-me-a")
        add_reapable_branch(repo_b, "reap-me-b")
        require("reap-me-a" in local_branches(repo_a), "fixture: repo_a has its reapable branch")
        require("reap-me-b" in local_branches(repo_b), "fixture: repo_b has its reapable branch")

        cfg = os.path.join(ROOT, "cfg_scoped")
        result = run_hook(
            {"hook_event_name": "SessionEnd", "cwd": repo_a},
            env_extra={"CLAUDE_CONFIG_DIR": cfg},
        )
        self.assertEqual(result.returncode, 0, result.stderr)

        self.assertNotIn("reap-me-a", local_branches(repo_a),
                          "the ending session's own repository should have been swept")
        self.assertIn("reap-me-b", local_branches(repo_b),
                       "a sibling repository must not be touched")

    def test_worktree_cwd_sweeps_the_primary_checkout_not_the_worktree_itself(self):
        """The dangerous mis-resolution this hook must avoid: pointing the sweep AT a linked
        worktree path instead of its primary checkout. If that ever regressed, the primary
        checkout's own worktree entry would stop being excluded from `decide_worktree` and
        could be evaluated as reapable -- proven here by asserting the primary checkout still
        exists after the sweep runs, not merely by asserting the hook exits 0.

        The linked worktree itself is NOT asserted to survive: no session record marks it live
        (this fixture never writes one), so `guard.worktree_live_session` correctly answers
        "not live" and the sweep correctly reaps it -- the same way it would reap any worktree
        whose session has ended and left no other claim on it. That is the sweep working as
        designed, not the defect this arm guards against."""
        primary = os.path.join(ROOT, "wt_primary")
        make_repo(primary)
        add_reapable_branch(primary, "reap-me-from-worktree")
        wt_branch = "wt-feature"
        require(run_vcs(primary, "branch", wt_branch).returncode == 0, "branch for worktree")
        wt_path = os.path.join(ROOT, "wt_linked")
        require(run_vcs(primary, "worktree", "add", wt_path, wt_branch).returncode == 0,
                "worktree add")
        require(os.path.isdir(wt_path), "fixture: linked worktree exists before the sweep")

        cfg = os.path.join(ROOT, "cfg_worktree_cwd")
        result = run_hook(
            {"hook_event_name": "SessionEnd", "cwd": wt_path},
            env_extra={"CLAUDE_CONFIG_DIR": cfg},
        )
        self.assertEqual(result.returncode, 0, result.stderr)

        self.assertTrue(os.path.isdir(primary), "the primary checkout must survive the sweep")
        self.assertNotIn("reap-me-from-worktree", local_branches(primary),
                          "the shared repository's reapable branch should still have been swept")

    def test_subdirectory_cwd_sweeps_its_own_repository_and_not_the_sibling(self):
        """A cwd inside a checkout (not its root) must resolve to that checkout's root, and the
        sibling checkout must be left alone."""
        repo_a = os.path.join(ROOT, "repo_a_sub")
        repo_b = os.path.join(ROOT, "repo_b_sub")
        make_repo(repo_a)
        make_repo(repo_b)
        add_reapable_branch(repo_a, "reap-me-a-sub")
        add_reapable_branch(repo_b, "reap-me-b-sub")
        subdir = os.path.join(repo_a, "src", "deep")
        os.makedirs(subdir, exist_ok=True)

        cfg = os.path.join(ROOT, "cfg_subdir_cwd")
        result = run_hook(
            {"hook_event_name": "SessionEnd", "cwd": subdir},
            env_extra={"CLAUDE_CONFIG_DIR": cfg},
        )
        self.assertEqual(result.returncode, 0, result.stderr)

        self.assertNotIn("reap-me-a-sub", local_branches(repo_a),
                         "a cwd inside the checkout should sweep that checkout")
        self.assertIn("reap-me-b-sub", local_branches(repo_b),
                      "a sibling repository must not be touched")


class SessionEndBudgetReadFromTheRows(unittest.TestCase):
    """session_end_sweep reads its ceiling, its exit margin and its least useful sweep from hooks/limits.json, through
    hooks/limits.py. A fixture file gives each one a value that no real row holds, so a build that types its own number
    fails here. The module is reloaded under the fixture, and again from the real file after each case."""

    CEILING, MARGIN, MIN_USEFUL = 47.0, 5.0, 2.0

    def setUp(self):
        import importlib
        import limits
        import session_end_sweep
        with open(os.path.join(REPO_ROOT, "hooks", "limits.json"), encoding="utf-8") as handle:
            real = json.load(handle)["rows"]
        ceiling_row = next(row for row in real if row["id"] == "session-end-hook-timeout-most")
        fixture_rows = [dict(ceiling_row, id=row_id, value=value) for row_id, value in (
            ("session-end-hook-timeout-most", self.CEILING),
            ("session-end-exit-margin", self.MARGIN),
            ("session-end-min-useful-sweep", self.MIN_USEFUL))]
        folder = tempfile.mkdtemp(prefix="session_end_rows_", dir=ROOT)
        self.addCleanup(shutil.rmtree, folder, True)
        path = os.path.join(folder, "limits.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump({"rows": fixture_rows}, handle)
        self.mod = session_end_sweep
        patcher = mock.patch.object(limits, "limits_path", return_value=path)
        patcher.start()
        self.addCleanup(importlib.reload, session_end_sweep)  # registered first, so it runs last: from the real file
        self.addCleanup(patcher.stop)
        importlib.reload(session_end_sweep)

    def test_the_ceiling_is_the_row_value(self):
        self.assertEqual(self.mod.SESSION_END_CEILING_SECONDS, self.CEILING,
                         "the hook's ceiling is %r, not the value of its row (%r)" % (self.mod.SESSION_END_CEILING_SECONDS, self.CEILING))

    def test_the_sweep_gets_the_whole_time_left_under_the_row_values(self):
        self.assertAlmostEqual(self.mod.remaining_sweep_timeout_seconds(0.0), self.CEILING - self.MARGIN,
                               msg="at 0 s spent the sweep timeout is %r, want the ceiling less the exit margin row"
                                   % (self.mod.remaining_sweep_timeout_seconds(0.0),))

    def test_a_sweep_with_less_than_the_least_useful_time_left_is_skipped_at_the_row_boundary(self):
        boundary = self.CEILING - self.MARGIN - self.MIN_USEFUL  # the elapsed time at which exactly MIN_USEFUL is left
        self.assertIsNone(self.mod.remaining_sweep_timeout_seconds(boundary + 0.01),
                          "0.01 s under the least useful sweep is still run: the sweep is not skipped at the row's floor")
        got = self.mod.remaining_sweep_timeout_seconds(boundary - 0.01)
        self.assertIsNotNone(got, "0.01 s over the least useful sweep is skipped: the floor is above the row's value")
        self.assertAlmostEqual(got, self.MIN_USEFUL + 0.01, places=6)


class HookBudgetFitsUnderItsHostCeiling(unittest.TestCase):
    """The timeout settings.json gives this hook is the hook's own ceiling and the limits row that names it. The
    numbers are read from the real settings.json and the real limits.json in this checkout, never copied into this file."""

    SETTINGS_PATH = os.path.join(REPO_ROOT, "settings.json")

    @staticmethod
    def _session_end_timeout(settings):
        for entry in settings.get("hooks", {}).get("SessionEnd", []):
            for h in entry.get("hooks", []):
                if "session_end_sweep.py" in (h.get("command") or ""):
                    return h.get("timeout")
        return None

    def _wired_timeout(self):
        """Return the timeout settings.json gives this hook, or skip when the hook is disarmed.

        Two different states reach this point, and folding them together would hide one of
        them. An ABSENT `SessionEnd` key is the disarm recorded in
        decisions/session-sweep-armed-on-liveness.md. There is no
        ceiling to check, so the three arms below have nothing to say, and they skip. The skip
        reads the config itself, so these arms come back on their own the day the hook returns.
        Nobody has to remember to remove a marker.

        A `SessionEnd` key that IS present but names no entry for this hook is the other state.
        That is a real defect, never the disarm, so it fails the way it always did.
        """
        timeout = self._session_end_timeout(self.settings)
        if timeout is None and "SessionEnd" not in self.settings.get("hooks", {}):
            raise unittest.SkipTest(
                "the SessionEnd hook is disarmed, see "
                "decisions/session-sweep-armed-on-liveness.md"
            )
        self.assertIsNotNone(timeout, "no SessionEnd entry in settings.json calls this hook")
        return timeout

    def setUp(self):
        import session_end_sweep
        self.mod = session_end_sweep
        with open(self.SETTINGS_PATH, encoding="utf-8") as handle:
            self.settings = json.load(handle)

    def test_guard_git_call_timeout_constant_matches_the_real_guard_git(self):
        """session_end_sweep.GUARD_GIT_CALL_TIMEOUT_SECONDS is a plain, hand-typed constant, so
        nothing else stops `git_reads._git`'s real subprocess timeout drifting away from it. THIS
        TEST reads the name the timeout takes out of `git_reads._git`'s own source and pins its value
        against the module's constant. The three arithmetic/settings.json arms around it never re-read
        git_reads.py, so a bump of `git_reads.READ_TOTAL_SECONDS` turns only this arm red."""
        import importlib
        import inspect
        import re
        git_reads = importlib.import_module("git_reads")
        match = re.search(r"timeout\s*=\s*([A-Z_]+)\b", inspect.getsource(git_reads._git))
        self.assertIsNotNone(match, "could not find git_reads._git's own timeout= in its source")
        real_timeout = float(getattr(git_reads, match.group(1)))
        self.assertEqual(
            real_timeout, self.mod.GUARD_GIT_CALL_TIMEOUT_SECONDS,
            "git_reads._git's real subprocess timeout (%r) no longer matches "
            "session_end_sweep.GUARD_GIT_CALL_TIMEOUT_SECONDS (%r); update the hand-typed "
            "constant"
            % (real_timeout, self.mod.GUARD_GIT_CALL_TIMEOUT_SECONDS),
        )

    def test_settings_json_timeout_is_the_ceiling_the_row_names(self):
        """The hook's own ceiling is the timeout settings.json gives it, and that number is the limits row
        `session-end-hook-timeout-most`. The hook stops on time against the ceiling, so a wired timeout
        above it would leave the hook's own exit nothing to do."""
        import limits
        timeout = self._wired_timeout()
        row = limits.limit("session-end-hook-timeout-most")
        self.assertEqual(float(timeout), float(row),
                         "settings.json's SessionEnd timeout (%r) is not the limits row's value (%r)" % (timeout, row))
        self.assertEqual(float(timeout), self.mod.SESSION_END_CEILING_SECONDS,
                         "the hook's ceiling (%r) is not the timeout settings.json gives it (%r)"
                         % (self.mod.SESSION_END_CEILING_SECONDS, timeout))

# Candidate basenames for the permission deny list, for Read and for Edit. Each one is checked at the
# root and in a folder. The expected verdict is the guard's own predicate, so a name is denied exactly
# when the guard holds it. The candidates are samples: the predicate decides, not this list.
ENV_REFUSE_CANDIDATES = (
    ".env", ".env.local", ".envrc", ".environment", ".envrc.example", ".env.example",
    ".env.example.bak", ".gitignore", "env", "config.env",
)


def _denied_by(entries, tool, path):
    """True when the permission entries deny `tool` on `path`, a file that may sit in a folder.

    The entries are read in order, and the last entry that matches decides. `Tool(glob)` denies, and
    `Tool(!glob)` lifts a denial, so a carve-out written ahead of its deny does not lift it. A glob
    with no slash, bare or under `**/`, matches the basename at any depth. A glob with a slash
    matches the whole path.
    """
    denied = False
    for entry in entries:
        found = re.fullmatch(r"(\w+)\((!?)(.+)\)", entry)
        if not found or found.group(1) != tool:
            continue
        glob = found.group(3)
        if glob.startswith("**/"):
            glob = glob[3:]
        target = path if "/" in glob else path.rsplit("/", 1)[-1]
        if fnmatch.fnmatchcase(target, glob):
            denied = not found.group(2)
    return denied


class PermissionsDenyCarriesTheStateFreeGuardRules(unittest.TestCase):
    """The second permissions.deny layer must keep every entry it shipped with, so a missing
    interpreter still blocks .env* (see settings.json, "permissions.deny").
    pkill, killall and the installed config paths are no deny entries: such an entry refuses before the hook runs, so an owner override
    could not lift it. The guard refuses them (machine-wide-kill, frozen-path), and the guard launcher blocks when
    python or guard.py is missing; the two cases below pin those two halves."""

    EXPECTED = (
        "Read(.env)", "Edit(.env)", "Read(.env.*)",
        "Edit(.env.*)", "Read(!.env.example)", "Edit(!.env.example)",
    )

    def test_deny_list_has_every_state_free_rule(self):
        with open(os.path.join(REPO_ROOT, "settings.json"), encoding="utf-8") as handle:
            deny = json.load(handle)["permissions"]["deny"]
        missing = [e for e in self.EXPECTED if e not in deny]
        self.assertFalse(missing, "settings.json permissions.deny is missing: %r" % missing)

    def test_deny_list_holds_no_pkill_or_killall_entry(self):
        with open(os.path.join(REPO_ROOT, "settings.json"), encoding="utf-8") as handle:
            deny = json.load(handle)["permissions"]["deny"]
        held = [e for e in deny if e.startswith(("Bash(pkill", "Bash(killall"))]
        self.assertEqual(held, [], "an owner override cannot lift a deny entry")

    def test_settings_refuse_no_installed_config_path(self):
        with open(os.path.join(REPO_ROOT, "settings.json"), encoding="utf-8") as handle:
            deny = json.load(handle)["permissions"]["deny"]
        held = [e for e in deny if "~/.claude/" in e]
        self.assertEqual(held, [], "an owner override cannot lift a deny entry")

    def test_the_refuse_reader_reads_the_forms_the_repo_writes(self):
        """The reader under the env cases below must read the entry forms settings.json uses, or
        those cases prove nothing."""
        self.assertTrue(_denied_by(["Read(.env)"], "Read", ".env"))
        self.assertTrue(_denied_by(["Read(.env)"], "Read", "config/.env"))  # a bare glob is any depth
        self.assertTrue(_denied_by(["Read(**/.env)"], "Read", "config/.env"))
        self.assertTrue(_denied_by(["Read(.env.*)"], "Read", ".env.local"))
        self.assertFalse(_denied_by(["Read(.env.*)", "Read(!.env.example)"], "Read", ".env.example"))
        self.assertTrue(_denied_by(["Read(!.env.example)", "Read(.env.*)"], "Read", ".env.example"))
        self.assertFalse(_denied_by(["Edit(.env)"], "Read", ".env"))

    def test_read_and_edit_refuse_match_the_guard_predicate_at_any_depth(self):
        """For each candidate basename, the deny list denies Read and Edit exactly when the guard's own
        predicate holds it, at the root and in a folder. A name the guard does not hold stays open."""
        with open(os.path.join(REPO_ROOT, "settings.json"), encoding="utf-8") as handle:
            deny = json.load(handle)["permissions"]["deny"]
        for tool in ("Read", "Edit"):
            for name in ENV_REFUSE_CANDIDATES:
                held = names_env_file(name)
                for path in (name, "config/" + name):
                    with self.subTest(tool=tool, path=path):
                        self.assertEqual(_denied_by(deny, tool, path), held,
                                         "%s(%s): the guard holds it %s" % (tool, path, held))

    def guard_launcher(self):
        with open(os.path.join(REPO_ROOT, "settings.json"), encoding="utf-8") as handle:
            pre = json.load(handle)["hooks"]["PreToolUse"]
        rows = [h["command"] for e in pre for h in e["hooks"]
                if h.get("type") == "command" and "guard.py" in h.get("command", "")
                and "stall_watch" not in h["command"]]
        self.assertEqual(len(rows), 1, "want one guard.py launcher, found %d" % len(rows))
        return rows[0]

    def run_launcher(self, with_guard, path):
        import shutil, tempfile
        shell = shutil.which("sh")
        if not shell:
            self.skipTest("no sh on this host")
        with tempfile.TemporaryDirectory(dir=ROOT) as cfg, tempfile.TemporaryDirectory(dir=ROOT) as empty:
            if with_guard:
                os.makedirs(os.path.join(cfg, "hooks"))
                open(os.path.join(cfg, "hooks", "guard.py"), "w").close()
            env = dict(os.environ, CLAUDE_CONFIG_DIR=cfg, PATH=empty if path is None else path)
            return run_capped([shell, "-c", self.guard_launcher()], input_text="{}", env=env, timeout=60)

    def test_the_guard_launcher_blocks_when_guard_py_is_missing(self):
        r = self.run_launcher(False, None)
        self.assertEqual(r.returncode, 2, r.stderr)

    def test_the_guard_launcher_blocks_when_python_is_missing(self):
        r = self.run_launcher(True, None)
        self.assertEqual(r.returncode, 2, r.stderr)

    def test_the_guard_denies_pkill_and_killall_as_machine_wide_kill(self):
        import tempfile
        guard = os.environ.get("GUARD_UNDER_TEST") or os.path.join(REPO_ROOT, "hooks", "guard.py")
        for command in ("pkill -f node", "pkill node", "killall node"):
            with self.subTest(command=command), tempfile.TemporaryDirectory() as cfg, \
                    tempfile.TemporaryDirectory() as work:
                env = dict(os.environ, CLAUDE_CONFIG_DIR=cfg, CLAUDE_GUARD_ROOT_PID=str(os.getpid()))
                env.pop("PYTHONPATH", None)
                env.pop("CLAUDE_CODE_SESSION_ID", None)
                payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": work})
                r = run_capped([sys.executable, guard], input_text=payload, env=env, timeout=120)
                self.assertEqual(r.returncode, 0, r.stderr)
                out = json.loads(r.stdout)["hookSpecificOutput"]
                self.assertEqual(out["permissionDecision"], "deny", r.stdout)
                self.assertIn("machine-wide-kill", out["permissionDecisionReason"])


class SweepReceivesTheRemainingBudgetNotAFixedNumber(unittest.TestCase):
    """Arm: HookSpendsWhatRemains. `remaining_sweep_timeout_seconds` is the exact function
    `handle` calls to compute the `timeout=` it hands `subprocess.run` -- proving facts about
    IT proves facts about the value the hook actually passes, with no sleep involved (CLAUDE.md,
    "never write a waiter loop")."""

    def setUp(self):
        import session_end_sweep
        self.mod = session_end_sweep

    def test_plenty_of_budget_left_is_not_capped_at_a_fixed_number(self):
        """With plenty left, the sweep's timeout is the time left, not a fixed cap: nine more seconds of budget
        give nine more seconds of timeout, so no number the module types can cap it."""
        earlier = self.mod.remaining_sweep_timeout_seconds(1.0)
        later = self.mod.remaining_sweep_timeout_seconds(10.0)
        self.assertIsNotNone(earlier)
        self.assertIsNotNone(later)
        self.assertAlmostEqual(earlier - later, 9.0,
                               msg="the sweep timeout did not follow the time left: at 1 s spent it is %.2f s, "
                                   "at 10 s spent %.2f s" % (earlier, later))

    def test_much_of_the_budget_already_spent_shrinks_the_timeout_to_match(self):
        """The hook starts with much of its budget already spent: the timeout the sweep receives
        falls by exactly the time spent. Five more seconds spent take five seconds off the timeout,
        whatever the ceiling and margin are, so the case names no constant."""
        earlier = self.mod.remaining_sweep_timeout_seconds(40.0)
        later = self.mod.remaining_sweep_timeout_seconds(45.0)
        self.assertIsNotNone(earlier)
        self.assertIsNotNone(later)
        self.assertAlmostEqual(earlier - later, 5.0,
                               msg="five more seconds spent took %.2f s off the sweep timeout, want 5" % (earlier - later))

    def test_too_little_budget_left_returns_none(self):
        """When nothing usable remains, the function must say so (None), not a near-zero or
        negative timeout that `subprocess.run` would reject or that could not run anything
        useful. Rows: the whole ceiling spent; an untrustworthy elapsed (negative, which must not
        add time back; nan and inf, which `except ValueError` never catches); an elapsed past the
        whole ceiling. Each row is one input to the same refusal."""
        ceiling = self.mod.SESSION_END_CEILING_SECONDS
        for elapsed in (ceiling, -1000.0, float("nan"), float("inf"), ceiling + 1000.0):
            with self.subTest(elapsed=elapsed):
                self.assertIsNone(self.mod.remaining_sweep_timeout_seconds(elapsed))


class HookSweepsNothingWhenTooLittleBudgetRemains(unittest.TestCase):
    """Arm: HookSkipsTheSweepWhenBudgetIsSpent. In-process: `elapsed_seconds` reaches `handle`
    only as an explicit argument, so this arm
    calls `handle` directly, the way a caller who genuinely has an elapsed reading would, with a
    real repository and a real reapable branch.

    `subprocess.run` is monkeypatched to RECORD each call, never to raise inside the callback:
    `handle` wraps that call in `except Exception`, on purpose, because the hook must fail open,
    so a raise inside the patched function is swallowed before it ever reaches this test runner
    (a test that signals failure through the code under test is at the mercy of that code).
    The recorded list is asserted on AFTER `handle` returns, the one point
    where no exception handler of `handle`'s own stands between the fact and the check."""

    def setUp(self):
        import session_end_sweep
        self.mod = session_end_sweep

    def test_too_little_budget_left_exits_cleanly_and_sweeps_nothing(self):
        repo = os.path.join(ROOT, "budget_too_little_repo")
        make_repo(repo)
        add_reapable_branch(repo, "reap-me-budget")
        require("reap-me-budget" in local_branches(repo), "fixture: reapable branch present")

        calls = []
        real_run = self.mod.subprocess.run

        def record_call(*args, **kwargs):
            # `session_end_sweep.subprocess` is the SAME module object `guard.py` imports too --
            # patching its `.run` patches it everywhere, including the real git calls
            # `guard.primary_checkout` still needs to make. Record, and short-circuit, only the one
            # shape `handle` uses for the sweep subprocess itself; let every other call (git)
            # through to the real `subprocess.run` untouched.
            argv = args[0] if args else kwargs.get("args")
            if isinstance(argv, list) and self.mod.SWEEP_PATH in argv:
                calls.append((args, kwargs))
                return subprocess.CompletedProcess(args=argv, returncode=0, stdout="", stderr="")
            return real_run(*args, **kwargs)

        self.mod.subprocess.run = record_call
        try:
            self.mod.handle(
                {"hook_event_name": "SessionEnd", "cwd": repo},
                elapsed_seconds=self.mod.SESSION_END_CEILING_SECONDS,
            )
        finally:
            self.mod.subprocess.run = real_run

        self.assertEqual(
            calls, [], "subprocess.run must never be called when too little budget remains"
        )
        self.assertIn("reap-me-budget", local_branches(repo),
                       "nothing was swept, so the reapable branch must still be there")


    def test_the_sweep_is_not_passed_the_attended_flag(self):
        repo = os.path.join(ROOT, "budget_strict_repo")
        make_repo(repo)
        calls = []
        real_run = self.mod.subprocess.run

        def record_call(*args, **kwargs):
            argv = args[0] if args else kwargs.get("args")
            if isinstance(argv, list) and self.mod.SWEEP_PATH in argv:
                calls.append(argv)
                return subprocess.CompletedProcess(args=argv, returncode=0, stdout="", stderr="")
            return real_run(*args, **kwargs)

        self.mod.subprocess.run = record_call
        try:
            self.mod.handle({"hook_event_name": "SessionEnd", "cwd": repo}, elapsed_seconds=0)
        finally:
            self.mod.subprocess.run = real_run
        self.assertEqual(len(calls), 1)
        self.assertIn("--confirm", calls[0])
        self.assertNotIn("--attended", calls[0])  # strict is the default


def hook_starts(mod, repo, elapsed, every_call=False):
    """The argv of each sweep subprocess `handle` starts, or with `every_call`, the argv of every
    process `handle` starts, git reads included, in order. The sweep is not run: its start is
    answered with an empty success. The git reads run for real, through the patched `run`."""
    calls = []
    real_run = mod.subprocess.run

    def record_call(*args, **kwargs):
        argv = args[0] if args else kwargs.get("args")
        is_sweep = isinstance(argv, list) and mod.SWEEP_PATH in argv
        if every_call or is_sweep:
            calls.append(argv)
        if is_sweep:
            return subprocess.CompletedProcess(args=argv, returncode=0, stdout="", stderr="")
        return real_run(*args, **kwargs)

    mod.subprocess.run = record_call
    try:
        mod.handle({"hook_event_name": "SessionEnd", "cwd": repo}, elapsed_seconds=elapsed)
    finally:
        mod.subprocess.run = real_run
    return calls


def deadline_value(argv):
    """The number after `--deadline-seconds` (as two arguments or as `=N`), or None when absent."""
    for i, arg in enumerate(argv):
        if arg == "--deadline-seconds" and i + 1 < len(argv):
            return float(argv[i + 1])
        if arg.startswith("--deadline-seconds="):
            return float(arg.split("=", 1)[1])
    return None


class SweepIsToldItsTimeLeftAsADeadline(unittest.TestCase):
    """Arm: HookPassesItsTimeLeft. The SessionEnd run is the only run with a deadline, so
    `handle` must hand the sweep its time left as an explicit `--deadline-seconds N`. N is
    `remaining_sweep_timeout_seconds(elapsed)`, the same number the hook uses as its own
    subprocess timeout. Recorded as in the arm above, never a real sweep."""

    def setUp(self):
        import session_end_sweep
        self.mod = session_end_sweep

    def sweep_argv_for(self, repo, elapsed):
        return hook_starts(self.mod, repo, elapsed)

    def test_the_sweep_is_passed_the_time_left_as_a_deadline_flag(self):
        repo = os.path.join(ROOT, "deadline_flag_repo")
        make_repo(repo)
        # elapsed 0 leaves the fixed 25 s cap; elapsed 45 leaves 55 - 45 - 3 = 7 s.
        for elapsed in (0.0, 45.0):
            with self.subTest(elapsed=elapsed):
                calls = self.sweep_argv_for(repo, elapsed)
                self.assertEqual(len(calls), 1, "the hook ran the sweep %d times" % len(calls))
                value = deadline_value(calls[0])
                self.assertIsNotNone(value, "the sweep got no --deadline-seconds: %r" % (calls[0],))
                self.assertAlmostEqual(value, self.mod.remaining_sweep_timeout_seconds(elapsed))

    def test_the_sweep_is_told_it_is_the_session_end_run(self):
        """The SessionEnd run passes `--session-end`: it judges branches and worktrees in its own
        repository only, stops dead-rooted servers rooted in that repository only (the daily job
        covers the rest of the machine), and skips the loose-process report."""
        repo = os.path.join(ROOT, "session_end_flag_repo")
        make_repo(repo)
        calls = self.sweep_argv_for(repo, 0.0)
        self.assertEqual(len(calls), 1, "the hook ran the sweep %d times" % len(calls))
        self.assertIn("--session-end", calls[0],
                      "the SessionEnd sweep was not told it is session-scoped: %r" % (calls[0],))


class SessionEndStopsOnlyServersInItsRepository(unittest.TestCase):
    """The SessionEnd sweep stops a dead-rooted server
    only when the server's root is the repository that ended the session. A server rooted elsewhere on
    the machine waits for the daily job. Driven through `handle`, as a SessionEnd does: the sweep child
    runs in-process (`sweep.main`, as SessionEndFetchThrottle runs it), the machine's dead-rooted read is
    answered with fixed decisions, and the stop seam is `sweep.send_signal`, the call every stop makes."""

    def setUp(self):
        import _nowindow
        import session_end_sweep
        import sweep
        self.hook, self.sweep, self.nowindow = session_end_sweep, sweep, _nowindow
        self.cfg = tempfile.mkdtemp(prefix="scope_cfg_", dir=ROOT)

    def build(self, name):
        """One base folder under ROOT, holding:
          here      this session's repository
          sibling   another repository
          under     a linked worktree inside `here`, at here/.claude/worktrees/x
          beside    a linked worktree beside `here`, at base/here-wt. The name shares `here`'s
                    prefix, so a prefix match with no folder boundary would wrongly stop it
          .claude   so a script missing from `base` itself has `base` as its project ancestor
        Returns the realpath of `here`, and one dead-rooted decision per server, shaped as
        `sweep.find_dead_rooted` returns them. Each decision's home is `_project_ancestor` of its
        missing script, as the real read computes it."""
        base = os.path.realpath(os.path.join(ROOT, name))
        os.makedirs(os.path.join(base, ".claude"))
        here, sibling = os.path.join(base, "here"), os.path.join(base, "sibling")
        under, beside = os.path.join(here, ".claude", "worktrees", "x"), os.path.join(base, "here-wt")
        make_repo(here)
        make_repo(sibling)
        for folder in (under, beside):
            os.makedirs(os.path.join(folder, ".claude"))

        def dead(pid, home, missing):
            return {"pid": pid, "command": "sh " + missing, "missing": missing, "home": home,
                    "action": "reap", "reason": "dead-rooted-server"}

        def home_of(folder):
            return self.sweep._project_ancestor(os.path.join(folder, "tools", "serve.sh"))

        return {
            "here": here,
            "in_repo": dead(910101, here, os.path.join(here, "tools", "serve.sh")),
            "sibling": dead(910102, sibling, os.path.join(sibling, "tools", "serve.sh")),
            "ancestor": dead(910103, base, os.path.join(base, "elsewhere", "x.sh")),
            "under": dead(910104, home_of(under), os.path.join(under, "tools", "serve.sh")),
            "beside": dead(910105, home_of(beside), os.path.join(beside, "tools", "serve.sh")),
        }

    def session_end(self, repo, decisions):
        """One SessionEnd for `repo`, with the machine's dead-rooted read answered by `decisions`.
        Returns the pids the sweep stopped, the root of each sweep child, what the sweep raised, and
        each kill that bypassed send_signal."""
        stopped, roots, raised, kills = [], [], [], []
        real_run, real_kill = self.nowindow.run, os.kill

        def sweep_in_process(argv, *args, **kwargs):
            if isinstance(argv, list) and self.hook.SWEEP_PATH in argv:
                roots.append(os.path.normcase(os.path.realpath(argv[2])))
                try:
                    with contextlib.redirect_stdout(io.StringIO()):
                        code = self.sweep.main(argv[2:])
                except (Exception, SystemExit) as exc:
                    raised.append(repr(exc))
                    code = 1
                return subprocess.CompletedProcess(argv, code or 0, "", "")
            return real_run(argv, *args, **kwargs)

        def stop(pid):
            stopped.append(pid)
            return True

        def kill(pid, sig):
            if sig == 0:
                return real_kill(pid, sig)  # a liveness probe, not a stop
            kills.append(pid)

        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": self.cfg}))
            stack.enter_context(mock.patch.object(self.nowindow, "run", sweep_in_process))
            stack.enter_context(mock.patch.object(os, "kill", kill))
            stack.enter_context(mock.patch.object(self.sweep, "find_dead_rooted", lambda: decisions))
            stack.enter_context(mock.patch.object(self.sweep, "send_signal", stop))
            stack.enter_context(mock.patch.object(self.sweep, "find_swept_listeners",
                                                  lambda paths: []))
            stack.enter_context(mock.patch.object(self.sweep, "sim_tier",
                                                  lambda confirm, record_path=None: []))
            stack.enter_context(mock.patch.object(self.sweep, "temp_pass", lambda confirm: 0))
            stack.enter_context(mock.patch.object(self.sweep, "print_grace_period_report",
                                                  lambda *a, **k: None))
            self.hook.handle({"hook_event_name": "SessionEnd", "cwd": repo}, elapsed_seconds=0.0)
        return stopped, roots, raised, kills

    def test_a_dead_server_outside_this_repository_is_not_stopped(self):
        fx = self.build("scope_mixed")
        stopped, roots, raised, kills = self.session_end(
            fx["here"], [fx["in_repo"], fx["sibling"], fx["ancestor"]])
        self.assertEqual(raised, [], "the sweep child raised, so this run proved nothing: %r" % (raised,))
        self.assertEqual(roots, [os.path.normcase(fx["here"])],
                         "the sweep child was not given this repository as its root")
        self.assertIn(fx["in_repo"]["pid"], stopped,
                      "a dead server rooted in this repository was not stopped")
        self.assertNotIn(fx["sibling"]["pid"], stopped,
                         "the session-end sweep stopped a dead server rooted in a sibling repository")
        self.assertNotIn(fx["ancestor"]["pid"], stopped,
                         "the session-end sweep stopped a dead server rooted in a folder above this "
                         "repository")
        self.assertEqual(kills, [], "a kill bypassed send_signal: %r" % (kills,))

    def test_a_session_end_with_only_outside_servers_stops_none(self):
        fx = self.build("scope_only_outside")
        stopped, roots, raised, kills = self.session_end(fx["here"], [fx["sibling"], fx["ancestor"]])
        self.assertEqual(raised, [], "the sweep child raised, so this run proved nothing: %r" % (raised,))
        self.assertEqual(roots, [os.path.normcase(fx["here"])],
                         "the sweep child was not given this repository as its root")
        self.assertEqual(stopped, [],
                         "the session-end sweep stopped dead servers rooted outside this repository: "
                         "%r" % (stopped,))
        self.assertEqual(kills, [], "a kill bypassed send_signal: %r" % (kills,))

    def test_worktree_under_this_repository_stops_and_sibling_worktree_does_not(self):
        fx = self.build("scope_worktrees")
        stopped, roots, raised, kills = self.session_end(fx["here"], [fx["under"], fx["beside"]])
        self.assertEqual(raised, [], "the sweep child raised, so this run proved nothing: %r" % (raised,))
        self.assertEqual(roots, [os.path.normcase(fx["here"])],
                         "the sweep child was not given this repository as its root")
        self.assertIn(fx["under"]["pid"], stopped,
                      "a dead server rooted in a linked worktree under this repository was not stopped")
        self.assertNotIn(fx["beside"]["pid"], stopped,
                         "the session-end sweep stopped a dead server rooted in a linked worktree "
                         "beside this repository")
        self.assertEqual(kills, [], "a kill bypassed send_signal: %r" % (kills,))


class SessionEndHookStartsOneSweepProcess(unittest.TestCase):
    """Cost of the SessionEnd path (rule outcomes-mechanize-rules: a test proves the cost a hook
    states). One payload with a cwd and no scratchpad, the case every session end takes.

    Measured with `hook_starts(..., every_call=True)`, one fixture repository with one commit. In a plain
    checkout `git_reads.primary_checkout` reads the files, so the hook starts 0 git reads, 1 sweep subprocess
    and 0 `ps` reads (no scratchpad in the payload). With a git location variable set (GIT_DIR) the reader
    falls back to git, and the git reads come back: GIT_FALLBACK_GIT_READS of them, naming the same repository.
    The sweep's own pid-list reads are measured by SessionEndScopeTests in janitor/test_sweep.py.
    """

    GIT_FALLBACK_GIT_READS = 2  # git_reads._read_common_dir's two git calls: --show-toplevel, then --git-common-dir

    def setUp(self):
        import git_reads
        import session_end_sweep
        self.mod = session_end_sweep
        self.git_reads = git_reads

    def starts_for(self, repo):
        """(sweep argvs, ps argvs, git argvs) that one session end starts on `repo`."""
        starts = hook_starts(self.mod, repo, 0.0, every_call=True)
        sweeps = [a for a in starts if isinstance(a, list) and self.mod.SWEEP_PATH in a]
        ps = [a for a in starts if isinstance(a, list) and a and a[0] == "ps"]
        git = [a for a in starts if isinstance(a, list) and a and a[0] == "git"]
        return sweeps, ps, git

    def test_the_hook_starts_exactly_one_sweep_subprocess_and_no_ps(self):
        repo = os.path.join(ROOT, "cost_one_sweep_repo")
        make_repo(repo)
        with mock.patch.dict(os.environ):
            for name in getattr(self.git_reads, "_GIT_LOCATION_ENV", ()):
                os.environ.pop(name, None)  # a plain checkout: no git location variable from the caller's shell
            sweeps, ps, git = self.starts_for(repo)
        self.assertEqual(len(sweeps), 1, "the hook started %d sweep subprocesses" % len(sweeps))
        self.assertEqual(len(ps), 0, "the hook started %d ps reads with no scratchpad" % len(ps))
        self.assertEqual(len(git), 0, "the hook started %d git reads, expected 0: the plain checkout's "
                                      "primary read is by file" % len(git))

    def test_a_git_location_variable_makes_the_hook_read_git_again(self):
        repo = os.path.join(ROOT, "cost_git_fallback_repo")
        make_repo(repo)
        with mock.patch.dict(os.environ, {"GIT_DIR": os.path.join(repo, ".git")}):
            sweeps, ps, git = self.starts_for(repo)
        self.assertEqual(len(sweeps), 1, "the hook started %d sweep subprocesses with GIT_DIR set" % len(sweeps))
        self.assertEqual(len(ps), 0, "the hook started %d ps reads with no scratchpad" % len(ps))
        self.assertEqual(len(git), self.GIT_FALLBACK_GIT_READS,
                         "the hook started %d git reads with GIT_DIR set, expected the %d of the git fallback"
                         % (len(git), self.GIT_FALLBACK_GIT_READS))
        root = sweeps[0][sweeps[0].index(self.mod.SWEEP_PATH) + 1]
        self.assertEqual(os.path.normcase(os.path.realpath(root)), os.path.normcase(os.path.realpath(repo)),
                         "the git fallback named %r as the primary checkout, expected %r" % (root, repo))


class SessionEndHookReadsKeepTheTotalTimeCap(unittest.TestCase):
    """The hook's budget is sized on a total-time cap per git read (HookBudgetFitsUnderItsHostCeiling), so the script
    run keeps that cap, not the silence window a read takes in another hook (decision hang-stop)."""

    def test_each_git_read_of_the_script_run_is_capped_on_total_time(self):
        import git_reads
        repo = os.path.join(ROOT, "total_cap_repo")
        make_repo(repo)
        payload = json.dumps({"hook_event_name": "SessionEnd", "cwd": repo})
        env = {"GIT_DIR": os.path.join(repo, ".git"),  # git reads in place of file reads
               "JANITOR_SWEEP_PATH": os.path.join(ROOT, "no-sweep.py")}  # no sweep starts
        with mock.patch.dict(os.environ, env), mock.patch.object(sys, "stdin", io.StringIO(payload)), \
                mock.patch.object(sys, "path", list(sys.path)), \
                mock.patch.object(git_reads._nowindow, "run", wraps=git_reads._nowindow.run) as run:
            with self.assertRaises(SystemExit):
                runpy.run_path(HOOK, run_name="__main__")
        bounds = [(c.kwargs.get("timeout"), c.kwargs.get("hang")) for c in run.call_args_list if c.args[0][0] == "git"]
        self.assertTrue(bounds, "scope: the hook ran no git read")
        self.assertEqual(set(bounds), {(10, None)}, "a read of the script run is not on the 10 s total-time cap")


from sweep import FETCH_THROTTLE_SECONDS  # noqa: E402  the window, read from its one home


def make_repo_with_remote(where):
    """A repo with an `origin` it has pushed to, so `ls-remote` has a remote to list."""
    make_repo(where)
    remote = where + "_remote.git"
    require(run_vcs(ROOT, "init", "-q", "--bare", remote).returncode == 0, "bare %r" % remote)
    require(run_vcs(where, "remote", "add", "origin", remote).returncode == 0, "remote add")
    require(run_vcs(where, "push", "-q", "-u", "origin", "main").returncode == 0, "push")
    run_vcs(where, "remote", "set-head", "origin", "main")


class SessionEndFetchThrottle(unittest.TestCase):
    """The SessionEnd sweep fetches and ls-remotes a repository at most once per 10 minutes.

    The tests fix this CONTRACT for the builder: the last fetch of each repository is one file in
    `<config dir>/state/sweep-fetch/`, named by the repository's common git dir, holding the
    decimal Unix time (seconds, wall clock) of that fetch. The common git dir is the key because
    every worktree of one clone shares its remote. The tests never read a file name; they list
    the folder, and rewrite or delete what they find.

    The hook is driven through `session_end_sweep.handle`, as a SessionEnd does. Its sweep child
    runs in-process (`sweep.main` on the hook's own argv), and `_nowindow.run`, the one home of
    every child start, is wrapped to count each `git fetch` and `git ls-remote` before running the
    real git."""

    RECORD_DIR = ("state", "sweep-fetch")
    # a fixed wall-clock second, well behind the real clock: a record written from the real clock cannot pass for it
    PINNED_WALL_CLOCK = 1_500_000_000.0

    def setUp(self):
        import _nowindow
        import session_end_sweep
        import sweep
        self.hook, self.sweep, self.nowindow = session_end_sweep, sweep, _nowindow
        self.cfg = tempfile.mkdtemp(prefix="throttle_cfg_", dir=ROOT)
        self.calls = []  # (kind, realpath of the -C folder)
        self.real_run = _nowindow.run
        self.saved_cfg = os.environ.get("CLAUDE_CONFIG_DIR")
        os.environ["CLAUDE_CONFIG_DIR"] = self.cfg
        _nowindow.run = self._counting_run

    def tearDown(self):
        self.nowindow.run = self.real_run
        if self.saved_cfg is None:
            os.environ.pop("CLAUDE_CONFIG_DIR", None)
        else:
            os.environ["CLAUDE_CONFIG_DIR"] = self.saved_cfg

    def _counting_run(self, argv, *args, **kwargs):
        if isinstance(argv, list) and self.hook.SWEEP_PATH in argv:
            with contextlib.redirect_stdout(io.StringIO()):
                code = self.sweep.main(argv[2:])
            return subprocess.CompletedProcess(argv, code or 0, "", "")
        if isinstance(argv, list) and "-C" in argv:
            at = argv.index("-C")
            sub = argv[at + 2:at + 3]
            if sub and sub[0] in ("fetch", "ls-remote"):
                self.calls.append((sub[0], os.path.normcase(os.path.realpath(argv[at + 1]))))
        return self.real_run(argv, *args, **kwargs)

    def session_end(self, cwd):
        self.hook.handle({"hook_event_name": "SessionEnd", "cwd": cwd}, elapsed_seconds=0.0)

    def pinned_clock(self):
        """The sweep's wall clock, pinned to PINNED_WALL_CLOCK. A fixture stamped from that value and the
        sweep that judges it read one instant, so a stall between the stamp and the judge cannot flip it."""
        pinned = mock.MagicMock(wraps=time)
        pinned.time.return_value = self.PINNED_WALL_CLOCK
        return mock.patch.object(self.sweep, "time", pinned)

    def counts(self, repo):
        where = os.path.normcase(os.path.realpath(repo))
        mine = [kind for kind, path in self.calls if path == where]
        return mine.count("fetch"), mine.count("ls-remote")

    def records(self):
        folder = os.path.join(self.cfg, *self.RECORD_DIR)
        if not os.path.isdir(folder):
            return []
        return [os.path.join(folder, n) for n in sorted(os.listdir(folder))]

    def set_records(self, text):
        for path in self.records():
            write(path, text)

    def repo(self, name):
        where = os.path.join(ROOT, name)
        make_repo_with_remote(where)
        return where

    def test_first_session_end_fetches_and_records_the_time(self):
        repo = self.repo("throttle_first")
        # pinned, so the record can be checked for exact equality with the sweep's own clock reading
        with self.pinned_clock():
            self.session_end(repo)
        fetches, listings = self.counts(repo)
        self.assertEqual(fetches, 1, "the first SessionEnd must fetch once")
        self.assertGreaterEqual(listings, 1, "the first SessionEnd must run ls-remote (counter check)")
        self.assertEqual(len(self.records()), 1, "one record per repository in the state folder")
        with open(self.records()[0], encoding="utf-8") as handle:
            self.assertEqual(float(handle.read().strip()), self.PINNED_WALL_CLOCK,
                             "the fetch record is not the sweep's own clock reading")

    def test_second_session_end_within_10_minutes_runs_no_fetch_and_no_ls_remote(self):
        repo = self.repo("throttle_second")
        self.session_end(repo)
        first = self.counts(repo)
        self.session_end(repo)
        self.assertEqual(self.counts(repo), first,
                         "the second SessionEnd inside 10 minutes ran git fetch or ls-remote")

    def test_a_record_just_inside_the_window_still_throttles(self):
        repo = self.repo("throttle_inside")
        with self.pinned_clock():
            self.session_end(repo)
            first = self.counts(repo)
            self.set_records(repr(self.PINNED_WALL_CLOCK - (FETCH_THROTTLE_SECONDS - 60)))
            self.session_end(repo)
        self.assertEqual(self.counts(repo), first)

    def test_after_10_minutes_it_fetches_again(self):
        repo = self.repo("throttle_after")
        with self.pinned_clock():
            self.session_end(repo)
            self.set_records(repr(self.PINNED_WALL_CLOCK - (FETCH_THROTTLE_SECONDS + 60)))
            self.session_end(repo)
        fetches, listings = self.counts(repo)
        self.assertEqual(fetches, 2, "a record older than 10 minutes must allow a new fetch")
        self.assertGreaterEqual(listings, 2)

    def test_the_fetch_after_the_window_renews_the_record(self):
        repo = self.repo("throttle_renew")
        with self.pinned_clock():
            self.session_end(repo)
            self.set_records(repr(self.PINNED_WALL_CLOCK - (FETCH_THROTTLE_SECONDS + 60)))
            self.session_end(repo)
            self.session_end(repo)
        self.assertEqual(self.counts(repo)[0], 2, "the renewed record must throttle the third call")

    def test_two_repositories_each_get_their_own_fetch(self):
        repo_a, repo_b = self.repo("throttle_a"), self.repo("throttle_b")
        self.session_end(repo_a)
        self.session_end(repo_b)
        self.assertEqual(self.counts(repo_a)[0], 1)
        self.assertEqual(self.counts(repo_b)[0], 1, "repo B must not borrow repo A's record")
        self.assertEqual(len(self.records()), 2, "one record per repository")
        self.session_end(repo_a)
        self.session_end(repo_b)
        self.assertEqual(self.counts(repo_a)[0], 1)
        self.assertEqual(self.counts(repo_b)[0], 1)

    def test_a_missing_corrupt_or_future_record_means_fetch_now(self):
        # Each row damages the record after a first fetch; the next SessionEnd must fetch again.
        rows = (
            ("missing", None),
            ("empty", ""),
            ("garbage", "not a time"),
            ("nan", "nan"),
            ("inf", "inf"),
            ("future", repr(self.PINNED_WALL_CLOCK + 3600)),
        )
        # pinned, so "future" is judged against the same clock that makes it future
        with self.pinned_clock():
            for label, text in rows:
                with self.subTest(record=label):
                    repo = self.repo("throttle_damaged_" + label)
                    self.session_end(repo)
                    self.assertEqual(len(self.records()), 1, "fixture: the first fetch left a record")
                    if text is None:
                        for path in self.records():
                            os.remove(path)
                    else:
                        self.set_records(text)
                    before = self.counts(repo)[0]
                    self.session_end(repo)
                    self.assertEqual(self.counts(repo)[0], before + 1,
                                     "a %s record must fail toward fetching" % label)
                    for path in self.records():
                        os.remove(path)

    def test_an_unwritable_record_folder_still_fetches_and_still_exits(self):
        repo = self.repo("throttle_unwritable")
        write(os.path.join(self.cfg, "state"), "a file where the state folder should be\n")
        self.session_end(repo)
        self.session_end(repo)
        self.assertEqual(self.counts(repo)[0], 2,
                         "with no record that can be kept, every SessionEnd fetches")

    def test_two_worktrees_of_one_clone_share_one_record(self):
        repo = self.repo("throttle_wt_primary")
        linked = os.path.join(ROOT, "throttle_wt_linked")
        require(run_vcs(repo, "worktree", "add", "-q", "-b", "wt-throttle", linked).returncode == 0,
                "worktree add")
        self.session_end(repo)
        self.session_end(linked)
        self.assertEqual(self.counts(repo)[0], 1, "the linked worktree's SessionEnd must not fetch again")
        self.assertEqual(len(self.records()), 1, "the clone's common git dir is the one key")

    def test_the_rest_of_the_sweep_still_runs_on_a_throttled_call(self):
        repo = self.repo("throttle_rest")
        self.session_end(repo)
        first = self.counts(repo)
        add_reapable_branch(repo, "reap-me-throttled")
        gone = os.path.join(ROOT, "throttle_rest_gone")
        require(run_vcs(repo, "worktree", "add", "-q", "-b", "gone-branch", gone).returncode == 0,
                "worktree add")
        shutil.rmtree(gone)  # a stale registration: `git worktree prune` is the sweep's own work
        self.session_end(repo)
        self.assertEqual(self.counts(repo), first, "fixture: the second call was throttled")
        self.assertNotIn("reap-me-throttled", local_branches(repo),
                         "a throttled call must still reap a merged branch")
        listed = run_vcs(repo, "worktree", "list", "--porcelain").stdout
        self.assertNotIn(os.path.basename(gone), listed,
                         "a throttled call must still prune a stale worktree registration")


    def pushed_branch(self, repo, name):
        """A branch with one commit no other branch holds, pushed to origin, `main` checked out."""
        require(run_vcs(repo, "checkout", "-q", "-b", name).returncode == 0, "checkout %s" % name)
        write(os.path.join(repo, name + ".txt"), name + chr(10))
        require(run_vcs(repo, "add", "-A").returncode == 0, "add %s" % name)
        require(run_vcs(repo, *IDENT, "commit", "-q", "-m", name).returncode == 0, "commit %s" % name)
        require(run_vcs(repo, "push", "-q", "origin", name).returncode == 0, "push %s" % name)
        require(run_vcs(repo, "checkout", "-q", "main").returncode == 0, "back to main")

    def test_a_throttled_call_reaps_no_branch_on_a_stale_on_remote_read(self):
        # The remote lost `gone-upstream` after our last fetch, so the local remote-tracking ref
        # is stale and the branch holds the only copy of its commit. A throttled run must keep
        # it, as a fetching run on the same state does. `still-pushed` is on the remote now, but
        # a throttled run cannot know that from a ref up to 10 minutes old: it is kept too.
        repo = self.repo("throttle_stale_remote")
        remote = repo + "_remote.git"
        self.session_end(repo)  # fetches, records the time
        self.pushed_branch(repo, "gone-upstream")
        self.pushed_branch(repo, "still-pushed")
        require(run_vcs(remote, "branch", "-D", "gone-upstream").returncode == 0, "delete on remote")
        first = self.counts(repo)
        self.session_end(repo)
        self.assertEqual(self.counts(repo), first, "fixture: the second call was throttled")
        self.assertIn("gone-upstream", local_branches(repo),
                      "a throttled call reaped a branch holding the only copy, on a stale ref")
        self.assertIn("still-pushed", local_branches(repo),
                      "a throttled call reaped a branch on the strength of an on-remote read")
        with self.pinned_clock():
            self.set_records(repr(self.PINNED_WALL_CLOCK - (FETCH_THROTTLE_SECONDS + 60)))
            self.session_end(repo)
        self.assertEqual(self.counts(repo)[0], first[0] + 1, "fixture: the third call fetched")
        self.assertIn("gone-upstream", local_branches(repo),
                      "a fetching run must keep the only copy once the stale ref is pruned")
        self.assertNotIn("still-pushed", local_branches(repo),
                         "a fetching run must still reap a branch the fresh remote holds")


class HookLoadsNoGuardModule(unittest.TestCase):
    """c16, janitor sweep fast on big repos. The hook starts at the end of every session, so its
    start-up cost is paid at every session's end. Neither importing it nor one whole run may load a
    module of the guard family. A fresh interpreter answers, because this file imported `guard`
    itself. The family comes from guard's own list, not a copy of it."""

    def modules_after(self, steps, env_extra=None):
        family = sorted({"guard", "guard_core", *guard._FAMILY_MODULES})
        code = ("import json, sys\nsys.path.insert(0, %r)\n%s\n"
                "print(json.dumps(sorted(set(sys.modules) & set(%r))))" % (HERE, steps, family))
        env = dict(os.environ)
        env.update(env_extra or {})
        done = run_capped([sys.executable, "-I", "-c", code], timeout=60, env=env)
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout.strip().splitlines()[-1])

    def test_importing_the_hook_loads_no_guard_module(self):
        self.assertEqual(self.modules_after("import session_end_sweep"), [],
                         "importing the hook loaded these guard modules")

    def test_one_whole_hook_run_loads_no_guard_module(self):
        repo = os.path.join(ROOT, "no_guard_repo")
        make_repo(repo)
        marker = os.path.join(ROOT, "no_guard_sweep_ran")
        stub = os.path.join(ROOT, "no_guard_sweep.py")
        write(stub, "open(%r, 'w').close()\n" % marker)
        steps = ("import session_end_sweep\nsession_end_sweep.handle("
                 "{'hook_event_name': 'SessionEnd', 'cwd': %r}, elapsed_seconds=0)" % repo)
        loaded = self.modules_after(steps, {"JANITOR_SWEEP_PATH": stub})
        self.assertTrue(os.path.isfile(marker), "the hook never ran the sweep, so this run proved "
                        "nothing: it must find the repository without the guard")
        self.assertEqual(loaded, [], "one hook run loaded these guard modules")


# THE SCRATCHPAD REAP (decision agent-end-reap-stops-leftovers).
# At SessionEnd the hook also stops each process whose PPID is 1,
# whose environment holds exactly `CLAUDE_CODE_SESSION_ID=<payload session_id>`, and whose cwd sits
# in the payload's `scratchpad_dir`. Both paths are realpath'd: macOS shows /var as /private/var, so
# the payload names the /var form while the holder's cwd reads back as /private/var. Each holder is
# a python process whose shell exits first, so init adopts it. A holder keeps a loopback socket for life,
# so a case sees its end with no pid, ps or kill, and it ends when its stop file appears.
TAG = "CLAUDE_CODE_SESSION_ID"
# No "/" in this text: MSYS sh on Windows can rewrite an argument that looks like a POSIX path.
HOLDER = textwrap.dedent("""\
    import os, socket, sys, time
    stem = sys.argv[1]
    link = socket.create_connection(("127.0.0.1", int(sys.argv[2])))
    end = time.time() + 300
    while time.time() < end and not os.path.exists(stem + ".stop"):
        time.sleep(0.1)
""")
HOLDERS = []  # (pid, stem path) of each holder this suite started, in start order
LINKS = {}  # stem path -> the accepted socket of that holder


def listen():
    """A loopback listener for one process's life socket."""
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    return server


def accept_link(server):
    """The connection to `server`, or None when none arrives in the 30 s start cap."""
    server.settimeout(30)
    try:
        return server.accept()[0]
    except socket.timeout:
        return None
    finally:
        server.close()


def assert_process_ends(case, link, what):
    """Passes once the OS closes the socket the process keeps for life, at its exit or kill. It reads no
    pid and runs no ps or kill, so a stop that failed cannot read as a pass. A process that never
    connected fails: then the case proved nothing."""
    case.assertIsNotNone(link, "%s never connected, so this case proved nothing" % what)
    with link:
        link.settimeout(10)
        try:
            data = link.recv(1)  # the process sends nothing, so only its end answers
        except socket.timeout:
            case.fail("%s still runs: its socket is still open" % what)
        except ConnectionError:
            return  # Windows resets a killed process's socket
        case.assertEqual(data, b"", "%s sent data, so its end is not proved" % what)


STOPPED = set()  # stem paths already stopped, so kill_holder stops each holder once


def kill_holder(pid):
    """Stop each holder this suite started with `pid`, once. The stop file ends the holder's loop on every
    platform. Off Windows a shell `kill` also runs, since the pid is the shell's `$!`; a `kill` that finds
    no process does nothing. On Windows the MSYS pid is not a Windows pid, so only the stop file is used."""
    stems = [stem for held, stem in HOLDERS if held == pid and stem not in STOPPED]
    if not stems:
        return
    for stem in stems:
        write(stem + ".stop", "")
    if os.name != "nt":
        run_capped(["sh", "-c", 'kill "$1" 2>/dev/null; true', "sh", str(pid)], timeout=10)
    STOPPED.update(stems)  # last: a stop that raised is retried by the next call, not skipped


def spawn_orphan(cwd, env_entries=()):
    """A holder in `cwd` with `env_entries` (NAME=value) in its environment, the inherited tag
    removed first. Returns its pid, or None when it is not a PPID-1 orphan on this host. A holder
    that is not an orphan is stopped before this returns. Each holder started goes in HOLDERS."""
    env = {key: value for key, value in os.environ.items() if key != TAG}
    env.update(entry.split("=", 1) for entry in env_entries)
    os.makedirs(cwd, exist_ok=True)
    stem = os.path.join(ROOT, uuid.uuid4().hex)
    pidfile = stem + ".pid"
    server = listen()
    try:
        # The shell's stdio is files and the holder's is /dev/null, so no pipe reaches the holder. Its
        # pid comes back in a file.
        run_capped(["sh", "-c", '"$@" </dev/null >/dev/null 2>&1 & echo $! > "$0"', pidfile,
                    sys.executable, "-c", HOLDER, stem, str(server.getsockname()[1])],
                   cwd=cwd, env=env, timeout=20)
        with open(pidfile, encoding="utf-8") as handle:
            pid = int(handle.read().strip())
    except (OSError, ValueError):
        server.close()
        return None
    HOLDERS.append((pid, stem))  # before the ppid check, so the holder is stopped even when the case skips
    LINKS[stem] = accept_link(server)  # each read below judges a holder that runs, not one still starting
    try:
        parent = run_capped(["ps", "-o", "ppid=", "-p", str(pid)], timeout=5).stdout.strip()
    except OSError:
        parent = ""
    if parent == "1":
        return pid
    kill_holder(pid)  # this case skips, so its holder must not outlive it
    return None


def still_running(pid):
    """True while `pid` is alive and not a zombie. A reaped process has no `ps` line at all."""
    state = run_capped(["ps", "-o", "stat=", "-p", str(pid)], timeout=5).stdout.strip()
    return bool(state) and not state.startswith("Z")


def stop_holders():
    """At exit, stop each holder. Never raises, but a failed stop is printed, not hidden."""
    for pid, _stem in HOLDERS:
        try:
            kill_holder(pid)
        except Exception as exc:
            print("stop_holders: could not stop holder %d: %r" % (pid, exc), file=sys.stderr)


atexit.register(stop_holders)


class ScratchpadReap(unittest.TestCase):
    """The hook stops a PPID-1 process that holds this session's tag and sits in the scratchpad.
    Every case must exit 0. Each holder is skipped when this host gives no PPID-1 orphan."""

    def make_dir(self, name):
        path = os.path.join(ROOT, name)
        os.makedirs(path, exist_ok=True)
        return path

    def hold(self, cwd, env_entries=()):
        pid = spawn_orphan(cwd, env_entries)
        if pid is None:
            self.skipTest("needs a PPID-1 orphan from ps, which this host does not give")
        self.addCleanup(kill_holder, pid)  # the holder ends with its own case
        return pid

    def session_end(self, session, cwd, scratchpad):
        payload = {"hook_event_name": "SessionEnd", "cwd": cwd, "session_id": session}
        if scratchpad is not None:
            payload["scratchpad_dir"] = scratchpad
        return run_hook(payload, env_extra={"CLAUDE_CONFIG_DIR": self.make_dir("cfg_reap")})

    def assert_stopped(self, pid):
        deadline = time.time() + 5
        while still_running(pid) and time.time() < deadline:
            time.sleep(0.1)  # poll step: exit is a condition of the pid, and deadline above caps the wait
        self.assertFalse(still_running(pid), "the hook left pid %d running" % pid)

    def test_tagged_orphan_in_scratchpad_is_stopped(self):
        repo = self.make_dir("reap_repo")
        make_repo(repo)
        scratch = self.make_dir("scratch_stop")
        pid = self.hold(scratch, [TAG + "=sess-reap-a"])
        result = self.session_end("sess-reap-a", repo, scratch)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_stopped(pid)

    def test_tagged_orphan_is_stopped_when_cwd_is_no_repository(self):
        """No repo sweep runs here, so the scratchpad reap must run on its own."""
        plain = self.make_dir("plain_cwd")
        scratch = self.make_dir("scratch_stop_plain")
        pid = self.hold(scratch, [TAG + "=sess-reap-b"])
        result = self.session_end("sess-reap-b", plain, scratch)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_stopped(pid)

    def test_another_sessions_tag_is_kept(self):
        scratch = self.make_dir("scratch_other")
        pid = self.hold(scratch, [TAG + "=sess-other-id"])
        result = self.session_end("sess-reap-c", self.make_dir("plain_c"), scratch)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(still_running(pid), "the hook stopped a process of another session")

    def test_no_tag_is_kept(self):
        scratch = self.make_dir("scratch_untagged")
        pid = self.hold(scratch)
        result = self.session_end("sess-reap-d", self.make_dir("plain_d"), scratch)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(still_running(pid), "the hook stopped an untagged process")

    def test_tagged_orphan_outside_the_scratchpad_is_kept(self):
        outside = self.make_dir("outside_scratch")
        pid = self.hold(outside, [TAG + "=sess-reap-e"])
        result = self.session_end("sess-reap-e", self.make_dir("plain_e"),
                                  self.make_dir("scratch_empty_e"))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(still_running(pid), "the hook stopped a process outside the scratchpad")

    def test_payload_without_scratchpad_keeps_the_tagged_orphan(self):
        scratch = self.make_dir("scratch_no_field")
        pid = self.hold(scratch, [TAG + "=sess-reap-f"])
        result = self.session_end("sess-reap-f", self.make_dir("plain_f"), None)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(still_running(pid), "the hook stopped a process with no scratchpad named")


class SkippedCaseLeavesNoHolder(unittest.TestCase):
    """A holder whose case skips is stopped before spawn_orphan returns: when ps names another parent,
    and on a host without ps. Before, it ran until the suite exited, and on Windows the exit-time stop
    could not reach it, so it outlived the job."""

    def assert_skips_and_leaves_no_holder(self, name, ps):
        """The shared step: run spawn_orphan with each `ps` call answered by `ps(argv)`, then prove it
        gave the skip, started one holder, and stopped it. Only ps is replaced; sh and kill are real."""
        real = run_capped

        def fake(argv, timeout, **kwargs):
            if list(argv[:1]) == ["ps"]:
                return ps(argv)
            return real(argv, timeout, **kwargs)

        before = len(HOLDERS)
        with mock.patch.object(sys.modules[__name__], "run_capped", fake):
            result = spawn_orphan(os.path.join(ROOT, "scratch_" + name), [TAG + "=" + name])
        started = HOLDERS[before:]
        for pid, _stem in started:
            self.addCleanup(kill_holder, pid)
        self.assertEqual(len(started), 1, "spawn_orphan started no holder, so this case proved nothing")
        self.assertIsNone(result, "a case that skips must get None, not a pid")
        pid, stem = started[0]
        assert_process_ends(self, LINKS.get(stem), "the holder of a skipped case (pid %d)" % pid)

    def test_the_holder_is_stopped_when_the_ppid_check_fails(self):
        self.assert_skips_and_leaves_no_holder(
            "sess-not-an-orphan", lambda argv: subprocess.CompletedProcess(argv, 0, "4242\n", ""))

    def test_a_host_without_ps_skips_and_leaves_no_holder(self):
        """On a host without ps, Popen raises FileNotFoundError, as CreateProcess does on Windows."""
        def no_ps(argv):
            raise FileNotFoundError(2, "No such file or directory", argv[0])
        self.assert_skips_and_leaves_no_holder("sess-no-ps", no_ps)


class KillHolderStopsOnce(unittest.TestCase):
    """kill_holder sends one kill per holder. A later call for the same holder does nothing: its pid may
    belong to another process by then."""

    def test_a_second_kill_of_one_holder_sends_no_second_kill(self):
        stem = os.path.join(ROOT, uuid.uuid4().hex + ".stem")
        sent = []

        def record(argv, timeout, **kwargs):
            sent.append(list(argv))
            return subprocess.CompletedProcess(argv, 0, "", "")

        with mock.patch.object(sys.modules[__name__], "HOLDERS", [(4242, stem)]), \
                mock.patch.object(sys.modules[__name__], "run_capped", record):
            kill_holder(4242)
            kill_holder(4242)
        self.assertTrue(os.path.exists(stem + ".stop"), "kill_holder wrote no stop file for its holder")
        shell_kills = [argv for argv in sent if argv[:1] == ["sh"]]
        self.assertEqual(len(shell_kills), 0 if os.name == "nt" else 1,
                         "two kill_holder calls for one holder sent %d shell kills" % len(shell_kills))


class KillHolderRetriesAFailedStop(unittest.TestCase):
    """A stop that raised did not stop its holder, so the next kill_holder call for that holder tries again.
    Otherwise the at-exit stop skips the holder, and it runs on."""

    def test_a_failed_stop_file_write_is_retried(self):
        stem = os.path.join(ROOT, uuid.uuid4().hex + ".stem")
        real_write = write
        calls = []

        def flaky_write(path, text):
            calls.append(path)
            if len(calls) == 1:
                raise OSError("the first stop write fails")
            real_write(path, text)

        def no_kill(argv, timeout, **kwargs):
            return subprocess.CompletedProcess(argv, 0, "", "")

        with mock.patch.object(sys.modules[__name__], "HOLDERS", [(4343, stem)]), \
                mock.patch.object(sys.modules[__name__], "write", flaky_write), \
                mock.patch.object(sys.modules[__name__], "run_capped", no_kill):
            with self.assertRaises(OSError):
                kill_holder(4343)
            kill_holder(4343)
        self.assertTrue(os.path.exists(stem + ".stop"),
                        "the retry after a failed stop write wrote no stop file, so the holder is never stopped")

    def test_a_failed_kill_is_retried(self):
        if os.name == "nt":
            self.skipTest("Windows sends no shell kill, so there is no kill to fail")
        stem = os.path.join(ROOT, uuid.uuid4().hex + ".stem")
        sent = []

        def flaky_kill(argv, timeout, **kwargs):
            sent.append(list(argv))
            if len(sent) == 1:
                raise OSError("the first kill fails")
            return subprocess.CompletedProcess(argv, 0, "", "")

        with mock.patch.object(sys.modules[__name__], "HOLDERS", [(4444, stem)]), \
                mock.patch.object(sys.modules[__name__], "run_capped", flaky_kill):
            with self.assertRaises(OSError):
                kill_holder(4444)
            kill_holder(4444)
        self.assertEqual(len(sent), 2, "a failed kill was not retried: %d kill attempts" % len(sent))


class SweepGetsNoPipes(unittest.TestCase):
    """handle() hands the sweep no pipe: stdin, stdout and stderr are DEVNULL, and nothing is captured. A
    pipe a grandchild inherits is what held the session open on Windows after a timeout kill."""

    def setUp(self):
        import session_end_sweep
        self.mod = session_end_sweep

    def test_the_sweep_gets_devnull_streams_and_no_capture(self):
        repo = os.path.join(ROOT, "no_pipes_repo")
        make_repo(repo)
        calls = []
        real_run = self.mod.subprocess.run

        def record_call(*args, **kwargs):
            argv = args[0] if args else kwargs.get("args")
            if isinstance(argv, list) and self.mod.SWEEP_PATH in argv:
                calls.append(kwargs)
                return subprocess.CompletedProcess(args=argv, returncode=0, stdout="", stderr="")
            return real_run(*args, **kwargs)

        self.mod.subprocess.run = record_call
        try:
            self.mod.handle({"hook_event_name": "SessionEnd", "cwd": repo}, elapsed_seconds=0)
        finally:
            self.mod.subprocess.run = real_run
        self.assertEqual(len(calls), 1, "handle must start the sweep once")
        for name in ("stdin", "stdout", "stderr"):
            self.assertEqual(calls[0].get(name), subprocess.DEVNULL,
                             "the sweep's %s must be DEVNULL, not a pipe" % name)
        self.assertFalse(calls[0].get("capture_output"), "the sweep's output must not be captured")


def kill_sweep(pid_path):
    """Stop the fake sweep named in `pid_path`, by the pid it wrote there. A missing or stale file is no sweep."""
    try:
        with open(pid_path, encoding="utf-8") as handle:
            pid = int(handle.read().strip())
        os.kill(pid, signal.SIGTERM)
    except (OSError, ValueError):
        pass


class HookRunIsCapped(unittest.TestCase):
    """A hook run past its cap fails by name. Before, the call raised TimeoutExpired, which reads as a
    crash of the harness. On Windows the same call also waited on the pipes after the kill. The cap
    starts when the sweep is up, so a slow host cannot spend it before the hook reaches the
    sweep."""

    def test_a_hook_run_past_its_cap_is_a_named_fail(self):
        repo = os.path.join(ROOT, "capped_repo")
        make_repo(repo)
        # The sweep writes its pid, keeps a life socket, and does not watch its parent: on Windows the dead
        # hook's pid stays in getppid(), so a parent check would run the full 600 s.
        pid_path = os.path.join(ROOT, "capped_sweep.pid")
        patient = os.path.join(ROOT, "fake_sweep_outlives_its_hook.py")
        write(patient, textwrap.dedent("""\
            import os
            import socket
            import time
            with open(os.environ["FAKE_SWEEP_PID"], "w", encoding="utf-8") as handle:
                handle.write(str(os.getpid()))
            link = socket.create_connection(("127.0.0.1", int(os.environ["FAKE_SWEEP_PORT"])))
            open(os.environ["FAKE_SWEEP_PID"] + ".up", "w").close()
            time.sleep(600)
        """))
        server = listen()
        port = str(server.getsockname()[1])

        def end_sweep():
            link = accept_link(server)  # before the kill: Windows may drop a queued connection that is reset
            kill_sweep(pid_path)  # the sweep this case started, by its own pid
            assert_process_ends(self, link, "the sweep the hook started")

        self.addCleanup(end_sweep)
        with self.assertRaises(AssertionError) as caught:
            run_hook({"hook_event_name": "SessionEnd", "cwd": repo},
                     env_extra={"JANITOR_SWEEP_PATH": patient, "FAKE_SWEEP_PID": pid_path, "FAKE_SWEEP_PORT": port},
                     timeout=2, start_after=pid_path + ".up")
        self.assertIn("hang guard", str(caught.exception))


class SecretFileNameTests(unittest.TestCase):
    """guard_env.names_secret_file, read on a basename. janitor/sweep.py keeps a dirty tree that holds one."""

    def test_secret_names_are_true(self):
        # id_rsa.pub is pinned True: the id_rsa* glob takes the public half too, and a keep costs only a tree.
        for name in (".env", ".env.local", "id_rsa", "id_rsa.pub", "server.pem", "credentials.json",
                     "AuthKey_ABC123.p8"):
            with self.subTest(name=name):
                self.assertTrue(names_secret_file(name), "%s is a secret file name, not read as one" % name)

    def test_dirty_tree_archive_wider_names_are_true(self):
        # The credential stores, keys, cloud keys and infra state that janitor/sweep.py keeps a dirty tree for.
        for name in (".netrc", ".pypirc", ".git-credentials", "cert.p12", "cert.pfx", "trust.jks",
                     "release.keystore", "server.key", "kubeconfig", "service-account.json",
                     "gcp-service-account-prod.json", "id_ed25519", "id_ecdsa", "id_dsa", "terraform.tfstate"):
            with self.subTest(name=name):
                self.assertTrue(names_secret_file(name), "%s is a secret file name, not read as one" % name)

    def test_other_names_are_false(self):
        for name in (".env.example", "README.md", "pem.txt"):
            with self.subTest(name=name):
                self.assertFalse(names_secret_file(name), "%s is read as a secret file name" % name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
