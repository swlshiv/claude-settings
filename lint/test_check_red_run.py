#!/usr/bin/env python3
"""Cases for lint/check_red_run.py. Standard library only.

    python3 lint/test_check_red_run.py

A commit that adds lines to a test path carries a trailer line in its message:

    Red-run: <command> -> <N> failed on <sha>     N >= 1, sha 7 or more hex digits
    Red-run: none: <reason>                       reason non-empty

The check reads the non-merge commits in <base>..HEAD, from --base <sha>, else env BASE_SHA. A test
path is one that hooks/guard.py is_test_rel judges. When HEAD holds lint/check_red_run.py, a commit whose
parent tree lacks it predates the check, so it is not judged. A repo without the file at HEAD gets no such
exemption: every non-merge commit that is not a revert is judged.

A commit also carries a Verified line, which says how the commit was verified:

    Verified: <command> -> <verdict>              a command that ran, and its verdict
    Verified: none: <reason>                      no command ran; the reason is not empty

Observe mode: a commit with no valid Verified line prints a gap line, and the exit code stays 0. Only a
Red-run gap sets exit 1. A merge and a revert are not judged. A repo whose HEAD does not carry the Verified
rollout judges no Verified line.

Each case builds a fixture repo under this run's folder (lint/_test_temp.py): a base commit, then
change commits on top. The check runs as the copy at lint/check_red_run.py in that repo. The cwd and
--root cases run the module by its path, from another directory. CHECK_RED_RUN_UNDER_TEST overrides the
module path, which a stub run uses.
"""
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
MODULE = os.path.abspath(os.environ.get("CHECK_RED_RUN_UNDER_TEST") or os.path.join(HERE, "check_red_run.py"))
sys.path.insert(0, os.path.join(HERE, "..", "testing"))
import tracked_tree  # noqa: E402  copies what git lists, so no fixture lists files (testing/tracked_tree.py)
sys.path.insert(0, os.path.join(HERE, "..", "hooks"))
import _nowindow  # noqa: E402  the one home of whether a pid runs (hooks/_nowindow.py)

CHECK_REL = "lint/check_red_run.py"
PENDING_REL = ".github/scripts/pending-red-runs.py"  # the script the `checks` run proves a ci-pending line with
# PENDING_RED_RUNS_UNDER_TEST overrides the script's path, as CHECK_RED_RUN_UNDER_TEST does for the check. A stub run points it at
# lint/red_run_stub_test.py, so each case fails on its own assert. With no override a missing script is an error, never the stub.
PENDING_SCRIPT = os.path.abspath(os.environ.get("PENDING_RED_RUNS_UNDER_TEST") or os.path.join(HERE, "..", *PENDING_REL.split("/")))
PENDING_PLACEHOLDER = {PENDING_REL: "# the CI step's script\n"}  # the check reads only that HEAD's tree holds it
PENDING_STEP = "Pending red run check"  # the checks.yml step that runs the script
PRODUCT_REL = "src/widgets.py"
PRODUCT_TEXT = "def widget():\n    return 1\n"
TEST_TEXT = "def test_widget():\n    assert widget() == 1\n"
GOOD = "Red-run: python3 lint/test_widgets.py -> 2 failed on abc1234"
VERIFIED = "Verified: python3 lint/test_widgets.py -> PASS"  # the default Verified line of a fixture commit
GADGET_PATH = "src/gadget.py"
GADGET_TEXT = "def gadget():\n    return 2\n"
GUARD_TEXT = ('import os\n\nHERE = os.path.dirname(os.path.abspath(__file__))\n'
              'SECTION_DIR = os.path.join(HERE, "..", "tests", "guard")\n')  # the runner's shape: a folder of section files
PRE_ROLLOUT_CHECK = "# the check file before the Verified rollout\n"  # a check file with no Verified rollout in it
ROLLOUT_MARKER = "verified-trailer-rollout-1"  # the string a check file holds once the Verified rollout landed
CASE_ROLLOUT_MARKER = "case-trailer-rollout-1"  # the string a check file holds once the Case trailer rollout landed
CASE_ROLLOUT_CHECK = "# the check file once the Case rollout landed: %s\n" % CASE_ROLLOUT_MARKER  # a check file that holds it
CHANGED_ROLLOUT_MARKER = "changed-check-rollout-1"  # the string a check file holds once the changed-check rollout landed
CHANGED_ROLLOUT_CHECK = "# the check file once the changed-check rollout landed: %s\n" % CHANGED_ROLLOUT_MARKER  # a check file that holds it
GIZMO_PATH = "lint/check_gizmo.py"  # a fake check the changed-check cases add, change, rename or delete
GIZMO_TEXT = "def check_gizmo():\n    return 0\n"
UTF8_LINES = ('import os, sys\nsys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hooks"))\n'
              "import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch\nutf8_streams.force_utf8_streams()\n")  # what a tool adds to switch its streams
GIZMO_SUITE = "lint/test_gizmo.py"  # its suite: the file name without the check_ prefix
STEM_SUITE = "lint/test_check_gizmo.py"  # its suite named after the whole file
DOODAD_PATH = "lint/check_doodad.py"  # a second fake check
DOODAD_TEXT = "def check_doodad():\n    return 0\n"
DOODAD_SUITE = "lint/test_doodad.py"
DOODAD_RETURNS_ONE = "def check_doodad():\n    return 1\n"  # a code change to the second check
GIZMO_RETURNS_ONE = "def check_gizmo():\n    return 1\n"  # a code change to the first check
GIZMO_DOC_OLD = 'def check_gizmo():\n    """Old words."""\n    return 0\n'  # a docstring is code: a change to its words is no comment change
GIZMO_DOC_NEW = 'def check_gizmo():\n    """New words."""\n    return 0\n'
NAMES_GIZMO = "Red-run: python3 lint/test_gizmo.py -> 2 failed on abc1234"
NAMES_GIZMO_EXTRA = "Red-run: python3 lint/test_gizmo_extra.py -> 2 failed on abc1234"  # a longer name that holds the shorter one
NAMES_STEM = "Red-run: python3 lint/test_check_gizmo.py -> 2 failed on abc1234"
NAMES_DOODAD = "Red-run: python3 lint/test_doodad.py -> 2 failed on abc1234"
NAMES_BOTH = "Red-run: python3 lint/test_gizmo.py lint/test_doodad.py -> 2 failed on abc1234"
NONE_NAMES_GIZMO = "Red-run: none: tidies the test_gizmo fixtures"
NONE_PLAIN = "Red-run: none: tidies the check"
ZERO_NAMES_GIZMO = "Red-run: python3 lint/test_gizmo.py -> 0 failed on abc1234"  # zero failures: not a valid red run
PENDING_GIZMO = "Red-run: ci-pending: lint/test_gizmo.py"  # the pending route for the gizmo suite, by path
PENDING_GIZMO_BARE = "Red-run: ci-pending: test_gizmo.py"  # the same suite, by file name
PENDING_DOODAD = "Red-run: ci-pending: lint/test_doodad.py"  # a pending line for another suite
PENDING_GIZMO_EXTRA = "Red-run: ci-pending: lint/test_gizmo_extra.py"  # a longer name that holds test_gizmo as a prefix
# Runs lint/check_red_run.py by path. A `fail` run makes the git call named by argv[2] exit 128, a read git cannot
# finish. A `count` run counts that call's starts. A grep counts only when it names the check file: that is a Verified read.
# A watch of `any` counts every git start, so a Case read's cost is the starts it adds.
PROBE = (
    "import importlib.util, os, subprocess, sys\n"
    "sys.path.insert(0, os.path.dirname(sys.argv[1]))\n"  # as the CLI: the script's folder first, so a Case read imports rule_audit
    "spec = importlib.util.spec_from_file_location('check_red_run', sys.argv[1])\n"
    "module = importlib.util.module_from_spec(spec)\n"
    "spec.loader.exec_module(module)\n"
    "watch, mode = sys.argv[2], sys.argv[3]\n"
    "real, starts = module._nowindow.run, []\n"
    "def watched(argv):\n"
    "    if watch == 'any':\n"
    "        return argv[0] == 'git'\n"
    "    return argv[:2] == ['git', watch] and (watch != 'grep' or module.SELF_REL in argv)\n"
    "def run(argv, *args, **kwargs):\n"
    "    if watched(argv):\n"
    "        starts.append(argv)\n"
    "        if mode == 'fail':\n"
    "            return subprocess.CompletedProcess(argv, 128, '', 'fatal: simulated failure of git ' + watch)\n"
    "    return real(argv, *args, **kwargs)\n"
    "module._nowindow.run = run\n"
    "rc = module.main(sys.argv[4:])\n"
    "print('PROBE_EXIT=%d' % rc)\n"
    "print('PROBE_STARTS=%d' % len(starts))\n"
)
# Every commit carries this block, as real commits do. A check that wants Red-run as the last
# trailer fails here, not on the first real commit.
ATTRIBUTION = ["Co-Authored-By: Claude <noreply@anthropic.com>",
               "Claude-Session: https://claude.ai/code/session_0000"]

GIT_ENV = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull)
for _name in ("BASE_SHA", "CI", "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
    GIT_ENV.pop(_name, None)  # a case sets BASE_SHA itself; the outer shell's values never leak in

RUN_FOLDER = None


def setUpModule():
    global RUN_FOLDER
    RUN_FOLDER = _test_temp.run_folder()


def tearDownModule():
    if RUN_FOLDER and os.path.isdir(RUN_FOLDER):
        tracked_tree.rm_tree(RUN_FOLDER)  # test-temp-standard: teardown removes the run folder


def read_module():
    with open(MODULE, encoding="utf-8", newline="") as f:
        return f.read()


class Fixture(unittest.TestCase):
    """A fixture repo: a base commit, then the change commits that a case adds on top."""

    def setUp(self):
        self.tree = tempfile.mkdtemp(dir=RUN_FOLDER, prefix="crr_")
        self.addCleanup(tracked_tree.rm_tree, self.tree)
        tracked_tree.copy_tracked(self.tree, "lint", "hooks")  # the check's imports, such as hooks/guard.py
        self.serial = 0
        self.git("init", "-q")
        self.git("symbolic-ref", "HEAD", "refs/heads/main")

    def git(self, *args, input=None):
        done = subprocess.run(["git", "-C", self.tree, "-c", "user.name=test", "-c", "user.email=test@example.com",
                               "-c", "core.autocrlf=false", *args],
                              check=True, capture_output=True, text=True, env=GIT_ENV, input=input)
        return done.stdout.strip()

    def has_file(self, rev, rel):
        done = subprocess.run(["git", "-C", self.tree, "cat-file", "-e", rev + ":" + rel],
                              capture_output=True, env=GIT_ENV)
        return done.returncode == 0

    def new_test_path(self):
        """A new test file path per call, so no two commits of one case add the same lines."""
        self.serial += 1
        return "lint/test_widgets_%d.py" % self.serial

    def commit(self, subject, files, red=None, verified=VERIFIED, case=None, extra=()):
        """Write files (a None value deletes one), commit them, return the full sha. `red` is the Red-run line.
        `verified` is the Verified line: the default is a valid one, and None leaves the line out. `case` is the
        Case trailer, such as `Case: extended <path>::<case>`; None leaves it out. `extra` is more body lines, after `red`."""
        for rel, text in files.items():
            path = os.path.join(self.tree, *rel.split("/"))
            if text is None:
                os.remove(path)
                continue
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="") as f:
                f.write(text)
        if files:
            self.git("add", "--", *files)  # only the named paths join the commit
        body = ([red] if red else []) + list(extra) + ([case] if case else []) + ([verified] if verified else []) + ATTRIBUTION
        self.git("commit", "-q", "--allow-empty", "--cleanup=verbatim", "-F", "-",
                 input=subject + "\n\n" + "\n".join(body) + "\n")
        return self.git("rev-parse", "HEAD")

    def base(self, files=None, check=True, check_text=None):
        """The base commit the check diffs from. check=False builds a parent tree from before the check landed.
        check_text, when set, is the check file's text in place of the current module."""
        files = dict(files or {})
        if check:
            files[CHECK_REL] = read_module() if check_text is None else check_text
        self.base_sha = self.commit("fixture base", files)
        self.assertEqual(self.has_file(self.base_sha, CHECK_REL), check)

    def merge(self, branch):
        self.git("merge", "-q", "--no-ff", "-m", "Merge " + branch, branch)
        return self.git("rev-parse", "HEAD")

    def ci_line(self, run, failed, sha):
        """A later commit, with no files, whose Red-run line says the CI run `run` failed `failed` tests on `sha`. The one home of the ci line."""
        return self.commit("record the draft run", {}, red="Red-run: ci %s -> %d failed on %s" % (run, failed, sha))

    def lint(self, args=None, env=None, script=None, cwd=None):
        """Run the check in the fixture repo: the copy by default, or `script` by path from `cwd`.
        Returns (exit code, stdout and stderr)."""
        argv = ["--base", self.base_sha] if args is None else args
        script = script or os.path.join(self.tree, "lint", "check_red_run.py")
        done = subprocess.run([sys.executable, script, *argv],
                              cwd=cwd or self.tree, capture_output=True, text=True, encoding="utf-8", errors="replace",
                              env=dict(GIT_ENV, **(env or {})))
        return done.returncode, done.stdout + done.stderr

    def run_probe(self, watch, mode, args=None):
        """Run the check by MODULE path in the fixture repo, under PROBE. Returns (exit code, output, starts of `watch`).
        The probe's result lines must print, so a crash is never read as an exit code. Not the fixture's disk copy: a
        case that commits the check file without the marker overwrites that copy."""
        argv = ["--base", self.base_sha] if args is None else args
        done = subprocess.run([sys.executable, "-c", PROBE, MODULE, watch, mode, *argv], cwd=self.tree,
                              capture_output=True, text=True, encoding="utf-8", errors="replace", env=GIT_ENV)
        out = done.stdout + done.stderr
        exits = re.findall(r"^PROBE_EXIT=(\d+)$", out, re.M)
        starts = re.findall(r"^PROBE_STARTS=(\d+)$", out, re.M)
        self.assertTrue(exits and starts, "the probe printed no result, so it crashed:\n" + out)
        return int(exits[0]), out, int(starts[0])


