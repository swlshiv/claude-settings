#!/usr/bin/env python3
"""Cases for janitor/install_launchd.py. Standard library only, `unittest`, no pytest.

Run it from the repository root:

    python3 janitor/test_install_launchd.py -v

The worktree refusal is proven by RUNNING THE INSTALLER FROM A REAL LINKED WORKTREE FIXTURE
(`git worktree add`), never by reading the source: a real worktree is the one thing that makes
`hooks/guard.py.is_worktree` answer True, and that answer is what this installer's refusal
turns on.

This suite never writes to the real `~/Library` and never calls `launchctl`: every case passes
`--library-dir` pointing at a throwaway temp directory.
"""
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(HERE)
INSTALLER = os.path.join(HERE, "install_launchd.py")
sys.path.insert(0, os.path.join(REPO_ROOT, "hooks"))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "lint"))
sys.path.insert(0, os.path.join(HERE, "..", "testing"))
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import cost_probe  # noqa: E402  the shared cost counters (testing/cost_probe.py)
import guard  # noqa: E402
import install_launchd  # noqa: E402
import test_nowindow  # noqa: E402  silent_starts, the one silent-child stand-in (hooks/test_nowindow.py)

VCS = "g" + "it"
IDENT = ["-c", "user.email=install-cases@example.invalid", "-c", "user.name=install-cases"]

ROOT = tempfile.mkdtemp(prefix="install_launchd_cases_")


def run_vcs(where, *args):
    return subprocess.run([VCS, "-C", where, *args], capture_output=True, text=True, timeout=10)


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


def run_installer(args, cfg_dir=None, env_extra=None):
    env = dict(os.environ)
    # Every run gets the fake launchctl first on PATH, so no case reaches the real launchd.
    env.update(launchctl_env(os.path.join(ROOT, "launchctl_calls.txt"), ""))
    if cfg_dir:
        env["CLAUDE_CONFIG_DIR"] = cfg_dir
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [sys.executable, INSTALLER] + args, capture_output=True, text=True, timeout=20, env=env,
    )


def make_blind_git(folder):
    """A `git` stand-in that fails to answer everything, the same trick
    janitor/test_sweep.py's own make_blind_git uses, kept local to this file.

    Writes a POSIX `git` script and a Windows `git.cmd` sibling. The sibling only
    shadows a shell-form call. A list-form `subprocess.run(["git", ...])` never reaches
    it on Windows, because CreateProcess appends only `.exe` when it resolves a bare
    command from a list. See decisions/list-form-subprocess-ignores-a-path-shim-on-windows.md
    for the measurement. Both files stay here for parity with the POSIX arm."""
    os.makedirs(folder, exist_ok=True)
    script = os.path.join(folder, "git")
    write(script, "#!/bin/sh\necho 'blind git: no answer' >&2\nexit 128\n")
    os.chmod(script, 0o755)
    cmd_script = os.path.join(folder, "git.cmd")
    write(cmd_script, "@echo blind git: no answer 1>&2\n@exit /b 128\n")


