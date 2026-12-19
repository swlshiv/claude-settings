#!/usr/bin/env python3
"""Cases for janitor/install_schtasks.py. Standard library only, `unittest`, no pytest.

Run it from the repository root:

    python3 janitor/test_install_schtasks.py -v

The worktree refusal is proven by RUNNING THE INSTALLER FROM A REAL LINKED WORKTREE FIXTURE
(`git worktree add`), never by reading the source. A real worktree is the one thing that makes
`hooks/guard.py.is_worktree` answer True. That answer is what this installer's refusal turns on.

This suite never calls `schtasks` and never writes outside a throwaway temp directory: every
case passes `--output-dir` pointing at one.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(HERE)
INSTALLER = os.path.join(HERE, "install_schtasks.py")
sys.path.insert(0, os.path.join(REPO_ROOT, "hooks"))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "lint"))
sys.path.insert(0, os.path.join(HERE, "..", "testing"))
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _test_temp  # noqa: E402  test-temp-standard: this suite's folders come from the run folder (lint/_test_temp.py)
import cost_probe  # noqa: E402  the shared cost counters (testing/cost_probe.py)
import guard  # noqa: E402
import install_launchd  # noqa: E402
import install_schtasks  # noqa: E402

VCS = "g" + "it"
IDENT = ["-c", "user.email=install-cases@example.invalid", "-c", "user.name=install-cases"]
NS = "{%s}" % install_schtasks.TASK_XML_NAMESPACE

ROOT = tempfile.mkdtemp(prefix="install_schtasks_cases_", dir=_test_temp.run_folder())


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


def run_installer(args, env_extra=None, script=INSTALLER):
    env = dict(os.environ)
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [sys.executable, script] + args, capture_output=True, text=True, timeout=20, env=env,
    )


def make_blind_git(folder):
    """A `git` (and `git.cmd`, for a shell-form call) stand-in that fails to answer
    everything. It is the same trick janitor/test_sweep.py's own make_blind_git uses,
    kept local to this file.

    A list-form `subprocess.run(["git", ...])` never reaches `git.cmd` on Windows,
    because CreateProcess appends only `.exe` when it resolves a bare command from a
    list. See decisions/list-form-subprocess-ignores-a-path-shim-on-windows.md."""
    os.makedirs(folder, exist_ok=True)
    script = os.path.join(folder, "git")
    write(script, "#!/bin/sh\necho 'blind git: no answer' >&2\nexit 128\n")
    os.chmod(script, 0o755)
    cmd_script = os.path.join(folder, "git.cmd")
    write(cmd_script, "@echo off\necho blind git: no answer 1>&2\nexit /b 128\n")
    os.chmod(cmd_script, 0o755)


class GeneratesTaskXmlForAnOrdinaryCheckout(unittest.TestCase):
    """Not the refusal arm: proves the happy path actually writes a usable task definition. The
    refusal arm below is then proven against a working installer, not a broken one that always
    refuses."""

    @classmethod
    def setUpClass(cls):
        cls.repo = os.path.join(ROOT, "ordinary_checkout")
        make_repo(cls.repo)
        require(guard.is_worktree(cls.repo) is False,
                "fixture: an ordinary checkout must answer is_worktree() == False")

    def test_writes_well_formed_xml_with_the_expected_task_and_command(self):
        out_dir = os.path.join(ROOT, "out_happy")
        result = run_installer(["--repo-root", self.repo, "--output-dir", out_dir])
        self.assertEqual(result.returncode, 0, result.stderr)
        xml_path = os.path.join(out_dir, install_schtasks.TASK_NAME + ".xml")
        self.assertTrue(os.path.isfile(xml_path), result.stdout + result.stderr)

        tree = ET.parse(xml_path)
        root = tree.getroot()
        self.assertEqual(root.tag, NS + "Task")
        self.assertNotIn("worktree", install_schtasks.TASK_NAME.lower())

        command = root.find("%sActions/%sExec/%sCommand" % (NS, NS, NS))
        arguments = root.find("%sActions/%sExec/%sArguments" % (NS, NS, NS))
        self.assertIsNotNone(command)
        self.assertIsNotNone(arguments)
        self.assertEqual(command.text, sys.executable)
        self.assertIn("sweep.py", arguments.text)
        self.assertIn("--confirm", arguments.text)
        self.assertNotIn("--attended", arguments.text)  # strict is the default
        # No --discover root: sweep.py resolves its own roots at run time (janitor.roots,
        # falling back to its own default candidate list). See the module docstring.
        self.assertNotIn("--discover", arguments.text)
        self.assertNotIn("Developer", arguments.text)

        trigger = root.find("%sTriggers/%sCalendarTrigger" % (NS, NS))
        self.assertIsNotNone(trigger, "must schedule a daily CalendarTrigger")

    def test_exact_time_script_quoting_and_daily_interval(self):
        # A folder with a space: the one case that makes the quoting matter.
        repo = os.path.join(ROOT, "checkout with space")
        make_repo(repo)
        out_dir = os.path.join(ROOT, "out_exact")
        result = run_installer(["--repo-root", repo, "--output-dir", out_dir,
                                "--hour", "5", "--minute", "42"])
        self.assertEqual(result.returncode, 0, result.stderr)
        root = ET.parse(os.path.join(out_dir, install_schtasks.TASK_NAME + ".xml")).getroot()
        trigger = "%sTriggers/%sCalendarTrigger/" % (NS, NS)
        self.assertEqual(root.find(trigger + NS + "StartBoundary").text, "2024-01-01T05:42:00")
        self.assertEqual(root.find(trigger + "%sScheduleByDay/%sDaysInterval" % (NS, NS)).text, "1")
        arguments = root.find("%sActions/%sExec/%sArguments" % (NS, NS, NS)).text
        # Exactly sweep.py (not session_end_sweep.py), quoted whole, then the one flag. The daily
        # job never carries --session-end, which judges branches and worktrees in its own repository
        # only, stops proven orphans machine-wide like the scheduled job, and skips the loose-process report.
        self.assertEqual(arguments, '"%s" --confirm' % os.path.join(repo, "janitor", "sweep.py"))
        self.assertNotIn("--session-end", arguments)

    def test_prints_the_real_schtasks_command_and_never_calls_it(self):
        out_dir = os.path.join(ROOT, "out_print_check")
        result = run_installer(["--repo-root", self.repo, "--output-dir", out_dir])
        self.assertEqual(result.returncode, 0, result.stderr)
        xml_path = os.path.join(out_dir, install_schtasks.TASK_NAME + ".xml")
        self.assertIn("schtasks /create /tn", result.stdout)
        self.assertIn(install_schtasks.TASK_NAME, result.stdout)
        self.assertIn(xml_path, result.stdout)

    def test_never_touches_the_repo_tree_git_status_stays_clean(self):
        before = subprocess.run(
            [VCS, "-C", self.repo, "status", "--porcelain"],
            capture_output=True, text=True, timeout=10,
        )
        require(before.returncode == 0, "git status before install")
        out_dir = os.path.join(ROOT, "out_status_check")
        result = run_installer(["--repo-root", self.repo, "--output-dir", out_dir])
        self.assertEqual(result.returncode, 0, result.stderr)
        after = subprocess.run(
            [VCS, "-C", self.repo, "status", "--porcelain"],
            capture_output=True, text=True, timeout=10,
        )
        require(after.returncode == 0, "git status after install")
        self.assertEqual(before.stdout, after.stdout,
                          "generating the XML must leave the checkout's git status untouched "
                          "-- it must never land inside the tracked tree")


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
        out_dir = os.path.join(ROOT, "out_refusal")
        result = run_installer(["--repo-root", self.linked, "--output-dir", out_dir])
        self.assertNotEqual(result.returncode, 0,
                             "the installer must refuse a linked worktree, not proceed")
        self.assertIn("worktree", result.stderr.lower())
        self.assertIn(os.path.realpath(self.primary), result.stderr,
                       "the refusal must name the main checkout as the remedy")
        xml_path = os.path.join(out_dir, install_schtasks.TASK_NAME + ".xml")
        self.assertFalse(os.path.isfile(xml_path),
                          "a refused install must not write any task XML at all")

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
        env["PATH"] = blind_bin + os.pathsep + env.get("PATH", "")
        out_dir = os.path.join(ROOT, "out_unreadable")
        result = subprocess.run(
            [sys.executable, INSTALLER, "--repo-root", repo, "--output-dir", out_dir],
            capture_output=True, text=True, timeout=20, env=env,
        )
        self.assertNotEqual(result.returncode, 0)
        xml_path = os.path.join(out_dir, install_schtasks.TASK_NAME + ".xml")
        self.assertFalse(os.path.isfile(xml_path))


class WritesXmlEncodingRealSchtasksAccepts(unittest.TestCase):
    """`schtasks /create /xml` was measured on this machine, against three encodings of one
    document. UTF-8, with or without a BOM, fails with "The task XML is malformed". UTF-16 LE
    with a BOM succeeds and deletes cleanly. These cases read the written bytes. They run on
    any platform, and never call `schtasks`."""

    @classmethod
    def setUpClass(cls):
        cls.repo = os.path.join(ROOT, "encoding_checkout")
        make_repo(cls.repo)

    def _write(self):
        out_dir = os.path.join(ROOT, "out_encoding")
        result = run_installer(["--repo-root", self.repo, "--output-dir", out_dir])
        self.assertEqual(result.returncode, 0, result.stderr)
        xml_path = os.path.join(out_dir, install_schtasks.TASK_NAME + ".xml")
        with open(xml_path, "rb") as handle:
            return handle.read()

    def test_written_file_begins_with_a_utf16_le_bom(self):
        raw = self._write()
        self.assertTrue(raw.startswith(b"\xff\xfe"),
                         "the file must open with a UTF-16 LE byte order mark, or real "
                         "schtasks.exe refuses it with 'The task XML is malformed'")
        # The XML declaration must name UTF-16, the encoding the byte order mark sets.
        declaration = raw[:100].decode("utf-16")
        self.assertIn("UTF-16", declaration.upper())


# The cost of one install. The installer writes one task file and starts no scheduler; its only child starts are the
# two git reads of is_worktree. The task runs once a day: one calendar trigger that repeats by day, and no boot or
# logon trigger. The cases pin its schedule, its trigger and the installer's starts.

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
        checkout, out_dir = os.path.join(case, "checkout"), os.path.join(case, "out")
        make_repo(checkout)
        with cost_probe.children() as log:
            code = install_schtasks.main(["--repo-root", checkout, "--output-dir", out_dir])
        return code, log, out_dir

    def test_one_task_file_is_written_and_no_scheduler_is_started(self):
        code, log, out_dir = self.install()
        self.assertEqual(code, 0)
        self.assertEqual(os.listdir(out_dir), [install_schtasks.TASK_NAME + ".xml"], "one task file is written")
        names = cost_probe.names(log.argvs)
        self.assertNotIn("schtasks", names, "the installer never starts schtasks")
        self.assertEqual(names, ["git", "git"],
                         "the only starts are the two git reads of is_worktree; got %r" % log.argvs)

    def test_the_task_runs_once_a_day_and_never_repeats(self):
        code, log, out_dir = self.install()
        root = ET.parse(os.path.join(out_dir, install_schtasks.TASK_NAME + ".xml")).getroot()
        self.assertEqual(root.find(".//" + NS + "DaysInterval").text, "1", "every one day")
        self.assertIsNone(root.find(".//" + NS + "Repetition"), "no repetition inside the day")

    def test_the_task_has_exactly_one_trigger_the_daily_calendar_time_and_no_boot_or_logon_start(self):
        # Task Scheduler has no RunAtLoad key. The task starts by itself only through its Triggers, so the one
        # trigger must be a calendar trigger that repeats every day, and no boot or logon trigger may sit beside it.
        code, log, out_dir = self.install()
        root = ET.parse(os.path.join(out_dir, install_schtasks.TASK_NAME + ".xml")).getroot()
        triggers = root.find(NS + "Triggers")
        self.assertIsNotNone(triggers, "the task has a Triggers element")
        self.assertEqual([child.tag for child in triggers], [NS + "CalendarTrigger"],
                         "one trigger, a calendar trigger, and no other; got %r" % [c.tag for c in triggers])
        calendar = triggers.find(NS + "CalendarTrigger")
        schedules = [child.tag for child in calendar if child.tag.startswith(NS + "Schedule")]
        self.assertEqual(schedules, [NS + "ScheduleByDay"], "the calendar trigger repeats by day; got %r" % schedules)


class BothInstallersUseTheOneSharedCore(unittest.TestCase):
    """What to run, the default time and the worktree refusal have one home: janitor/install_job.py."""

    def test_the_command_and_default_time_come_from_the_shared_core(self):
        import install_job
        self.assertEqual(install_job.sweep_command("/r"),
                         [sys.executable, os.path.join("/r", "janitor", "sweep.py"), "--confirm"])
        self.assertEqual((install_job.DEFAULT_HOUR, install_job.DEFAULT_MINUTE), (3, 17))
        self.assertFalse(hasattr(install_schtasks, "resolve_primary_checkout"),
                         "the local copy of guard.primary_checkout is gone")
        arguments = install_schtasks.build_task_xml("/r", 3, 17).decode("utf-16")
        self.assertIn(install_schtasks._quote_arg(install_job.sweep_command("/r")[1]) + " --confirm", arguments)

    def test_the_refusal_is_the_shared_cores_and_returns_one(self):
        import install_job
        primary = os.path.join(ROOT, "core_refusal_primary")
        make_repo(primary)
        linked = os.path.join(ROOT, "core_refusal_linked")
        require(run_vcs(primary, "worktree", "add", "-b", "core-refusal", linked).returncode == 0, "worktree add")
        self.assertEqual(install_job.refuse_if_not_main_checkout(linked), 1)
        self.assertIsNone(install_job.refuse_if_not_main_checkout(primary))


class RejectsAnOutOfRangeHourOrMinute(unittest.TestCase):
    """`--hour` takes 0-23 and `--minute` takes 0-59, for both installers (`add_common_args` in
    janitor/install_job.py). An out-of-range value exits 2 (argparse's own error), names the flag and
    its range on stderr, and writes no job file. The boundary values still install. Before the check,
    `--hour 99 --minute -4` exited 0 and wrote `2024-01-01T99:-4:00` into the task XML."""

    # Each installer, the flag that points it at a testing output folder, and the job file it writes there.
    INSTALLERS = (
        ("schtasks", INSTALLER, "--output-dir",
         lambda folder: os.path.join(folder, install_schtasks.TASK_NAME + ".xml")),
        ("launchd", os.path.join(HERE, "install_launchd.py"), "--library-dir",
         lambda folder: os.path.join(folder, "LaunchAgents", install_launchd.LABEL + ".plist")),
    )
    BAD = (("--hour", "24"), ("--hour", "-1"), ("--minute", "60"), ("--minute", "-1"))
    BOUNDARY = (["--hour", "0", "--minute", "0"], ["--hour", "23", "--minute", "59"])
    RANGE = {"--hour": (0, 23), "--minute": (0, 59)}

    @classmethod
    def setUpClass(cls):
        cls.repo = os.path.join(ROOT, "range_checkout")
        make_repo(cls.repo)

    def run_at(self, script, output_flag, folder, flags):
        """One install into FOLDER. CLAUDE_CONFIG_DIR points into FOLDER too: the launchd installer
        writes its log folder under the config folder, and that must stay out of the owner's ~/.claude."""
        return run_installer(["--repo-root", self.repo, output_flag, folder] + flags,
                             env_extra={"CLAUDE_CONFIG_DIR": os.path.join(folder, "config")}, script=script)

    def test_out_of_range_is_refused_and_boundaries_still_install(self):
        for name, script, output_flag, job_of in self.INSTALLERS:
            for index, (flag, value) in enumerate(self.BAD):
                with self.subTest(installer=name, flag=flag, value=value):
                    folder = os.path.join(ROOT, "range_%s_bad_%d" % (name, index))
                    result = self.run_at(script, output_flag, folder, [flag, value])
                    self.assertEqual(result.returncode, 2,
                                     "%s %s must exit 2; stderr: %s" % (flag, value, result.stderr))
                    self.assertIn(flag, result.stderr, "stderr must name the flag")
                    low, high = self.RANGE[flag]
                    self.assertRegex(result.stderr, r"\b%d\s*(?:-|to|\.\.)\s*%d\b" % (low, high),
                                     "stderr must name the allowed range %d-%d" % (low, high))
                    self.assertFalse(os.path.exists(job_of(folder)), "a refused install writes no job file")
            for index, flags in enumerate(self.BOUNDARY):
                with self.subTest(installer=name, flags=flags):
                    folder = os.path.join(ROOT, "range_%s_edge_%d" % (name, index))
                    result = self.run_at(script, output_flag, folder, flags)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertTrue(os.path.isfile(job_of(folder)),
                                    "a boundary value still writes its job file")


if __name__ == "__main__":
    unittest.main(verbosity=2)