class CheckCase(Fixture):
    """Cases for lint/check_red_run.py, the check that reads each Red-run trailer."""

    def setUp(self):
        self.assertTrue(os.path.isfile(MODULE), "module absent: lint/check_red_run.py")
        super().setUp()

    def assertClean(self, args=None, env=None, script=None, cwd=None):
        rc, out = self.lint(args, env, script, cwd)
        self.assertEqual(rc, 0, out)
        self.assertNotIn("Traceback", out, out)

    def assertGap(self, out, sha, subject, rel):
        """The output names the commit by short sha and subject, and names the path it added on the sha's line."""
        short = sha[:7]
        self.assertNotIn("Traceback", out, out)
        self.assertIn(short, out, out)
        self.assertIn(subject, out, out)
        self.assertTrue(any(short in line and rel in line for line in out.splitlines()),
                        "no line names %s with %s:\n%s" % (short, rel, out))

    def assertFlagged(self, sha, subject, rel, script=None, cwd=None):
        rc, out = self.lint(script=script, cwd=cwd)
        self.assertEqual(rc, 1, out)
        self.assertGap(out, sha, subject, rel)
        return out

    def scratch_repo_test_commit(self, red=None):
        """One test commit in a repo that lacks the check file at HEAD, the shape of any repo but claude-settings.
        The tree's disk copy of the script is untracked, so the case also rejects a check read from disk."""
        self.base(check=False)
        rel = self.new_test_path()
        sha = self.commit("add widget tests", {rel: TEST_TEXT}, red=red)
        self.assertFalse(self.has_file("HEAD", CHECK_REL))
        return rel, sha

    def flagged_untrailered(self):
        """Flag one test commit that carries no trailer. Returns the check's output."""
        self.base()
        rel = self.new_test_path()
        sha = self.commit("add widget tests", {rel: TEST_TEXT})
        return self.assertFlagged(sha, "add widget tests", rel)

    def test_untrailered_test_commit_is_flagged(self):
        out = self.flagged_untrailered()
        # The check's message states both trailer forms, and how to add a trailer to a commit.
        self.assertIn("Red-run: <command> -> <N> failed on <sha>", out, out)
        self.assertIn("Red-run: none: <reason>", out, out)
        self.assertIn("reword", out, out)

    def test_remedy_names_no_force_or_interactive_route(self):
        out = self.flagged_untrailered()
        # The sessions cannot run a forced push or an interactive rebase.
        self.assertIsNone(re.search(r"--force|\s-f\b", out), "remedy names a forced push:\n" + out)
        self.assertIsNone(re.search(r"rebase\s+(-i\b|--interactive)", out),
                          "remedy names an interactive rebase:\n" + out)
        self.assertIsNone(re.search(r"(?:^|[\s`])\+[\w/:]", out), "remedy names a + refspec:\n" + out)

    def test_remedy_amend_carries_a_message(self):
        out = self.flagged_untrailered()
        self.assertIn("--amend", out, "remedy names no amend route for the last commit:\n" + out)
        # An amend with no -m opens an editor, which a session cannot drive.
        for amend in re.finditer(r"--amend", out):
            segment = re.split(r"[`\n]", out[amend.end():], maxsplit=1)[0]
            self.assertIsNotNone(re.search(r"(?<![\w-])-m\b|--message\b", segment),
                                 "remedy names an amend with no -m:\n" + out)

    def test_remedy_names_plain_push(self):
        out = self.flagged_untrailered()
        pushes = re.findall(r"git push[^`\n]*", out)
        self.assertTrue(any(not re.search(r"--force|\s-f\b", push) for push in pushes),
                        "remedy names no git push without a force flag:\n" + out)

    def test_remedy_names_cherry_pick_route(self):
        out = self.flagged_untrailered()
        # A pushed older commit goes onto a new branch by cherry-pick, since an interactive rebase cannot run.
        self.assertIn("cherry-pick", out, "remedy names no cherry-pick route for a pushed older commit:\n" + out)

    def test_valid_red_run_trailer_passes(self):
        for red in (GOOD, "Red-run: python3 lint/test_widgets.py -> 1 failed on abcdef1",
                    "Red-run: python3 lint/test_widgets.py -> 1 failed on " + "a" * 40):
            with self.subTest(red=red):
                self.base()
                self.commit("add widget tests", {self.new_test_path(): TEST_TEXT}, red=red)
                self.assertClean()
        # A new case is allowed with a real red run: the Case trailer says it is new, the Red-run line shows it red.
        self.base()
        self.commit("add widget tests", {self.new_test_path(): TEST_TEXT}, red=GOOD,
                    case="Case: new: none covers widget resolution")
        self.assertClean()

    def test_none_with_a_reason_passes(self):
        """A `none` re-point passes when its Case trailer cites the case it re-points, which the parent tree holds.
        Without a Case trailer it is refused (test_new_case_with_none_is_flagged)."""
        rel = "lint/test_widgets_base.py"
        self.base({rel: TEST_TEXT})
        self.commit("re-point widget fixtures", {self.new_test_path(): TEST_TEXT},
                    red="Red-run: none: re-points fixtures", case="Case: extended %s::test_widget" % rel)
        self.assertClean()

    def test_none_without_a_reason_is_flagged(self):
        for red in ("Red-run: none", "Red-run: none:", "Red-run: none:   "):
            with self.subTest(red=red):
                self.base()
                rel = self.new_test_path()
                sha = self.commit("add widget tests", {rel: TEST_TEXT}, red=red)
                self.assertFlagged(sha, "add widget tests", rel)

    def test_zero_failures_is_flagged(self):
        self.base()
        rel = self.new_test_path()
        sha = self.commit("add widget tests", {rel: TEST_TEXT},
                          red="Red-run: python3 lint/test_widgets.py -> 0 failed on abc1234")
        self.assertFlagged(sha, "add widget tests", rel)

    def test_short_or_missing_sha_is_flagged(self):
        for red in ("Red-run: python3 lint/test_widgets.py -> 1 failed on abc123",
                    "Red-run: python3 lint/test_widgets.py -> 1 failed"):
            with self.subTest(red=red):
                self.base()
                rel = self.new_test_path()
                sha = self.commit("add widget tests", {rel: TEST_TEXT}, red=red)
                self.assertFlagged(sha, "add widget tests", rel)

    def test_extended_case_that_exists_passes(self):
        # The cited case is in the parent tree, the tree the commit starts from. test_widget is an uncalled module
        # function, so it passes only under exists_only (no live-call proof). A section case of the guard runner passes too.
        rel = "lint/test_widgets_base.py"
        self.base({rel: TEST_TEXT})
        self.commit("add widget tests", {rel: TEST_TEXT + "\ndef test_more():\n    assert 2\n"}, red=GOOD,
                    case="Case: extended %s::test_widget" % rel)
        self.assertClean()
        with self.subTest(case="a section case of the guard runner"):
            self.base({"hooks/test_guard.py": GUARD_TEXT, "tests/guard/test_s0.py": 'add("section_case_0", None)\n'})
            self.assertNotIn("section_case_0", GUARD_TEXT, "scope: the runner's own text must not name the case")
            self.assertTrue(self.has_file(self.base_sha, "tests/guard/test_s0.py"), "scope: the section file is in the parent tree")
            self.commit("add widget tests", {self.new_test_path(): TEST_TEXT}, red=GOOD,
                        case="Case: extended hooks/test_guard.py::section_case_0")
            self.assertClean()
        with self.subTest(case="a table that a loop registers from, extended by one row"):
            rel = "lint/test_widgets_rows.py"
            old = 'ROWS = (("alpha", "ls"),)\nfor name, cmd in ROWS:\n    add("case %s" % name, cmd, "allow")\n'
            new = 'ROWS = (("alpha", "ls"), ("beta", "pwd"))\nfor name, cmd in ROWS:\n    add("case %s" % name, cmd, "allow")\n'
            self.base({rel: old})
            self.assertTrue(self.has_file(self.base_sha, rel), "scope: the parent tree holds the table's file")
            self.assertIn("for name, cmd in ROWS:", old, "scope: the parent's table has a top-level loop")
            self.commit("add a row to the table", {rel: new}, red=GOOD, case="Case: extended %s::ROWS" % rel)
            self.assertClean()

    def test_extended_case_that_is_missing_is_flagged(self):
        """A Case trailer that names no case is flagged over a parent whose check file holds the Case rollout marker.
        The second and third rows have a HEAD that lacks the marker, so the HEAD gate answers them. The parent gate's
        own row is in test_new_case_with_none_is_flagged."""
        rows = ((CASE_ROLLOUT_CHECK, None, True, "a Case trailer that names no case passed"),
                (PRE_ROLLOUT_CHECK, None, False, "a Case trailer that names no case over a parent without the Case marker was flagged"),
                (CASE_ROLLOUT_CHECK, PRE_ROLLOUT_CHECK, False,
                 "a Case trailer that names no case was flagged with HEAD lacking the Case marker"))
        for parent, head, must_flag, cause in rows:
            with self.subTest(cause=cause):
                self.base(check_text=parent)
                rel = self.new_test_path()
                cited = rel + "::test_missing"
                sha = self.commit("add widget tests", {rel: TEST_TEXT}, red=GOOD, case="Case: extended " + cited)
                if head is not None:
                    self.commit("drop the Case rollout", {CHECK_REL: head})
                    self.assertNotIn(CASE_ROLLOUT_MARKER, self.git("show", "HEAD:" + CHECK_REL), "scope: HEAD lacks the Case marker")
                rc, out = self.lint(script=MODULE)
                self.assertNotIn("Traceback", out, out)
                named = [line for line in out.splitlines() if "FAIL" in line and sha[:7] in line and cited in line]
                if must_flag:
                    self.assertEqual(rc, 1, cause + ":\n" + out)
                    self.assertTrue(named, "no FAIL line names %s with the cited %s:\n%s" % (sha[:7], cited, out))
                else:
                    self.assertEqual(rc, 0, cause + ":\n" + out)
                    self.assertEqual(named, [], cause + ":\n" + out)
        with self.subTest(case="a name no table in the parent binds, in a file that the parent holds"):
            table = "lint/test_widgets_rows.py"
            self.base({table: 'ROWS = (("alpha", "ls"),)\nfor name, cmd in ROWS:\n    add("case %s" % name, cmd, "allow")\n'})
            self.assertTrue(self.has_file(self.base_sha, table), "scope: the parent tree holds the table's file")
            rel = self.new_test_path()
            sha = self.commit("add widget tests", {rel: TEST_TEXT}, red=GOOD, case="Case: extended %s::MISSING_ROWS" % table)
            rc, out = self.lint()
            self.assertNotIn("Traceback", out, out)
            self.assertEqual(rc, 1, "a Case trailer that names no table passed:\n" + out)
            self.assertIn("registered case named 'MISSING_ROWS'", out, "the file is read, and the name is the cause:\n" + out)
            self.assertTrue(any(sha[:7] in line and "MISSING_ROWS" in line for line in out.splitlines()),
                            "no line names %s with the cited MISSING_ROWS:\n%s" % (sha[:7], out))

    def test_new_case_with_none_is_flagged(self):
        """`Red-run: none` is refused beside a new case, and beside no Case trailer when it changes test code (not a document).
        A commit is judged only when its parent and HEAD both hold the Case rollout marker. The fifth row's HEAD lacks
        it, so the HEAD gate answers that row. The last row's HEAD holds it, so only the parent gate can skip it."""
        # The third row: a Markdown file under a test folder is a document, not test code, so no Case trailer is owed.
        rows = (("Case: new: none covers widget resolution", None, TEST_TEXT, True, "a new case with Red-run none passed", None, None),
                (None, None, TEST_TEXT, True, "a Red-run none with no Case trailer passed", None, None),
                (None, "tests/fixture/notes.md", "# Fixture notes\n\nfixture text\n", False,
                 "a Markdown file under a test folder with Red-run none and no Case trailer failed", None, None),
                (None, None, TEST_TEXT, True,
                 "a Red-run none with no Case trailer over a parent that holds the Case marker passed", CASE_ROLLOUT_CHECK, None),
                (None, None, TEST_TEXT, False,
                 "a Red-run none with no Case trailer over a parent without the Case marker failed", PRE_ROLLOUT_CHECK, None),
                (None, None, TEST_TEXT, False,
                 "a Red-run none with no Case trailer over a parent without the Case marker was flagged while HEAD held the marker",
                 PRE_ROLLOUT_CHECK, CASE_ROLLOUT_CHECK))
        for case, rel, text, must_fail, cause, parent, head in rows:
            with self.subTest(case=case, rel=rel, cause=cause):
                self.base(check_text=parent)
                if parent is not None:
                    self.assertEqual(CASE_ROLLOUT_MARKER in self.git("show", self.base_sha + ":" + CHECK_REL), parent == CASE_ROLLOUT_CHECK,
                                     "scope: the parent's check file holds the Case marker only in the marked row")
                rel = rel or self.new_test_path()
                sha = self.commit("add widget tests", {rel: text},
                                  red="Red-run: none: skipped the red run", case=case)
                if head is not None:
                    self.commit("land the Case rollout", {CHECK_REL: head})
                    self.assertIn(CASE_ROLLOUT_MARKER, self.git("show", "HEAD:" + CHECK_REL), "scope: HEAD holds the Case marker")
                rc, out = self.lint(script=MODULE)
                self.assertNotIn("Traceback", out, out)
                flagged = any("FAIL" in line and sha[:7] in line and "Case" in line for line in out.splitlines())
                if must_fail:
                    self.assertEqual(rc, 1, cause + ":\n" + out)
                    self.assertTrue(flagged, "no FAIL line names %s with the Case cause:\n%s" % (sha[:7], out))
                else:
                    self.assertEqual(rc, 0, cause + ":\n" + out)
                    self.assertFalse(flagged, cause + ":\n" + out)

    def test_commit_without_a_case_line_is_observed(self):
        self.base()
        rel = self.new_test_path()
        sha = self.commit("add widget tests", {rel: TEST_TEXT}, red=GOOD)
        rc, out = self.lint()
        self.assertNotIn("Traceback", out, out)
        self.assertEqual(rc, 0, "a missing Case trailer set the exit code:\n" + out)
        self.assertTrue(any("OBSERVE" in line and sha[:7] in line and "Case" in line for line in out.splitlines()),
                        "no OBSERVE line names %s with its missing Case trailer:\n%s" % (sha[:7], out))

    def abs_cite(self, rel, name):
        """A Case cite of the checkout's file `rel` by its absolute path, in forward slashes, as one token."""
        path = os.path.join(self.tree, *rel.split("/")).replace(os.sep, "/")
        self.assertNotRegex(path, r"\s", "scope: a path with a space does not parse as a Case trailer")
        self.assertTrue(os.path.isabs(path), "scope: the cite is absolute")
        return path + "::" + name

    def non_py_cite(self, cite, base_files=None, disk=None):
        """One commit that cites `cite` over a parent tree of `base_files`. `disk` writes files to the checkout without
        committing them. Returns (exit code, output, sha) of the check."""
        self.base(base_files or {})
        for rel, text in (disk or {}).items():
            with open(os.path.join(self.tree, *rel.split("/")), "w", encoding="utf-8", newline="") as f:
                f.write(text)
        sha = self.commit("add widget tests", {self.new_test_path(): TEST_TEXT}, red=GOOD, case="Case: extended " + cite)
        rc, out = self.lint()
        self.assertNotIn("Traceback", out, out)
        return rc, out, sha

    def test_case_id_that_is_not_py_is_flagged_when_absent(self):
        # A non-.py cite resolves in the parent tree: the file must be there, and the literal case name must be in it.
        cited = "docs/widgets.txt::a case"
        with self.subTest(case="a file the parent tree lacks"):
            rc, out, sha = self.non_py_cite(cited)
            self.assertEqual(rc, 1, "a Case trailer that names a file the parent tree lacks passed:\n" + out)
            self.assertTrue(any(sha[:7] in line and cited in line for line in out.splitlines()),
                            "no line names %s with the cited %s:\n%s" % (sha[:7], cited, out))
        with self.subTest(case="a .mjs file in the parent tree that holds the name"):
            rc, out, _sha = self.non_py_cite("lint/widgets_cases.mjs::widget case",
                                             {"lint/widgets_cases.mjs": "test('widget case', () => {});\n"})
            self.assertEqual(rc, 0, "a Case trailer whose .mjs file holds the name failed:\n" + out)
        with self.subTest(case="a .sh file in the parent tree that lacks the name"):
            cited = "lint/widgets_cases.sh::widget case"
            rc, out, sha = self.non_py_cite(cited, {"lint/widgets_cases.sh": "run_case other\n"})
            self.assertNotIn("widget case", self.git("show", self.base_sha + ":lint/widgets_cases.sh"), "scope: the name is absent")
            self.assertEqual(rc, 1, "a Case trailer whose .sh file lacks the name passed:\n" + out)
            self.assertTrue(any(sha[:7] in line and cited in line for line in out.splitlines()),
                            "no line names %s with the cited %s:\n%s" % (sha[:7], cited, out))
        with self.subTest(case="a .sh file only the checkout holds"):
            cited = "lint/widgets_disk.sh::widget_case"
            rc, out, sha = self.non_py_cite(cited, disk={"lint/widgets_disk.sh": "run_case widget_case\n"})
            self.assertTrue(os.path.isfile(os.path.join(self.tree, "lint", "widgets_disk.sh")), "scope: the file is on disk")
            self.assertFalse(self.has_file(sha, "lint/widgets_disk.sh"), "scope: the commit's tree lacks the file")
            self.assertEqual(rc, 1, "a Case trailer that resolves only on disk passed:\n" + out)

    def test_case_that_only_the_disk_holds_is_flagged(self):
        # copy_tracked puts the non-suite files of lint/ on disk, but the commits add only the files a case names.
        # A Case trailer resolves in the parent tree, never on disk and never in the commit's own additions.
        self.base()
        rel = self.new_test_path()
        cited = "lint/_test_temp.py::run_folder"
        sha = self.commit("add widget tests", {rel: TEST_TEXT}, red=GOOD, case="Case: extended " + cited)
        self.assertTrue(os.path.isfile(os.path.join(self.tree, "lint", "_test_temp.py")),
                        "scope: the cited file must be on disk")
        self.assertFalse(self.has_file(sha, "lint/_test_temp.py"), "scope: the commit's tree lacks the file")
        rc, out = self.lint()
        self.assertEqual(rc, 1, "a Case trailer that resolves only on disk passed:\n" + out)
        self.assertTrue(any(sha[:7] in line and cited in line for line in out.splitlines()),
                        "no line names %s with the cited %s:\n%s" % (sha[:7], cited, out))
        with self.subTest(case="a function only the commit adds to a parent-tree file"):
            rel = "lint/test_widgets_base.py"
            self.base({rel: TEST_TEXT})
            self.assertNotIn("def test_added", self.git("show", self.base_sha + ":" + rel), "scope: the parent lacks the case")
            cited = rel + "::test_added"
            sha = self.commit("add a widget test", {rel: TEST_TEXT + "\ndef test_added():\n    assert 3\n"}, red=GOOD,
                              case="Case: extended " + cited)
            self.assertIn("def test_added", self.git("show", sha + ":" + rel), "scope: the commit's tree holds the case")
            rc, out = self.lint()
            self.assertEqual(rc, 1, "a Case trailer that names a case only its own commit adds passed:\n" + out)
            self.assertTrue(any(sha[:7] in line and cited in line for line in out.splitlines()),
                            "no line names %s with the cited %s:\n%s" % (sha[:7], cited, out))
        with self.subTest(case="a section case only the commit adds"):
            self.base({"hooks/test_guard.py": GUARD_TEXT})
            self.assertFalse(self.has_file(self.base_sha, "tests/guard/test_s9.py"), "scope: the parent lacks the section file")
            cited = "hooks/test_guard.py::section_case_9"
            sha = self.commit("add a guard section", {"tests/guard/test_s9.py": 'add("section_case_9", None)\n'}, red=GOOD,
                              case="Case: extended " + cited)
            rc, out = self.lint()
            self.assertEqual(rc, 1, "a Case trailer that names a section case only its own commit adds passed:\n" + out)
            self.assertTrue(any(sha[:7] in line and cited in line for line in out.splitlines()),
                            "no line names %s with the cited %s:\n%s" % (sha[:7], cited, out))
        with self.subTest(case="an absolute path to a file only the checkout holds"):
            self.base()
            cited = self.abs_cite("lint/_test_temp.py", "run_folder")
            self.assertTrue(os.path.isfile(os.path.join(self.tree, "lint", "_test_temp.py")), "scope: the file is on disk")
            self.assertFalse(self.has_file(self.base_sha, "lint/_test_temp.py"), "scope: the parent tree lacks the file")
            sha = self.commit("add widget tests", {self.new_test_path(): TEST_TEXT}, red=GOOD, case="Case: extended " + cited)
            rc, out = self.lint()
            self.assertNotIn("Traceback", out, out)
            self.assertEqual(rc, 1, "an absolute Case path to a file only the checkout holds passed:\n" + out)
            self.assertTrue(any(sha[:7] in line and cited in line for line in out.splitlines()),
                            "no line names %s with the cited %s:\n%s" % (sha[:7], cited, out))
        with self.subTest(case="an absolute path to a file the parent tree holds"):
            rel = "lint/test_widgets_base.py"
            self.base({rel: TEST_TEXT})
            self.assertTrue(self.has_file(self.base_sha, rel), "scope: the parent tree holds the file")
            relative = self.commit("add widget tests", {self.new_test_path(): TEST_TEXT}, red=GOOD,
                                   case="Case: extended %s::test_widget" % rel)  # control: the same cite, relative, passes
            cited = self.abs_cite(rel, "test_widget")
            sha = self.commit("add gadget tests", {self.new_test_path(): TEST_TEXT}, red=GOOD, case="Case: extended " + cited)
            rc, out = self.lint()
            self.assertNotIn("Traceback", out, out)
            self.assertFalse(any(relative[:7] in line and "FAIL" in line for line in out.splitlines()),
                             "control: the relative Case trailer of the same file is flagged:\n" + out)
            self.assertEqual(rc, 1, "an absolute Case path to a file the parent tree holds passed:\n" + out)
            self.assertTrue(any(sha[:7] in line and cited in line for line in out.splitlines()),
                            "no line names %s with the cited %s:\n%s" % (sha[:7], cited, out))

    def test_commit_that_only_deletes_test_lines_passes(self):
        rel = "lint/test_trim.py"
        self.base({rel: "def test_a():\n    assert 1\n    assert 2\n"})
        self.commit("trim widget asserts", {rel: "def test_a():\n    assert 1\n"})
        self.assertClean()
        self.base({rel: "def test_b():\n    assert 3\n"})
        self.commit("delete widget test file", {rel: None})
        self.assertClean()

    def test_product_only_commit_passes(self):
        self.base()
        self.commit("change widget product", {PRODUCT_REL: PRODUCT_TEXT})
        self.assertClean()

    def test_test_and_product_in_one_commit_is_flagged(self):
        self.base()
        rel = self.new_test_path()
        sha = self.commit("change widgets and tests", {PRODUCT_REL: PRODUCT_TEXT, rel: TEST_TEXT})
        self.assertFlagged(sha, "change widgets and tests", rel)

    def test_bad_commit_is_named_before_a_good_head(self):
        self.base()
        rel = self.new_test_path()
        bad = self.commit("add widget tests", {rel: TEST_TEXT})
        self.commit("change widget product", {PRODUCT_REL: PRODUCT_TEXT})
        rc, out = self.lint()
        self.assertEqual(rc, 1, out)
        self.assertGap(out, bad, "add widget tests", rel)
        self.assertNotIn("change widget product", out, out)  # only a gap prints a subject; the range is read

    def test_merge_of_a_tested_side_passes(self):
        self.base()
        rel = self.new_test_path()
        self.git("checkout", "-q", "-b", "side")
        self.commit("add widget tests", {rel: TEST_TEXT}, red=GOOD)
        self.git("checkout", "-q", "main")
        self.commit("change widget product", {PRODUCT_REL: PRODUCT_TEXT})
        self.merge("side")  # brings in the test lines, and is not judged itself
        self.assertClean()

    def test_merge_flags_its_untrailered_side_commit_not_the_merge(self):
        self.base()
        rel = self.new_test_path()
        self.git("checkout", "-q", "-b", "side")
        side = self.commit("add widget tests", {rel: TEST_TEXT})
        self.git("checkout", "-q", "main")
        self.commit("change widget product", {PRODUCT_REL: PRODUCT_TEXT})
        self.merge("side")
        rc, out = self.lint()
        self.assertEqual(rc, 1, out)
        self.assertGap(out, side, "add widget tests", rel)
        self.assertNotIn("Merge side", out, out)  # only a gap prints a subject, so the merge stays unnamed

    def test_commit_before_the_check_landed_is_not_judged(self):
        self.base(check=False)
        landed = self.commit("land the red-run check", {CHECK_REL: read_module(), self.new_test_path(): TEST_TEXT})
        self.assertFalse(self.has_file(self.base_sha, CHECK_REL))  # the landing commit's parent lacks the check
        self.assertClean()
        rel = self.new_test_path()
        later = self.commit("add a second widget test", {rel: TEST_TEXT})
        self.assertTrue(self.has_file(landed, CHECK_REL))  # the next commit's parent has the check
        rc, out = self.lint()
        self.assertEqual(rc, 1, out)
        self.assertGap(out, later, "add a second widget test", rel)
        self.assertNotIn(landed[:7], out, out)

    def test_untrailered_test_commit_in_repo_without_check_is_flagged(self):
        """No rollout exemption without the check file at HEAD. The script runs by its absolute path, from the scratch repo."""
        rel, sha = self.scratch_repo_test_commit()
        self.assertFlagged(sha, "add widget tests", rel, script=MODULE, cwd=self.tree)

    def test_trailered_test_commit_in_repo_without_check_passes(self):
        """The same scratch repo, with a valid trailer on its test commit, is green. The script runs by its absolute path."""
        self.scratch_repo_test_commit(red=GOOD)
        self.assertClean(script=MODULE, cwd=self.tree)

    def test_files_that_only_look_like_tests_are_not_judged(self):
        self.base()
        self.commit("add contest helpers", {"src/contest.py": "def contest():\n    return 1\n",
                                            "src/attest.py": "def attest():\n    return 1\n"})
        self.assertClean()

    def test_file_in_a_test_folder_is_a_test_path(self):
        self.base()
        sha = self.commit("add roadmap test helpers", {"tests/helpers.py": "def helper():\n    return 1\n"})
        self.assertFlagged(sha, "add roadmap test helpers", "tests/helpers.py")

    def test_unreadable_base_exits_two_as_unknown(self):
        self.base()
        self.commit("add widget tests", {self.new_test_path(): TEST_TEXT})  # a real finding, so 0 would be wrong
        for args, env in ((["--base", "0" * 40], None), ([], {"BASE_SHA": "1" * 40})):
            with self.subTest(args=args, env=env):
                rc, out = self.lint(args, env)
                self.assertEqual(rc, 2, out)
                self.assertIn("unknown", out.lower(), out)
                self.assertNotIn("Traceback", out, out)

    def test_base_comes_from_base_sha_without_a_flag(self):
        self.base()
        rel = self.new_test_path()
        sha = self.commit("add widget tests", {rel: TEST_TEXT})
        rc, out = self.lint([], {"BASE_SHA": self.base_sha})
        self.assertEqual(rc, 1, out)
        self.assertGap(out, sha, "add widget tests", rel)

    def test_check_reads_the_repo_it_is_run_in(self):
        """The repo comes from the current directory, not from the checkout that holds the script."""
        self.base()
        rel = self.new_test_path()
        sha = self.commit("add widget tests", {rel: TEST_TEXT})
        rc, out = self.lint(script=MODULE, cwd=self.tree)
        self.assertEqual(rc, 1, "the check must read the repo it runs in, not its own checkout:\n" + out)
        self.assertGap(out, sha, "add widget tests", rel)

    def test_root_flag_names_the_repo_to_read(self):
        """--root picks the repo whatever the current directory is. The cwd here is outside any repo."""
        self.base()
        rel = self.new_test_path()
        sha = self.commit("add widget tests", {rel: TEST_TEXT})
        cwd = tempfile.mkdtemp(dir=RUN_FOLDER, prefix="cwd_")
        self.addCleanup(tracked_tree.rm_tree, cwd)
        rc, out = self.lint(["--root", self.tree, "--base", self.base_sha], script=MODULE, cwd=cwd)
        self.assertEqual(rc, 1, out)
        self.assertNotIn("usage", out, out)
        self.assertGap(out, sha, "add widget tests", rel)

    def test_revert_of_a_test_deletion_is_not_judged(self):
        """A revert re-adds the lines it undoes. Its message carries the This reverts commit line, not a trailer."""
        rel = "lint/test_trim.py"
        self.base({rel: "def test_a():\n    assert 1\n    assert 2\n"})
        trim = self.commit("trim widget asserts", {rel: "def test_a():\n    assert 1\n"})
        self.git("revert", "--no-edit", trim)
        self.assertIn("This reverts commit ", self.git("log", "-1", "--format=%B"))  # the case is a revert
        self.assertClean()

    def test_reapply_of_a_revert_is_not_judged(self):
        """A revert of a revert re-adds the test file. It carries the This reverts commit line, not a trailer."""
        rel = self.new_test_path()
        self.base()
        added = self.commit("add widget tests", {rel: TEST_TEXT}, red=GOOD)
        self.git("revert", "--no-edit", added)
        self.git("revert", "--no-edit", "HEAD")  # the reapply: it re-adds the test file
        self.assertIn("This reverts commit ", self.git("log", "-1", "--format=%B"))  # the case is a reapply
        self.assertTrue(self.has_file("HEAD", rel))
        self.assertClean()

    def test_normal_untrailered_commit_after_a_revert_is_still_flagged(self):
        """The revert exemption covers the revert commit alone. A normal test commit after it is still a gap."""
        rel = "lint/test_trim.py"
        self.base({rel: "def test_a():\n    assert 1\n    assert 2\n"})
        trim = self.commit("trim widget asserts", {rel: "def test_a():\n    assert 1\n"})
        self.git("revert", "--no-edit", trim)
        normal = self.new_test_path()
        sha = self.commit("add widget tests", {normal: TEST_TEXT})
        rc, out = self.lint()
        self.assertEqual(rc, 1, out)
        self.assertGap(out, sha, "add widget tests", normal)

    def pending_judge(self, message, rel):
        """judge() on one commit the call has not made yet, with test path `rel` staged. The range is empty, so only
        the pending row can name a gap. The module is loaded by path (MODULE), so CHECK_RED_RUN_UNDER_TEST still applies.
        Returns one list of fields per row."""
        probe = ("import importlib.util, sys\n"
                 "spec = importlib.util.spec_from_file_location('check_red_run', sys.argv[1])\n"
                 "module = importlib.util.module_from_spec(spec)\n"
                 "spec.loader.exec_module(module)\n"
                 "found, _last = module.judge(sys.argv[2], 'HEAD', 'HEAD', pending=[(sys.argv[3], [sys.argv[4]])])\n"
                 "for row in found:\n"
                 "    print('\\t'.join(row))\n")
        done = subprocess.run([sys.executable, "-c", probe, MODULE, self.tree, message, rel],
                              capture_output=True, text=True, encoding="utf-8", errors="replace", env=GIT_ENV)
        self.assertEqual(done.returncode, 0, done.stderr)
        return [line.split("\t") for line in done.stdout.splitlines()]

    def test_pending_revert_of_a_test_commit_is_not_judged(self):
        """A commit made earlier in the same call whose message carries git's This reverts commit line is no gap,
        as a landed revert is not (decision red-run-trailer-on-test-commits, item 7). The next case is the control."""
        self.base()
        found = self.pending_judge("Revert \"add widget tests\"\n\nThis reverts commit abc1234.\n", self.new_test_path())
        self.assertEqual(found, [], "a pending revert of a test commit is judged, want no row")

    def test_pending_plain_test_commit_is_judged(self):
        """Control: the same test path under a plain message is one pending gap, shown as sha new."""
        self.base()
        rel = self.new_test_path()
        found = self.pending_judge("add widget tests\n", rel)
        # The path list ends with its total: one path, uncut, so the line says total: 1 (cut_list.joined).
        self.assertEqual(found, [["new", "add widget tests", rel + "; total: 1"]],
                         "a pending plain test commit is not one gap row")

    def judge_shas(self, base, remotes=""):
        """judge() on base..HEAD, with `remotes` as its remotes option when set (the guard's --remotes forms). Returns
        the short sha of each row, oldest first. The module is loaded by path (MODULE), as pending_judge does."""
        probe = ("import importlib.util, sys\n"
                 "spec = importlib.util.spec_from_file_location('check_red_run', sys.argv[1])\n"
                 "module = importlib.util.module_from_spec(spec)\n"
                 "spec.loader.exec_module(module)\n"
                 "kwargs = {'remotes': sys.argv[3]} if sys.argv[3] else {}\n"
                 "found, _last = module.judge(sys.argv[2], sys.argv[4], 'HEAD', **kwargs)\n"
                 "for row in found:\n"
                 "    print(row[0])\n")
        done = subprocess.run([sys.executable, "-c", probe, MODULE, self.tree, remotes, base],
                              capture_output=True, text=True, encoding="utf-8", errors="replace", env=GIT_ENV)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout.split()

    def test_judge_with_remotes_leaves_out_only_the_commits_that_remote_holds(self):
        """judge() with `remotes` set leaves out the commits that remote's refs hold, and no other. Two sibling gaps
        join in a merge: origin holds the first, other holds the second. A chain would not do, for a ref that holds the
        second also holds its ancestor the first. Scope first: the gaps are siblings and each ref holds its own. The
        control judges both with no option."""
        self.base()
        base = self.base_sha
        self.git("checkout", "-q", "-b", "side", base)
        second = self.commit("add gadget tests", {self.new_test_path(): TEST_TEXT})
        self.git("checkout", "-q", "main")
        first = self.commit("add widget tests", {self.new_test_path(): TEST_TEXT})
        self.merge("side")  # HEAD is a merge of the two gaps, and the merge is not judged
        self.assertEqual(self.git("merge-base", first, second), base, "fixture: the two gaps are siblings")
        self.git("update-ref", "refs/remotes/origin/topic", first)
        self.git("update-ref", "refs/remotes/other/topic", second)
        self.assertEqual(self.git("rev-parse", "refs/remotes/origin/topic"), first, "fixture: origin holds the first gap")
        self.assertEqual(self.git("rev-parse", "refs/remotes/other/topic"), second, "fixture: other holds the second gap")
        self.assertEqual(sorted(self.judge_shas(base)), sorted([first[:7], second[:7]]),
                         "control: no remotes option judges both gaps")
        self.assertEqual(self.judge_shas(base, "--remotes=origin"), [second[:7]],
                         "--remotes=origin leaves out the commit only origin holds, and judges the one other holds")
        self.assertEqual(self.judge_shas(base, "--remotes=other"), [first[:7]],
                         "--remotes=other leaves out the commit only other holds, and judges the one origin holds")
        self.assertEqual(self.judge_shas(base, "--remotes"), [], "--remotes, every remote's refs, leaves out both gaps")