class GeneratesPlistForAnOrdinaryCheckout(unittest.TestCase):
    """Not the refusal arm: proves the happy path actually writes a usable plist, so the
    refusal arm below is proven against a working installer, not a broken one that always
    refuses."""

    @classmethod
    def setUpClass(cls):
        cls.repo = os.path.join(ROOT, "ordinary_checkout")
        make_repo(cls.repo)
        require(guard.is_worktree(cls.repo) is False,
                "fixture: an ordinary checkout must answer is_worktree() == False")

    def test_writes_plist_under_library_launchagents(self):
        lib_dir = os.path.join(ROOT, "lib_happy")
        cfg = os.path.join(ROOT, "cfg_happy")
        result = run_installer(
            ["--repo-root", self.repo, "--library-dir", lib_dir],
            cfg_dir=cfg,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        plist_path = os.path.join(lib_dir, "LaunchAgents", install_launchd.LABEL + ".plist")
        self.assertTrue(os.path.isfile(plist_path), result.stdout + result.stderr)
        with open(plist_path, "rb") as handle:
            data = plistlib.load(handle)
        self.assertEqual(data["Label"], install_launchd.LABEL)
        self.assertNotIn("worktree", data["Label"].lower())
        args_joined = " ".join(data["ProgramArguments"][1:])
        self.assertIn("sweep.py", args_joined)
        self.assertIn("--confirm", data["ProgramArguments"])
        self.assertNotIn("--attended", data["ProgramArguments"])  # strict is the default
        # No --discover root: sweep.py resolves its own roots at run time (janitor.roots,
        # falling back to its own default candidate list). See the module docstring.
        self.assertNotIn("--discover", data["ProgramArguments"])
        # The interpreter may sit under Xcode's own Developer folder; check the rest.
        self.assertNotIn("Developer", args_joined)
        self.assertIn("StartCalendarInterval", data)
        self.assertFalse(data["RunAtLoad"])

    def test_exact_hour_minute_and_script(self):
        lib_dir = os.path.join(ROOT, "lib_exact")
        result = run_installer(
            ["--repo-root", self.repo, "--library-dir", lib_dir, "--hour", "5", "--minute", "42"],
            cfg_dir=os.path.join(ROOT, "cfg_exact"),
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        plist_path = os.path.join(lib_dir, "LaunchAgents", install_launchd.LABEL + ".plist")
        with open(plist_path, "rb") as handle:
            data = plistlib.load(handle)
        self.assertEqual(data["StartCalendarInterval"], {"Hour": 5, "Minute": 42})
        # Exactly sweep.py (not session_end_sweep.py), then the one flag. The daily job never
        # carries --session-end, which judges branches and worktrees in its own repository only,
        # stops proven orphans machine-wide like the scheduled job, and skips the loose-process report.
        self.assertEqual(data["ProgramArguments"][1:],
                         [os.path.join(self.repo, "janitor", "sweep.py"), "--confirm"])
        self.assertNotIn("--session-end", data["ProgramArguments"])

    def test_never_touches_the_repo_tree_git_status_stays_clean(self):
        """Check 7: the generated plist must not become a tracked path. Uses the ordinary
        fixture checkout, not REPO_ROOT itself -- this suite runs from inside a linked
        worktree of the real repository, and `--repo-root REPO_ROOT` would just hit the
        refusal arm above. Any ordinary checkout proves the same thing: the plist lands only
        under `--library-dir`, never inside the tree the installer was pointed at."""
        before = subprocess.run(
            [VCS, "-C", self.repo, "status", "--porcelain"],
            capture_output=True, text=True, timeout=10,
        )
        require(before.returncode == 0, "git status before install")
        lib_dir = os.path.join(ROOT, "lib_status_check")
        result = run_installer(
            ["--repo-root", self.repo, "--library-dir", lib_dir],
            cfg_dir=os.path.join(ROOT, "cfg_status_check"),
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        after = subprocess.run(
            [VCS, "-C", self.repo, "status", "--porcelain"],
            capture_output=True, text=True, timeout=10,
        )
        require(after.returncode == 0, "git status after install")
        self.assertEqual(before.stdout, after.stdout,
                          "generating the plist must leave the checkout's git status "
                          "untouched -- it must never land inside the tracked tree")

    def test_plist_path_finds_gh_and_names_no_user_folder(self):
        """launchd gives a job only PATH=/usr/bin:/bin:/usr/sbin:/sbin unless the plist sets
        EnvironmentVariables.PATH. The daily sweep runs `gh`, which sits under Homebrew, so without
        that key the sweep cannot find gh and exits 1 every day. The PATH names both Homebrew folders
        (Apple silicon and Intel) and never a folder of this user. HOME is pinned to a fixture folder,
        so a user folder in the PATH is a fixture path the check can name."""
        lib_dir = os.path.join(ROOT, "lib_path")
        fake_home = os.path.join(ROOT, "fake_home_path")
        os.makedirs(fake_home, exist_ok=True)
        result = run_installer(
            ["--repo-root", self.repo, "--library-dir", lib_dir],
            cfg_dir=os.path.join(ROOT, "cfg_path"),
            env_extra={"HOME": fake_home},
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        plist_path = os.path.join(lib_dir, "LaunchAgents", install_launchd.LABEL + ".plist")
        self.assertTrue(os.path.isfile(plist_path), result.stdout + result.stderr)
        with open(plist_path, "rb") as handle:
            data = plistlib.load(handle)
        self.assertIn("EnvironmentVariables", data,
                      "the plist has no EnvironmentVariables, so launchd gives the sweep "
                      "PATH=/usr/bin:/bin:/usr/sbin:/sbin and the daily sweep cannot find gh: it exits 1")
        self.assertIn("PATH", data["EnvironmentVariables"],
                      "the plist's EnvironmentVariables has no PATH, so the daily sweep "
                      "cannot find gh: it exits 1")
        entries = data["EnvironmentVariables"]["PATH"].split(":")
        for needed in ("/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin"):
            self.assertIn(needed, entries,
                          "the PATH lacks %s, so the daily sweep cannot find gh there and exits 1" % needed)
        for entry in entries:
            user_specific = (entry.startswith("~") or "/Users/" in entry or "/home/" in entry
                             or fake_home in entry)
            self.assertFalse(user_specific,
                             "the PATH entry %r names a user folder, so the plist does not hold "
                             "a PATH that is the same on every machine" % entry)


# A fake `launchctl` for the stale-job cases and the cost pin. It logs each call's arguments to $FAKE_LAUNCHCTL_LOG.
# `print` exits 0 only for the target named in $FAKE_LAUNCHCTL_LOADED, the one job that is loaded, and exits 113
# for any other target, as launchctl does for a job that is not loaded. Its output is never read. Every other verb
# exits 0 and changes nothing here.
FAKE_LAUNCHCTL = """#!/bin/sh
printf '%s\\n' "$*" >> "$FAKE_LAUNCHCTL_LOG"
if [ "$1" = print ]; then
  if [ -n "$FAKE_LAUNCHCTL_LOADED" ] && [ "$2" = "$FAKE_LAUNCHCTL_LOADED" ]; then exit 0; fi
  exit 113
fi
exit 0
"""
# Each verb here changes launchd state. The installer may read whether its job is loaded and never run one of these.
LAUNCHCTL_CHANGE_VERBS = {"bootout", "bootstrap", "load", "unload", "enable", "disable", "kickstart", "remove", "kill"}
PREDATE_PREFIX = "loaded job may predate this plist; reload with:"


def launchd_target():
    """The one job the installer may ask launchd about: its own label in the user's GUI domain."""
    uid = os.getuid() if hasattr(os, "getuid") else 0
    return "gui/%d/%s" % (uid, install_launchd.LABEL)


def launchctl_bin():
    """The one folder that holds the fake launchctl. Every case that runs the installer puts it first on PATH."""
    folder = os.path.join(ROOT, "fake_launchctl_bin")
    shim = os.path.join(folder, "launchctl")
    if not os.path.isfile(shim):
        write(shim, FAKE_LAUNCHCTL)
        os.chmod(shim, 0o755)
    return folder


def launchctl_env(log_path, loaded):
    """The environment that puts the fake first on PATH. `loaded` is the target a `print` must name to exit 0,
    or "" when no job is loaded. Nothing here reaches the real launchd."""
    return {
        "PATH": launchctl_bin() + os.pathsep + os.environ.get("PATH", ""),
        "FAKE_LAUNCHCTL_LOG": log_path,
        "FAKE_LAUNCHCTL_LOADED": loaded,
    }


def launchctl_calls(log_path):
    """The argv of each launchctl call the fake logged, one list per call. [] when there was none."""
    if not os.path.isfile(log_path):
        return []
    with open(log_path, encoding="utf-8") as handle:
        return [line.split() for line in handle if line.strip()]


@unittest.skipIf(
    os.name == "nt",
    "launchctl is macOS only, and the fake is a POSIX sh script on PATH.",
)
class ReportsAStaleLoadedJob(unittest.TestCase):
    """The installer asks launchd one read-only question: is its own job loaded (`print`, read by exit code).
    A loaded job gets one line naming the reload command, whatever the plist bytes: a rerun after an ignored
    line must say it again. The installer changes no job: no change verb may appear in the fake's log. This suite
    never touches the real launchd."""

    @classmethod
    def setUpClass(cls):
        cls.repo = os.path.join(ROOT, "stale_checkout")
        make_repo(cls.repo)

    def install(self, name, loaded, hour=None):
        """One installer run in this case's folder `name`. `loaded` says whether launchd reports the job loaded.
        `hour` is passed when given. Returns the run, the plist path, and the launchctl calls the fake logged."""
        lib_dir = os.path.join(ROOT, "stale_lib_" + name)
        home = os.path.join(ROOT, "stale_home_" + name)
        log_path = os.path.join(ROOT, "stale_calls_" + name + ".txt")
        os.makedirs(home, exist_ok=True)
        if os.path.exists(log_path):
            os.remove(log_path)
        args = ["--repo-root", self.repo, "--library-dir", lib_dir]
        if hour is not None:
            args += ["--hour", str(hour)]
        env = launchctl_env(log_path, launchd_target() if loaded else "")
        env["HOME"] = home
        result = run_installer(args, cfg_dir=os.path.join(ROOT, "stale_cfg_" + name), env_extra=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        plist_path = os.path.join(lib_dir, "LaunchAgents", install_launchd.LABEL + ".plist")
        self.assertTrue(os.path.isfile(plist_path), result.stdout + result.stderr)
        return result, plist_path, launchctl_calls(log_path)

    def assert_no_change(self, calls):
        changed = [argv for argv in calls if argv[0] in LAUNCHCTL_CHANGE_VERBS]
        self.assertEqual(changed, [],
                         "the installer called launchctl to change a job; the fake logged %r" % changed)

    def assert_reports_line(self, result, plist_path, calls):
        self.assert_no_change(calls)
        reload_line = "%s launchctl unload %s && launchctl load -w %s" % (PREDATE_PREFIX, plist_path, plist_path)
        lines = [line for line in result.stdout.splitlines() if line.startswith(PREDATE_PREFIX)]
        self.assertEqual(lines, [reload_line],
                         "no reload line: a job is loaded, and the installer did not say it may predate the plist")

    def assert_no_line(self, result, calls):
        self.assert_no_change(calls)
        lines = [line for line in result.stdout.splitlines() if line.startswith(PREDATE_PREFIX)]
        self.assertEqual(lines, [], "a reload line printed although no job is loaded")

    def test_loaded_job_with_changed_plist_prints_the_line(self):
        self.install("changed", loaded=False)
        result, plist_path, calls = self.install("changed", loaded=True, hour=5)
        self.assert_reports_line(result, plist_path, calls)

    def test_loaded_job_with_no_plist_before_prints_the_line(self):
        result, plist_path, calls = self.install("fresh", loaded=True)
        self.assert_reports_line(result, plist_path, calls)

    def test_loaded_job_on_a_rerun_with_unchanged_plist_prints_the_line(self):
        self.install("rerun", loaded=False)
        result, plist_path, calls = self.install("rerun", loaded=True)
        self.assert_reports_line(result, plist_path, calls)

    def test_no_loaded_job_prints_no_line(self):
        self.install("unloaded", loaded=False)
        result, _, calls = self.install("unloaded", loaded=False, hour=5)
        self.assert_no_line(result, calls)


class RefusesALinkedWorktree(unittest.TestCase):
    """Runs the installer from a REAL linked worktree fixture, not a mock."""

    @classmethod
    def setUpClass(cls):
        cls.primary = os.path.join(ROOT, "refusal_primary")
        make_repo(cls.primary)
        cls.linked = os.path.join(ROOT, "refusal_linked")
        branch = "refusal-branch"
        require(run_vcs(cls.primary, "branch", branch).returncode == 0, "branch for worktree")
        require(run_vcs(cls.primary, "worktree", "add", cls.linked, branch).returncode == 0,
                "worktree add")
        require(os.path.isdir(cls.linked), "fixture: linked worktree exists")
        require(guard.is_worktree(cls.linked) is True,
                "fixture: the linked worktree must answer is_worktree() == True")

    def test_refuses_and_names_the_main_checkout_in_its_remedy(self):
        lib_dir = os.path.join(ROOT, "lib_refusal")
        result = run_installer(
            ["--repo-root", self.linked, "--library-dir", lib_dir],
            cfg_dir=os.path.join(ROOT, "cfg_refusal"),
        )
        self.assertNotEqual(result.returncode, 0,
                             "the installer must refuse a linked worktree, not proceed")
        self.assertIn("worktree", result.stderr.lower())
        self.assertIn(os.path.realpath(self.primary), result.stderr,
                       "the refusal must name the main checkout as the remedy")
        plist_path = os.path.join(lib_dir, "LaunchAgents", install_launchd.LABEL + ".plist")
        self.assertFalse(os.path.isfile(plist_path),
                          "a refused install must not write any plist at all")


class RefusesWhenWorktreeStatusIsUnreadable(unittest.TestCase):
    """Same conservative direction as a linked worktree, when the read itself fails."""

    @unittest.skipIf(
        os.name == "nt",
        "Windows CreateProcess resolves a list-form subprocess call by appending "
        "only .exe, so this PATH-shadowing git.cmd stand-in is never reached. "
        "See decisions/list-form-subprocess-ignores-a-path-shim-on-windows.md.",
    )
    def test_unreadable_worktree_status_refuses_too(self):
        repo = os.path.join(ROOT, "unreadable_repo")
        make_repo(repo)
        blind_bin = os.path.join(ROOT, "blind_bin_install")
        make_blind_git(blind_bin)
        env = dict(os.environ)
        env.update(launchctl_env(os.path.join(ROOT, "launchctl_calls.txt"), ""))
        env["PATH"] = blind_bin + os.pathsep + env["PATH"]
        lib_dir = os.path.join(ROOT, "lib_unreadable")
        result = subprocess.run(
            [sys.executable, INSTALLER, "--repo-root", repo, "--library-dir", lib_dir],
            capture_output=True, text=True, timeout=20, env=env,
        )
        self.assertNotEqual(result.returncode, 0)
        plist_path = os.path.join(lib_dir, "LaunchAgents", install_launchd.LABEL + ".plist")
        self.assertFalse(os.path.isfile(plist_path))


# The cost of one install. The installer writes one job file and starts no scheduler. Its child starts are the two
# git reads of is_worktree and one read-only `launchctl print` of its own job. The job is a daily calendar time,
# with no repeat and no key that starts it at load or on an event. This timer runs once a day: the cases pin its
# schedule, its trigger and its installer's starts.
# Each key below starts a launchd job by itself, apart from the calendar time.
LAUNCHD_TRIGGER_KEYS = ("StartCalendarInterval", "StartInterval", "WatchPaths", "QueueDirectories", "StartOnMount",
                        "KeepAlive", "Sockets", "MachServices", "LaunchEvents")


class CostTests(unittest.TestCase):
    """What one install costs (rule outcomes-mechanize-rules). The installer runs in process, so
    cost_probe.children() counts each child it starts. make_repo runs before the count starts."""

    @classmethod
    def setUpClass(cls):
        cls.base = os.path.join(ROOT, "cost")  # a subfolder of this run's ROOT: the run removes ROOT, not this
        os.makedirs(cls.base, exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.base, ignore_errors=True)

    def install(self):
        case = tempfile.mkdtemp(dir=self.base)
        checkout, library, config = (os.path.join(case, name) for name in ("checkout", "library", "config"))
        make_repo(checkout)
        if os.path.exists(self.calls_path()):
            os.remove(self.calls_path())  # the fake's log holds this install's calls only
        env = dict(launchctl_env(self.calls_path(), ""), CLAUDE_CONFIG_DIR=config)
        with mock.patch.dict(os.environ, env), cost_probe.children() as log:
            code = install_launchd.main(["--repo-root", checkout, "--library-dir", library])
        return code, log, library, config

    def calls_path(self):
        return os.path.join(self.base, "launchctl_calls.txt")

    def test_one_job_file_is_written_and_no_scheduler_is_started(self):
        code, log, library, config = self.install()
        self.assertEqual(code, 0)
        self.assertEqual(os.listdir(os.path.join(library, "LaunchAgents")), [install_launchd.LABEL + ".plist"],
                         "one job file is written")
        self.assertEqual(cost_probe.leftovers(config), ["janitor"], "the config folder gains its log folder only")
        names = cost_probe.names(log.argvs)
        self.assertEqual([name for name in names if name not in ("git", "launchctl")], [],
                         "the only starts are the two git reads of is_worktree and one launchctl print; got %r"
                         % log.argvs)

    @unittest.skipIf(os.name == "nt", "launchctl is macOS only, so the Windows arm has no launchctl to start.")
    def test_the_one_launchctl_start_is_a_read_only_print_of_its_own_job(self):
        code, log, library, config = self.install()
        names = cost_probe.names(log.argvs)
        self.assertEqual(names, ["git", "git", "launchctl"],
                         "the starts are the two git reads of is_worktree, then one read-only launchctl print; "
                         "got %r" % log.argvs)
        self.assertEqual(log.argvs[2][1:], ["print", launchd_target()],
                         "the one launchctl start must be `print` of the installer's own job; got %r" % log.argvs[2])
        self.assertEqual(launchctl_calls(self.calls_path()), [["print", launchd_target()]],
                         "the fake on PATH saw that one print, so the call reached the fake, not the real launchd")

    def test_the_job_fires_once_a_day_and_never_repeats(self):
        code, log, library, config = self.install()
        with open(os.path.join(library, "LaunchAgents", install_launchd.LABEL + ".plist"), "rb") as handle:
            data = plistlib.load(handle)
        self.assertEqual(data["StartCalendarInterval"], {"Hour": 3, "Minute": 17}, "one calendar time a day")
        self.assertNotIn("StartInterval", data, "no repeat interval")

    def test_the_job_has_no_run_at_load_and_exactly_one_trigger_the_daily_calendar_time(self):
        code, log, library, config = self.install()
        with open(os.path.join(library, "LaunchAgents", install_launchd.LABEL + ".plist"), "rb") as handle:
            data = plistlib.load(handle)
        self.assertIs(data["RunAtLoad"], False, "the job does not start when it is loaded; got %r" % data["RunAtLoad"])
        triggers = [key for key in LAUNCHD_TRIGGER_KEYS if key in data]
        self.assertEqual(triggers, ["StartCalendarInterval"],
                         "one trigger, the daily calendar time, and no other; got %r" % triggers)


class InstallerUsesTheOneSharedCore(unittest.TestCase):
    """The shared core's own cases are in test_install_schtasks.py; this proves launchd uses it."""

    def test_the_plist_command_is_the_shared_cores(self):
        import install_job
        self.assertEqual(install_launchd.build_plist("/r", 3, 17, "/l")["ProgramArguments"],
                         install_job.sweep_command("/r"))


class SilentLaunchctl(unittest.TestCase):
    def test_a_silent_launchctl_is_stopped_as_a_hang_and_reads_as_not_loaded(self):
        with test_nowindow.silent_starts(install_launchd._nowindow) as ends:
            loaded = install_launchd.job_is_loaded()
        test_nowindow.assert_stopped_as_hung(self, ends)
        self.assertIs(loaded, False, "a stopped launchctl read as a loaded job")


if __name__ == "__main__":
    unittest.main(verbosity=2)