class CiPendingCase(Fixture):
    """Cases for the ci-pending route (decision red-run-trailer-on-test-commits): a test commit whose Red-run line is `ci-pending`
    passes the commit-time read, and the CLI fails it until a later commit names its CI run with `Red-run: ci <run> -> N failed on
    <sha>`, N 1 or more. The gap line's phrase is held here as text, since a check without the route has no such line."""

    PENDING_FAIL = "its Red-run is pending a CI run, and no later commit names it"
    UNLISTED_FAIL = "names a file that the long-file table does not list"
    TABLE_REL = ".github/scripts/suite-seconds.json"   # the long-file table the check reads at HEAD

    def pending_commit(self, extra=(), base_files=None, words=""):
        """A test commit of one new path whose Red-run line is `ci-pending`, then `words` after the path, on a base that holds
        `base_files`. Returns (sha, path)."""
        self.base(base_files)
        rel = self.new_test_path()
        sha = self.commit("add widget tests", {rel: TEST_TEXT}, red="Red-run: ci-pending: " + rel + words, extra=extra)
        return sha, rel

    def assertObservedForCi(self, sha, rc, out):
        """The pending commit sha is left to the `checks` run: exit 0 and an OBSERVE line that names the commit and the CI step."""
        self.assertEqual(rc, 0, "a pending line that CI proves still fails the check:\n" + out)
        self.assertTrue(any("OBSERVE" in line and sha[:7] in line and PENDING_STEP in line for line in out.splitlines()),
                        "no OBSERVE line names %s and the step %r:\n%s" % (sha[:7], PENDING_STEP, out))

    def assertClean(self):
        rc, out = self.lint()
        self.assertEqual(rc, 0, out)
        self.assertNotIn("Traceback", out, out)

    def test_ci_pending_line_is_a_valid_trailer(self):
        """The commit-time read takes a ci-pending line as a trailer, so the test commit gets no `no valid Red-run trailer` gap.
        The pending read still names it, which the cases below pin."""
        self.pending_commit()
        rc, out = self.lint()
        self.assertNotIn("no valid Red-run trailer", out, "a ci-pending line is read as no trailer:\n" + out)

    def test_pending_commit_resolved_by_a_later_ci_line_is_clean(self):
        """A later ci line that cites the pending commit by a 7-character prefix, with N 1 or more, resolves it: the check is clean."""
        sha, _rel = self.pending_commit()
        self.ci_line("4321", 3, sha[:7])
        self.assertClean()

    def test_pending_commit_with_no_later_ci_line_is_flagged(self):
        """Control for the resolved case: the pending commit alone is one pending gap, named by its short sha."""
        sha, _rel = self.pending_commit()
        rc, out = self.lint()
        self.assertEqual(rc, 1, out)
        self.assertIn(self.PENDING_FAIL, out, "a pending commit with no ci line is not named as pending:\n" + out)
        self.assertIn(sha[:7], out, out)
        # A repo whose HEAD holds the CI script: the `checks` run proves the line, so no `ci` line is wanted.
        self.setUp()
        sha, rel = self.pending_commit(base_files=PENDING_PLACEHOLDER)
        self.assertTrue(self.has_file("HEAD", PENDING_REL), "scope: HEAD holds the script")
        self.assertObservedForCi(sha, *self.lint())

    def test_pending_line_with_a_stray_word_is_told_not_to_amend_a_pushed_commit(self):
        """The amend-pushed guard refuses an amend of a pushed commit, so the remedy names the added reword commit."""
        self.pending_commit(base_files=PENDING_PLACEHOLDER, words=" -v")
        rc, out = self.lint()
        self.assertEqual(rc, 1, out)
        self.assertIn("for a pushed commit add an `amend! <sha>` commit", out, out)

    def test_ci_line_for_another_commit_does_not_resolve_it(self):
        """A later ci line that cites a commit other than the pending one leaves the pending commit unresolved."""
        self.pending_commit()
        self.ci_line("4321", 3, self.base_sha[:7])
        rc, out = self.lint()
        self.assertEqual(rc, 1, out)
        self.assertIn(self.PENDING_FAIL, out, "a ci line for another commit resolves the pending one:\n" + out)

    def test_ci_line_with_zero_failures_does_not_resolve_it(self):
        """A later ci line that says the CI run failed 0 tests is no red run, so the pending commit stays unresolved."""
        sha, _rel = self.pending_commit()
        self.ci_line("4321", 0, sha[:7])
        rc, out = self.lint()
        self.assertEqual(rc, 1, out)
        self.assertIn(self.PENDING_FAIL, out, "a ci line with 0 failures resolves the pending commit:\n" + out)

    def test_pending_revert_is_not_judged(self):
        """A revert of a test commit, with a ci-pending line, is no gap: git's `This reverts commit` line leaves it out of the
        pending read. The control is test_pending_commit_with_no_later_ci_line_is_flagged."""
        self.base()
        rel = self.new_test_path()
        self.commit("Revert \"add widget tests\"", {rel: TEST_TEXT}, red="Red-run: ci-pending: " + rel,
                    extra=("This reverts commit %s." % self.base_sha,))
        self.assertClean()

    def test_reverted_pending_commit_is_not_judged(self):
        """A ci-pending test commit that a plain `git revert` undoes, with no ci line, is no gap: the pair nets to nothing, so
        `--base` exits 0. The control is test_pending_commit_with_no_later_ci_line_is_flagged. The nearest case,
        test_pending_revert_is_not_judged, puts the pending line on the revert commit itself, so it does not show this."""
        sha, _rel = self.pending_commit()
        self.git("revert", "--no-edit", sha)
        self.assertClean()

    def test_pending_commit_reverted_on_a_branch_is_not_judged_at_a_merge_where_main_changes_its_file(self):
        """A ci-pending test commit on a branch, then a plain revert of it, while main changes the same test file. HEAD is the
        merge of the two, as CI checks out. The branch's side adds nothing to that file, so the pending commit is not judged
        and `--base` exits 0. The control is test_reverted_pending_commit_is_not_judged, which has no merge and no main change."""
        rel = self.new_test_path()
        self.base({rel: TEST_TEXT})
        self.git("checkout", "-q", "-b", "pr")
        sha = self.commit("add an assert", {rel: TEST_TEXT + "    assert widget() == 2\n"}, red="Red-run: ci-pending: " + rel)
        self.git("revert", "--no-edit", sha)
        self.git("checkout", "-q", "main")
        main_sha = self.commit("add an assert from main", {rel: TEST_TEXT + "    assert widget() == 3\n"}, red=GOOD)
        self.merge("pr")  # HEAD holds main's change to the file; the branch's side is the same as the base on it
        rc, out = self.lint(["--base", main_sha])  # CI passes main's tip as --base, which is newer than the fixture base
        self.assertEqual(rc, 0, out)
        self.assertNotIn("Traceback", out, out)

    def assertPendingJudged(self, sha, rc, out):
        """The pending commit sha is still judged: the check exits 1 and names it as pending by its short sha."""
        self.assertEqual(rc, 1, "the pending commit is not judged, want exit 1:\n" + out)
        self.assertIn(self.PENDING_FAIL, out, out)
        self.assertIn(sha[:7], out, out)

    def test_revert_of_the_revert_restoring_the_tests_keeps_the_pending_commit_judged(self):
        """A ci-pending test commit, a plain revert of it, then a revert of that revert, which brings the test file back. The
        file at head is the pending commit's own, so the pending commit is still judged."""
        sha, _rel = self.pending_commit()
        self.git("revert", "--no-edit", sha)
        self.git("revert", "--no-edit", "HEAD")
        rc, out = self.lint()
        self.assertPendingJudged(sha, rc, out)

    def test_partial_revert_naming_the_original_keeps_the_pending_commit_judged(self):
        """A ci-pending test commit, then a commit that removes one of its lines and carries a revert line naming it. The file
        at head differs from the parent's, so the pending commit is still judged."""
        sha, rel = self.pending_commit()
        self.commit("Partially revert add widget tests", {rel: "def test_widget():\n"},
                    extra=("This reverts commit %s." % sha,))
        rc, out = self.lint()
        self.assertPendingJudged(sha, rc, out)

    def test_hand_written_revert_line_on_a_commit_that_removes_nothing_keeps_the_pending_commit_judged(self):
        """A ci-pending test commit, then a commit with no file change that carries a hand-written revert line naming it. The
        commit removes nothing, so the pending commit is still judged."""
        sha, _rel = self.pending_commit()
        self.commit("Note the revert", {}, extra=("This reverts commit %s." % sha,))
        rc, out = self.lint()
        self.assertPendingJudged(sha, rc, out)

    def test_pending_commit_that_only_removes_test_lines_is_judged_past_a_forged_revert_line(self):
        """A ci-pending commit that only removes a test line, with the removal still in effect at head, then a later commit
        whose revert line names it. The file at head differs from the parent's, so the pending commit is still judged."""
        rel = self.new_test_path()
        self.base({rel: TEST_TEXT})
        sha = self.commit("remove the assert", {rel: "def test_widget():\n"}, red="Red-run: ci-pending: " + rel)
        self.commit("Note the revert", {}, extra=("This reverts commit %s." % sha,))
        rc, out = self.lint()
        self.assertPendingJudged(sha, rc, out)

    def test_pending_line_beside_a_real_red_is_not_pending(self):
        """A commit with a real red run and a ci-pending line has run its tests, so nothing is pending and the check is clean."""
        self.base()
        rel = self.new_test_path()
        self.commit("add widget tests", {rel: TEST_TEXT}, red=GOOD, extra=("Red-run: ci-pending: " + rel,))
        self.assertClean()

    def test_ci_pending_for_an_unlisted_file_fails_even_with_a_ci_line(self):
        """A ci-pending line for a file that the long-file table at HEAD does not list is a FAIL of its own: the commit's file has a red
        run that this check can make, so a later ci line does not stand in for it. The control is the listed case below."""
        rel = self.new_test_path()
        self.base({self.TABLE_REL: '{"files": {"lint/test_other.py": {"s": 90}}}\n'})
        sha = self.commit("add widget tests", {rel: TEST_TEXT}, red="Red-run: ci-pending: " + rel)
        self.ci_line("4321", 3, sha[:7])
        rc, out = self.lint()
        self.assertEqual(rc, 1, out)
        self.assertIn(self.UNLISTED_FAIL, out, "a ci-pending line for an unlisted file is judged as a CI-only run:\n" + out)
        # With the CI script at HEAD any test file is proven by the `checks` run, with or without a case name after it.
        for words in ("", " WidgetCase.test_widget", " WidgetCase"):
            with self.subTest(script="at HEAD", words=words):
                self.setUp()
                files = dict(PENDING_PLACEHOLDER, **{self.TABLE_REL: '{"files": {"lint/test_other.py": {"s": 90}}}\n'})
                sha, _rel = self.pending_commit(base_files=files, words=words)
                self.assertObservedForCi(sha, *self.lint())

    def test_ci_pending_second_word_that_is_no_case_name_is_flagged(self):
        """With the CI script at HEAD, the words after the file are case names. A flag, a shell character, a comment opener or a
        lone quote is none, and the line stays a FAIL."""
        for words in (" -k", " --fast", " a;b", " $(id)", " `id`", " a|b", " Don't", ' "', " # later", " /* x */", " //x"):
            with self.subTest(words=words):
                self.setUp()
                sha, _rel = self.pending_commit(base_files=PENDING_PLACEHOLDER, words=words)
                rc, out = self.lint()
                self.assertEqual(rc, 1, "a ci-pending line with %r after its file passed:\n%s" % (words, out))
                self.assertTrue(any("FAIL" in line and sha[:7] in line for line in out.splitlines()), out)

    def test_reverted_pending_commit_with_a_new_test_commit_in_its_file_is_not_judged(self):
        """The way out when CI says `not red`: a plain revert, then a new test commit in the same file. The reverted commit is
        not judged, though the file at head differs from that commit's parent."""
        rel = self.new_test_path()
        self.base({rel: TEST_TEXT})
        sha = self.commit("add an assert", {rel: TEST_TEXT + "    assert widget() == 1\n"}, red="Red-run: ci-pending: " + rel)
        self.git("revert", "--no-edit", sha)
        self.commit("add a red assert", {rel: TEST_TEXT + "    assert widget() == 2\n"}, red=GOOD)
        self.assertClean()

    def test_ci_pending_for_a_listed_file_is_resolved_by_a_ci_line(self):
        """Control for the unlisted case: a table that lists the pending file leaves the route as it was, so a later ci line resolves it."""
        rel = self.new_test_path()
        self.base({self.TABLE_REL: '{"files": {"%s": {"s": 90}}}\n' % rel})
        sha = self.commit("add widget tests", {rel: TEST_TEXT}, red="Red-run: ci-pending: " + rel)
        self.ci_line("4321", 3, sha[:7])
        self.assertClean()


# The fixture test file of the script cases. It marks each run at MARK, an absolute path outside every checkout, so a case
# reads whether the script ran it.
MARKED_SUITE = """import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import widgets

with open(%r, "a") as handle:
    handle.write("ran\\n")


class WidgetCase(unittest.TestCase):
    def test_widget(self):
        self.assertEqual(widgets.widget(), 2)


class OtherCase(unittest.TestCase):
    def test_other(self):
        self.assertEqual(1, 1)


if __name__ == "__main__":
    unittest.main()
"""
PASSING_SUITE = """import unittest


class OtherCase(unittest.TestCase):
    def test_other(self):
        self.assertEqual(1, 1)


if __name__ == "__main__":
    unittest.main()
"""
NEW_TEST = """

def test_one_more():
    assert 1
"""
MARKED_NODE = """import test from 'node:test';
import assert from 'node:assert';
import { readFileSync } from 'node:fs';

test('value', () => assert.strictEqual(readFileSync('src/value.txt', 'utf8').trim(), '2'));
"""
# A suite with its own runner: it prints one `FAIL <case name>` line per failed case, as hooks/case_runner_test.py does. %s: the cases,
# (name, the value widget() must return); an empty name prints a bare `FAIL`, so the output holds no case name. It ends with that
# runner's summary line, so each name is its whole line.
PRINTED_SUITE = """import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import widgets

failed = [name for name, want in %s if widgets.widget() != want]
for name in failed:
    print(("FAIL " + name).strip())
print("%%d cases, %%d failed, 0 skipped" %% (%d, len(failed)))
sys.exit(1 if failed else 0)
"""
# A suite whose runner puts a detail on the `FAIL` line, in the forms of this repo's runners, and prints no summary line. The detail
# holds the copy's own path, so it differs in each run. %%s: the cases, as above.
DETAIL_SUITE = """import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import widgets

failed = [name for name, want in %s if widgets.widget() != want]
for name in failed:
    print("FAIL " + name.replace("@", os.path.abspath(__file__)))
sys.exit(1 if failed else 0)
"""
EPSILON = "lint/test_epsilon.py"
DELTA = "lint/test_delta.py"
ALPHA, BETA, CRASH, OFF_LINUX, NODE_SUITE = ("lint/test_alpha.py", "lint/test_beta.py", "lint/test_crash.py", "lint/test_win.py",
                                             "lint/test_gamma.mjs")
FIXTURE_CHECKS = """name: fixture checks
on: pull_request
jobs:
  linux:
    runs-on: ubuntu-latest
    steps:
      - run: python3 lint/test_alpha.py
      - run: python3 lint/test_beta.py
      - run: python3 lint/test_crash.py
      - run: node --test lint/test_gamma.mjs
      - run: node --test skills/plain-english-map/tests/typescript-home.test.mjs
      - run: python3 lint/test_delta.py
      - run: python3 lint/test_epsilon.py
  windows:
    runs-on: windows-latest
    steps:
      - run: python3 lint/test_win.py
"""
SCRIPT_HANG_CAP = 600  # a hang guard, far above one script run of a few one-case suites
SUITE_HANG_CAP = 20  # a hang guard inside a fixture suite that waits for another run or for the case
TERM_HANG_CAP = 30  # a hang guard for the script's end after TERM, below the 60 s the sleeping suite waits
# The head of a fixture suite that waits. `wait(ok, cap)` polls until `ok()` is true, and is False when the hang guard ended it.
WAITING_HEAD = """import os
import time


def wait(ok, cap=%d):
    end = time.monotonic() + cap
    while not ok():
        if time.monotonic() > end:
            return False
        time.sleep(0.05)
    return True


""" % SUITE_HANG_CAP
# ALPHA's test-commit run: it writes `met` once BETA's suite has started, then ends only after both of BETA's runs ended, so
# line 2 is always done before line 1. Filled with BETA's mark, `met` and the script's output file.
MEETS_BETA = WAITING_HEAD + """def beta_ended():
    with open(%(out)r, encoding="utf-8", errors="replace") as handle:
        text = handle.read()
    return all("run end: line 2 of 2, run %%d of 2" %% n in text for n in (1, 2))


if wait(lambda: os.path.exists(%(beta)r)):
    open(%(met)r, "w").close()
    wait(beta_ended)
"""
# A suite that does not end until the case writes `release`. It writes `expired` when the hang guard ended the wait instead.
WAITS_FOR_RELEASE = WAITING_HEAD + """if not wait(lambda: os.path.exists(%(release)r)):
    open(%(expired)r, "w").close()
"""
# A suite that names its process in `pid` and then sleeps far past TERM_HANG_CAP.
SLEEPS = WAITING_HEAD + """with open(%(pid)r + ".part", "w") as handle:
    handle.write(str(os.getpid()))
os.replace(%(pid)r + ".part", %(pid)r)
wait(lambda: False, 60)
"""
# The script with a TERM that lands after a worker takes a run and before that run's process starts. The worker sends the TERM
# from its `run start:` line and goes on to start the run only once the main thread has made its first stop_runs call.
TERM_AS_A_RUN_STARTS = """import importlib.util
import os
import signal
import sys
import threading

spec = importlib.util.spec_from_file_location("pending_red_runs", os.path.abspath(%(script)r))
script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(script)
emit, stop_runs, stopped = script.emit, script.stop_runs, threading.Event()


def emit_then_term(text):
    emit(text)
    if text.startswith("run start:") and not os.path.exists(%(sent)r):
        open(%(sent)r, "w").close()
        os.kill(os.getpid(), signal.SIGTERM)
        stopped.wait(%(cap)d)


def stop_then_release():
    stop_runs()
    stopped.set()


script.emit, script.stop_runs = emit_then_term, stop_then_release
script._nowindow.end_on_signals()
sys.exit(script.main(sys.argv[1:]))
"""
# A suite that writes `overlap` when another run of such a suite is live beside it. It stays live for up to 3 s to be seen.
SEEKS_A_SECOND_RUN = WAITING_HEAD + """live = %(live)r
own = os.path.join(live, str(os.getpid()))
open(own, "w").close()
if wait(lambda: len(os.listdir(live)) > 1, 3):
    open(%(overlap)r, "w").close()
    wait(lambda: False, 1)
os.remove(own)
"""
# A suite that reads the product facts. RECORDS_FACTS records them.
READS_FACTS = """import os

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "value.txt")) as handle:
    value = handle.read().strip()
"""
# Each run writes its record to a file of its own, in the folder filled in, so runs side by side cannot mix their records.
# A run whose import fails records the value alone.
RECORDS_FACTS = """import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
fact = "value=%%s" %% value
try:
    import widgets

    fact += " widget=%%d" %% widgets.widget()
finally:
    handle, _ = tempfile.mkstemp(dir=%r)
    os.write(handle, fact.encode())
    os.close(handle)


"""
# The second fact's test, which the second test commit adds to the suite.
VALUE_CASE = """class ValueCase(unittest.TestCase):
    def test_value(self):
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "value.txt")) as handle:
            self.assertEqual(handle.read().strip(), "2")


"""


def widget(value):
    return "def widget():\n    return %d\n" % value


class PendingRedRunsCase(Fixture):
    """Cases for .github/scripts/pending-red-runs.py (decision red-run-trailer-on-test-commits): the `checks` run takes each
    `Red-run: ci-pending` commit of base..HEAD, runs its file at that commit, and fails unless an assertion goes red. Exit 0:
    every run red. Exit 1: any other end. Exit 2: the range is unread."""

    def setUp(self):
        super().setUp()
        self.marks = tempfile.mkdtemp(dir=RUN_FOLDER, prefix="marks_")
        self.addCleanup(tracked_tree.rm_tree, self.marks)

    def start(self, files=None, value=1, listed=()):
        """The base commit: the tools, the script under test, the fixture's checks.yml, the product at `value` and `files`."""
        tracked_tree.copy_tracked(self.tree, "bin", ".github/scripts")
        with open(PENDING_SCRIPT, encoding="utf-8", newline="") as handle:
            script = handle.read()
        table = '{"files": {%s}}\n' % ", ".join('"%s": {"s": 90}' % rel for rel in listed)
        base = {PENDING_REL: script, ".github/workflows/checks.yml": FIXTURE_CHECKS, ".github/scripts/suite-seconds.json": table,
                PRODUCT_REL: widget(value), "src/value.txt": "%d\n" % value}
        base.update(files or {})
        for rel, text in base.items():
            path = os.path.join(self.tree, *rel.split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="") as handle:
                handle.write(text)
        self.git("add", "-A")
        self.base(base)

    def mark(self, rel):
        return os.path.join(self.marks, os.path.basename(rel) + ".ran")

    def ran(self, rel):
        return os.path.exists(self.mark(rel))

    def pend(self, rel, words="", text=None, also=None):
        """A test commit of `rel` (a marked suite unless `text` is given) with its ci-pending line. Returns the sha."""
        files = {rel: MARKED_SUITE % self.mark(rel) if text is None else text}
        files.update(also or {})
        return self.commit("add tests in " + rel, files, red="Red-run: ci-pending: " + rel + words)

    def product(self, value):
        return self.commit("change the product", {PRODUCT_REL: widget(value), "src/value.txt": "%d\n" % value})

    def script_argv(self, base=None):
        return [sys.executable, os.path.join(*PENDING_REL.split("/")), "--base", base or self.base_sha]

    def script_env(self, jobs):
        """MUTATE_JOBS is set, so the host's core count does not decide a case. PYTHONUNBUFFERED is left out: the script flushes itself."""
        env = dict(GIT_ENV, MUTATE_JOBS=str(jobs))
        env.pop("PYTHONUNBUFFERED", None)
        return env

    def prove(self, base=None, jobs=4):
        done = subprocess.run(self.script_argv(base), cwd=self.tree, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", env=self.script_env(jobs), stdin=subprocess.DEVNULL, timeout=SCRIPT_HANG_CAP)
        return done.returncode, done.stdout + done.stderr

    def named(self, name):
        return os.path.join(self.marks, name)

    def read(self, path):
        with open(path, encoding="utf-8", errors="replace") as handle:
            return handle.read()

    def start_script(self, jobs=4, argv=None):
        """The script (or `argv`), running, with both streams in one file. The case's end stops what is left of its process group."""
        with open(self.named("script.out"), "wb") as out:
            proc = subprocess.Popen(argv or self.script_argv(), cwd=self.tree, env=self.script_env(jobs), stdin=subprocess.DEVNULL,
                                    stdout=out, stderr=subprocess.STDOUT, start_new_session=True)

        def stop():
            if os.name == "posix":
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except OSError:
                    pass
            proc.kill()
            proc.wait()

        self.addCleanup(stop)
        return proc

    def wait_while_running(self, proc, ok):
        """Poll until `ok()` is true or the script has ended. Returns the last `ok()`."""
        end = time.monotonic() + SCRIPT_HANG_CAP
        while not ok() and proc.poll() is None and time.monotonic() < end:
            time.sleep(0.05)
        return ok()

    def pend_two_facts(self, first="", second=""):
        """Two ci-pending lines on one file, each followed by the product commit that makes its new test green.
        The second test commit adds a case on a second product fact. Returns the two shas."""
        os.mkdir(self.named("facts"))
        facts = READS_FACTS + RECORDS_FACTS % self.named("facts")
        suite = facts + MARKED_SUITE % self.mark(ALPHA)
        self.start()
        one = self.pend(ALPHA, first, text=suite)
        self.commit("fix the widget", {PRODUCT_REL: widget(2)})
        two = self.pend(ALPHA, second, text=suite.replace('if __name__ == "__main__":', VALUE_CASE + 'if __name__ == "__main__":'))
        self.commit("fix the value", {"src/value.txt": "2\n"})
        return one, two

    def runs_with_both_facts(self):
        """How many runs read both fixed facts: only a run at HEAD can."""
        folder = self.named("facts")
        runs = [self.read(os.path.join(folder, name)) for name in os.listdir(folder)]
        self.assertIn("value=1 widget=1", runs, "scope: no run at the first test commit: %r" % runs)
        return runs.count("value=2 widget=2")

    def assertProven(self, rel, sha, rc, out):
        self.assertEqual(rc, 0, "a test that is red at its commit is not taken as proof:\n" + out)
        self.assertTrue(any(sha[:7] in line and rel in line and "assert" in line for line in out.splitlines()),
                        "no line names %s, %s and the class assert:\n%s" % (sha[:7], rel, out))

    def assertRefused(self, sha, rc, out, word):
        self.assertEqual(rc, 1, "want exit 1:\n" + out)
        self.assertTrue(any(sha[:7] in line and word in line.lower() for line in out.splitlines()),
                        "no line names %s and says %r:\n%s" % (sha[:7], word, out))

    def line_of(self, sha, out):
        """The step's one verdict line for `sha`, without its own prefix."""
        lines = [line for line in out.splitlines() if line.startswith("pending-red-runs:") and sha[:7] in line]
        self.assertEqual(len(lines), 1, "want one line for %s:\n%s" % (sha[:7], out))
        return lines[0].removeprefix("pending-red-runs:").strip()

    def pend_on_a_file_red_at_the_parent(self):
        """ALPHA fails at the pending commit's parent; the pending commit adds one more test to it."""
        self.start({ALPHA: MARKED_SUITE % self.mark(ALPHA)})
        return self.pend(ALPHA, text=(MARKED_SUITE % self.mark(ALPHA)) + NEW_TEST)

    def assertRedBeforeTheTestCommit(self, sha, rc, out):
        self.assertEqual(rc, 1, "a file that is red before the test commit passed as proof:\n" + out)
        text = self.line_of(sha, out)
        self.assertTrue(text.startswith("FAIL:"), "the line is not a FAIL: %s" % text)
        text = text.lower()
        self.assertTrue("before" in text or "parent" in text, "the line does not say the file is red before the test commit: %s" % text)
        self.assertTrue("red-run:" in text and "->" in text, "the line gives no real red line to write: %s" % text)
        self.assertTrue("local" in text or "own computer" in text, "the line does not say to run it locally: %s" % text)
        self.assertNotIn("red-run: ci ", text, "a `Red-run: ci` line clears no file the table does not list: %s" % text)

    def test_a_file_already_red_at_the_parent_is_not_proof(self):
        """A test that fails in the copy on unchanged code is red with or without the new cases. The controls: a file that
        passes at the parent, and a named class the parent does not have yet, are still proven."""
        self.start({ALPHA: MARKED_SUITE % self.mark(ALPHA), BETA: PASSING_SUITE, CRASH: PASSING_SUITE})
        red_before = self.pend(ALPHA, text=(MARKED_SUITE % self.mark(ALPHA)) + NEW_TEST)
        passed_before = self.pend(BETA)
        new_class = self.pend(CRASH, " WidgetCase")
        rc, out = self.prove()
        self.assertRedBeforeTheTestCommit(red_before, rc, out)
        for sha, name in ((passed_before, BETA), (new_class, CRASH + " WidgetCase")):
            with self.subTest(control=name):
                self.assertEqual(self.line_of(sha, out), "%s %s: assert" % (sha[:7], name), out)

    def test_a_new_red_case_is_proof_beside_one_that_was_red_at_the_parent(self):
        """Where the runner prints case names, each case that fails now is compared with the same case at the parent: one new red
        proves the line, and the cases red at the parent too are listed. Controls: every red case red at the parent, and output
        with no case name, are refused. So is a line whose cases are red at the parent and print a detail that differs in each run."""
        unittest_old = MARKED_SUITE % self.mark(ALPHA)
        unittest_new = unittest_old.replace('if __name__ == "__main__":', "class GadgetCase(unittest.TestCase):\n    def test_widget(self):\n"
                                            "        self.assertEqual(widgets.widget(), 3)\n\n\n" 'if __name__ == "__main__":')
        old_case, new_case, green_case, unnamed = ("CI01 old case", 2), ("CI02 new case", 3), ("CI03 green case", 1), ("", 2)
        printed_suite = lambda *cases: PRINTED_SUITE % (list(cases), len(cases))
        detailed = [("CI04 slash case :: got @", 2), ("CI05 colon case: got @", 2), ("- CI06 dash case: missing in @", 2)]
        self.start({ALPHA: unittest_old, BETA: printed_suite(old_case), CRASH: printed_suite(old_case), DELTA: printed_suite(unnamed),
                    EPSILON: DETAIL_SUITE % detailed})
        same_method = self.pend(ALPHA, text=unittest_new)
        printed = self.pend(BETA, text=printed_suite(old_case, new_case))
        none_new = self.pend(CRASH, text=printed_suite(old_case, green_case))
        no_names = self.pend(DELTA, text=printed_suite(unnamed, ("", 3)))
        new_detail = self.pend(EPSILON, text=DETAIL_SUITE % [*detailed, green_case])
        rc, out = self.prove()
        for sha, rel, listed, new in ((same_method, ALPHA, ("WidgetCase", "test_widget"), "GadgetCase"), (printed, BETA, ("CI01 old case",), "CI02")):
            with self.subTest(new_red=rel):
                text = self.line_of(sha, out)
                self.assertFalse(text.startswith("FAIL:"), "a line with a new red case was refused:\n" + out)
                self.assertIn(rel + ": assert", text, out)
                for word in listed:
                    self.assertIn(word, text, "the line does not list the case that was red at the parent too: " + text)
                self.assertNotIn(new, text, "the line lists the new case as red at the parent: " + text)
        for sha, label in ((none_new, "every red case is red at the parent"), (no_names, "no case name in the output"),
                           (new_detail, "the same cases, each with a detail that differs from the parent run")):
            with self.subTest(control=label):
                text = self.line_of(sha, out)
                self.assertTrue(text.startswith("FAIL:") and "parent" in text, "want the refusal of a run red at the parent: " + text)
        self.assertEqual(rc, 1, out)

    def test_a_file_red_at_the_parent_is_reported_once_and_not_also_at_head(self):
        sha = self.pend_on_a_file_red_at_the_parent()
        self.product(3)
        rc, out = self.prove()
        self.assertRedBeforeTheTestCommit(sha, rc, out)
        self.assertNotIn("not green at head", out.lower(), "the step also judged HEAD, though the parent is red:\n" + out)

    def test_red_at_the_test_commit_and_green_at_head_is_proof(self):
        self.start()
        sha = self.pend(ALPHA)
        self.product(2)
        self.assertProven(ALPHA, sha, *self.prove())

    def test_red_at_the_test_commit_with_no_product_commit_yet_is_proof(self):
        self.start()
        sha = self.pend(ALPHA, " WidgetCase.test_widget")
        self.assertProven(ALPHA, sha, *self.prove())

    def test_red_at_the_test_commit_and_still_red_at_head_is_refused(self):
        """The control run: a test that fails because of the copy or the runner is red everywhere, so it proves nothing."""
        self.start()
        sha = self.pend(ALPHA)
        self.product(3)
        rc, out = self.prove()
        self.assertEqual(rc, 1, "a test that is still red after the product commit passed as proof:\n" + out)
        self.assertTrue(self.line_of(sha, out).startswith("FAIL:"), out)

    def test_green_at_the_test_commit_is_not_red(self):
        self.start(value=2)
        sha = self.pend(ALPHA)
        self.assertRefused(sha, *self.prove(), "not red")

    def test_a_crash_on_import_is_no_red(self):
        self.start()
        sha = self.pend(CRASH, text="import no_such_module_here\n")
        rc, out = self.prove()
        self.assertRefused(sha, rc, out, "crash")
        text = self.line_of(sha, out).lower()
        self.assertTrue("red-run:" in text and "->" in text, "the crash line gives no real red line to write: %s" % text)
        self.assertTrue("local" in text or "own computer" in text, "the crash line does not say to run it locally: %s" % text)
        self.assertNotIn("red-run: ci ", text, "a `Red-run: ci` line clears no file the table does not list: %s" % text)

    def test_a_named_class_that_is_green_is_refused_though_another_class_is_red(self):
        self.start()
        sha = self.pend(ALPHA, " OtherCase")
        self.assertRefused(sha, *self.prove(), "not red")

    def test_a_file_the_commit_adds_no_test_line_to_is_refused(self):
        self.start({BETA: MARKED_SUITE % self.mark(BETA)})
        sha = self.commit("add tests in " + ALPHA, {ALPHA: MARKED_SUITE % self.mark(ALPHA)}, red="Red-run: ci-pending: " + BETA)
        rc, out = self.prove()
        self.assertEqual(rc, 1, "a line that names a file the commit did not change passed:\n" + out)
        self.assertIn(sha[:7], out, out)

    def test_a_file_that_linux_does_not_run_says_to_run_it_locally(self):
        self.start()
        sha = self.pend(OFF_LINUX)
        self.assertRefused(sha, *self.prove(), "local")

    def test_a_file_that_needs_the_root_npm_install_says_to_run_it_locally(self):
        """The red-run copy has no node_modules, so a red there says nothing about the new cases."""
        rel = "skills/plain-english-map/tests/typescript-home.test.mjs"
        self.start()
        sha = self.pend(rel, text=MARKED_NODE)
        rc, out = self.prove()
        self.assertRefused(sha, rc, out, "local")
        self.assertRefused(sha, rc, out, "npm")

    def test_a_file_or_class_gone_at_head_is_named_with_a_next_step(self):
        """A later rename, after a product change, leaves the run at HEAD nothing to run: the line says so and what to do."""
        self.start({BETA: "# old\n"})
        moved = self.pend(BETA)
        renamed = self.pend(ALPHA, " WidgetCase")
        self.product(2)
        self.commit("rename the tests", {BETA: None, "lint/test_moved.py": MARKED_SUITE % self.mark(BETA),
                                         ALPHA: (MARKED_SUITE % self.mark(ALPHA)).replace("class WidgetCase", "class GadgetCase")},
                    red=GOOD)
        rc, out = self.prove()
        self.assertEqual(rc, 1, "want exit 1:\n" + out)
        for sha, name in ((moved, BETA), (renamed, "WidgetCase")):
            with self.subTest(gone=name):
                lines = [line for line in out.splitlines() if line.startswith("pending-red-runs:") and sha[:7] in line]
                self.assertEqual(len(lines), 1, "scope: want one line for %s:\n%s" % (sha[:7], out))
                text = lines[0].removeprefix("pending-red-runs:").lower()
                self.assertIn(name.lower(), text, lines[0])
                self.assertTrue(any(word in text for word in ("renamed", "gone", "no longer")),
                                "the line does not say %s may be gone or renamed at HEAD: %s" % (name, lines[0]))
                # A `Red-run: ci <run>` line clears no unlisted file. Two ways out work: the old name back at HEAD, or a real red line.
                self.assertTrue(re.search(r"\b(restore|put)\b", text) or ("red-run:" in text and "->" in text),
                                "the line gives no next step that works: %s" % lines[0])
                self.assertNotIn("red-run: ci ", text, "a `Red-run: ci` line clears no file the table does not list: %s" % lines[0])

    def test_a_reverted_pending_commit_is_not_run(self):
        self.start()
        gone = self.pend(BETA)
        self.git("revert", "--no-edit", gone)
        live = self.pend(ALPHA)
        rc, out = self.prove()
        self.assertTrue(self.ran(ALPHA), "scope: the live pending commit was not run:\n" + out)
        self.assertFalse(self.ran(BETA), "a reverted pending commit was run:\n" + out)
        self.assertProven(ALPHA, live, rc, out)

    def test_a_reverted_pending_commit_stays_skipped_past_a_new_test_commit_in_its_file(self):
        self.start({BETA: "# old\n"}, value=2)
        gone = self.pend(BETA)
        self.git("revert", "--no-edit", gone)
        self.commit("add a red test", {BETA: "# old\n# new\n"}, red=GOOD)
        self.product(1)
        live = self.pend(ALPHA)
        rc, out = self.prove()
        self.assertTrue(self.ran(ALPHA), "scope: the live pending commit was not run:\n" + out)
        self.assertFalse(self.ran(BETA), "a reverted pending commit was run:\n" + out)
        self.assertProven(ALPHA, live, rc, out)

    def test_a_pending_commit_taken_back_by_hand_is_not_run(self):
        """A plain commit restores the base text, with no revert line: the test change is gone, so there is nothing to prove."""
        self.start({BETA: "# old\n"})
        self.pend(BETA)
        self.commit("take the test back", {BETA: "# old\n"}, red="Red-run: none: the test goes back")
        live = self.pend(ALPHA)
        rc, out = self.prove()
        self.assertTrue(self.ran(ALPHA), "scope: the live pending commit was not run:\n" + out)
        self.assertFalse(self.ran(BETA), "a pending commit whose test change is gone was run:\n" + out)
        self.assertProven(ALPHA, live, rc, out)

    def test_a_listed_file_that_a_ci_line_resolves_is_not_run(self):
        """The two-commit route stays for a file Linux cannot run: a resolved line is not run again."""
        self.start(listed=(BETA, OFF_LINUX))
        for rel in (BETA, OFF_LINUX):
            self.ci_line("4321", 3, self.pend(rel)[:7])
        live = self.pend(ALPHA)
        rc, out = self.prove()
        self.assertTrue(self.ran(ALPHA), "scope: the live pending commit was not run:\n" + out)
        self.assertFalse(self.ran(BETA) or self.ran(OFF_LINUX), "a resolved listed file was run:\n" + out)
        self.assertProven(ALPHA, live, rc, out)

    def test_an_unlisted_file_with_a_hand_written_ci_line_is_still_run(self):
        self.start(value=2)
        sha = self.pend(ALPHA)
        self.ci_line("4321", 3, sha[:7])
        rc, out = self.prove()
        self.assertTrue(self.ran(ALPHA), "a typed ci line cleared an unlisted file:\n" + out)
        self.assertRefused(sha, rc, out, "not red")

    def test_each_pending_commit_is_reported_though_the_first_is_bad(self):
        self.start()
        bad = self.pend(ALPHA, " OtherCase")
        good = self.pend(BETA)
        rc, out = self.prove()
        self.assertEqual(rc, 1, out)
        self.assertTrue(self.line_of(bad, out).startswith("FAIL:"), "the bad pending commit is not refused:\n" + out)
        self.assertEqual(self.line_of(good, out), "%s %s: assert" % (good[:7], BETA), out)

    def test_two_lines_with_one_command_share_the_run_at_head(self):
        one, two = self.pend_two_facts()
        head = self.git("rev-parse", "HEAD")
        rc, out = self.prove()
        self.assertEqual(rc, 0, out)
        for sha in (one, two):
            self.assertEqual(self.line_of(sha, out), "%s %s: assert" % (sha[:7], ALPHA), out)
        self.assertEqual(self.runs_with_both_facts(), 1, "two lines with one command did not share one run at HEAD:\n" + out)
        shared = "run start: line 1 of 2, run 3 of 3, HEAD; line 2 of 2, run 3 of 3, HEAD: %s %s" % (head[:7], ALPHA)
        self.assertEqual(out.splitlines().count(shared), 1, "the shared run does not name both lines:\n" + out)

    def test_control_lines_with_different_case_words_each_run_head(self):
        one, two = self.pend_two_facts(" WidgetCase", " ValueCase")
        rc, out = self.prove()
        self.assertEqual(rc, 0, out)
        for sha, name in ((one, "WidgetCase"), (two, "ValueCase")):
            self.assertEqual(self.line_of(sha, out), "%s %s %s: assert" % (sha[:7], ALPHA, name), out)
        self.assertEqual(self.runs_with_both_facts(), 2, "two commands did not each get a run at HEAD:\n" + out)

    def test_lines_run_side_by_side_and_print_in_line_order(self):
        self.start()
        met = self.named("met")
        waits = MEETS_BETA % {"beta": self.mark(BETA), "met": met, "out": self.named("script.out")}
        first = self.pend(ALPHA, text=waits + MARKED_SUITE % self.mark(ALPHA))
        second = self.pend(BETA)
        proc = self.start_script()
        rc = proc.wait(timeout=SCRIPT_HANG_CAP)
        out = self.read(self.named("script.out"))
        self.assertTrue(os.path.exists(met), "line 2 did not start while line 1 was still running:\n" + out)
        self.assertEqual(rc, 0, out)
        lines = out.splitlines()
        verdicts = ["pending-red-runs: %s %s: assert" % (sha[:7], rel) for sha, rel in ((first, ALPHA), (second, BETA))]
        self.assertEqual([line for line in lines if line.startswith("pending-red-runs:")], verdicts,
                         "the verdicts are not in line order, though line 2 ended first:\n" + out)

    def test_control_one_job_runs_one_suite_at_a_time(self):
        self.start()
        live, overlap = self.named("live"), self.named("overlap")
        os.mkdir(live)
        seeks = SEEKS_A_SECOND_RUN % {"live": live, "overlap": overlap}
        for rel in (ALPHA, BETA):
            self.pend(rel, text=seeks + MARKED_SUITE % self.mark(rel))
        rc, out = self.prove(jobs=1)
        self.assertTrue(self.ran(ALPHA) and self.ran(BETA), "scope: both suites did not run:\n" + out)
        self.assertEqual(rc, 0, out)
        self.assertFalse(os.path.exists(overlap), "two runs were live at once with MUTATE_JOBS=1:\n" + out)

    def test_a_run_is_named_while_it_goes_on(self):
        self.start()
        release, expired = self.named("release"), self.named("expired")
        waits = WAITS_FOR_RELEASE % {"release": release, "expired": expired}
        sha = self.pend(ALPHA, text=waits + MARKED_SUITE % self.mark(ALPHA))
        proc = self.start_script()
        start = "run start: line 1 of 1, run 1 of 2, the test commit: %s %s" % (sha[:7], ALPHA)
        self.wait_while_running(proc, lambda: start in self.read(self.named("script.out")).splitlines())
        open(release, "w").close()
        rc = proc.wait(timeout=SCRIPT_HANG_CAP)
        out = self.read(self.named("script.out"))
        self.assertIn(start, out.splitlines(), "no line names the running run:\n" + out)
        self.assertFalse(os.path.exists(expired), "the line naming the run came only after the suite gave up waiting:\n" + out)
        self.assertRegex(out, r"(?m)^run end: line 1 of 1, run 1 of 2, the test commit: \d+ s$")
        self.assertEqual(rc, 0, out)

    def test_control_a_refused_line_prints_its_output_before_its_verdict(self):
        self.start()
        bad = self.pend(ALPHA, " OtherCase", text='print("alpha-suite-output", flush=True)\n' + MARKED_SUITE % self.mark(ALPHA))
        good = self.pend(BETA)
        rc, out = self.prove()
        self.assertEqual(rc, 1, out)
        verdict = "pending-red-runs: FAIL: %s %s OtherCase: not red: the run passed" % (bad[:7], ALPHA)
        lines = out.splitlines()
        self.assertIn(verdict, lines, out)
        self.assertIn("alpha-suite-output", lines[:lines.index(verdict)], "line 1's test output is not before its verdict:\n" + out)
        self.assertEqual(self.line_of(good, out), "%s %s: assert" % (good[:7], BETA), out)

    @unittest.skipUnless(os.name == "posix", "TERM is POSIX only")
    def test_term_stops_the_running_suite_and_starts_no_queued_run(self):
        """One job, so BETA's runs are queued behind ALPHA's sleeping one. A TERM ends the script as UNKNOWN, exit 2."""
        self.start()
        pid_file = self.named("pid")
        self.pend(ALPHA, text=SLEEPS % {"pid": pid_file} + MARKED_SUITE % self.mark(ALPHA))
        self.pend(BETA)
        proc = self.start_script(jobs=1)
        self.assertTrue(self.wait_while_running(proc, lambda: os.path.exists(pid_file)),
                        "scope: the sleeping suite never started:\n" + self.read(self.named("script.out")))
        self.assertFalse(self.ran(BETA), "scope: BETA ran before the TERM, so no run was queued")
        suite = int(self.read(pid_file))
        proc.send_signal(signal.SIGTERM)
        try:
            rc = proc.wait(timeout=TERM_HANG_CAP)
        except subprocess.TimeoutExpired:
            self.fail("the script did not end after TERM:\n" + self.read(self.named("script.out")))
        out = self.read(self.named("script.out"))
        end = time.monotonic() + TERM_HANG_CAP
        while _nowindow.pid_running(suite) and time.monotonic() < end:
            time.sleep(0.05)
        self.assertFalse(_nowindow.pid_running(suite), "the suite still runs after the script ended:\n" + out)
        self.assertFalse(self.ran(BETA), "a queued run started after the TERM:\n" + out)
        self.assertEqual(rc, 2, "a TERM did not end the script as UNKNOWN, exit 2:\n" + out)

    @unittest.skipUnless(os.name == "posix", "TERM is POSIX only")
    def test_term_as_a_run_starts_still_stops_that_run(self):
        """A TERM that stop_runs cannot see yet: the run's process starts after it. The sleeping suite must not run out."""
        self.start()
        self.pend(ALPHA, text=SLEEPS % {"pid": self.named("pid")} + MARKED_SUITE % self.mark(ALPHA))
        sent, driver = self.named("sent"), self.named("driver.py")
        with open(driver, "w", encoding="utf-8") as handle:
            handle.write(TERM_AS_A_RUN_STARTS % {"script": os.path.join(*PENDING_REL.split("/")), "sent": sent, "cap": SUITE_HANG_CAP})
        proc = self.start_script(jobs=1, argv=[sys.executable, driver, *self.script_argv()[2:]])
        try:
            rc = proc.wait(timeout=TERM_HANG_CAP)
        except subprocess.TimeoutExpired:
            self.assertTrue(os.path.exists(sent), "scope: no TERM was sent:\n" + self.read(self.named("script.out")))
            self.fail("a run that started just after the TERM was not stopped, so the script waits for its whole suite:\n"
                      + self.read(self.named("script.out")))
        out = self.read(self.named("script.out"))
        self.assertTrue(os.path.exists(sent), "scope: no TERM was sent:\n" + out)
        self.assertEqual(rc, 2, "a TERM did not end the script as UNKNOWN, exit 2:\n" + out)

    def test_control_no_pending_commit_starts_no_test(self):
        self.start()
        self.commit("add tests", {ALPHA: MARKED_SUITE % self.mark(ALPHA)}, red=GOOD)
        rc, out = self.prove()
        self.assertEqual(rc, 0, out)
        self.assertFalse(self.ran(ALPHA), "a commit with no pending line was run:\n" + out)

    def test_an_unreadable_range_exits_2(self):
        self.start()
        self.pend(ALPHA)
        rc, out = self.prove(base="0" * 40)
        self.assertEqual(rc, 2, "an unread range is not reported as unknown:\n" + out)

    def test_a_node_test_file_red_on_an_assertion_is_proof(self):
        self.assertTrue(shutil.which("node"), "node is not on PATH")
        self.start()
        sha = self.pend(NODE_SUITE, text=MARKED_NODE)
        self.product(2)
        self.assertProven(NODE_SUITE, sha, *self.prove())


class CaseFixCase(Fixture):
    """Cases for the Case-fix line: a later commit of the range corrects an earlier commit's wrong `Case: extended` cite.
    The line is `Case-fix: <sha> extended <path>::<case>`. <sha> names the earlier commit, 7 or more hex digits, and the
    case must be in that commit's parent tree. A valid correction clears that commit's FAIL and no other. A correction that
    names a case the parent lacks, a commit outside the range, no commit at all, or a commit whose cite is right, stays a
    FAIL that names the correction's own commit. The control for each is test_extended_case_that_is_missing_is_flagged,
    where the same wrong cite with no correction is a FAIL."""

    PARENT = "lint/test_widgets_base.py"   # the parent tree's test file: it holds test_widget and no other case
    WRONG = PARENT + "::test_gone"         # a cite of a case the parent lacks

    def wrong_commit(self):
        """A parent tree that holds test_widget, then a test commit that cites WRONG, which the parent lacks. Returns its sha."""
        self.base({self.PARENT: TEST_TEXT})
        self.assertNotIn("def test_gone", self.git("show", self.base_sha + ":" + self.PARENT), "scope: the parent lacks the cited case")
        return self.commit("add widget tests", {self.new_test_path(): TEST_TEXT}, red=GOOD, case="Case: extended " + self.WRONG)

    def correction(self, named, cite):
        """A later commit with no files, whose Case-fix line names the commit `named` and `cite`. Returns its own sha."""
        return self.commit("correct the case line", {}, extra=("Case-fix: %s extended %s" % (named[:7], cite),))

    def run_check(self):
        rc, out = self.lint()
        self.assertNotIn("Traceback", out, out)
        return rc, out

    @staticmethod
    def names(out, sha):
        """True when a FAIL line of the check's output names the commit `sha` by its short sha."""
        return any("FAIL" in line and sha[:7] in line for line in out.splitlines())

    def test_case_fix_on_a_later_commit_clears_its_wrong_cite(self):
        wrong = self.wrong_commit()
        self.correction(wrong, self.PARENT + "::test_widget")
        rc, out = self.run_check()
        self.assertFalse(self.names(out, wrong), "a later Case-fix line that names a case the parent holds left the wrong cite a FAIL:\n" + out)
        self.assertEqual(rc, 0, "a valid correction left the check at exit 1:\n" + out)

    def test_case_fix_naming_a_case_the_parent_lacks_is_flagged(self):
        wrong = self.wrong_commit()
        fix = self.correction(wrong, self.WRONG)
        rc, out = self.run_check()
        self.assertTrue(self.names(out, fix), "no FAIL line names the correction %s, which names a case the parent lacks:\n%s" % (fix[:7], out))
        self.assertEqual(rc, 1, "a correction that names a case the parent lacks passed:\n" + out)

    def test_case_fix_naming_the_base_commit_is_flagged(self):
        """The base commit is no commit of the range: a correction that names it is a FAIL of its own."""
        self.wrong_commit()
        fix = self.correction(self.base_sha, self.PARENT + "::test_widget")
        rc, out = self.run_check()
        self.assertTrue(self.names(out, fix), "no FAIL line names the correction %s, which names the base commit:\n%s" % (fix[:7], out))
        self.assertEqual(rc, 1, "a correction that names a commit outside the range passed:\n" + out)

    def test_case_fix_naming_no_commit_is_flagged(self):
        """A sha no commit holds is a FAIL of the correction's own commit, not a read that cannot run (exit 2)."""
        self.wrong_commit()
        fix = self.correction("0123456789abcdef0123456789abcdef01234567", self.PARENT + "::test_widget")
        rc, out = self.run_check()
        self.assertTrue(self.names(out, fix), "no FAIL line names the correction %s, which names no commit:\n%s" % (fix[:7], out))
        self.assertEqual(rc, 1, "a correction that names no commit passed or stopped as unknown:\n" + out)

    def test_case_fix_that_corrects_nothing_is_flagged(self):
        """The commit a correction names cites a case its parent holds, so there is no wrong cite for it to correct."""
        self.base({self.PARENT: TEST_TEXT})
        right = self.commit("add widget tests", {self.new_test_path(): TEST_TEXT}, red=GOOD,
                            case="Case: extended " + self.PARENT + "::test_widget")
        fix = self.correction(right, self.PARENT + "::test_widget")
        rc, out = self.run_check()
        self.assertTrue(self.names(out, fix), "no FAIL line names the correction %s, which corrects a cite that was right:\n%s" % (fix[:7], out))
        self.assertEqual(rc, 1, "a correction of a right cite passed:\n" + out)

    def test_case_fix_clears_only_the_commit_it_names(self):
        """Two wrong commits. A correction of the first clears the first's FAIL and leaves the second's FAIL. The control
        for the second is the same cite with no correction, which is a FAIL."""
        self.base({self.PARENT: TEST_TEXT})
        first = self.commit("add widget tests", {self.new_test_path(): TEST_TEXT}, red=GOOD, case="Case: extended " + self.WRONG)
        second = self.commit("add gadget tests", {self.new_test_path(): TEST_TEXT}, red=GOOD,
                             case="Case: extended " + self.PARENT + "::test_gone_too")
        self.correction(first, self.PARENT + "::test_widget")
        rc, out = self.run_check()
        self.assertFalse(self.names(out, first), "the correction of the first commit left the first commit's FAIL:\n" + out)
        self.assertTrue(self.names(out, second), "the correction of the first commit cleared the second commit's FAIL:\n" + out)
        self.assertEqual(rc, 1, "the second commit's FAIL must keep exit 1:\n" + out)

    def test_case_fix_clears_one_wrong_cite_of_its_commit_not_every_one(self):
        """One commit with two wrong cites and a correction of one of them. The commit's FAILs stay: one correction
        does not clear both wrong cites."""
        self.base({self.PARENT: TEST_TEXT})
        wrong = self.commit("add widget and gadget tests", {self.new_test_path(): TEST_TEXT}, red=GOOD,
                            case="Case: extended " + self.WRONG, extra=("Case: extended " + self.PARENT + "::test_gone_too",))
        self.correction(wrong, self.PARENT + "::test_widget")
        rc, out = self.run_check()
        self.assertTrue(self.names(out, wrong), "one correction cleared every wrong cite of the commit, not one:\n" + out)
        self.assertEqual(rc, 1, "a commit with two wrong cites and one correction passed:\n" + out)

    def test_case_fix_naming_a_case_in_another_file_clears_nothing(self):
        """A wrong cite in one test file, and a correction that names a case the parent holds in another file. The
        correction is not the cite's file, so the cite stays a FAIL on its commit."""
        other = "lib/test_widgets_other.py"
        self.base({self.PARENT: TEST_TEXT, other: TEST_TEXT})
        wrong = self.commit("add widget tests", {self.new_test_path(): TEST_TEXT}, red=GOOD, case="Case: extended " + self.WRONG)
        self.correction(wrong, other + "::test_widget")
        rc, out = self.run_check()
        self.assertTrue(self.names(out, wrong), "a correction that names a case in another file cleared the wrong cite in %s:\n%s" % (self.PARENT, out))
        self.assertEqual(rc, 1, "a correction in another file passed over the wrong cite:\n" + out)


class VerifiedCase(Fixture):
    """Cases for the Verified line: each commit says how it was verified. In observe mode a gap prints and the exit
    code stays 0. A case that expects a listing also lists an untrailered control commit, so a red shows the listing
    missing, never a crash. A control is green on the old code too and says so in its docstring."""

    def names_verified(self, out, sha):
        """True when an output line says Verified and names the commit by its short sha."""
        return any("Verified" in line and sha[:7] in line for line in out.splitlines())

    def assertListed(self, out, sha, subject):
        """Scope before subject: a line says Verified and names the commit by short sha. Then that line names the subject."""
        lines = [line for line in out.splitlines() if "Verified" in line and sha[:7] in line]
        self.assertTrue(lines, "no Verified line names %s:\n%s" % (sha[:7], out))
        self.assertIn(subject, lines[0], "the Verified line for %s does not name its subject:\n%s" % (sha[:7], out))

    def assertNotListed(self, out, sha, why):
        self.assertFalse(self.names_verified(out, sha), "%s:\n%s" % (why, out))

    def test_commit_without_a_verified_line_is_listed_and_exit_stays_zero(self):
        self.base()
        sha = self.commit("change widget product", {PRODUCT_REL: PRODUCT_TEXT}, verified=None)
        rc, out = self.lint()
        self.assertEqual(rc, 0, "observe mode: a Verified gap must leave the exit code at 0:\n" + out)
        self.assertListed(out, sha, "change widget product")

    def test_test_commit_with_a_red_run_and_no_verified_line_keeps_exit_zero(self):
        self.base()
        rel = self.new_test_path()
        sha = self.commit("add widget tests", {rel: TEST_TEXT}, red=GOOD, verified=None)
        rc, out = self.lint()
        self.assertEqual(rc, 0, "a Verified gap must not set the exit code when the Red-run line is valid:\n" + out)
        self.assertListed(out, sha, "add widget tests")

    def test_verified_command_and_verdict_passes(self):
        self.base()
        passing = self.commit("change widget product", {PRODUCT_REL: PRODUCT_TEXT},
                              verified="Verified: python3 lint/test_widgets.py -> PASS")
        control = self.commit("change gadget product", {GADGET_PATH: GADGET_TEXT}, verified=None)
        rc, out = self.lint()
        self.assertEqual(rc, 0, out)
        self.assertListed(out, control, "change gadget product")  # control: the range does produce a listing
        self.assertNotListed(out, passing, "a commit with a Verified command and verdict is listed as a gap")

    def test_verified_none_with_a_reason_passes(self):
        self.base()
        passing = self.commit("change widget product", {PRODUCT_REL: PRODUCT_TEXT},
                              verified="Verified: none: re-points widget fixtures")
        control = self.commit("change gadget product", {GADGET_PATH: GADGET_TEXT}, verified=None)
        rc, out = self.lint()
        self.assertEqual(rc, 0, out)
        self.assertListed(out, control, "change gadget product")  # control: the range does produce a listing
        self.assertNotListed(out, passing, "a commit with Verified none and a reason is listed as a gap")

    def test_bare_verified_none_is_listed(self):
        self.base()
        made = []
        for n, verified in enumerate(("Verified: none", "Verified: none:", "Verified: none:   ")):
            subject = "change gadget %d" % n
            sha = self.commit(subject, {"src/gadget_%d.py" % n: "def gadget_%d():\n    return %d\n" % (n, n)}, verified=verified)
            made.append((sha, subject, verified))
        rc, out = self.lint()
        self.assertEqual(rc, 0, out)
        for sha, subject, verified in made:
            with self.subTest(verified=verified):
                self.assertListed(out, sha, subject)

    def test_merge_commit_is_not_judged(self):
        self.base()
        self.git("checkout", "-q", "-b", "side")
        side = self.commit("change gadget product", {GADGET_PATH: GADGET_TEXT}, verified=None)
        self.git("checkout", "-q", "main")
        self.commit("change widget product", {PRODUCT_REL: PRODUCT_TEXT})
        merged = self.merge("side")
        rc, out = self.lint()
        self.assertEqual(rc, 0, out)
        self.assertListed(out, side, "change gadget product")  # control: the side commit is judged
        self.assertNotListed(out, merged, "a merge commit is listed as a Verified gap")

    def test_revert_commit_is_not_judged(self):
        self.base()
        self.commit("change gadget product", {GADGET_PATH: GADGET_TEXT}, verified=None)
        self.git("revert", "--no-edit", "HEAD")
        reverted = self.git("rev-parse", "HEAD")
        self.assertIn("This reverts commit ", self.git("log", "-1", "--format=%B"))  # scope: the case is a revert
        control = self.commit("change widget product", {PRODUCT_REL: PRODUCT_TEXT}, verified=None)
        rc, out = self.lint()
        self.assertEqual(rc, 0, out)
        self.assertListed(out, control, "change widget product")  # control: a plain commit in the range is judged
        self.assertNotListed(out, reverted, "a revert commit is listed as a Verified gap")

    def test_verified_check_starts_at_the_commit_after_the_landing(self):
        """The landing commit's parent holds a check file with no Verified rollout. The file alone does not start the check."""
        self.base(check_text=PRE_ROLLOUT_CHECK)
        landing = self.commit("land the Verified check", {CHECK_REL: read_module()}, verified=None)
        self.assertTrue(self.has_file(self.base_sha, CHECK_REL))  # the landing commit's parent holds a check file
        later = self.commit("change widget product", {PRODUCT_REL: PRODUCT_TEXT}, verified=None)
        self.assertTrue(self.has_file(landing, CHECK_REL))  # the next commit's parent holds the check too
        rc, out = self.lint()
        self.assertEqual(rc, 0, out)
        self.assertListed(out, later, "change widget product")
        self.assertNotListed(out, landing, "the landing commit's parent has no Verified rollout, yet the landing commit is listed")

    def test_every_untrailered_commit_in_a_long_range_is_listed(self):
        """Full-size state: 25 commits with no Verified line, each one a gap."""
        self.base()
        shas = [self.commit("change part %d" % i, {"src/part_%d.py" % i: "def part():\n    return %d\n" % i}, verified=None)
                for i in range(25)]
        rc, out = self.lint()
        self.assertEqual(rc, 0, out)
        missing = [sha[:7] for sha in shas if not self.names_verified(out, sha)]
        self.assertEqual(missing, [], "Verified gaps not listed, of %d commits:\n%s" % (len(shas), out))

    def test_empty_range_lists_nothing(self):
        """Empty state, a control green on the old code too: a range with no commits prints no sha."""
        self.base()
        rc, out = self.lint()
        self.assertEqual(rc, 0, out)
        self.assertEqual([line for line in out.splitlines() if re.search(r"\b[0-9a-f]{7,40}\b", line)], [], out)

    def test_repo_without_the_check_judges_no_verified_line(self):
        """A control, green on the old code too: a repo whose HEAD lacks the check file gets no Verified line, so child repos stay off."""
        self.base(check=False)
        sha = self.commit("change widget product", {PRODUCT_REL: PRODUCT_TEXT}, verified=None)
        rc, out = self.lint(script=MODULE, cwd=self.tree)
        self.assertEqual(rc, 0, out)
        self.assertNotListed(out, sha, "a repo whose HEAD lacks the check lists a Verified gap")

    def gap_rows(self, base):
        """The rows `gaps` returns for the fixture repo, the call the push guard makes (hooks/guard_merge.py)."""
        probe = ("import importlib.util, sys\n"
                 "spec = importlib.util.spec_from_file_location('check_red_run', sys.argv[1])\n"
                 "module = importlib.util.module_from_spec(spec)\n"
                 "spec.loader.exec_module(module)\n"
                 "for line in module.gaps(sys.argv[2], sys.argv[3]):\n"
                 "    print(line)\n")
        done = subprocess.run([sys.executable, "-c", probe, MODULE, self.tree, base],
                              capture_output=True, text=True, encoding="utf-8", errors="replace", env=GIT_ENV)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout.splitlines()

    def test_push_guard_gaps_name_no_verified_line(self):
        """A control, green on the old code too: `gaps`, which the push guard calls in every repo, lists no Verified gap.
        Only main() reports a Verified gap, in observe mode."""
        self.base()
        self.commit("change widget product", {PRODUCT_REL: PRODUCT_TEXT}, verified=None)
        self.assertEqual(self.gap_rows(self.base_sha), [], "gaps() lists a Verified gap, which the push guard would read")

    def test_unread_verified_read_exits_zero_with_one_observe_line(self):
        """A Verified read git cannot finish prints one OBSERVE line and exits 0, not the Unknown exit 2."""
        self.base()
        self.commit("change widget product", {PRODUCT_REL: PRODUCT_TEXT}, verified=None)  # the Verified read judges this commit
        rc, out, starts = self.run_probe("grep", "fail")
        self.assertGreaterEqual(starts, 1, "the simulated failure never reached the Verified read:\n" + out)  # scope before subject
        self.assertEqual(rc, 0, "observe mode: an unread Verified line must leave the exit code at 0:\n" + out)
        observe = [line for line in out.splitlines() if "OBSERVE" in line]
        self.assertEqual(len(observe), 1, "one OBSERVE line for the unread Verified read:\n" + out)
        self.assertIn("the Verified line read could not run", observe[0], out)

    def test_unread_verified_read_keeps_the_red_run_exit_one(self):
        """A Red-run gap keeps exit 1 when the Verified read cannot finish, and the OBSERVE line joins the FAIL line.
        The Verified read's Unknown does not raise that exit to 2."""
        self.base()
        self.commit("add widget tests", {self.new_test_path(): TEST_TEXT}, verified=None)  # no Red-run line: a Red-run gap
        rc, out, starts = self.run_probe("grep", "fail")
        self.assertGreaterEqual(starts, 1, "the simulated failure never reached the Verified read:\n" + out)  # scope before subject
        self.assertTrue(any("check_red_run: FAIL" in line for line in out.splitlines()), "the Red-run gap is not named:\n" + out)
        self.assertEqual(rc, 1, "a Red-run gap keeps the exit at 1 when the Verified read cannot run:\n" + out)
        observe = [line for line in out.splitlines() if "OBSERVE" in line]
        self.assertEqual(len(observe), 1, "one OBSERVE line for the unread Verified read:\n" + out)

    def test_unread_case_read_keeps_an_earlier_fail_and_exits_one(self):
        """A Case read git cannot finish fails nothing, as the Verified read does, so the FAIL of an earlier commit
        must still print and keep exit 1. The control is the same range with every read finishing. A commit the Case read
        judges, under a marker read git cannot finish, adds one OBSERVE line that names the Case read, beside the Verified
        one. Its control, with no such commit, is test_unread_verified_read_exits_zero_with_one_observe_line."""
        base = "lint/test_widgets_base.py"
        self.base({base: TEST_TEXT})
        earlier = self.commit("add widget tests", {self.new_test_path(): TEST_TEXT},
                              red="Red-run: none: skipped the red run", case="Case: new: none covers widget resolution")
        self.commit("add gadget tests", {self.new_test_path(): TEST_TEXT}, red=GOOD,
                    case="Case: extended %s::test_widget" % base)

        def earlier_fail(out):
            return any("FAIL" in line and earlier[:7] in line for line in out.splitlines())

        rc, out, _starts = self.run_probe("show", "count")
        self.assertTrue(earlier_fail(out), "control: the earlier commit's FAIL is not printed:\n" + out)
        self.assertEqual(rc, 1, "control: a FAIL line must set exit 1:\n" + out)
        rc, out, starts = self.run_probe("show", "fail")
        self.assertGreaterEqual(starts, 1, "the simulated failure never reached the Case read:\n" + out)  # scope before subject
        self.assertTrue(earlier_fail(out), "the earlier FAIL is dropped when a later Case read cannot finish:\n" + out)
        self.assertEqual(rc, 1, "an earlier FAIL must keep exit 1 when a later Case read cannot finish:\n" + out)
        for cite_dir in ("lint/", "tests/guard/"):
            with self.subTest(case="a Case trailer that names the directory " + cite_dir):
                self.base({"lint/test_widgets_base.py": TEST_TEXT, "tests/guard/test_s0.py": 'add("section_case_0", None)\n'})
                self.assertTrue(self.git("ls-tree", "--name-only", self.base_sha, "--", cite_dir).strip(),
                                "scope: the parent tree holds the directory " + cite_dir)
                earlier = self.commit("add widget tests", {self.new_test_path(): TEST_TEXT},
                                      red="Red-run: none: skipped the red run", case="Case: new: none covers widget resolution")
                dir_sha = self.commit("add gadget tests", {self.new_test_path(): TEST_TEXT}, red=GOOD,
                                      case="Case: extended %s::x" % cite_dir)
                rc, out = self.lint()
                self.assertNotIn("Traceback", out, "a Case trailer that names a directory raised a traceback:\n" + out)
                self.assertTrue(any("FAIL" in line and earlier[:7] in line for line in out.splitlines()),
                                "the earlier FAIL is dropped when a Case trailer names a directory:\n" + out)
                self.assertTrue(any(("FAIL" in line or "OBSERVE" in line) and dir_sha[:7] in line for line in out.splitlines()),
                                "no FAIL or OBSERVE line names %s with the directory cite:\n%s" % (dir_sha[:7], out))
                self.assertEqual(rc, 1, "an earlier FAIL must keep exit 1 when a Case trailer names a directory:\n" + out)
        # A commit the Case read judges (a parent that holds the marker, Red-run none, no Case line, a test path) under a
        # marker read git cannot finish. The Verified read's OBSERVE stays; the Case read adds one that names it, and no FAIL.
        self.base()
        self.commit("add widget tests", {self.new_test_path(): TEST_TEXT}, red="Red-run: none: skipped the red run")
        rc, out, starts = self.run_probe("grep", "fail")
        self.assertGreaterEqual(starts, 1, "the simulated failure never reached the marker read:\n" + out)  # scope before subject
        self.assertEqual(rc, 0, "observe mode: an unread marker must leave the exit code at 0:\n" + out)
        self.assertFalse(any("FAIL" in line for line in out.splitlines()), "a failed marker read printed a FAIL:\n" + out)
        verified = [line for line in out.splitlines() if "OBSERVE" in line and "the Verified line read could not run" in line]
        self.assertEqual(len(verified), 1, "one OBSERVE line for the unread Verified read:\n" + out)
        case = [line for line in out.splitlines() if "OBSERVE" in line and "the Case trailer read could not run" in line]
        self.assertEqual(len(case), 1, "a failed Case read prints no OBSERVE line that names it:\n" + out)

    def case_read_starts(self, base_files, cited):
        """Git starts that one Case cite costs, as (control, cited). The control judges one commit that carries
        `Case: new`; the cited run judges one commit that cites `cited`. Each commit sits on a branch of its own off the
        base, so each run judges one commit and the two runs differ only in the cite's reads."""
        self.base(base_files)
        base = self.base_sha
        self.git("checkout", "-q", "-b", "control")
        self.commit("change widget", {self.new_test_path(): TEST_TEXT}, red=GOOD,
                    case="Case: new: none covers widget resolution")
        self.git("checkout", "-q", "-b", "cited", base)
        self.commit("change widget", {self.new_test_path(): TEST_TEXT}, red=GOOD, case="Case: extended " + cited)
        counts = []
        for branch in ("control", "cited"):
            self.git("checkout", "-q", branch)
            rc, out, starts = self.run_probe("any", "count", ["--base", base])
            self.assertEqual(rc, 0, "the cited run must pass, so the reads are the pass path:\n" + out)
            counts.append(starts)
        return counts

    def test_hooks_guard_cite_starts_at_most_two_git_reads(self):
        """The cost of one hooks/test_guard.py cite is at most two git starts: one batch read and one show. With a read
        pair per section file, the five section files here start 2 + 1 + 2 * 5 = 13."""
        files = {"hooks/test_guard.py": GUARD_TEXT}
        for n in range(5):
            files["tests/guard/test_s%d.py" % n] = 'add("section_case_%d", None)\n' % n
        control, cited = self.case_read_starts(files, "hooks/test_guard.py::section_case_0")
        self.assertGreaterEqual(cited - control, 1, "scope: the cite starts no git read")
        self.assertLessEqual(cited - control, 2,
                             "one hooks/test_guard.py cite starts %d git processes; its cost is at most 2" % (cited - control))

    def test_plain_py_cite_starts_at_most_two_git_reads(self):
        """The cost of one plain .py cite is at most two git starts: one show per cite. The ls-tree is per commit, so the
        control run pays it too."""
        control, cited = self.case_read_starts({"lint/test_widgets_base.py": TEST_TEXT},
                                               "lint/test_widgets_base.py::test_widget")
        self.assertGreaterEqual(cited - control, 1, "scope: the cite starts no git read")
        self.assertLessEqual(cited - control, 2,
                             "one plain .py cite starts %d git processes; its cost is at most 2" % (cited - control))

    def test_unread_red_run_read_still_exits_two(self):
        """Control for the observe cases: a Red-run read git cannot finish still exits 2, as UNKNOWN."""
        self.base()
        self.commit("change widget product", {PRODUCT_REL: PRODUCT_TEXT}, verified=None)
        rc, out, starts = self.run_probe("log", "fail")
        self.assertGreaterEqual(starts, 1, "the simulated failure never reached the Red-run read:\n" + out)  # scope before subject
        self.assertEqual(rc, 2, "a Red-run read git cannot finish must exit 2:\n" + out)
        self.assertIn("check_red_run: UNKNOWN", out, out)

    def test_empty_range_starts_no_git_grep(self):
        """Empty state, a control. The Cost of decision verified-trailer (Verified line): an empty
        range starts no git grep."""
        self.base()
        rc, out, starts = self.run_probe("grep", "count")
        self.assertEqual(rc, 0, out)
        self.assertEqual(starts, 0, "an empty range starts %d git grep; the Cost says 0" % starts)

    def test_verified_read_starts_one_git_grep_and_one_per_unverified_commit(self):
        """Control. The Cost of decision verified-trailer: one git grep for HEAD, then one for the
        parent of each commit with no valid line that is not a revert. Three such commits, one verified commit and its
        revert: 1 + 3."""
        self.base()
        for i in range(3):
            self.commit("change part %d" % i, {"src/part_%d.py" % i: "def part():\n    return %d\n" % i}, verified=None)
        self.commit("change part 3", {"src/part_3.py": "def part():\n    return 3\n"})  # a valid line: no git grep
        self.git("revert", "--no-edit", "HEAD")  # a revert: not judged, so no git grep
        rc, out, starts = self.run_probe("grep", "count")
        self.assertEqual(rc, 0, out)
        self.assertEqual(starts, 1 + 3, "the Verified read starts %d git grep; the Cost says 1 + 3" % starts)

    def test_full_size_range_starts_one_git_grep_per_commit_plus_one(self):
        """Full-size state, a control: 25 unverified commits start 1 + 25 git grep."""
        self.base()
        for i in range(25):
            self.commit("change part %d" % i, {"src/part_%d.py" % i: "def part():\n    return %d\n" % i}, verified=None)
        rc, out, starts = self.run_probe("grep", "count")
        self.assertEqual(rc, 0, out)
        self.assertEqual(starts, 1 + 25, "the Verified read starts %d git grep; the Cost says 1 + 25" % starts)

    def test_head_without_the_marker_starts_one_git_grep(self):
        """Control. The Cost of decision verified-trailer: a HEAD without the marker starts one git grep."""
        self.base()
        self.commit("change widget product", {PRODUCT_REL: PRODUCT_TEXT}, verified=None)
        dropped = self.commit("drop the Verified rollout", {CHECK_REL: PRE_ROLLOUT_CHECK}, verified=None)
        self.assertNotIn(ROLLOUT_MARKER, self.git("show", dropped + ":" + CHECK_REL), "fixture: HEAD still holds the marker")
        rc, out, starts = self.run_probe("grep", "count")
        self.assertEqual(rc, 0, out)
        self.assertEqual(starts, 1, "a HEAD without the marker starts %d git grep; the Cost says 1" % starts)

    def test_head_without_the_marker_judges_nothing_over_a_parent_that_has_it(self):
        """HEAD lacks the marker and its parent holds it: no commit is judged. The control is the same range with HEAD
        holding the marker, which lists both commits. Red on a check that drops the HEAD gate."""
        self.base()
        self.git("checkout", "-q", "-b", "keep")
        held = self.commit("change widget product", {PRODUCT_REL: PRODUCT_TEXT}, verified=None)  # its parent holds the marker
        kept = self.commit("change gadget product", {GADGET_PATH: GADGET_TEXT}, verified=None)  # HEAD holds the marker
        rc, out, _starts = self.run_probe("grep", "count")
        self.assertEqual(rc, 0, out)
        self.assertListed(out, held, "change widget product")  # control: with the marker at HEAD, the parent's commit is judged
        self.assertListed(out, kept, "change gadget product")
        self.git("checkout", "-q", "-b", "drop", held)
        dropped = self.commit("drop the Verified rollout", {CHECK_REL: PRE_ROLLOUT_CHECK}, verified=None)  # HEAD lacks the marker
        self.assertNotIn(ROLLOUT_MARKER, self.git("show", dropped + ":" + CHECK_REL), "fixture: HEAD still holds the marker")
        self.assertIn(ROLLOUT_MARKER, self.git("show", held + ":" + CHECK_REL), "fixture: the parent lost the marker")
        rc, out, _starts = self.run_probe("grep", "count")
        self.assertEqual(rc, 0, out)
        self.assertNotListed(out, dropped, "a HEAD without the marker is judged over a parent that holds it")
        self.assertNotListed(out, held, "a commit is judged when HEAD lacks the marker")

    def test_root_commit_is_not_judged_and_its_child_is_listed(self):
        """A root commit has no parent, so it is not judged. The commit on it is judged: the root holds the marker.
        The child's listing is the control: an empty listing cannot pass the root check."""
        self.base()
        self.git("checkout", "-q", "--orphan", "new-history")
        self.git("rm", "-r", "-q", "--cached", "--", ".")  # the root commit holds only the check file, which it names
        root = self.commit("start a new history", {CHECK_REL: read_module()}, verified=None)
        self.assertEqual(self.git("log", "-1", "--format=%P", root), "", "fixture: the root commit has a parent")  # scope
        child = self.commit("change widget product", {PRODUCT_REL: PRODUCT_TEXT}, verified=None)
        rc, out, _starts = self.run_probe("grep", "count")
        self.assertEqual(rc, 0, out)
        self.assertListed(out, child, "change widget product")
        self.assertNotListed(out, root, "a root commit is judged, so it is listed as a Verified gap")


def suite_name(path):
    """The basename of a suite without .py: the name a Red-run line must hold."""
    return os.path.basename(path)[:-len(".py")]


def load_check_module():
    """The check module, loaded at its own path, for the functions a case calls in-process."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("check_red_run_changed", MODULE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_comment_only():
    """The comment-only judge, loaded at its own path, for the function a case calls in-process."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("comment_only_pinned", os.path.join(HERE, "comment_only.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ChangedCheckCase(Fixture):
    """Cases for the changed-check read (the CLI only). A commit that adds, modifies or renames a lint/check_*.py file
    needs a real Red-run line that names its suite somewhere in the PR range, base..HEAD: on that commit or on another one.
    A commit whose own `Red-run: none:` line is there passes instead when every check it changes changes only comments.
    The suite is the file the commit's own tree holds, never the disk. A row with must_fail False expects a pass."""

    def judged(self, base_files, files, red, subject="add check_gizmo", case=None, verified=VERIFIED, disk=None, before=(), after=()):
        """Start a fresh fixture repo, base it on `base_files` and the marked check file, write `disk` into the checkout without
        committing it, commit each (subject, files, red) of `before`, then commit `files`, then each step of `after`. Each call
        starts its own repo, so a row never repeats an earlier row's file text (a repeated text makes an empty commit). Returns
        (exit code, output, sha) of the check commit `files` makes, from the check run by MODULE over the whole range."""
        self.setUp()
        self.base(base_files, check_text=CHANGED_ROLLOUT_CHECK)
        for rel, text in (disk or {}).items():
            with open(os.path.join(self.tree, *rel.split("/")), "w", encoding="utf-8", newline="") as f:
                f.write(text)
        for step_subject, step_files, step_red in before:
            self.commit(step_subject, step_files, red=step_red)
        sha = self.commit(subject, files, red=red, case=case, verified=verified)
        for step_subject, step_files, step_red in after:
            self.commit(step_subject, step_files, red=step_red)
        rc, out = self.lint(script=MODULE)
        self.assertNotIn("Traceback", out, out)
        return rc, out, sha

    def fail_lines(self, out, sha):
        """The FAIL lines the check printed for commit `sha`, by its short sha."""
        return [line for line in out.splitlines() if line.startswith("check_red_run: FAIL: %s " % sha[:7])]

    def assertNamesSuite(self, out, sha, subject, suite):
        """One FAIL line for the commit, in the form `check_red_run: FAIL: <sha7> <subject>: ...`, and that line names the suite."""
        lines = self.fail_lines(out, sha)
        self.assertEqual(len(lines), 1, "one FAIL line for %s, naming %s:\n%s" % (sha[:7], suite, out))
        self.assertTrue(lines[0].startswith("check_red_run: FAIL: %s %s: " % (sha[:7], subject)), "the FAIL line's form:\n" + out)
        self.assertIn(suite_name(suite), lines[0], "the FAIL line does not name the suite:\n" + out)

    def assertNoFail(self, out, sha, cause):
        self.assertEqual(self.fail_lines(out, sha), [], cause + ":\n" + out)

    def assertObserved(self, rc, out, sha, cause):
        """Observe: the exit stays 0, no FAIL names the commit, and one OBSERVE line names it."""
        self.assertEqual(rc, 0, cause + ":\n" + out)
        self.assertNoFail(out, sha, cause)
        self.assertTrue(any("OBSERVE" in line and sha[:7] in line for line in out.splitlines()),
                        "no OBSERVE line names %s (%s):\n%s" % (sha[:7], cause, out))

    def test_check_change_must_name_its_suite_in_its_red_run(self):
        """A check change whose commit's tree holds the suite fails unless a real Red-run line in its range names that suite, or
        its own `Red-run: none:` line stands over comment-only changes. Rows with `before` or `after` commits put the red line on
        another commit of the range, or give the check's commit a test-author commit before it."""
        giz = {GIZMO_PATH: GIZMO_TEXT}
        rows = (
            (True, "a Red-run line that names another file fails", {GIZMO_SUITE: TEST_TEXT}, giz, GOOD, GIZMO_SUITE),
            (True, "a check change with no Red-run line fails", {GIZMO_SUITE: TEST_TEXT}, giz, None, GIZMO_SUITE),
            (True, "a Red-run line with zero failures fails", {GIZMO_SUITE: TEST_TEXT}, giz, ZERO_NAMES_GIZMO, GIZMO_SUITE),
            (True, "a real Red-run line that names a longer suite, test_gizmo_extra, fails", {GIZMO_SUITE: TEST_TEXT}, giz,
             NAMES_GIZMO_EXTRA, GIZMO_SUITE),
            (True, "Red-run none with a reason that names no suite fails", {GIZMO_SUITE: TEST_TEXT}, giz, NONE_PLAIN, GIZMO_SUITE),
            (True, "the file-named suite that no line names fails", {STEM_SUITE: TEST_TEXT}, giz, GOOD, STEM_SUITE),
            (True, "a modified check fails as an added one does", {GIZMO_PATH: GIZMO_TEXT, GIZMO_SUITE: TEST_TEXT},
             {GIZMO_PATH: GIZMO_TEXT + "# changed\n"}, GOOD, GIZMO_SUITE),
            (True, "a suite that the same commit adds, and no line names, fails", {}, {GIZMO_PATH: GIZMO_TEXT, GIZMO_SUITE: TEST_TEXT},
             GOOD, GIZMO_SUITE),
            (False, "a Red-run line that names the suite passes", {GIZMO_SUITE: TEST_TEXT}, giz, NAMES_GIZMO, GIZMO_SUITE),
            (False, "a Red-run line that names the file-named suite passes", {STEM_SUITE: TEST_TEXT}, giz, NAMES_STEM, STEM_SUITE),
            (True, "Red-run none whose reason names the suite fails: a changed check needs a real Red-run line", {GIZMO_SUITE: TEST_TEXT},
             giz, NONE_NAMES_GIZMO, GIZMO_SUITE),
            (False, "a suite the same commit adds, and its line names, passes", {}, {GIZMO_PATH: GIZMO_TEXT, GIZMO_SUITE: TEST_TEXT},
             NAMES_GIZMO, GIZMO_SUITE),
            (False, "a real Red-run line that names the suite on an earlier commit of the range passes", {}, giz, GOOD, GIZMO_SUITE,
             {"before": [("add test_gizmo", {GIZMO_SUITE: TEST_TEXT}, NAMES_GIZMO)]}),
            (False, "a real Red-run line that names the suite on a later commit of the range passes", {GIZMO_SUITE: TEST_TEXT}, giz, None,
             GIZMO_SUITE, {"after": [("fix the product", {PRODUCT_REL: PRODUCT_TEXT}, NAMES_GIZMO)]}),
            (False, "a builder commit with no Red-run line passes when the test-author commit's real line names the suite",
             {GIZMO_PATH: GIZMO_TEXT}, {GIZMO_PATH: GIZMO_RETURNS_ONE}, None, GIZMO_SUITE,
             {"before": [("add test_gizmo", {GIZMO_SUITE: TEST_TEXT}, NAMES_GIZMO)]}),
            (False, "a builder commit whose none: line stands over a code change passes when the test-author commit's real line names the suite",
             {GIZMO_PATH: GIZMO_TEXT}, {GIZMO_PATH: GIZMO_RETURNS_ONE}, NONE_PLAIN, GIZMO_SUITE,
             {"before": [("add test_gizmo", {GIZMO_SUITE: TEST_TEXT}, NAMES_GIZMO)]}),
            (True, "a real Red-run line that names another suite, on another commit, still fails", {GIZMO_SUITE: TEST_TEXT}, giz, None,
             GIZMO_SUITE, {"after": [("add test_doodad", {DOODAD_SUITE: TEST_TEXT}, NAMES_DOODAD)]}),
            (True, "a real Red-run line that names a longer suite, on another commit, does not name the shorter one",
             {GIZMO_SUITE: TEST_TEXT}, giz, None, GIZMO_SUITE, {"after": [("add test_gizmo_extra", {"lint/test_gizmo_extra.py": TEST_TEXT}, NAMES_GIZMO_EXTRA)]}),
            (True, "a none: line that names the suite, on another commit, gives the check nothing", {GIZMO_SUITE: TEST_TEXT}, giz, None,
             GIZMO_SUITE, {"after": [("tidy the product", {PRODUCT_REL: PRODUCT_TEXT}, NONE_NAMES_GIZMO)]}),
            (False, "a comment-only change with its own none: line passes", {GIZMO_PATH: GIZMO_TEXT, GIZMO_SUITE: TEST_TEXT},
             {GIZMO_PATH: GIZMO_TEXT + "# changed\n"}, NONE_PLAIN, GIZMO_SUITE),
            (True, "a comment-only change with no Red-run line fails", {GIZMO_PATH: GIZMO_TEXT, GIZMO_SUITE: TEST_TEXT},
             {GIZMO_PATH: GIZMO_TEXT + "# changed\n"}, None, GIZMO_SUITE),
            (True, "a comment-only change whose none: line sits on another commit fails", {GIZMO_PATH: GIZMO_TEXT, GIZMO_SUITE: TEST_TEXT},
             {GIZMO_PATH: GIZMO_TEXT + "# changed\n"}, None, GIZMO_SUITE, {"after": [("tidy the product", {PRODUCT_REL: PRODUCT_TEXT}, NONE_PLAIN)]}),
            (True, "a none: line with a code change that also adds a comment elsewhere in the file fails",
             {GIZMO_PATH: GIZMO_TEXT, GIZMO_SUITE: TEST_TEXT}, {GIZMO_PATH: "# a comment added at the top\n" + GIZMO_RETURNS_ONE},
             NONE_PLAIN, GIZMO_SUITE),
            (True, "a none: line with a change to a docstring fails: a docstring is code",
             {GIZMO_PATH: GIZMO_DOC_OLD, GIZMO_SUITE: TEST_TEXT}, {GIZMO_PATH: GIZMO_DOC_NEW}, NONE_PLAIN, GIZMO_SUITE),
            (False, "a none: line over a change that adds only the UTF-8 switch lines passes",
             {GIZMO_PATH: GIZMO_TEXT, GIZMO_SUITE: TEST_TEXT}, {GIZMO_PATH: GIZMO_TEXT + UTF8_LINES}, NONE_PLAIN, GIZMO_SUITE),
            (False, "the UTF-8 switch lines with the helper's own error mode and a trailing comment pass",
             {GIZMO_PATH: GIZMO_TEXT, GIZMO_SUITE: TEST_TEXT},
             {GIZMO_PATH: GIZMO_TEXT + UTF8_LINES.replace("force_utf8_streams()", 'force_utf8_streams(errors="replace")  # why')}, NONE_PLAIN, GIZMO_SUITE),
            (True, "the UTF-8 switch lines plus one other added line fail",
             {GIZMO_PATH: GIZMO_TEXT, GIZMO_SUITE: TEST_TEXT}, {GIZMO_PATH: GIZMO_TEXT + UTF8_LINES + "x = 1\n"}, NONE_PLAIN, GIZMO_SUITE),
            (True, "the UTF-8 switch lines with a removed line fail",
             {GIZMO_PATH: GIZMO_TEXT, GIZMO_SUITE: TEST_TEXT}, {GIZMO_PATH: "def check_gizmo():\n" + UTF8_LINES}, NONE_PLAIN, GIZMO_SUITE),
            (True, "the UTF-8 switch lines with no none: line fail",
             {GIZMO_PATH: GIZMO_TEXT, GIZMO_SUITE: TEST_TEXT}, {GIZMO_PATH: GIZMO_TEXT + UTF8_LINES}, None, GIZMO_SUITE),
            (True, "a look-alike call to another module's helper fails",
             {GIZMO_PATH: GIZMO_TEXT, GIZMO_SUITE: TEST_TEXT}, {GIZMO_PATH: GIZMO_TEXT + "other.force_utf8_streams()\n"}, NONE_PLAIN, GIZMO_SUITE),
        )
        for row in rows:
            must_fail, cause, base_files, files, red, suite, *extra = row
            steps = extra[0] if extra else {}  # the commits before or after the check commit, when the range holds more
            with self.subTest(cause=cause):
                rc, out, sha = self.judged(base_files, files, red, **steps)
                self.assertTrue(self.has_file(sha, suite), "scope: the commit's tree holds the suite:\n" + out)
                if must_fail:
                    self.assertEqual(rc, 1, cause + ":\n" + out)
                    self.assertNamesSuite(out, sha, "add check_gizmo", suite)
                else:
                    self.assertEqual(rc, 0, cause + ":\n" + out)
                    self.assertNoFail(out, sha, cause)

    def test_two_checks_in_one_commit_need_both_suites_named(self):
        """Two checks: a real Red-run line in the range names each check's suite, and each suite no real line names is one FAIL line
        that names its check commit. A `none:` line passes only when both checks change only comments."""
        both = {GIZMO_PATH: GIZMO_TEXT, DOODAD_PATH: DOODAD_TEXT}
        suites = {GIZMO_SUITE: TEST_TEXT, DOODAD_SUITE: TEST_TEXT}
        subject = "add check_gizmo and check_doodad"
        with self.subTest(cause="one suite named, the other left out"):
            rc, out, sha = self.judged(suites, both, NAMES_GIZMO, subject=subject)
            self.assertTrue(self.has_file(sha, GIZMO_SUITE) and self.has_file(sha, DOODAD_SUITE), "scope: both suites in the tree")
            self.assertEqual(rc, 1, out)
            self.assertNamesSuite(out, sha, subject, DOODAD_SUITE)
        with self.subTest(cause="neither suite named: one FAIL line per suite"):
            rc, out, sha = self.judged(suites, both, GOOD, subject=subject)
            self.assertEqual(rc, 1, out)
            lines = self.fail_lines(out, sha)
            self.assertEqual(len(lines), 2, "one FAIL line per unnamed suite:\n" + out)
            for suite in (GIZMO_SUITE, DOODAD_SUITE):
                self.assertTrue(any(suite_name(suite) in line for line in lines), "no FAIL line names %s:\n%s" % (suite, out))
        with self.subTest(cause="both suites named in one line passes"):
            rc, out, sha = self.judged(suites, both, NAMES_BOTH, subject=subject)
            self.assertEqual(rc, 0, out)
            self.assertNoFail(out, sha, "a line that names both suites")
        checks = {**suites, GIZMO_PATH: GIZMO_TEXT, DOODAD_PATH: DOODAD_TEXT}  # both checks in the base, so a change to each is a change
        with self.subTest(cause="a none: line passes when both checks change only comments"):
            tidied = {GIZMO_PATH: GIZMO_TEXT + "# c\n", DOODAD_PATH: DOODAD_TEXT + "# d\n"}
            rc, out, sha = self.judged(checks, tidied, NONE_PLAIN, subject=subject)
            self.assertEqual(rc, 0, out)
            self.assertNoFail(out, sha, "a none: line on a commit whose two check diffs are comment-only")
        with self.subTest(cause="a none: line fails when one of two checks changes code: one FAIL line per suite no line names"):
            mixed = {GIZMO_PATH: GIZMO_TEXT + "# c\n", DOODAD_PATH: DOODAD_RETURNS_ONE}
            rc, out, sha = self.judged(checks, mixed, NONE_PLAIN, subject=subject)
            self.assertEqual(rc, 1, out)
            self.assertEqual(len(self.fail_lines(out, sha)), 2, "one FAIL line per suite no real line names:\n" + out)
        with self.subTest(cause="a real line on a later check's commit names the first suite; the second suite stays unnamed"):
            rc, out, doodad = self.judged(suites, {DOODAD_PATH: DOODAD_TEXT}, NAMES_GIZMO, subject="add check_doodad",
                                          before=[("add check_gizmo", {GIZMO_PATH: GIZMO_TEXT}, None)])
            gizmo = self.git("rev-parse", "HEAD~1")
            self.assertEqual(rc, 1, out)
            self.assertEqual(self.fail_lines(out, gizmo), [], "the range names the gizmo suite, so its commit gets no FAIL:\n" + out)
            self.assertNamesSuite(out, doodad, "add check_doodad", DOODAD_SUITE)
        with self.subTest(cause="real lines on the two checks' commits, one each in the range, pass both"):
            rc, out, doodad = self.judged(suites, {DOODAD_PATH: DOODAD_TEXT}, None, subject="add check_doodad",
                                          before=[("add check_gizmo", {GIZMO_PATH: GIZMO_TEXT}, NAMES_GIZMO)],
                                          after=[("fix the product", {PRODUCT_REL: PRODUCT_TEXT}, NAMES_DOODAD)])
            gizmo = self.git("rev-parse", "HEAD~2")
            self.assertEqual(rc, 0, out)
            self.assertNoFail(out, doodad, "the doodad suite is named on a later commit of the range")
            self.assertNoFail(out, gizmo, "the gizmo suite is named on its own commit")
        with self.subTest(cause="two checks in one commit: a real line names one suite, so one FAIL line names the other"):
            rc, out, sha = self.judged(suites, both, None, subject=subject, after=[("fix the product", {PRODUCT_REL: PRODUCT_TEXT}, NAMES_GIZMO)])
            self.assertEqual(rc, 1, out)
            lines = self.fail_lines(out, sha)
            self.assertEqual(len(lines), 1, "one FAIL line, for the suite no real line names:\n" + out)
            self.assertIn(suite_name(DOODAD_SUITE), lines[0], "the FAIL line does not name the unnamed suite:\n" + out)

    def test_suite_outside_the_commit_tree_is_observed_not_failed(self):
        """The suite is read from the commit's own tree, never the disk. A suite the tree lacks is one OBSERVE line."""
        with self.subTest(cause="no suite anywhere"):
            rc, out, sha = self.judged({}, {GIZMO_PATH: GIZMO_TEXT}, NAMES_GIZMO)
            self.assertFalse(self.has_file(sha, GIZMO_SUITE), "scope: the commit's tree lacks the suite")
            self.assertObserved(rc, out, sha, "no suite in the commit's tree")
        with self.subTest(cause="a suite the commit deletes"):
            rc, out, sha = self.judged({GIZMO_SUITE: TEST_TEXT}, {GIZMO_PATH: GIZMO_TEXT, GIZMO_SUITE: None}, NAMES_GIZMO)
            self.assertTrue(self.has_file(self.base_sha, GIZMO_SUITE), "scope: the parent tree holds the suite")
            self.assertFalse(self.has_file(sha, GIZMO_SUITE), "scope: the commit's tree lacks it")
            self.assertObserved(rc, out, sha, "a suite the commit deletes")
        with self.subTest(cause="a suite only on disk"):  # last: the untracked file stays in the checkout
            rc, out, sha = self.judged({}, {GIZMO_PATH: GIZMO_TEXT}, NAMES_GIZMO, disk={GIZMO_SUITE: TEST_TEXT})
            self.assertTrue(os.path.isfile(os.path.join(self.tree, *GIZMO_SUITE.split("/"))), "scope: the suite is on disk")
            self.assertFalse(self.has_file(sha, GIZMO_SUITE), "scope: the commit's tree lacks the suite")
            self.assertObserved(rc, out, sha, "a suite only on disk")

    def test_renamed_check_is_judged_at_its_new_path(self):
        """A rename old->new reads as a change of the new path, so the new path's suite must be named."""
        base = {GIZMO_PATH: GIZMO_TEXT, DOODAD_SUITE: TEST_TEXT}
        renamed = {GIZMO_PATH: None, DOODAD_PATH: GIZMO_TEXT}
        subject = "rename check_gizmo to check_doodad"
        with self.subTest(cause="the line names the old check's suite"):
            rc, out, sha = self.judged(base, renamed, NAMES_GIZMO, subject=subject)
            self.assertTrue(self.has_file(sha, DOODAD_PATH) and not self.has_file(sha, GIZMO_PATH), "scope: a rename in the commit")
            self.assertEqual(rc, 1, out)
            self.assertNamesSuite(out, sha, subject, DOODAD_SUITE)
        with self.subTest(cause="the line names the new check's suite"):
            rc, out, sha = self.judged(base, renamed, NAMES_DOODAD, subject=subject)
            self.assertEqual(rc, 0, out)
            self.assertNoFail(out, sha, "a renamed check whose new suite the line names")
        with self.subTest(cause="a comment-only rename with a none: line fails: the new path has no parent copy to compare"):
            moved = {GIZMO_PATH: None, DOODAD_PATH: GIZMO_TEXT + "# renamed\n"}
            rc, out, sha = self.judged({GIZMO_PATH: GIZMO_TEXT, DOODAD_SUITE: TEST_TEXT}, moved, NONE_PLAIN, subject=subject)
            self.assertFalse(self.has_file(self.base_sha, DOODAD_PATH), "scope: the parent tree lacks the new path")
            self.assertEqual(rc, 1, out)
            self.assertNamesSuite(out, sha, subject, DOODAD_SUITE)

    def test_only_a_check_file_add_or_change_is_judged(self):
        """Not judged: a check deletion, a suite-only change, a file outside lint/check_*.py, a check_*_test.py test file,
        a revert and a merge. The anchor row, a check change that names no suite, fails, so the method is red on the old code."""
        with self.subTest(cause="anchor: a check change that names no suite fails"):
            rc, out, sha = self.judged({GIZMO_SUITE: TEST_TEXT}, {GIZMO_PATH: GIZMO_TEXT}, GOOD)
            self.assertEqual(rc, 1, out)
            self.assertNamesSuite(out, sha, "add check_gizmo", GIZMO_SUITE)
        with self.subTest(cause="a change to the suite only"):
            rc, out, sha = self.judged({GIZMO_SUITE: TEST_TEXT}, {GIZMO_SUITE: TEST_TEXT + "\ndef test_more():\n    assert 4\n"},
                                       GOOD, subject="extend test_gizmo")
            self.assertNotIn(GIZMO_PATH, self.git("show", "--name-only", "--format=", sha).split(), "scope: the commit touches no check file")
            self.assertEqual(rc, 0, out)
            self.assertNoFail(out, sha, "a suite-only change")
        with self.subTest(cause="a commit that only deletes a check"):
            rc, out, sha = self.judged({GIZMO_PATH: GIZMO_TEXT, GIZMO_SUITE: TEST_TEXT}, {GIZMO_PATH: None}, None,
                                       subject="remove check_gizmo")
            self.assertFalse(self.has_file(sha, GIZMO_PATH), "scope: the commit's tree lacks the check")
            self.assertEqual(rc, 0, out)
            self.assertNoFail(out, sha, "a deletion of a check")
        with self.subTest(cause="a file outside lint/check_*.py, with no suite"):
            rc, out, sha = self.judged({GIZMO_SUITE: TEST_TEXT},
                                       {"lint/gizmo_helper.py": GIZMO_TEXT, "tools/check_gizmo.py": GIZMO_TEXT}, None,
                                       subject="add gizmo helpers")
            self.assertTrue(self.has_file(sha, "tools/check_gizmo.py"), "scope: a check-named file outside lint/")
            self.assertEqual(rc, 0, out)
            self.assertNoFail(out, sha, "a file that is not lint/check_*.py")
        with self.subTest(cause="a check_*_test.py file is a test file, not a check"):
            rc, out, sha = self.judged({"lint/test_check_gizmo_test.py": TEST_TEXT}, {"lint/check_gizmo_test.py": GIZMO_TEXT},
                                       NAMES_GIZMO, subject="add check_gizmo_test")
            self.assertTrue(self.has_file(sha, "lint/test_check_gizmo_test.py"), "scope: its suite is in the tree")
            self.assertEqual(rc, 0, out)
            self.assertNoFail(out, sha, "a check_*_test.py test file")
        with self.subTest(cause="a revert of a check change"):
            self.setUp()  # a fresh repo: the earlier rows left their files in the shared tree
            self.base({GIZMO_PATH: GIZMO_TEXT, GIZMO_SUITE: TEST_TEXT}, check_text=CHANGED_ROLLOUT_CHECK)
            changed = self.commit("tweak check_gizmo", {GIZMO_PATH: GIZMO_TEXT + "# tweak\n"}, red=NAMES_GIZMO)
            self.git("revert", "--no-edit", changed)
            reverted = self.git("rev-parse", "HEAD")
            self.assertIn("This reverts commit", self.git("log", "-1", "--format=%B", reverted), "scope: the revert message")
            rc, out = self.lint(script=MODULE)
            self.assertEqual(rc, 0, out)
            self.assertNoFail(out, reverted, "a revert of a check change")
        with self.subTest(cause="a merge that brings a named check change"):
            self.setUp()  # a fresh repo: the earlier rows left their files in the shared tree
            self.base({GIZMO_SUITE: TEST_TEXT}, check_text=CHANGED_ROLLOUT_CHECK)
            self.git("checkout", "-q", "-b", "side")
            self.commit("add check_gizmo", {GIZMO_PATH: GIZMO_TEXT}, red=NAMES_GIZMO)
            self.git("checkout", "-q", "main")
            merged = self.merge("side")
            self.assertEqual(len(self.git("rev-list", "--parents", "-n", "1", merged).split()), 3, "scope: a merge commit")
            self.assertTrue(self.has_file(merged, GIZMO_PATH), "scope: the merge brings the check")
            rc, out = self.lint(script=MODULE)
            self.assertEqual(rc, 0, out)
            self.assertNoFail(out, merged, "a merge commit")

    def test_suite_named_outside_the_red_run_line_still_fails(self):
        """Bypass: a suite name in the subject, the Verified line or a Case line is not a Red-run line that names it."""
        for cause, kwargs in (
            ("the subject", {"subject": "add check_gizmo, covered by test_gizmo"}),
            ("the Verified line", {"verified": "Verified: python3 lint/test_gizmo.py -> PASS"}),
            ("a Case line", {"case": "Case: extended lint/test_gizmo.py::test_gizmo_rule"}),
        ):
            with self.subTest(cause=cause):
                rc, out, sha = self.judged({GIZMO_SUITE: TEST_TEXT}, {GIZMO_PATH: GIZMO_TEXT}, GOOD, **kwargs)
                self.assertEqual(rc, 1, cause + ":\n" + out)
                self.assertNamesSuite(out, sha, kwargs.get("subject", "add check_gizmo"), GIZMO_SUITE)

    def test_rollout_marker_on_head_and_parent_decides_the_judgement(self):
        """A commit is judged only when its parent's check file and HEAD's both hold the changed-check marker."""
        gizmo = {GIZMO_PATH: GIZMO_TEXT}
        with self.subTest(cause="a parent and a HEAD that both hold the marker judge the commit"):
            rc, out, sha = self.judged({GIZMO_SUITE: TEST_TEXT}, gizmo, GOOD)
            self.assertEqual(rc, 1, out)
            self.assertNamesSuite(out, sha, "add check_gizmo", GIZMO_SUITE)
        with self.subTest(cause="a parent without the marker is not judged, though HEAD holds it"):
            self.setUp()  # a fresh repo: the first row left its files in the shared tree
            self.base({GIZMO_SUITE: TEST_TEXT}, check_text=PRE_ROLLOUT_CHECK)
            sha = self.commit("add check_gizmo", gizmo, red=GOOD)
            self.commit("land the changed-check rollout", {CHECK_REL: CHANGED_ROLLOUT_CHECK})
            self.assertIn(CHANGED_ROLLOUT_MARKER, self.git("show", "HEAD:" + CHECK_REL), "scope: HEAD holds the marker")
            self.assertNotIn(CHANGED_ROLLOUT_MARKER, self.git("show", sha + ":" + CHECK_REL), "scope: the commit's own check lacks it")
            rc, out = self.lint(script=MODULE)
            self.assertEqual(rc, 0, out)
            self.assertNoFail(out, sha, "a parent without the marker")
        with self.subTest(cause="a HEAD without the marker judges nothing, though the parent holds it"):
            self.setUp()  # a fresh repo: the earlier rows left their files in the shared tree
            self.base({GIZMO_SUITE: TEST_TEXT}, check_text=CHANGED_ROLLOUT_CHECK)
            sha = self.commit("add check_gizmo", gizmo, red=GOOD)
            self.commit("drop the changed-check rollout", {CHECK_REL: PRE_ROLLOUT_CHECK})
            self.assertNotIn(CHANGED_ROLLOUT_MARKER, self.git("show", "HEAD:" + CHECK_REL), "scope: HEAD lacks the marker")
            self.assertIn(CHANGED_ROLLOUT_MARKER, self.git("show", sha + ":" + CHECK_REL), "scope: the commit's parent holds it")
            rc, out = self.lint(script=MODULE)
            self.assertEqual(rc, 0, out)
            self.assertNoFail(out, sha, "a HEAD without the marker")

    def test_unread_changed_check_read_fails_nothing(self):
        """A changed-check read git cannot finish leaves the exit code as the same range gives without the failure, and prints
        exactly one OBSERVE line. The check names its suite, so the range exits 0 without the failure."""
        self.base({GIZMO_SUITE: TEST_TEXT}, check_text=CHANGED_ROLLOUT_CHECK)
        sha = self.commit("add check_gizmo", {GIZMO_PATH: GIZMO_TEXT}, red=NAMES_GIZMO)
        baseline_rc, baseline_out = self.lint(script=MODULE)
        self.assertNotIn("Traceback", baseline_out, baseline_out)
        self.assertNoFail(baseline_out, sha, "scope: the same range judges the named check clean without the failure")
        rc, out, starts = self.run_probe("ls-tree", "fail")
        self.assertGreaterEqual(starts, 1, "the simulated failure never reached the changed-check read:\n" + out)  # scope before subject
        self.assertEqual(rc, baseline_rc, "a read git cannot finish changed the exit code:\n" + out)
        self.assertNoFail(out, sha, "a read git cannot finish named a FAIL")
        observe = [line for line in out.splitlines() if "OBSERVE" in line]
        self.assertEqual(len(observe), 1, "one OBSERVE line for the unread changed-check read:\n" + out)
        with self.subTest(cause="a range git cannot read"):
            fails, observes = load_check_module().changed_check_gaps(self.tree, "no-such-base-for-this-row")
            self.assertEqual(fails, [], "a range git cannot read names a FAIL:\n" + "\n".join(fails))
            self.assertEqual(len(observes), 1, "one OBSERVE line for an unread range:\n" + "\n".join(observes))

    def test_changed_check_gaps_takes_root_and_base_and_returns_two_lists(self):
        """The one home of the changed-check read: changed_check_gaps(root, base, head="HEAD") returns (fails, observes). The
        comment-only read it runs takes the same root, so comment_only is pinned to read the repo it is given, not the cwd's."""
        fn = getattr(load_check_module(), "changed_check_gaps", None)
        self.assertIsNotNone(fn, "lint/check_red_run.py has no changed_check_gaps(root, base, head) function")
        self.base({GIZMO_SUITE: TEST_TEXT}, check_text=CHANGED_ROLLOUT_CHECK)
        sha = self.commit("add check_gizmo", {GIZMO_PATH: GIZMO_TEXT}, red=GOOD)
        result = fn(self.tree, self.base_sha)
        self.assertIsInstance(result, tuple, "changed_check_gaps returns no (fails, observes) pair")
        self.assertEqual(len(result), 2, "changed_check_gaps returns no (fails, observes) pair")
        fails, observes = result
        self.assertIsInstance(fails, list)
        self.assertIsInstance(observes, list)
        self.assertEqual(len(fails), 1, "one FAIL line for the unnamed suite:\n%r" % (result,))
        self.assertTrue(fails[0].startswith("check_red_run: FAIL: %s add check_gizmo: " % sha[:7]), "the FAIL line's form: " + fails[0])
        self.assertIn(suite_name(GIZMO_SUITE), fails[0], "the FAIL line does not name the suite: " + fails[0])
        with self.subTest(cause="comment_only takes the repo it is given by a root keyword, so a comment-only change there passes"):
            import inspect
            comment_only = load_comment_only()
            self.assertIn("root", inspect.signature(comment_only.comment_only).parameters,
                          "comment_only.comment_only has no root keyword, so it reads the cwd's repo, not the repo it is given")
            self.setUp()  # a fresh repo: the first part of this case left its files in the tree
            self.base({GIZMO_PATH: GIZMO_TEXT, GIZMO_SUITE: TEST_TEXT}, check_text=CHANGED_ROLLOUT_CHECK)
            parent = self.base_sha
            tidied = self.commit("tidy check_gizmo", {GIZMO_PATH: GIZMO_TEXT + "# changed\n"}, red=NONE_PLAIN)
            self.assertTrue(comment_only.comment_only(parent, tidied, GIZMO_PATH, root=self.tree),
                            "a comment-only change in the given repo reads as code")
            changed = self.commit("change check_gizmo", {GIZMO_PATH: GIZMO_RETURNS_ONE}, red=NONE_PLAIN)
            self.assertFalse(comment_only.comment_only(tidied, changed, GIZMO_PATH, root=self.tree),
                             "a code change in the given repo reads as comment-only")

    def test_only_the_cli_reads_the_changed_check(self):
        """The push guard's gaps() does not read the changed check: the CLI prints its FAIL, and gaps() lists nothing."""
        self.base({GIZMO_SUITE: TEST_TEXT}, check_text=CHANGED_ROLLOUT_CHECK)
        sha = self.commit("add check_gizmo", {GIZMO_PATH: GIZMO_TEXT}, red=GOOD)
        rc, out = self.lint(script=MODULE)
        self.assertEqual(rc, 1, "the CLI does not judge the changed check:\n" + out)
        self.assertNamesSuite(out, sha, "add check_gizmo", GIZMO_SUITE)
        self.assertEqual(load_check_module().gaps(self.tree, self.base_sha), [], "gaps() lists the changed check, which the push guard reads")

    def pending_chain(self, pending_red, pending_files, check_files=None, base_files=None, same=False, ci_failed=3, cites="pending"):
        """A fresh fixture repo on a base that holds the changed-check marker and `base_files`. The test-author commit adds
        `pending_files` with `pending_red`; the check commit adds `check_files` (lint/check_gizmo.py by default). `same` puts
        `pending_files` on the check commit instead, one commit for both. When `ci_failed` is set, a later commit with no files
        holds a ci line that cites the pending commit's sha, or the base's when `cites` is "base". Returns (check sha, pending sha)."""
        self.setUp()
        self.base(base_files, check_text=CHANGED_ROLLOUT_CHECK)
        check_files = {GIZMO_PATH: GIZMO_TEXT} if check_files is None else check_files
        if same:
            pending = check = self.commit("add check_gizmo", {**check_files, **pending_files}, red=pending_red)
        else:
            pending = self.commit("add test_gizmo", pending_files, red=pending_red)
            check = self.commit("add check_gizmo", check_files)
        if ci_failed is not None:
            self.ci_line(4321, ci_failed, pending[:7] if cites == "pending" else self.base_sha[:7])
        return check, pending

    def changed_fails(self):
        """The changed-check read's FAIL lines for the fixture's range, read in process: the read alone, so the ci-pending FAIL that
        `ci_pending_gaps` prints is left out."""
        fails, _observes = load_check_module().changed_check_gaps(self.tree, self.base_sha)
        return fails

    def test_pending_suite_line_resolved_by_a_later_ci_run_passes_the_changed_check(self):
        """A `Red-run: ci-pending` line that names the check's suite passes the changed-check read once a later commit's ci line
        cites the pending commit's sha with N 1 or more. The rows: the pending commit apart from the check commit, naming the suite
        by path and then by file name, and the check and its suite in one commit. Main FAILs every row: no real Red-run line names the suite."""
        for cause, pending_red, same in (
            ("the pending commit is apart from the check and names the suite by path", PENDING_GIZMO, False),
            ("the pending commit is apart from the check and names the suite by file name", PENDING_GIZMO_BARE, False),
            ("the check and its suite are one commit that names the suite by path", PENDING_GIZMO, True),
        ):
            with self.subTest(cause=cause):
                check, pending = self.pending_chain(pending_red, {GIZMO_SUITE: TEST_TEXT}, same=same)
                self.assertTrue(self.has_file(check, GIZMO_SUITE), "scope: the check commit's tree holds the suite")
                self.assertIn(pending_red, self.git("show", "-s", "--format=%B", pending), "scope: the pending line is in the pending commit")
                fails = self.changed_fails()
                self.assertEqual(self.fail_lines("\n".join(fails), check), [],
                                 cause + ": the changed-check read FAILs a check whose suite a later ci run resolved:\n" + "\n".join(fails))

    def test_pending_suite_line_no_ci_run_resolves_still_fails_the_changed_check(self):
        """A pending line passes the changed-check read only with a resolving ci line. The rows with no such line keep the check's
        FAIL, which names its suite: no ci line, a ci line that cites another commit, a ci line with 0 failures, and a pending line
        that names another suite, or a longer name that holds the suite's name as a prefix. Main FAILs every row, so each row pins it."""
        for cause, pending_red, pending_files, base_files, kwargs in (
            ("no ci line resolves the pending commit", PENDING_GIZMO, {GIZMO_SUITE: TEST_TEXT}, None, {"ci_failed": None}),
            ("a ci line cites the base commit, not the pending one", PENDING_GIZMO, {GIZMO_SUITE: TEST_TEXT}, None, {"cites": "base"}),
            ("a ci line says 0 failures", PENDING_GIZMO, {GIZMO_SUITE: TEST_TEXT}, None, {"ci_failed": 0}),
            ("the pending line names test_doodad, another suite", PENDING_DOODAD, {DOODAD_SUITE: TEST_TEXT},
             {GIZMO_SUITE: TEST_TEXT}, {}),
            ("the pending line names test_gizmo_extra, a longer name", PENDING_GIZMO_EXTRA, {"lint/test_gizmo_extra.py": TEST_TEXT},
             {GIZMO_SUITE: TEST_TEXT}, {}),
        ):
            with self.subTest(cause=cause):
                check, pending = self.pending_chain(pending_red, pending_files, base_files=base_files, **kwargs)
                self.assertTrue(self.has_file(check, GIZMO_SUITE), "scope: the check commit's tree holds the suite")
                self.assertIn(pending_red, self.git("show", "-s", "--format=%B", pending), "scope: the pending line is in the pending commit")
                self.assertNamesSuite("\n".join(self.changed_fails()), check, "add check_gizmo", GIZMO_SUITE)

    def test_pending_suite_line_counts_when_the_ci_script_is_at_head(self):
        """With the CI script at HEAD the `checks` run proves a pending line, so the changed-check read counts it with no `ci` line.
        The control is the first row of the case above, the same range with no script."""
        check, _pending = self.pending_chain(PENDING_GIZMO, {GIZMO_SUITE: TEST_TEXT}, base_files=PENDING_PLACEHOLDER, ci_failed=None)
        self.assertTrue(self.has_file(check, PENDING_REL), "scope: the check commit's tree holds the script")
        fails = self.changed_fails()
        self.assertEqual(self.fail_lines("\n".join(fails), check), [], "a pending line that CI proves does not count:\n" + "\n".join(fails))


class CaseNewCaptureCase(unittest.TestCase):
    """CASE_NEW in lint/check_red_run.py holds <behaviour> in group 1. The commit-time search guard reads that one constant,
    so it takes the behaviour from the line the same way. The module loads at its own path, as the check file is read."""

    @staticmethod
    def case_new():
        import importlib.util
        spec = importlib.util.spec_from_file_location("check_red_run_pinned", os.path.join(HERE, "check_red_run.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module.CASE_NEW

    def test_case_new_captures_the_behaviour(self):
        """`Case: new: none covers <behaviour>` leaves exactly <behaviour> in group 1 of CASE_NEW."""
        found = self.case_new().match("Case: new: none covers search the suite before a new case")
        captured = found.group(1) if found and found.re.groups else None
        self.assertEqual(captured, "search the suite before a new case", "CASE_NEW holds no capture of <behaviour>")

    def test_case_extended_line_is_no_new_case(self):
        """Control: a `Case: extended` line is no `Case: new` line, so CASE_NEW does not match it."""
        self.assertIsNone(self.case_new().match("Case: extended lint/test_x.py::test_widget"),
                          "CASE_NEW matches a Case: extended line")


class ShownListTests(unittest.TestCase):
    """_shown joins the paths it names and ends with the list's total. The lists run 3 past MAX_PATHS: three paths
    past the cut is enough for a cut and a total to both show."""

    def setUp(self):
        sys.path.insert(0, HERE)
        import check_red_run  # noqa: E402  the module under test, loaded in process for one joined list
        self.module = check_red_run

    def paths(self):
        return ["p%02d" % i for i in range(self.module.MAX_PATHS + 3)]

    def test_cut_list_keeps_the_first_paths_in_order(self):
        # Control: holds on main too, so a red of the total test is the total and nothing else.
        paths = self.paths()
        text = self.module._shown(paths)
        for path in paths[:self.module.MAX_PATHS]:
            self.assertIn(path, text, "scope: _shown drops a path it should show")
        self.assertNotIn(paths[-1], text, "scope: _shown shows a path it should cut")

    def test_cut_list_ends_with_the_total(self):
        paths = self.paths()
        text = self.module._shown(paths)
        want = "showing %d of %d" % (self.module.MAX_PATHS, len(paths))
        self.assertTrue(text.endswith(want), "the cut list does not end with its total: %r" % text[-40:])

    def test_uncut_list_ends_with_the_total(self):
        text = self.module._shown(["p00", "p01"])
        self.assertTrue(text.endswith("total: 2"), "the uncut list does not end with its total: %r" % text[-40:])


if __name__ == "__main__":
    unittest.main()
