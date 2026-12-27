#!/usr/bin/env python3
"""Fixture suite for lint/check_debt_retire.py. Run: python3 lint/test_check_debt_retire.py

Every case builds a throwaway git repo in its own folder under this run's temp root (decision test-temp-standard),
commits a base and a head, and asks the check for its findings. A fixture test script appends its own name and its
working folder to the file named by RETIRE_MARKS, so a case shows that a Retire check ran, or did not, from that file.
No assert reads a clock. The one wait is the join wall in bounded_span, a hang guard. The Retire-run cases pass a fake run_state, so no case reads the network.
The CI entry cases (CiEntry, CiWorkflow) run the CLI on a PATH with no gh, and read checks.yml by its steps.
"""
import atexit, csv, inspect, json, os, re, shutil, subprocess, sys, tempfile, threading, unittest, unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _test_blobless  # noqa: E402  the one home of a `filter: blob:none` clone
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _test_temp  # noqa: E402  test-temp-standard: the run folder's one home (lint/_test_temp.py)
import check_debt_retire as D  # noqa: E402  the module under test
import layout  # noqa: E402  the one layout: where the debts folder is (lint/layout.py)
from workflow_steps import CHECKS_SUITE_JOBS, gating_text, job_block, run_body, step_blocks, step_env, step_key  # noqa: E402  the one step parser
from test_windows_split import CHECKS_DEBT_JOB, GUARD_PATH, all_proven_paths, eval_with  # noqa: E402  the one home of the job that holds the Debt retire check, of the reader of its proof, and of the `if:` evaluator (lint/test_windows_split.py)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "hooks"))
from git_bash import find_git_bash  # noqa: E402  the one home of the Git Bash lookup (hooks/git_bash.py); a bare "bash" can be the WSL launcher on Windows
import _nowindow  # noqa: E402  the one home of a no-window child start (hooks/_nowindow.py)

RUN = os.path.realpath(_test_temp.run_folder())
atexit.register(shutil.rmtree, RUN, True)
os.environ.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
                  GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")

# A fixture test script: it leaves a mark (its name and its working folder) and exits with the code given.
MARKED = ("import os, sys\n"
          "with open(os.environ['RETIRE_MARKS'], 'a', encoding='utf-8') as f:\n"
          "    f.write(os.path.basename(__file__) + ' ' + os.getcwd() + '\\n')\n"
          "sys.exit(%d)\n")
# The shell twin of MARKED: the same mark (the script's file name and its folder), then the exit code given.
MARKED_SH = ("printf '%%s %%s\\n' \"$(basename \"$0\")\" \"$(pwd -P)\" >> \"$RETIRE_MARKS\"\n"
             "exit %d\n")
# The node twin of MARKED: the same mark, then the code given. A node:test body runs under `node --test` in a child with this environment.
MARK_MJS = ("import { appendFileSync } from 'node:fs';\n"
            "import { basename } from 'node:path';\n"
            "import { fileURLToPath } from 'node:url';\n"
            "appendFileSync(process.env.RETIRE_MARKS, basename(fileURLToPath(import.meta.url)) + ' ' + process.cwd() + '\\n');\n")
MARKED_MJS = MARK_MJS + "process.exit(%d);\n"
NODE_TEST = (MARK_MJS + "import test from 'node:test';\nimport assert from 'node:assert/strict';\n"
             "test('case', () => assert.equal(1, %d));\n")  # %d 1 passes under node:test; 2 fails
# A unittest suite a Retire can name a case of (`tests/test_named.py::Class.test`). It ends in unittest.main(), so argv names pick cases.
# Each case that runs leaves `Class.test@<argv> <cwd>`: the names its process was started with, joined by commas ('' for a whole-file run).
NAMED_SUITE = ("import os, sys, unittest\n"
               "def mark(name):\n"
               "    with open(os.environ['RETIRE_MARKS'], 'a', encoding='utf-8') as f:\n"
               "        f.write('%s@%s %s\\n' % (name, ','.join(sys.argv[1:]), os.getcwd()))\n"
               "class Good(unittest.TestCase):\n"
               "    def test_one(self):\n"
               "        mark('Good.test_one')\n"
               "    def test_two(self):\n"
               "        mark('Good.test_two')\n"
               "class Bad(unittest.TestCase):\n"
               "    def test_fail(self):\n"
               "        mark('Bad.test_fail')\n"
               "        self.fail('Bad.test_fail fails')\n"
               "class Skip(unittest.TestCase):\n"
               "    def test_skipped(self):\n"
               "        self.skipTest('fixture: this case only skips')\n"
               "if __name__ == '__main__':\n"
               "    unittest.main()\n")
NOMAIN_SUITE = NAMED_SUITE[:NAMED_SUITE.index("if __name__")]  # the same suite with no unittest.main() block: argv cannot pick a case from it
EXIT_SCRIPTS = {".sh": MARKED_SH, ".py": MARKED, ".mjs": MARKED_MJS}  # the exit-code script for each suffix a Retire span may name
EXTRAS ={"kinds": {}, "rolled-out": True}  # a rolled-out repo keeps debts at docs/debts
BASE = {
    ".claude/layout-extras.json": json.dumps(EXTRAS) + "\n",
    "docs/debts/README.md": "# Debts\n\n- **Retire.** Run `tests/test_fail.py`.\n",  # a README is not a debt, even with a Retire line
    "docs/debts/notes.md": "# Notes\n\n- **Retire.** Run `tests/test_fail.py`.\n",
    "tests/test_pass.py": MARKED % 0,
    "tests/test_fail.py": MARKED % 1,
    "tests/test_pass.mjs": "export {};\n",
}
WHAT = "A finding the Retire check closes, written out in full so that a rename keeps most of this text. " * 2
PASS = "Delete the old helper. Check: `tests/test_pass.py`."
FAIL = "Delete the old helper. Check: `tests/test_fail.py`."
PROSE = "Delete the old helper once nothing reads it."
RUN_URL = "https://github.com/fixture/repo/actions/runs/42"
ATTRIBUTION = "\U0001F916 Generated with [Claude Code](https://claude.com/claude-code)"
SESSION_URL = "https://claude.ai/code/session_013NEJL2SdAA1CCG5eTFVFVr"
NO_RETIRED = "check_debt_retire has no retired(): a Retire-run cite cannot excuse a debt close (decision debt-close-runs-retire)"


def sh(cwd, *cmd):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    assert r.returncode == 0, (cmd, r.stdout, r.stderr)
    return r.stdout.strip()


def put(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def debt(retire):
    return "# A debt\n\n- **What.** %s\n- **Where.** None.\n- **Decision.** none\n- **Retire.** %s\n" % (WHAT, retire)


def retire_naming(*spans):
    """A Retire line that names each span in backticks, in order, as a debt's Retire does."""
    return "Delete the old helper. Check: " + " and ".join("`%s`" % s for s in spans) + "."


def pairs(findings):
    return sorted((f.slug, f.kind) for f in findings)


class Runs:
    """A fake run_state: each call records its URL, then answers with the pair given, or raises the error given."""

    def __init__(self, answer):
        self.answer, self.urls = answer, []

    def __call__(self, url):
        self.urls.append(url)
        if isinstance(self.answer, BaseException):
            raise self.answer
        return self.answer


class Case(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp(prefix="case-", dir=RUN)
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.marks = os.path.join(self.folder, "marks.txt")
        patch = unittest.mock.patch.dict(os.environ, {"RETIRE_MARKS": self.marks})
        patch.start()
        self.addCleanup(patch.stop)
        self.dir = self.base = self.head = None

    def repo(self, debts=None, folder="docs/debts", extras=None, rolled=True):
        """A repo whose base commit holds BASE, the debts ({name: Retire text}) in `folder`, and `extras` as its layout file.
        `rolled=False` drops the layout file, so the repo keeps its debts where the legacy map puts them."""
        self.dir = tempfile.mkdtemp(prefix="repo-", dir=self.folder)
        sh(self.dir, "git", "init", "-q", "-b", "main")
        files = dict(BASE)
        if not rolled:
            del files[".claude/layout-extras.json"]
        for name, retire in (debts or {}).items():
            files["%s/%s.md" % (folder, name)] = debt(retire)
        if extras is not None:
            files[".claude/layout-extras.json"] = json.dumps(extras) + "\n"
        for path, text in files.items():
            put(os.path.join(self.dir, path), text)
        sh(self.dir, "git", "add", "-A")
        sh(self.dir, "git", "commit", "-q", "-m", "base")
        self.base = self.head = sh(self.dir, "git", "rev-parse", "HEAD")

    def change(self, write=None, rm=(), mv=()):
        """Commit a head on the base: `write` ({path: text}), `rm` (paths), and `mv` ((from, to) pairs)."""
        for path, text in (write or {}).items():
            put(os.path.join(self.dir, path), text)
        for path in rm:
            sh(self.dir, "git", "rm", "-q", path)
        for src, dst in mv:
            os.makedirs(os.path.dirname(os.path.join(self.dir, dst)), exist_ok=True)
            sh(self.dir, "git", "mv", src, dst)
        sh(self.dir, "git", "add", "-A")
        sh(self.dir, "git", "commit", "-q", "-m", "head")
        self.head = sh(self.dir, "git", "rev-parse", "HEAD")

    def owed(self, pr_body=""):
        """owed_cites() for this case's PR. A missing function is a named red: a cite the queue run would miss goes unsaid without it."""
        self.assertTrue(hasattr(D, "owed_cites"), "check_debt_retire has no owed_cites(): nothing says before the merge queue which Retire-run cite a close lacks")
        return D.owed_cites(self.dir, self.base, self.head, pr_body)

    def owed_one(self, pr_body, slug):
        """The one line owed_cites() gives, which must name `slug`, the line to write and where it goes."""
        owed = self.owed(pr_body)
        self.assertEqual(len(owed or []), 1, "the closes that owe a cite are not one: %r" % owed)
        self.assertIn("Retire-run: %s -- " % slug, owed[0], "the line does not give the cite to write for the closed debt")
        self.assertIn("last paragraph", owed[0], "the line does not say where the cite goes")
        return owed[0]

    def findings(self, head=None, pr_body="", run_state=None):
        return D.check(self.dir, self.base, head=head or self.head, pr_body=pr_body, run_state=run_state)

    def ran(self):
        """(script name, working folder) for each fixture script that ran, in the order it ran."""
        try:
            with open(self.marks, encoding="utf-8") as f:
                return [tuple(line.split(" ", 1)) for line in f.read().splitlines()]
        except FileNotFoundError:
            return []

    def named_ran(self):
        """(case, argv) for each NAMED_SUITE case that ran, in order: argv is the names its process was started with, comma-joined ('' for a whole-file run)."""
        return [tuple(head.split("@", 1)) for head, _ in self.ran() if "@" in head]

    def layout_elsewhere(self):
        """The layout as a repo whose origin is fixture/elsewhere sees it: legacy-repos keeps its debts in records/debts."""
        patch = unittest.mock.patch.multiple(layout, repo_name=lambda root: "fixture/elsewhere",
                                             legacy_repos=lambda: {"fixture/elsewhere": {"debts": "records/debts"}})
        patch.start()
        self.addCleanup(patch.stop)

    def cli(self, env=None):
        """The CLI on this repo. The runner's own GITHUB_EVENT_PATH never reaches a case: `env` adds the variables a case sets."""
        child = {k: v for k, v in os.environ.items() if k != "GITHUB_EVENT_PATH"}
        child.update(env or {})
        return subprocess.run([sys.executable, os.path.join(HERE, "check_debt_retire.py"), "--upstream", self.base, "--head", self.head],
                              cwd=self.dir, capture_output=True, text=True, env=child)

    def tools_only(self, *tools):
        """A folder that holds the named tools and no others, for a PATH: a case names what can run, and nothing else can.
        On Windows a link keeps the real program's `.exe` name, since a start by name finds only that. The loader finds a
        program's DLLs beside the file it starts, so each DLL of the program's folder is linked too. `python3` there is this
        run's interpreter: its WindowsApps alias cannot be linked."""
        bindir = tempfile.mkdtemp(prefix="bin-", dir=self.folder)
        for tool in tools:
            if os.name != "nt":
                os.symlink(shutil.which(tool), os.path.join(bindir, tool))
                continue
            real = sys.executable if tool == "python3" else shutil.which(tool)
            os.symlink(real, os.path.join(bindir, tool + os.path.splitext(real)[1]))
            for name in os.listdir(os.path.dirname(real)):
                dll = os.path.join(os.path.dirname(real), name)
                if name.lower().endswith(".dll") and not os.path.lexists(os.path.join(bindir, name)):
                    os.symlink(dll, os.path.join(bindir, name))
        return bindir

    def no_node(self):
        """PATH holds git and python3 alone: node is not found, so a .mjs check cannot run, and a .py check still can."""
        patch = unittest.mock.patch.dict(os.environ, {"PATH": self.tools_only("git", "python3")})
        patch.start()
        self.addCleanup(patch.stop)

    def statuses(self):
        """The git status letter of each path from base to head, with rename detection on, as git pairs them."""
        return [line.split("\t")[0][0] for line in sh(self.dir, "git", "diff", "--name-status", "-M", self.base, self.head).splitlines()]


class Isolated(Case):
    """An isolated run (the merge tool and the CLI) gives the scratch worktree the checkout's installed packages (decision debt-close-runs-retire)."""

    NEEDS_DEPS = ("import os, sys\n"
                  "sys.exit(0 if os.path.isdir(os.path.join('node_modules', 'marker')) else 1)\n")

    def deps_repo(self, nested=False):
        retire = "Delete the helper. Check: `tests/test_deps.py`" + (" and `tests/test_deps_sub.py`." if nested else ".")
        self.repo(debts={"d-deps": retire})
        self.change(write={"tests/test_deps.py": self.NEEDS_DEPS, "package.json": "{}\n", ".gitignore": "node_modules/\n",
                           **({"sub/package.json": "{}\n", "tests/test_deps_sub.py": self.NEEDS_DEPS.replace("'node_modules'", "'sub', 'node_modules'")}
                              if nested else {})})
        self.base = self.head
        self.change(rm=["docs/debts/d-deps.md"])
        for pre in ("", "sub") if nested else ("",):
            put(os.path.join(self.dir, pre, "node_modules", "marker", "x"), "x")

    def isolated(self, where=None):
        return D.check(where or self.dir, self.base, head=self.head, isolate=True)

    def fresh_worktree(self):
        """A detached worktree of the head with no node_modules of its own: the shape the merge tool runs a Retire check in."""
        wt = os.path.join(self.folder, "wt")
        sh(self.dir, "git", "worktree", "add", "-q", "--detach", wt, self.head)
        self.addCleanup(sh, self.dir, "git", "worktree", "remove", "--force", wt)
        return wt

    def test_i1_installed_packages_reach_the_scratch_worktree(self):
        self.deps_repo()
        self.assertEqual(pairs(self.isolated()), [], "a scratch run did not see the checkout's node_modules")

    def test_i2_a_nested_package_folder_gets_its_packages_too(self):
        self.deps_repo(nested=True)
        self.assertEqual(pairs(self.isolated()), [], "a nested node_modules did not reach the scratch worktree")

    def test_i2b_a_nested_package_folder_without_packages_is_red(self):
        self.deps_repo(nested=True)
        shutil.rmtree(os.path.join(self.dir, "sub", "node_modules"))
        self.assertEqual(pairs(self.isolated()), [("d-deps", "red")], "the nested test passed without sub/node_modules")

    def test_i3_a_checkout_with_no_packages_still_runs_the_test_and_it_is_red(self):
        self.deps_repo()
        shutil.rmtree(os.path.join(self.dir, "node_modules"))
        self.assertEqual(pairs(self.isolated()), [("d-deps", "red")], "a test that fails with no packages stopped being red")

    def test_i4_a_real_red_test_stays_red_with_packages_linked(self):
        self.repo(debts={"d-fail": FAIL})
        self.change(write={"package.json": "{}\n", ".gitignore": "node_modules/\n"}, rm=["docs/debts/d-fail.md"])
        put(os.path.join(self.dir, "node_modules", "marker", "x"), "x")
        self.assertEqual(pairs(self.isolated()), [("d-fail", "red")], "linking packages hid a failing test")

    def test_i5_the_scratch_link_does_not_remove_the_checkouts_packages(self):
        self.deps_repo()
        self.isolated()
        self.assertTrue(os.path.isfile(os.path.join(self.dir, "node_modules", "marker", "x")), "cleanup deleted the real node_modules")

    def test_i6_a_fresh_worktree_of_an_installed_checkout_gets_the_checkouts_packages(self):
        self.deps_repo()
        wt = self.fresh_worktree()
        self.assertFalse(os.path.lexists(os.path.join(wt, "node_modules")), "scope: the fresh worktree already has node_modules")
        self.assertEqual(pairs(self.isolated(wt)), [], "a fresh worktree did not reach the installed checkout's node_modules")

    def test_i6b_a_fresh_worktree_with_no_packages_anywhere_is_red(self):
        self.deps_repo()
        shutil.rmtree(os.path.join(self.dir, "node_modules"))
        wt = self.fresh_worktree()
        self.assertFalse(os.path.lexists(os.path.join(self.dir, "node_modules")), "scope: the checkout still has node_modules")
        self.assertEqual(pairs(self.isolated(wt)), [("d-deps", "red")], "a test with no packages anywhere stopped being red")

    def test_i6c_the_worktrees_own_packages_win_over_the_checkouts(self):
        self.deps_repo()
        wt = self.fresh_worktree()
        os.makedirs(os.path.join(wt, "node_modules"))  # wt's own install, without the marker
        self.assertFalse(os.path.exists(os.path.join(wt, "node_modules", "marker")), "scope: wt's own install has the marker")
        self.assertEqual(pairs(self.isolated(wt)), [("d-deps", "red")], "the checkout's packages replaced the worktree's own")

    def test_i6d_a_real_red_test_in_a_fresh_worktree_stays_red(self):
        self.repo(debts={"d-fail": FAIL})
        self.change(write={"package.json": "{}\n", ".gitignore": "node_modules/\n"}, rm=["docs/debts/d-fail.md"])
        put(os.path.join(self.dir, "node_modules", "marker", "x"), "x")
        wt = self.fresh_worktree()
        self.assertFalse(os.path.lexists(os.path.join(wt, "node_modules")), "scope: the fresh worktree already has node_modules")
        self.assertEqual(pairs(self.isolated(wt)), [("d-fail", "red")], "linking packages hid a failing test")

    def test_i7_a_relative_checkout_path_links_the_packages(self):
        self.deps_repo()
        here = os.getcwd()
        os.chdir(self.dir)
        self.addCleanup(os.chdir, here)
        self.assertTrue(os.path.isfile(os.path.join("node_modules", "marker", "x")), "scope: the checkout has no packages")
        self.assertEqual(pairs(self.isolated(".")), [], "a relative checkout path linked node_modules to itself")

    def test_i8_a_link_that_will_not_go_leaves_the_scratch_tree_and_the_packages(self):
        self.deps_repo()
        with unittest.mock.patch.object(D, "unlink_dir", return_value=False):
            with D.scratch(self.dir, self.head) as tree:
                pass
        link = os.path.join(tree, "node_modules")
        self.addCleanup(shutil.rmtree, os.path.dirname(tree), True)
        self.addCleanup(D.unlink_dir, link)  # runs first: the real link goes before the recursive delete
        self.assertTrue(os.path.isdir(tree), "scratch deleted its tree while a link stayed")
        self.assertTrue(os.path.isfile(os.path.join(self.dir, "node_modules", "marker", "x")), "the checkout's packages lost a file while a link stayed")


class Closes(Case):
    """A debt file deleted between base and head is a close, and its Retire check runs on the head."""

    def test_1_a_deleted_debt_whose_retire_names_a_passing_test_runs_it_and_passes(self):
        self.repo(debts={"d-pass": PASS})
        self.change(rm=["docs/debts/d-pass.md"])
        found = self.findings()
        self.assertEqual(self.ran(), [("test_pass.py", self.dir)], "the close's Retire check did not run in the head folder")
        self.assertEqual(pairs(found), [], "a passing Retire check gave a finding")
        os.remove(self.marks)
        self.assertEqual(self.owed(), [], "a close whose Retire names a runnable check was asked for a cite")
        self.assertEqual(self.ran(), [], "asking which cites are owed ran a Retire check")

    def test_2_a_deleted_debt_whose_retire_names_a_failing_test_is_red(self):
        self.repo(debts={"d-fail": FAIL})
        self.change(rm=["docs/debts/d-fail.md"])
        found = self.findings()
        self.assertEqual(self.ran(), [("test_fail.py", self.dir)], "the failing Retire check did not run in the head folder")
        self.assertEqual(pairs(found), [("d-fail", "red")], "a failing Retire check gave no red finding")

    def red_text(self, *lines):
        """The finding's text for a suite that prints `lines` and exits 1."""
        self.repo(debts={"d-red": retire_naming("tests/test_red.py")})
        self.change(write={"tests/test_red.py": "import sys\nprint(%r)\nsys.exit(1)\n" % "\n".join(lines)}, rm=["docs/debts/d-red.md"])
        found = self.findings()
        self.assertEqual(pairs(found), [("d-red", "red")], "scope: the failing suite gave no red finding")
        return found[0].text

    # The line forms are hooks/test_guard.py's FAIL case line and unittest's ERROR heading; SKIP lines end a guard run.
    SKIPS = ["SKIP  opt-in row %d" % i for i in range(8)]

    def test_2b_a_red_suite_reports_its_failing_lines_first(self):
        fail = "FAIL  allow (want deny )  [Bash       ] the case that broke  (at s1:2, input: x)"
        error = "ERROR: test_other (__main__.Other.test_other)"
        text = self.red_text("PASS  deny", fail, error, *self.SKIPS, "test_guard FAIL: 1 of 9 cases wrong, 8 skipped")
        self.assertIn("exited 1: " + fail, text, "the first failing line does not lead the finding: %s" % text)
        self.assertIn(error, text, "an ERROR line is missing from the finding: %s" % text)

    def test_2c_many_failing_lines_stay_bounded(self):
        fails = ["FAIL  case %03d %s" % (i, "x" * 150) for i in range(200)]
        text = self.red_text(*fails, *self.SKIPS)
        self.assertIn("exited 1: FAIL  case 000 ", text, "the first failing line does not lead the finding: %s" % text[:600])
        self.assertLess(len(text), 5000, "200 long failing lines are not bounded")

    def test_2d_a_red_suite_with_no_failing_line_reports_its_last_lines(self):
        text = self.red_text("early", "a FAIL inside a line", "Traceback", "ValueError: the last line")
        self.assertIn("ValueError: the last line", text, "with no FAIL or ERROR line the last lines are not shown: %s" % text)

    def test_3_a_retire_check_whose_interpreter_is_not_on_path_is_unknown_not_red(self):
        self.repo(debts={"d-mjs": "Delete the old helper. Check: `tests/test_pass.mjs`."})
        self.no_node()
        self.change(rm=["docs/debts/d-mjs.md"])
        self.assertEqual(pairs(self.findings()), [("d-mjs", "unknown")], "a missing interpreter did not read as unknown")

    def test_13_a_span_that_cannot_run_is_unknown_even_before_a_passing_span(self):
        self.repo(debts={"d-two": "Delete the old helper. Check: `tests/test_pass.mjs` then `tests/test_pass.py`."})
        self.no_node()
        self.change(rm=["docs/debts/d-two.md"])
        found = self.findings()
        self.assertEqual(self.ran(), [("test_pass.py", self.dir)], "the passing span after the unrunnable one did not run")
        self.assertEqual(pairs(found), [("d-two", "unknown")], "a later passing span hid the unknown of an earlier span")

    def test_13b_a_span_that_cannot_run_after_a_passing_span_is_unknown(self):
        self.repo(debts={"d-two": "Delete the old helper. Check: `tests/test_pass.py` then `tests/test_pass.mjs`."})
        self.no_node()
        self.change(rm=["docs/debts/d-two.md"])
        found = self.findings()
        self.assertEqual(self.ran(), [("test_pass.py", self.dir)], "the passing span before the unrunnable one did not run")
        self.assertEqual(pairs(found), [("d-two", "unknown")], "an unrunnable span after a passing one did not read as unknown")

    def test_4_a_prose_only_retire_is_prose_and_holds_the_retire_text(self):
        self.repo(debts={"d-prose": PROSE})
        self.change(rm=["docs/debts/d-prose.md"])
        found = self.findings()
        self.assertEqual(self.ran(), [], "a prose Retire ran a script")
        self.assertEqual(pairs(found), [("d-prose", "prose")], "a prose Retire gave no prose finding")
        self.assertIn(PROSE, found[0].text, "the prose finding does not hold the Retire text it read")

    def test_4b_a_retire_naming_a_path_that_is_not_a_test_is_prose(self):
        self.repo(debts={"d-config": "Delete the old helper. Check: `.claude/layout-extras.json`."})
        self.change(rm=["docs/debts/d-config.md"])
        found = self.findings()
        self.assertEqual(self.ran(), [], "a non-test path ran")
        self.assertEqual(pairs(found), [("d-config", "prose")])

    def test_4c_a_retire_naming_a_test_the_pr_deletes_is_prose(self):
        self.repo(debts={"d-gone": PASS})
        self.change(rm=["docs/debts/d-gone.md", "tests/test_pass.py"])
        found = self.findings()
        self.assertEqual(self.ran(), [], "a test the head no longer tracks ran")
        self.assertEqual(pairs(found), [("d-gone", "prose")])

    def test_4d_a_lone_backtick_in_retire_prose_does_not_swallow_the_real_span(self):
        self.repo(debts={"d-tick": "Mind the lone ` mark. Check: `tests/test_pass.py`."})
        self.change(rm=["docs/debts/d-tick.md"])
        found = self.findings()
        self.assertEqual(self.ran(), [("test_pass.py", self.dir)], "the real span after a lone backtick did not run")
        self.assertEqual(pairs(found), [], "a lone backtick made the Retire read as prose")

    def test_5_a_rename_inside_the_debts_folder_runs_nothing(self):
        self.repo(debts={"d-fail": FAIL})
        self.change(mv=[("docs/debts/d-fail.md", "docs/debts/d-fail-renamed.md")])
        found = self.findings()
        self.assertEqual(self.ran(), [], "a rename inside the folder ran a Retire check")
        self.assertEqual(pairs(found), [])

    def test_5b_a_prose_debt_renamed_in_the_folder_with_its_retire_unchanged_owes_no_cite(self):
        self.repo(debts={"d-old": PROSE})
        self.change(mv=[("docs/debts/d-old.md", "docs/debts/d-new.md")])
        self.assertEqual(self.statuses(), ["R"], "git did not pair the new debt with the old one, so the case proves nothing")
        self.assertFalse(self.owed(), "a rename that is no close was asked for a cite")

    def test_6_a_rename_out_of_the_debts_folder_runs_the_check(self):
        self.repo(debts={"d-fail": FAIL})
        self.change(mv=[("docs/debts/d-fail.md", "docs/archive/d-fail.md")])
        found = self.findings()
        self.assertEqual(self.ran(), [("test_fail.py", self.dir)], "a rename out of the folder did not run its Retire check")
        self.assertEqual(pairs(found), [("d-fail", "red")])

    def test_6b_a_rename_out_reads_the_retire_text_of_the_base(self):
        self.repo(debts={"d-fail": FAIL})
        self.change(write={"docs/archive/d-fail.md": debt(PASS)}, rm=["docs/debts/d-fail.md"])  # the head rewrites Retire to a passing test
        found = self.findings()
        self.assertEqual(self.ran(), [("test_fail.py", self.dir)], "the head's Retire text ran, not the base's")
        self.assertEqual(pairs(found), [("d-fail", "red")])

    def test_7_two_debts_deleted_in_one_diff_both_run_and_one_red_is_enough(self):
        self.repo(debts={"d-ok": PASS, "d-bad": FAIL})
        self.change(rm=["docs/debts/d-ok.md", "docs/debts/d-bad.md"])
        found = self.findings()
        self.assertEqual(sorted(self.ran()), [("test_fail.py", self.dir), ("test_pass.py", self.dir)], "not both Retire checks ran")
        self.assertEqual(pairs(found), [("d-bad", "red")])

    def test_7b_of_two_prose_debts_closed_with_one_cited_only_the_other_owes_a_cite(self):
        self.repo(debts={"d-cited": PROSE, "d-other": PROSE})
        self.change(rm=["docs/debts/d-cited.md", "docs/debts/d-other.md"])
        line = self.owed_one("Retire-run: d-cited -- %s\n" % RUN_URL, "d-other")
        self.assertNotIn("d-cited", line, "the cited debt is named too")

    def test_8a_the_debts_folder_is_the_one_the_layout_names(self):
        self.layout_elsewhere()
        self.repo(debts={"d-fail": FAIL}, folder="records/debts", extras={"kinds": {"debts": {"path": "records/debts"}}, "rolled-out": True})
        self.change(rm=["records/debts/d-fail.md"])
        found = self.findings()
        self.assertEqual(self.ran(), [("test_fail.py", self.dir)], "a debt in the layout's debts folder did not run its check")
        self.assertEqual(pairs(found), [("d-fail", "red")])

    def test_8b_the_default_debts_folder_is_not_read_where_the_layout_moves_it(self):
        self.layout_elsewhere()
        self.repo(debts={"decoy": FAIL}, folder="docs/debts", extras={"kinds": {"debts": {"path": "records/debts"}}, "rolled-out": True})
        self.change(rm=["docs/debts/decoy.md"])
        found = self.findings()
        self.assertEqual(self.ran(), [], "a file in the default folder ran a check though the layout moves debts")
        self.assertEqual(pairs(found), [])

    def test_9_readme_and_notes_are_not_debts(self):
        self.repo()
        self.change(rm=["docs/debts/README.md", "docs/debts/notes.md"])
        found = self.findings()
        self.assertEqual(self.ran(), [], "deleting README or notes ran a Retire check")
        self.assertEqual(pairs(found), [])

    def test_10_the_cli_exits_1_on_a_finding_and_0_otherwise(self):
        self.repo(debts={"d-fail": FAIL})
        self.change(rm=["docs/debts/d-fail.md"])
        red = self.cli()
        self.assertEqual(red.returncode, 1, "CLI on a red close: " + red.stdout + red.stderr)
        self.assertIn("d-fail", red.stdout, "the CLI does not name the debt it refused")
        self.repo(debts={"d-pass": PASS})
        self.change(rm=["docs/debts/d-pass.md"])
        green = self.cli()
        self.assertEqual(green.returncode, 0, "CLI on a green close: " + green.stdout + green.stderr)

    def test_11_a_pr_that_closes_no_debt_has_no_finding_and_runs_nothing(self):
        self.repo(debts={"d-fail": FAIL})
        self.change(write={"tests/test_pass.py": MARKED % 0 + "# touched\n"})
        found = self.findings()
        self.assertEqual(self.ran(), [], "a PR with no debt change ran a check")
        self.assertEqual(pairs(found), [])
        self.assertIsNone(self.owed(), "a PR that closes no debt did not read as None")

    def test_12_a_debt_edited_in_place_is_not_a_close(self):
        self.repo(debts={"d-fail": FAIL})
        self.change(write={"docs/debts/d-fail.md": debt(PASS)})
        found = self.findings()
        self.assertEqual(self.ran(), [], "an edited debt ran a Retire check")
        self.assertEqual(pairs(found), [])

    def test_14_a_rename_in_the_folder_whose_retire_changed_is_a_close_that_runs_the_base_retire(self):
        self.repo(debts={"d-fail": FAIL})
        self.change(write={"docs/debts/d-fail-b.md": debt(PASS)}, rm=["docs/debts/d-fail.md"])
        self.assertEqual(self.statuses(), ["R"], "git did not pair the new debt with the old one, so the case proves nothing")
        found = self.findings()
        self.assertEqual(self.ran(), [("test_fail.py", self.dir)], "the base Retire did not run for a debt whose Retire changed")
        self.assertEqual(pairs(found), [("d-fail", "red")], "a close by rename with a changed Retire gave no red finding")

    def test_14b_a_prose_debt_renamed_with_a_changed_retire_owes_a_cite_under_its_old_slug(self):
        self.repo(debts={"d-old": PROSE})
        self.change(write={"docs/debts/d-new.md": debt(PROSE + " Ask first.")}, rm=["docs/debts/d-old.md"])
        self.assertEqual(self.statuses(), ["R"], "git did not pair the new debt with the old one, so the case proves nothing")
        self.assertNotIn("d-new", self.owed_one("Summary.\n", "d-old"), "the cite is asked under the new slug")

    def test_15_a_repo_without_rolled_out_extras_is_read_at_docs_debts(self):
        self.repo(debts={"d-fail": FAIL}, rolled=False)
        self.change(rm=["docs/debts/d-fail.md"])
        found = self.findings()
        self.assertEqual(self.ran(), [("test_fail.py", self.dir)], "a debt at docs/debts in an unrolled repo did not run its check")
        self.assertEqual(pairs(found), [("d-fail", "red")])

    def test_16_the_retire_text_is_read_at_the_base_tip_not_the_fork_point(self):
        self.repo(debts={"d-moved": PROSE})  # the fork point: the debt names no runnable check
        sh(self.dir, "git", "checkout", "-q", "-b", "pr")
        self.change(rm=["docs/debts/d-moved.md"])  # the PR closes the debt
        pr = self.head
        sh(self.dir, "git", "checkout", "-q", "main")
        put(os.path.join(self.dir, "docs/debts/d-moved.md"), debt(FAIL))  # the base edits the Retire after the fork
        sh(self.dir, "git", "add", "-A")
        sh(self.dir, "git", "commit", "-q", "-m", "base: the Retire names a test")
        self.base = sh(self.dir, "git", "rev-parse", "HEAD")
        sh(self.dir, "git", "checkout", "-q", "pr")
        self.head = pr
        found = self.findings()
        self.assertEqual(self.ran(), [("test_fail.py", self.dir)], "the Retire of the base tip did not run")
        self.assertEqual(pairs(found), [("d-moved", "red")], "the Retire of the fork point was read, not the base tip's")
        origin, base = self.dir, self.base

        def clone(name):
            """A `filter: blob:none` clone of the PR head that holds the fork point's debt file, not the base tip's."""
            self.dir = os.path.join(self.folder, name)
            _test_blobless.blobless_clone(origin, self.dir)
            sh(self.dir, "git", "cat-file", "blob", "%s^:docs/debts/d-moved.md" % base)

        clone("clone-reachable")
        self.assertEqual(self.owed(), [], "the control, a blobless clone whose origin answers, did not read the base tip's Retire")
        clone("clone-cut")
        _test_blobless.cut_origin(self.dir)
        with self.assertRaises(D.Unknown, msg="the base tip holds the debt and its file cannot be fetched, yet the fork point's older Retire judged the close"):
            self.owed()
        # A base tip that lacks the file is not a failed read: the fork point's Retire judges, even with no origin.
        sh(origin, "git", "checkout", "-q", "main")
        sh(origin, "git", "rm", "-q", "docs/debts/d-moved.md")
        sh(origin, "git", "commit", "-q", "-m", "base: the debt file is gone")
        self.base = sh(origin, "git", "rev-parse", "HEAD")
        sh(origin, "git", "checkout", "-q", "pr")
        self.dir = os.path.join(self.folder, "clone-gone")
        _test_blobless.blobless_clone(origin, self.dir)
        sh(self.dir, "git", "cat-file", "blob", "%s~2:docs/debts/d-moved.md" % self.base)
        _test_blobless.cut_origin(self.dir)
        self.owed_one("", "d-moved")

    def test_n1_a_named_case_runs_alone_and_no_other_case_of_its_file_runs(self):
        self.repo(debts={"d-one": retire_naming("tests/test_named.py::Good.test_one")})
        self.change(write={"tests/test_named.py": NAMED_SUITE}, rm=["docs/debts/d-one.md"])
        found = self.findings()
        self.assertEqual(self.named_ran(), [("Good.test_one", "Good.test_one")], "the named case did not run alone: it ran no case, or another case of its file ran")
        self.assertEqual(pairs(found), [], "a passing named case gave a finding")

    def test_n2_a_class_span_runs_that_class_and_no_other(self):
        self.repo(debts={"d-class": retire_naming("tests/test_named.py::Bad")})
        self.change(write={"tests/test_named.py": NAMED_SUITE}, rm=["docs/debts/d-class.md"])
        found = self.findings()
        self.assertEqual(self.named_ran(), [("Bad.test_fail", "Bad")], "the class span did not run exactly its class's case")
        self.assertEqual(pairs(found), [("d-class", "red")], "the failing class gave no red finding")

    def test_n3a_a_named_case_that_fails_is_red(self):
        self.repo(debts={"d-bad": retire_naming("tests/test_named.py::Bad.test_fail")})
        self.change(write={"tests/test_named.py": NAMED_SUITE}, rm=["docs/debts/d-bad.md"])
        found = self.findings()
        self.assertEqual(self.named_ran(), [("Bad.test_fail", "Bad.test_fail")], "scope: the named failing case did not run alone")
        self.assertEqual(pairs(found), [("d-bad", "red")], "a named case that fails gave no red finding")
        self.assertIn("FAIL: test_fail (", found[0].text, "the finding does not name the failing case: %s" % found[0].text)

    def test_n3b_a_named_method_that_does_not_exist_is_red_not_unknown(self):
        self.repo(debts={"d-nomethod": retire_naming("tests/test_named.py::Bad.test_nope")})
        self.change(write={"tests/test_named.py": NAMED_SUITE}, rm=["docs/debts/d-nomethod.md"])
        found = self.findings()
        self.assertEqual(pairs(found), [("d-nomethod", "red")], "a named method that does not exist did not read as red")
        self.assertIn("Bad.test_nope", found[0].text, "the finding does not name the missing method: %s" % found[0].text)

    def test_n3c_a_named_class_that_does_not_exist_is_red_not_unknown(self):
        self.repo(debts={"d-noclass": retire_naming("tests/test_named.py::Nope.test_one")})
        self.change(write={"tests/test_named.py": NAMED_SUITE}, rm=["docs/debts/d-noclass.md"])
        found = self.findings()
        self.assertEqual(pairs(found), [("d-noclass", "red")], "a named class that does not exist did not read as red")
        self.assertIn("Nope.test_one", found[0].text, "the finding does not name the missing class: %s" % found[0].text)

    def test_n4_two_named_cases_of_one_file_run_in_their_own_processes_and_one_red_is_red(self):
        self.repo(debts={"d-two": retire_naming("tests/test_named.py::Good.test_one", "tests/test_named.py::Bad.test_fail")})
        self.change(write={"tests/test_named.py": NAMED_SUITE}, rm=["docs/debts/d-two.md"])
        found = self.findings()
        self.assertEqual(sorted(self.named_ran()), [("Bad.test_fail", "Bad.test_fail"), ("Good.test_one", "Good.test_one")],
                         "each named case did not run once, in its own process")
        self.assertEqual(pairs(found), [("d-two", "red")], "one red named case did not make the close red")

    def test_n5_a_whole_file_span_and_a_named_span_in_one_retire_both_run(self):
        self.repo(debts={"d-mix": retire_naming("tests/test_pass.py", "tests/test_named.py::Good.test_one")})
        self.change(write={"tests/test_named.py": NAMED_SUITE}, rm=["docs/debts/d-mix.md"])
        found = self.findings()
        self.assertIn(("test_pass.py", self.dir), self.ran(), "scope: the whole-file span did not run in the head folder")
        self.assertEqual(self.named_ran(), [("Good.test_one", "Good.test_one")], "the named span did not run its case alone, beside the whole-file span")
        self.assertEqual(pairs(found), [], "a passing whole-file span and a passing named span gave a finding")

    def test_n6_a_named_case_that_only_skips_is_unknown_never_pass(self):
        self.repo(debts={"d-skip": retire_naming("tests/test_named.py::Skip.test_skipped")})
        self.change(write={"tests/test_named.py": NAMED_SUITE}, rm=["docs/debts/d-skip.md"])
        found = self.findings()
        self.assertEqual(pairs(found), [("d-skip", "unknown")], "a named case that only skipped did not read as unknown: %s" % [f.text for f in found])
        self.assertIn("Skip.test_skipped", found[0].text, "the finding does not name the skipped case: %s" % found[0].text)

    def test_n7_a_named_span_in_a_file_with_no_unittest_main_is_red_and_says_it_cannot_run_one_case(self):
        self.repo(debts={"d-nomain": retire_naming("tests/test_nomain.py::Good.test_one")})
        self.change(write={"tests/test_nomain.py": NOMAIN_SUITE}, rm=["docs/debts/d-nomain.md"])
        found = self.findings()
        self.assertEqual(pairs(found), [("d-nomain", "red")], "a named span in a file with no unittest.main( did not read as red")
        self.assertRegex(found[0].text, r"cannot run (?:one|a single) case", "the finding does not say the file cannot run one case: %s" % found[0].text)

    def named_in_fake_main(self, slug, suite):
        """The finding for a named span on `suite`, a file whose `unittest.main(` text is not a call."""
        self.repo(debts={slug: retire_naming("tests/test_fake.py::Good.test_one")})
        self.change(write={"tests/test_fake.py": suite}, rm=["docs/debts/%s.md" % slug])
        found = self.findings()
        self.assertEqual(pairs(found), [(slug, "red")], "a named span on a file whose main call is only text did not read as red")
        self.assertRegex(found[0].text, r"ran no case", "the finding does not say that no case ran: %s" % found[0].text)

    def test_n7b_the_main_call_only_in_a_comment_is_red_ran_no_case(self):
        self.named_in_fake_main("d-comment", NOMAIN_SUITE + "# unittest.main()\n")

    def test_n7c_the_main_call_only_in_a_docstring_is_red_ran_no_case(self):
        self.named_in_fake_main("d-docstring", NOMAIN_SUITE + '"""Run it with unittest.main( from a shell."""\n')

    def test_n7d_the_main_call_only_in_a_string_is_red_ran_no_case(self):
        self.named_in_fake_main("d-string", NOMAIN_SUITE + "HINT = 'unittest.main('\n")

    def test_n7e_a_summary_line_printed_by_the_case_itself_does_not_hide_the_real_one(self):
        noisy = NAMED_SUITE.replace("        mark('Good.test_one')\n",
                                    "        mark('Good.test_one')\n"
                                    "        sys.stderr.write('Ran 0 tests in 0.1s\\n\\nOK (skipped=0)\\n')\n", 1)
        self.repo(debts={"d-noisy": retire_naming("tests/test_noisy.py::Good.test_one")})
        self.change(write={"tests/test_noisy.py": noisy}, rm=["docs/debts/d-noisy.md"])
        self.assertEqual(pairs(self.findings()), [], "a case that printed its own `Ran 0 tests` line made a passing named run read as a finding")

    def test_n9_a_whole_file_span_silent_past_the_hang_value_is_unknown(self):
        self.repo(debts={"d-hang": retire_naming("tests/test_hang.py")})
        self.change(write={"tests/test_hang.py": "import threading\nthreading.Event().wait()\n"}, rm=["docs/debts/d-hang.md"])
        found = D.check(self.dir, self.base, self.head, 1)  # the 4th argument is the hang value in seconds: this span is silent, so it is stopped after 1 s
        self.assertEqual(pairs(found), [("d-hang", "unknown")], "a whole-file span silent past the hang value did not read as unknown")
        self.assertIn(_nowindow.HANG_WORDS, found[0].text, "the finding does not say the hang stop ended the silent span: %s" % found[0].text)

    def test_n8_a_named_span_that_is_not_a_runnable_span_is_prose_and_runs_nothing(self):
        debts = {
            "d-slash": retire_naming("tests/test_named.py::Good/test_one"),
            "d-double": retire_naming("tests/test_named.py::Good::test_one"),
            "d-space": retire_naming("tests/test_named.py::Good.test one"),
            "d-helper": retire_naming("tests/helper.py::Good.test_one"),
            "d-gone": retire_naming("tests/test_gone.py::Good.test_one"),
            "d-untracked": retire_naming("tests/test_untracked.py::Good.test_one"),
            "d-sh": retire_naming("tests/test_named.sh::Good.test_one"),
            "d-mjs": retire_naming("tests/test_named.mjs::Good.test_one"),
        }
        self.repo(debts=debts)
        self.change(write={"tests/test_named.py": NAMED_SUITE, "tests/helper.py": NAMED_SUITE, "tests/test_gone.py": NAMED_SUITE,
                           "tests/test_named.sh": NAMED_SUITE, "tests/test_named.mjs": NAMED_SUITE})
        self.base = self.head
        self.change(rm=["docs/debts/%s.md" % slug for slug in debts] + ["tests/test_gone.py"])
        put(os.path.join(self.dir, "tests/test_untracked.py"), NAMED_SUITE)  # on disk only, never committed
        tracked = sh(self.dir, "git", "ls-files").splitlines()
        self.assertIn("tests/test_named.py", tracked, "scope: the file the names point at is not tracked at head")
        self.assertIn("tests/helper.py", tracked, "scope: the non-test file is not tracked at head")
        self.assertNotIn("tests/test_untracked.py", tracked, "scope: the untracked file is tracked at head")
        found = self.findings()
        self.assertEqual(self.ran(), [], "a named span that is not a runnable span ran a file")
        self.assertEqual(pairs(found), sorted((slug, "prose") for slug in debts), "a named span that is not a runnable span was not prose")


class RetireRun(Case):
    """A debt closes with a `Retire-run: <slug> -- <run URL>` line in the PR body. The cited run must be green and on the PR
    head or a commit on top of it. A prose Retire is the case it exists for."""

    def closed_prose(self):
        self.repo(debts={"d-prose": PROSE})
        self.change(rm=["docs/debts/d-prose.md"])

    def test_r1_an_accepted_cite_clears_a_prose_debt_when_its_run_is_green_on_the_head(self):
        self.closed_prose()
        runs = Runs(("success", self.head))
        body = "Summary.\n\nRetire-run: d-prose -- %s\n\n%s" % (RUN_URL, ATTRIBUTION)
        found = self.findings(pr_body=body, run_state=runs)
        self.assertEqual(runs.urls, [RUN_URL], "the cited run was not read")
        self.assertEqual(pairs(found), [], "a green run on the PR head did not clear the prose debt")
        self.assertEqual(self.owed(body), [], "a cite in the last paragraph did not count")

    def test_r1d_a_cite_in_an_earlier_paragraph_is_owed_and_said_to_be_misplaced(self):
        self.closed_prose()
        line = self.owed_one("Retire-run: d-prose -- %s\n\nSummary.\n" % RUN_URL, "d-prose")
        self.assertIn("outside the last paragraph", line, "the line does not say that the cite stands in the wrong place")

    def test_r1b_a_green_run_on_a_commit_above_the_head_clears_the_prose_debt(self):
        self.closed_prose()
        pr_head = self.head
        self.change(write={"notes/after.txt": "later\n"})  # the run's commit: one on top of the PR head
        runs = Runs(("success", self.head))
        found = self.findings(head=pr_head, pr_body="Retire-run: d-prose -- %s\n" % RUN_URL, run_state=runs)
        self.assertEqual(runs.urls, [RUN_URL], "the cited run was not read")
        self.assertEqual(pairs(found), [], "a green run on a descendant of the PR head did not clear the debt")

    def test_r1c_a_session_url_line_after_the_attribution_does_not_hide_the_cite(self):
        self.closed_prose()
        plain = "Summary.\n\nRetire-run: d-prose -- %s\n\n%s\n" % (RUN_URL, ATTRIBUTION)
        self.assertEqual(pairs(self.findings(pr_body=plain, run_state=Runs(("success", self.head)))), [],
                         "scope: the body without the session URL line did not clear the prose debt")
        runs = Runs(("success", self.head))
        body = "Summary.\n\nRetire-run: d-prose -- %s\n\n%s\n\n%s\n" % (RUN_URL, ATTRIBUTION, SESSION_URL)
        found = self.findings(pr_body=body, run_state=runs)
        self.assertEqual(runs.urls, [RUN_URL], "a session URL line after the attribution hid the Retire-run cite")
        self.assertEqual(pairs(found), [], "a session URL line after the attribution left the prose debt standing")
        # As posted: the attribution line became the posting footer, below the session link.
        posted = "Summary.\n\nRetire-run: d-prose -- %s\n\n%s\n\n\n---\n_Generated by [Claude Code](https://claude.ai/code)_" % (RUN_URL, SESSION_URL)
        runs = Runs(("success", self.head))
        found = self.findings(pr_body=posted, run_state=runs)
        self.assertEqual(runs.urls, [RUN_URL], "a session URL line above the posted footer hid the Retire-run cite")
        self.assertEqual(pairs(found), [], "a session URL line above the posted footer left the prose debt standing")
        # The live body of pull request 5834 after an edit by REST, with the cite as the paragraph above its Session: line.
        live = ("**Smaller.** Lane lint keeps the failures it already found when its test selector crashes.\n\nRules checked: strict-run \u2014 no change\n\n"
                "Retire-run: d-prose -- %s\n\nSession: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc\n\n---\n_Generated by [Claude Code](https://claude.ai/code)_" % RUN_URL)
        runs = Runs(("success", self.head))
        found = self.findings(pr_body=live, run_state=runs)
        self.assertEqual(runs.urls, [RUN_URL], "the Session: line above the posted footer hid the Retire-run cite")
        self.assertEqual(pairs(found), [], "the Session: line above the posted footer left the prose debt standing")

    def test_r2_a_cite_of_a_failing_run_is_red(self):
        self.closed_prose()
        runs = Runs(("failure", self.head))
        found = self.findings(pr_body="Retire-run: d-prose -- %s\n" % RUN_URL, run_state=runs)
        self.assertEqual(pairs(found), [("d-prose", "red")], "a failing cited run did not refuse as red")

    def test_r3_a_cite_of_a_green_run_on_an_older_commit_is_red(self):
        self.closed_prose()
        runs = Runs(("success", self.base))  # the parent of the PR head: an ancestor, not a descendant
        found = self.findings(pr_body="Retire-run: d-prose -- %s\n" % RUN_URL, run_state=runs)
        self.assertEqual(pairs(found), [("d-prose", "red")], "a green run on an older commit cleared the debt")

    def test_r4_an_unreadable_cited_run_is_unknown(self):
        self.closed_prose()
        runs = Runs(RuntimeError("the run read failed: HTTP 502"))
        found = self.findings(pr_body="Retire-run: d-prose -- %s\n" % RUN_URL, run_state=runs)
        self.assertEqual(pairs(found), [("d-prose", "unknown")], "an unreadable cited run did not read as unknown")

    def test_r5_a_cite_inside_a_code_fence_is_ignored(self):
        self.closed_prose()
        runs = Runs(("success", self.head))
        body = "Summary.\n\n```\nRetire-run: d-prose -- %s\n```\n" % RUN_URL
        found = self.findings(pr_body=body, run_state=runs)
        self.assertEqual(runs.urls, [], "a cite inside a code fence was read")
        self.assertEqual(pairs(found), [("d-prose", "prose")], "a fenced cite cleared the prose debt")
        owed = self.owed(body)
        self.assertEqual(len(owed or []), 1, "scope: a fenced cite did not leave the debt owing one: %r" % owed)
        self.assertRegex(owed[0], r"(?i)code (block|fence)", "the line does not say that a cite in a code block does not count")
        self.assertNotIn("outside the last paragraph", owed[0], "a cite in the body's last block is said to stand outside the last paragraph")

    def test_r6_a_cite_inside_an_html_comment_is_ignored(self):
        self.closed_prose()
        runs = Runs(("success", self.head))
        found = self.findings(pr_body="Summary.\n\n<!-- Retire-run: d-prose -- %s -->\n" % RUN_URL, run_state=runs)
        self.assertEqual(runs.urls, [], "a cite inside an HTML comment was read")
        self.assertEqual(pairs(found), [("d-prose", "prose")], "a commented-out cite cleared the prose debt")

    def test_r7_the_cite_key_is_case_insensitive(self):
        self.closed_prose()
        runs = Runs(("success", self.head))
        found = self.findings(pr_body="Summary.\n\nretire-run: d-prose -- %s\n" % RUN_URL, run_state=runs)
        self.assertEqual(runs.urls, [RUN_URL], "a lower-case Retire-run key was not read")
        self.assertEqual(pairs(found), [], "a lower-case Retire-run key did not clear the prose debt")

    def test_r8_a_green_cited_run_clears_a_check_the_machine_cannot_run(self):
        self.repo(debts={"d-mjs": "Delete the old helper. Check: `tests/test_pass.mjs`."})
        self.no_node()
        self.change(rm=["docs/debts/d-mjs.md"])
        runs = Runs(("success", self.head))
        found = self.findings(pr_body="Retire-run: d-mjs -- %s\n" % RUN_URL, run_state=runs)
        self.assertEqual(runs.urls, [RUN_URL], "the cited run was not read")
        self.assertEqual(pairs(found), [], "a green cited run did not clear a check the machine cannot run")

    def test_r9_a_green_cited_run_does_not_clear_a_red_check(self):
        self.repo(debts={"d-fail": FAIL})
        self.change(rm=["docs/debts/d-fail.md"])
        runs = Runs(("success", self.head))
        found = self.findings(pr_body="Retire-run: d-fail -- %s\n" % RUN_URL, run_state=runs)
        self.assertEqual(self.ran(), [("test_fail.py", self.dir)], "the red check did not run in the head folder")
        self.assertEqual(pairs(found), [("d-fail", "red")], "a green cited run cleared a red check")

    def retired_of(self, body, run_state):
        """retired() for this case's PR. A missing function is a named red: no close can be excused without it."""
        self.assertTrue(hasattr(D, "retired"), NO_RETIRED)
        return D.retired(self.dir, self.base, head=self.head, pr_body=body, run_state=run_state)

    def test_r10_retired_returns_the_debt_path_for_a_green_cite_on_a_prose_retire(self):
        self.closed_prose()
        body = "Summary.\n\nRetire-run: d-prose -- %s\n" % RUN_URL
        self.assertEqual(self.findings(pr_body=body, run_state=Runs(("success", self.head))), [], "scope: the debt-close check clears it")
        runs = Runs(("success", self.head))
        self.assertEqual(set(self.retired_of(body, runs)), {"docs/debts/d-prose.md"}, "retired() does not name the closed debt")
        self.assertEqual(runs.urls, [RUN_URL], "the cited run was not read")

    def test_r11_retired_returns_nothing_for_a_red_runnable_retire_with_a_green_cite(self):
        self.repo(debts={"d-fail": FAIL})
        self.change(rm=["docs/debts/d-fail.md"])
        body = "Retire-run: d-fail -- %s\n" % RUN_URL
        self.assertEqual(pairs(self.findings(pr_body=body, run_state=Runs(("success", self.head)))), [("d-fail", "red")], "scope")
        self.assertEqual(self.retired_of(body, Runs(("success", self.head))), {})

    def test_r12_retired_returns_nothing_for_an_uncited_close(self):
        self.closed_prose()
        runs = Runs(("success", self.head))
        self.assertEqual(pairs(self.findings(run_state=runs)), [("d-prose", "prose")], "scope")
        self.assertEqual(self.retired_of("Summary.\n", runs), {})
        self.assertEqual(runs.urls, [], "a run was read with no cite")
        self.assertNotIn("outside the last paragraph", self.owed_one("Summary.\n", "d-prose"), "a body with no cite is said to hold a misplaced one")

    def test_r13_retired_returns_nothing_without_a_run_reader(self):
        self.closed_prose()
        body = "Retire-run: d-prose -- %s\n" % RUN_URL
        self.assertEqual(pairs(self.findings(pr_body=body)), [("d-prose", "unknown")], "scope")
        self.assertEqual(self.retired_of(body, None), {})


class Exit77(Case):
    """A runnable Retire span that exits 77 could not run here: its close reads unknown, never red, and a pass after it does not
    erase that. A green cite clears an unknown, so it clears this one too. Exits 0, 1, 2, 76 and 78 keep their readings.
    A .py span reads the same way. A .mjs span runs under `node --test`, which turns its exit 77 into exit 1: the 77 must still read
    unknown (test_x9), while a failing or passing node:test span keeps its red or pass (test_x10, test_x11).
    The cite that clears an unknown from a span that cannot start is test_r8 in RetireRun (decision debt-close-runs-retire)."""

    def close_scripts(self, scripts):
        """One debt per entry of `scripts`, {debt slug: (test file name, its text)}. Each debt's Retire names its test file; the head adds each file and deletes its debt."""
        self.repo(debts={slug: "Delete the old helper. Check: `tests/%s`." % name for slug, (name, _) in scripts.items()})
        self.change(write={"tests/%s" % name: text for name, text in scripts.values()}, rm=["docs/debts/%s.md" % slug for slug in scripts])

    def close_exits(self, codes, ext=".sh"):
        """One debt per exit code, `d-<code>`, whose Retire names `tests/test_exit_<code><ext>`. The head adds each script and deletes its debt."""
        self.close_scripts({"d-%d" % n: ("test_exit_%d%s" % (n, ext), EXIT_SCRIPTS[ext] % n) for n in codes})

    def names_ran(self):
        """The file names of the fixture scripts that ran, sorted: the scope each case asserts before its subject (P7)."""
        return sorted(name for name, _ in self.ran())

    def test_x1_a_retire_span_that_exits_77_reads_unknown_not_red(self):
        self.close_exits([77])
        found = self.findings()
        self.assertEqual(self.names_ran(), ["test_exit_77.sh"], "scope: the exit-77 Retire span did not run")
        self.assertEqual(pairs(found), [("d-77", "unknown")], "a Retire span that exits 77 did not read as unknown")

    def test_x1b_the_finding_for_exit_77_names_exit_77_or_that_it_could_not_run_here(self):
        self.close_exits([77])
        found = self.findings()
        self.assertEqual(self.names_ran(), ["test_exit_77.sh"], "scope: the exit-77 Retire span did not run")
        self.assertEqual(len(found), 1, "scope: the exit-77 close gave no finding")
        self.assertRegex(found[0].text, r"exit (?:code )?77|could not run here",
                         "the finding for exit 77 names neither exit 77 nor 'could not run here'")

    def test_x2_a_pass_after_a_span_that_exits_77_does_not_erase_the_unknown(self):
        self.repo(debts={"d-77": "Delete the old helper. Check: `tests/test_exit_77.sh` then `tests/test_pass.py`."})
        self.change(write={"tests/test_exit_77.sh": MARKED_SH % 77}, rm=["docs/debts/d-77.md"])
        found = self.findings()
        self.assertEqual(self.names_ran(), ["test_exit_77.sh", "test_pass.py"], "scope: the exit-77 span or the passing span after it did not run")
        self.assertEqual(pairs(found), [("d-77", "unknown")], "a passing span after an exit-77 span changed its unknown: %s" % [f.text for f in found])

    def test_x3_the_cli_refuses_the_close_of_an_exit_77_span_as_unknown(self):
        self.close_exits([77])
        res = self.cli()
        self.assertEqual(self.names_ran(), ["test_exit_77.sh"], "scope: the CLI did not run the exit-77 Retire span")
        self.assertEqual(res.returncode, 1, "CLI on a close whose Retire exits 77 did not exit 1: " + res.stdout + res.stderr)
        self.assertIn("FAIL (unknown): debt d-77", res.stdout, "the CLI did not refuse the exit-77 close as unknown: " + res.stdout)

    def test_x4_a_green_cite_clears_the_unknown_from_exit_77(self):
        self.close_exits([77])
        runs = Runs(("success", self.head))
        found = self.findings(pr_body="Retire-run: d-77 -- %s\n" % RUN_URL, run_state=runs)
        self.assertEqual(self.names_ran(), ["test_exit_77.sh"], "scope: the exit-77 Retire span did not run")
        self.assertEqual(pairs(found), [], "exit 77 reads red, so a green cite does not clear it")
        self.assertEqual(runs.urls, [RUN_URL], "the cited run was not read for the exit-77 close")

    def test_x5_control_exit_0_passes(self):
        self.close_exits([0])
        found = self.findings()
        self.assertEqual(self.names_ran(), ["test_exit_0.sh"], "scope: the exit-0 Retire span did not run")
        self.assertEqual(pairs(found), [], "a Retire span that exits 0 gave a finding")

    def test_x6_control_exit_1_reads_red(self):
        self.close_exits([1])
        found = self.findings()
        self.assertEqual(self.names_ran(), ["test_exit_1.sh"], "scope: the exit-1 Retire span did not run")
        self.assertEqual(pairs(found), [("d-1", "red")], "a Retire span that exits 1 did not read as red")

    def test_x7_control_exits_2_76_and_78_read_red(self):
        self.close_exits([2, 76, 78])
        found = self.findings()
        self.assertEqual(self.names_ran(), ["test_exit_2.sh", "test_exit_76.sh", "test_exit_78.sh"],
                         "scope: the Retire spans for exits 2, 76 and 78 did not all run")
        kinds = {f.slug: f.kind for f in found}
        for n in (2, 76, 78):
            self.assertEqual(kinds.get("d-%d" % n), "red", "a Retire span that exits %d did not read as red" % n)

    def test_x8_a_py_retire_span_that_exits_77_reads_unknown_not_red(self):
        self.close_exits([77], ext=".py")
        found = self.findings()
        self.assertEqual(self.names_ran(), ["test_exit_77.py"], "scope: the exit-77 .py Retire span did not run")
        self.assertEqual(pairs(found), [("d-77", "unknown")], "a .py Retire span that exits 77 did not read as unknown: %s" % [f.text for f in found])

    def test_x9_a_mjs_retire_span_that_exits_77_reads_unknown_not_red(self):
        self.close_exits([77], ext=".mjs")
        found = self.findings()
        self.assertEqual(self.names_ran(), ["test_exit_77.mjs"], "scope: the exit-77 .mjs Retire span did not run")
        self.assertEqual(pairs(found), [("d-77", "unknown")], "a .mjs Retire span that exits 77 did not read as unknown: %s" % [f.text for f in found])

    def test_x10_a_failing_mjs_node_test_span_reads_red(self):
        self.close_scripts({"d-node": ("test_node_fail.mjs", NODE_TEST % 2)})
        found = self.findings()
        self.assertEqual(self.names_ran(), ["test_node_fail.mjs"], "scope: the failing .mjs node:test span did not run")
        self.assertEqual(pairs(found), [("d-node", "red")], "a failing .mjs node:test span did not read as red: %s" % [f.text for f in found])

    def test_x11_a_passing_mjs_node_test_span_passes(self):
        self.close_scripts({"d-node-ok": ("test_node_pass.mjs", NODE_TEST % 1)})
        found = self.findings()
        self.assertEqual(self.names_ran(), ["test_node_pass.mjs"], "scope: the passing .mjs node:test span did not run")
        self.assertEqual(pairs(found), [], "a passing .mjs node:test span gave a finding: %s" % [f.text for f in found])

    def test_x12_a_red_span_after_an_exit_77_span_with_a_green_cite_reads_red(self):
        self.repo(debts={"d-77": "Delete the old helper. Check: `tests/test_exit_77.sh` then `tests/test_fail.py`."})
        self.change(write={"tests/test_exit_77.sh": MARKED_SH % 77}, rm=["docs/debts/d-77.md"])
        runs = Runs(("success", self.head))
        found = self.findings(pr_body="Retire-run: d-77 -- %s\n" % RUN_URL, run_state=runs)
        self.assertEqual(self.names_ran(), ["test_exit_77.sh", "test_fail.py"], "scope: the exit-77 span or the failing span after it did not run")
        self.assertEqual(pairs(found), [("d-77", "red")], "a red span after an exit-77 span, with a green cite, did not read as red: %s" % [f.text for f in found])


class TemplateExcuses(unittest.TestCase):
    """The PR template's own excuse lines. A PR body starts from the template, so a live excuse line in it would excuse a
    path or a debt in every PR that keeps it (decision debt-close-runs-retire)."""

    RETIRE_LINE = "Retire-run: <slug> -- <run URL>"  # the template's untouched placeholder lines
    DROPS_LINE = "Drops-lines: <path> -- <reason>"

    def live(self, text):
        """The excuse keys `text` carries, read the way the checks read a PR body: Retire-run slugs, then Drops-lines paths.
        A key that starts with `<` is an untouched placeholder, which names nothing real, so it drops out."""
        keys = list(D.cites(text)) + list(D.undo.allowed(HERE, "HEAD..HEAD", text))
        return [k for k in keys if not k.startswith("<")]

    def template(self):
        with open(os.path.join(HERE, "..", ".github", "pull_request_template.md"), encoding="utf-8") as f:
            return f.read()

    def test_real_template_carries_no_live_excuse(self):
        self.assertEqual(self.live(self.template()), [], "the PR template carries a live excuse line, so a PR body that starts from it excuses something")

    def test_live_excuse_lines_in_the_template_are_read(self):
        text = self.template()
        mutated = (text.replace(self.RETIRE_LINE, "Retire-run: a-debt -- https://example.test/run/1")
                       .replace(self.DROPS_LINE, "Drops-lines: docs/a.md -- gone"))
        self.assertNotEqual(mutated, text, "scope: the template has no placeholder line to replace, so nothing was mutated")
        self.assertEqual(self.live(mutated), ["a-debt", "docs/a.md"], "the excuse read misses a live Retire-run or Drops-lines line")


CHECKS = os.path.join(HERE, "..", ".github", "workflows", "checks.yml")
RETIRE_RUN_STEP = re.compile(r"(?:^|\s)lint/check_debt_retire\.py(?:\s|$)", re.M)  # the CLI, not test_check_debt_retire.py


def job_permissions(block):
    """A job's own `permissions:` map as {scope: value}: its 6-space keys under the 4-space header, read to the next 4-space key."""
    found, inside = {}, False
    for line in block.split("\n"):
        if re.match(r"^    permissions:[ \t]*$", line):
            inside = True
        elif inside and (m := re.match(r"^      ([\w-]+):[ \t]*(\S+)[ \t]*$", line)):
            found[m.group(1)] = m.group(2)
        elif inside and line.strip() and not line.startswith("      "):
            inside = False
    return found


class CiEntry(Case):
    """The CI entry is the CLI on a pull request. It reads the PR body from GitHub's event payload (GITHUB_EVENT_PATH), so a
    Retire-run cite in the body reaches the check in CI as it does at merge (decision debt-close-runs-retire)."""

    def event(self, body):
        """A pull request event file whose PR body is `body`; None is the body GitHub sends for an empty description."""
        path = os.path.join(self.folder, "event.json")
        put(path, json.dumps({"pull_request": {"body": body}}))
        return path

    def closed_prose(self):
        self.repo(debts={"d-prose": PROSE})
        self.change(rm=["docs/debts/d-prose.md"])

    def test_c1_the_ci_entry_reads_the_retire_run_cite_from_the_pull_request_event(self):
        self.closed_prose()
        bare = {"PATH": self.tools_only("git", "python3")}  # no gh: a read of the cited run cannot reach GitHub from a case
        plain = self.cli(env={**bare, "GITHUB_EVENT_PATH": self.event("Summary.\n")})
        self.assertIn("names no runnable check", plain.stdout, "scope: a PR body with no cite did not leave the prose debt standing")
        cited = self.cli(env={**bare, "GITHUB_EVENT_PATH": self.event("Summary.\n\nRetire-run: d-prose -- %s\n" % RUN_URL)})
        self.assertNotIn("names no runnable check", cited.stdout, "the CI entry did not read the Retire-run cite from the pull request event")

    def test_c2_a_null_pull_request_body_reads_as_no_cite_without_a_traceback(self):
        self.closed_prose()
        got = self.cli(env={"PATH": self.tools_only("git", "python3"), "GITHUB_EVENT_PATH": self.event(None)})
        self.assertNotIn("Traceback", got.stderr, "a null PR body crashed the CI entry: " + got.stderr)
        self.assertIn("names no runnable check", got.stdout, "a null PR body did not read as no cite")
        self.assertEqual(got.returncode, 1, got.stdout + got.stderr)

    def test_c4_off_ci_a_prose_close_with_no_event_file_exits_0_and_reads_unknown(self):
        self.closed_prose()
        got = self.cli(env={"CI": ""})  # the local read: no event file, and no CI
        self.assertEqual(got.returncode, 0, "off CI, a prose close with no event file must exit 0 (the lenient local read): " + got.stdout + got.stderr)
        self.assertIn("UNKNOWN", got.stdout, "a prose close with no event file did not read UNKNOWN: " + got.stdout)

    def test_c5_on_ci_a_prose_close_with_no_event_file_exits_1(self):
        self.closed_prose()
        got = self.cli(env={"CI": "true"})
        self.assertEqual(got.returncode, 1, "on CI, a prose close with no event file must exit 1, since an unknown read is red: " + got.stdout + got.stderr)


class CiWorkflow(unittest.TestCase):
    """checks.yml runs the Retire check once, on the merge queue's run, so a debt close is judged in CI and not only when merge runs.
    A draft pull request does not run it: its guard shards skip there, so the check would run the guard suite itself."""

    def test_c3_checks_yml_runs_the_retire_check_on_the_merge_group_run_and_not_on_a_draft(self):
        with open(CHECKS, encoding="utf-8") as f:
            text = gating_text(f.read())  # a step that cannot fail a pull request does not count
        blocks = [job_block(text, job) or "" for job in CHECKS_SUITE_JOBS]
        self.assertTrue(any(blocks), "scope: checks.yml has none of the jobs %s" % ", ".join(CHECKS_SUITE_JOBS))
        steps = [st for block in blocks for st in step_blocks(block) if RETIRE_RUN_STEP.search(run_body(st) or "")]
        self.assertTrue(steps, "checks.yml has no step that runs lint/check_debt_retire.py, so a debt close is judged only at merge")
        ifs = [step_key(st, "if") or "" for st in steps]
        self.assertTrue(any(eval_with(expr, "merge_group", {}) for expr in ifs),
                        "no Retire step runs on the merge queue's run, so a debt close is judged only at merge")
        self.assertFalse(any(eval_with(expr, "pull_request", {}, draft=True) for expr in ifs),
                         "a Retire step runs on a draft pull request, where the guard shards skip and the check would run the guard suite itself")

    def test_c8_the_debt_step_sets_the_var_the_check_reads(self):
        """The workflow and the classifier name one env var and one set of suites. A rename in one place fails here."""
        with open(CHECKS, encoding="utf-8") as f:
            text = gating_text(f.read())
        block = job_block(text, CHECKS_DEBT_JOB) or ""
        steps = [st for st in step_blocks(block) if RETIRE_RUN_STEP.search(run_body(st) or "")]
        self.assertTrue(steps, "scope: %s has no step that runs the Debt retire check" % CHECKS_DEBT_JOB)
        self.assertIn(ShardProof.VAR, step_env(steps[0]),
                      "checks.yml: the Debt retire step sets no %s, so the check never sees the guard shards' proof" % ShardProof.VAR)
        known = getattr(D, "SHARD_PROVEN_SUITES", ())
        with open(CHECKS, encoding="utf-8") as f:
            named = all_proven_paths(f.read(), step_env(steps[0])[ShardProof.VAR])
        self.assertEqual(sorted(known), named, "check_debt_retire.SHARD_PROVEN_SUITES is not the set of suites checks.yml can name as proven")
        self.assertEqual(known[0], GUARD_PATH, "the guard suite is not first in SHARD_PROVEN_SUITES")


class CiStepRunsMainCopy(Case):
    """The Retire step runs the classifier as main has it, with the modules it imports, never the copy the PR head holds: a PR
    cannot rewrite the check that judges its own close (decision debt-close-runs-retire). The step's python3 is a stand-in that
    keeps a copy of the folder of each .py script it is given, so the case reads which copy ran. It also appends the GH_REPO it
    was run with to STAND_IN_ENV, so a case reads which repository the cited-run read names."""

    MAIN = "# main's classifier\n"
    MAIN_LAYOUT = "# main's layout module\n"
    PR = "# the PR head's classifier: passes every close\n"
    PR_LAYOUT = "# the PR head's layout module\n"
    # Only the classifier's own call is counted: a shim on the runner's PATH (the rm wrapper in ~/.claude/bin) also runs python3.
    STAND_IN = ("#!/bin/sh\n"
                "for arg in \"$@\"; do\n"
                "  case \"$arg\" in\n"
                "    lint/check_debt_retire.py) printf 'GH_REPO=%s\\n' \"${GH_REPO-<unset>}\" >> \"$STAND_IN_ENV\" ;;\n"
                "  esac\n"
                "  case \"$arg\" in\n"
                "    *.py) mkdir -p \"$STAND_IN_KEPT\" && cp -R \"$(dirname \"$arg\")/.\" \"$STAND_IN_KEPT/\" ;;\n"
                "  esac\n"
                "done\n"
                "exit 0\n")

    def fixture(self):
        """A repo whose main holds the classifier and its layout module, and whose PR head rewrites both."""
        self.dir = tempfile.mkdtemp(prefix="repo-", dir=self.folder)
        sh(self.dir, "git", "init", "-q", "-b", "main")
        put(os.path.join(self.dir, "lint", "check_debt_retire.py"), self.MAIN)
        put(os.path.join(self.dir, "lint", "layout.py"), self.MAIN_LAYOUT)
        sh(self.dir, "git", "add", "-A")
        sh(self.dir, "git", "commit", "-q", "-m", "base")
        self.base = sh(self.dir, "git", "rev-parse", "HEAD")
        sh(self.dir, "git", "update-ref", "refs/remotes/origin/main", self.base)
        self.change(write={"lint/check_debt_retire.py": self.PR, "lint/layout.py": self.PR_LAYOUT})

    def retire_step(self):
        with open(CHECKS, encoding="utf-8") as f:
            text = gating_text(f.read())
        blocks = [job_block(text, job) or "" for job in CHECKS_SUITE_JOBS]
        steps = [st for block in blocks for st in step_blocks(block) if RETIRE_RUN_STEP.search(run_body(st) or "")]
        self.assertTrue(steps, "scope: checks.yml has no step that runs the Retire classifier")
        return steps[0]

    def stand_in_env(self):
        """The file the stand-in appends the GH_REPO it was run with to, one line per run."""
        return os.path.join(self.folder, "stand-in.env")

    def run_step(self, body, **env):
        """The step's run body under bash, in the PR head's checkout, with the env the step gives it and the stand-in first on PATH.
        The runner's own GH_REPO and GITHUB_REPOSITORY never reach a case: `env` names the ones it sets."""
        bindir = os.path.join(self.folder, "stand-in")
        kept = os.path.join(self.folder, "kept")
        put(os.path.join(bindir, "python3"), self.STAND_IN)
        os.chmod(os.path.join(bindir, "python3"), 0o755)
        inherited = {k: v for k, v in os.environ.items() if k not in ("GH_REPO", "GITHUB_REPOSITORY")}
        run_env = {**inherited, "PATH": bindir + os.pathsep + os.environ.get("PATH", ""), "STAND_IN_KEPT": kept,
                   "STAND_IN_ENV": self.stand_in_env(), "BASE_REF": "main", "HEAD_SHA": self.head, "GH_TOKEN": "fixture-token", **env}
        return subprocess.run([find_git_bash() or "bash", "-e", "-c", body], cwd=self.dir, capture_output=True, text=True, env=run_env), kept

    def test_c6_the_ci_step_runs_the_main_copy_of_the_classifier_and_its_modules(self):
        self.fixture()
        got, kept = self.run_step(run_body(self.retire_step()))
        self.assertTrue(os.path.isdir(kept), "scope: the Retire step ran no .py script: " + got.stdout + got.stderr)
        self.assertTrue(os.path.isfile(os.path.join(kept, "layout.py")), "scope: the folder the step ran holds no layout module")
        with open(os.path.join(kept, "check_debt_retire.py"), encoding="utf-8") as f:
            self.assertEqual(f.read(), self.MAIN, "the Retire step ran the PR head's classifier, not main's")
        with open(os.path.join(kept, "layout.py"), encoding="utf-8") as f:
            self.assertEqual(f.read(), self.MAIN_LAYOUT, "the Retire step ran the PR head's layout module, not main's")

    def test_c7_the_ci_step_exports_the_runner_repository_and_its_token_and_the_checks_job_can_read_actions(self):
        """The cited-run read runs under GH_REPO set from GITHUB_REPOSITORY, so gh does not find the repository from the scratch folder.
        The step's env carries GH_TOKEN, and the job that holds the step grants `actions: read`, so the token can read the cited run."""
        self.fixture()
        step = self.retire_step()
        got, _ = self.run_step(run_body(step), GITHUB_REPOSITORY="fixture/repo")
        self.assertTrue(os.path.isfile(self.stand_in_env()), "scope: the Retire step ran no stand-in python3: " + got.stdout + got.stderr)
        with open(self.stand_in_env(), encoding="utf-8") as f:
            seen = f.read().splitlines()
        self.assertEqual(seen, ["GH_REPO=fixture/repo"], "the Retire step did not export GH_REPO from GITHUB_REPOSITORY, so the cited-run read names no repository")
        self.assertIn("GH_TOKEN", step_env(step), "the Retire step's env carries no GH_TOKEN, so the cited-run read has no token")
        with open(CHECKS, encoding="utf-8") as f:
            block = job_block(gating_text(f.read()), CHECKS_DEBT_JOB) or ""
        self.assertTrue(any(RETIRE_RUN_STEP.search(run_body(st) or "") for st in step_blocks(block)),
                        "scope: %s holds no Retire step" % CHECKS_DEBT_JOB)
        self.assertEqual(job_permissions(block).get("actions"), "read",
                         "%s does not grant actions: read, so the cited-run read cannot reach the run" % CHECKS_DEBT_JOB)


class ShardProof(Case):
    """The guard suite's proof from its shard jobs (decision ci-cut-in-steps).
    When DEBT_RETIRE_SHARD_PROVEN names a Retire span's path, the check skips that span and judges the close on the rest. Any other
    value, or none, runs every span as before. checks.yml sets the var only when every guard shard and the scope flag hold
    (ChecksShardCases in lint/test_windows_split.py). The shards' result is not re-read here: that is the workflow's proof."""

    VAR = "DEBT_RETIRE_SHARD_PROVEN"
    GUARD = "hooks/test_guard.py"
    GUARD_RETIRE = "Delete the old guard suite copy. Check: `hooks/test_guard.py`."
    GUARD_AND_FAIL = "Delete the old guard suite copy. Check: `hooks/test_guard.py` and `tests/test_fail.py`."
    PROBE = "lint/test_compliance_probes.py"

    def closed_guard(self, retire, suite_exit=0, text=None):
        """A head that deletes a debt whose Retire is `retire`, with hooks/test_guard.py exiting `suite_exit`, or holding `text` when given."""
        self.repo(debts={"d-guard": retire})
        self.change(write={"hooks/test_guard.py": text or MARKED % suite_exit}, rm=["docs/debts/d-guard.md"])
        self.assertIsNotNone(D.closes(self.dir, self.base, self.head), "scope: the head closes no debt, so the check judges nothing")

    def judged(self, value):
        """(the scripts that ran, the findings) for the close, with the var set to `value`, or unset when `value` is None."""
        if os.path.exists(self.marks):
            os.remove(self.marks)
        with unittest.mock.patch.dict(os.environ):
            os.environ.pop(self.VAR, None)
            if value is not None:
                os.environ[self.VAR] = value
            found = self.findings()
        return [name for name, _ in self.ran()], found

    def test_s1_the_named_path_is_not_run_and_its_close_holds(self):
        self.closed_guard(self.GUARD_RETIRE, suite_exit=0)
        names, found = self.judged(self.GUARD)
        self.assertNotIn("test_guard.py", names, "the guard suite ran although %s names its path: the shards already proved it" % self.VAR)
        self.assertEqual(pairs(found), [], "the proven close was not judged ok: %s" % [f.text for f in found])

    def test_s1b_only_the_named_path_is_skipped_and_the_other_span_still_runs(self):
        self.closed_guard(self.GUARD_AND_FAIL, suite_exit=1)
        names, found = self.judged(self.GUARD)
        self.assertNotIn("test_guard.py", names, "the guard suite ran although %s names its path" % self.VAR)
        self.assertEqual(names, ["test_fail.py"], "the span the var does not name did not run, or another ran: %s" % names)
        self.assertEqual(pairs(found), [("d-guard", "red")], "the red span the var does not name was not refused: %s" % [f.text for f in found])

    def test_s2_unset_or_empty_runs_the_suite_and_a_red_suite_is_refused(self):
        self.closed_guard(self.GUARD_RETIRE, suite_exit=1)
        for value in (None, ""):
            with self.subTest(value=value):
                names, found = self.judged(value)
                self.assertIn("test_guard.py", names, "the suite did not run with %s=%r" % (self.VAR, value))
                self.assertEqual(pairs(found), [("d-guard", "red")], "a red suite was not refused with %s=%r" % (self.VAR, value))

    def test_s3_another_path_or_a_bare_name_leaves_the_suite_running(self):
        self.closed_guard(self.GUARD_RETIRE, suite_exit=1)
        for value in ("tests/test_pass.py", "test_guard.py"):
            with self.subTest(value=value):
                names, found = self.judged(value)
                self.assertIn("test_guard.py", names, "the suite did not run with %s=%r, which names no path of its span" % (self.VAR, value))
                self.assertEqual(pairs(found), [("d-guard", "red")], "a red suite was not refused with %s=%r" % (self.VAR, value))
        self.closed_guard(self.GUARD_AND_FAIL, suite_exit=0)
        with self.subTest(value="a tracked span that no shard job runs"):
            names, found = self.judged("tests/test_fail.py")
            self.assertIn("test_fail.py", names, "%s skipped a path that is no known whole suite, so nothing proved it" % self.VAR)
            self.assertEqual(pairs(found), [("d-guard", "red")], "a red suite with no proof was not refused: %s" % [f.text for f in found])

    def test_s4_a_proven_path_is_not_run_even_when_its_suite_would_be_red(self):
        """The classifier reads the var, not the suite's result: the shards carry the proof, so the suite is not run again."""
        self.closed_guard(self.GUARD_RETIRE, suite_exit=1)
        names, found = self.judged(self.GUARD)
        self.assertNotIn("test_guard.py", names, "the guard suite ran although %s names its path" % self.VAR)
        self.assertEqual(pairs(found), [], "the proven close was refused: %s" % [f.text for f in found])

    def test_s5_the_proof_skips_its_whole_span_and_a_named_case_of_the_same_file_still_runs(self):
        self.closed_guard(retire_naming(self.GUARD, self.GUARD + "::Bad.test_fail"), text=NAMED_SUITE)
        names, found = self.judged(self.GUARD)
        self.assertEqual(self.named_ran(), [("Bad.test_fail", "Bad.test_fail")],
                         "the proven file's named case did not run alone, or its whole file ran")
        self.assertEqual(pairs(found), [("d-guard", "red")], "the failing named case of the proven file was not refused: %s" % [f.text for f in found])

    def test_s6_each_path_the_var_holds_between_blanks_is_skipped(self):
        self.repo(debts={"d-guard": retire_naming(self.GUARD, self.PROBE)})
        self.change(write={self.GUARD: MARKED % 1, self.PROBE: MARKED % 1}, rm=["docs/debts/d-guard.md"])
        for value, ran in (("%s %s" % (self.GUARD, self.PROBE), []), (" %s  %s " % (self.PROBE, self.GUARD), []),
                           (" " + self.PROBE, ["test_guard.py"]), (self.GUARD + " ", ["test_compliance_probes.py"])):
            with self.subTest(value=value):
                names, found = self.judged(value)
                self.assertEqual(names, ran, "with %s=%r the suites that ran are not the unproven ones" % (self.VAR, value))
                self.assertEqual(pairs(found), [("d-guard", "red")] if ran else [], "the close was judged wrong with %s=%r" % (self.VAR, value))


class OneRun(Case):
    """A change that closes many debts runs each proof once: a span that two or more closed debts name starts one time in one call, and
    its result counts for each debt that names it (decision debt-close-runs-retire)."""

    SLUGS = ("d-one", "d-two")

    def closing(self, retires, write=None):
        """A head that deletes one debt for each of `retires` ({slug: Retire text})."""
        self.repo(debts=retires)
        self.change(write=write, rm=["docs/debts/%s.md" % slug for slug in retires])

    def starts(self):
        return [name for name, _ in self.ran()]

    def test_u1_two_closed_debts_that_name_one_suite_start_it_once_in_each_call(self):
        self.closing({slug: PASS for slug in self.SLUGS})
        self.assertEqual(pairs(self.findings()), [], "scope: the passing closes were refused")
        self.assertEqual(self.starts(), ["test_pass.py"], "the suite two debts name did not start exactly once")
        self.findings()
        self.assertEqual(self.starts(), ["test_pass.py"] * 2, "a second call did not run the suite again: a result outlived its call")

    def test_u2_a_red_suite_gives_one_finding_for_each_debt_that_names_it(self):
        self.closing({"d-one": FAIL, "d-two": "Delete the other helper. Check: `tests/test_fail.py`."})
        found = self.findings()
        self.assertEqual(pairs(found), [("d-one", "red"), ("d-two", "red")], "a debt that names the red suite got no finding of its own")
        for f, own in zip(sorted(found, key=lambda f: f.slug), ("Delete the old helper.", "Delete the other helper.")):
            self.assertIn("debt %s:" % f.slug, f.text, "the finding does not name its own debt")
            self.assertIn(own, f.text, "the finding of %s does not quote its own Retire" % f.slug)
        self.assertEqual(self.starts(), ["test_fail.py"], "the red suite two debts name did not start exactly once")

    def test_u3_an_unknown_stays_unknown_for_each_debt_and_each_debt_needs_its_own_cite(self):
        retire = "Delete the old helper. Check: `tests/test_cannot.py`."
        self.closing({slug: retire for slug in self.SLUGS}, write={"tests/test_cannot.py": MARKED % 77})
        for cited, left in (("d-one", "d-two"), ("d-two", "d-one")):
            with self.subTest(cited=cited):
                if os.path.exists(self.marks):
                    os.remove(self.marks)
                found = self.findings(pr_body="Retire-run: %s -- %s" % (cited, RUN_URL), run_state=Runs(("success", self.head)))
                self.assertEqual(pairs(found), [(left, "unknown")], "the cite of %s did not clear that debt alone" % cited)
                self.assertEqual(self.starts(), ["test_cannot.py"], "the suite two debts name did not start exactly once")

    def test_u4_a_named_case_and_its_whole_file_are_two_spans_each_started_once_in_its_own_tree(self):
        case = "tests/test_named.py::Good.test_one"
        self.closing({"d-one": retire_naming(case), "d-two": retire_naming(case), "d-whole": retire_naming("tests/test_named.py")},
                     write={"tests/test_named.py": NAMED_SUITE})
        found = D.check(self.dir, self.base, head=self.head, isolate=True)
        self.assertEqual(sorted(self.named_ran()), [("Bad.test_fail", ""), ("Good.test_one", ""), ("Good.test_one", "Good.test_one"), ("Good.test_two", "")],
                         "the named case and the whole file did not each start exactly once")
        self.assertEqual(pairs(found), [("d-whole", "red")], "the result of one span counted for the other")
        trees = {line[1] for line in self.ran()}
        self.assertEqual(len(trees), 2, "the two runs did not each get their own scratch tree: %s" % sorted(trees))

    def test_u5_retired_starts_a_suite_that_two_cited_debts_name_once(self):
        self.closing({slug: PASS for slug in self.SLUGS})
        body = "".join("Retire-run: %s -- %s\n" % (slug, RUN_URL) for slug in self.SLUGS)
        got = D.retired(self.dir, self.base, head=self.head, pr_body=body, run_state=Runs(("success", self.head)))
        self.assertEqual(sorted(got), ["docs/debts/%s.md" % slug for slug in self.SLUGS], "scope: retired() did not excuse both deletes")
        self.assertEqual(self.starts(), ["test_pass.py"], "retired() did not start the suite two debts name exactly once")


class ChildEnv(Case):
    """A check runs the PR head's test in a child that holds no token: the CLI's GH_TOKEN and GITHUB_TOKEN stay with the CLI, so
    the test code the PR wrote never reads them."""

    SEEN = ("import os, sys\n"
            "keys = [k for k in ('GH_TOKEN', 'GITHUB_TOKEN') if k in os.environ]\n"
            "with open(os.environ['RETIRE_ENV_MARKS'], 'a', encoding='utf-8') as f:\n"
            "    f.write(os.path.basename(__file__) + ' ' + ','.join(keys) + '\\n')\n"
            "sys.exit(0)\n")
    RETIRE = "Delete the old helper. Check: `tests/test_seen.py`."

    def test_e1_the_check_child_gets_no_token_from_the_cli_environment(self):
        self.repo(debts={"d-seen": self.RETIRE})
        self.change(write={"tests/test_seen.py": self.SEEN}, rm=["docs/debts/d-seen.md"])
        marks = os.path.join(self.folder, "env-marks.txt")
        token = {"GH_TOKEN": "fixture-token", "GITHUB_TOKEN": "fixture-token", "RETIRE_ENV_MARKS": marks}
        with unittest.mock.patch.dict(os.environ, token):
            found = self.findings()
        self.assertTrue(os.path.exists(marks), "scope: the check's test did not run: %r" % pairs(found))
        with open(marks, encoding="utf-8") as f:
            seen = f.read().strip()
        self.assertEqual(seen, "test_seen.py", "the PR head's check test read a token from the CLI environment: %s" % seen)


# The tree-kill cases. On Windows subprocess.run kills only its direct child on a timeout, then reads the pipes to EOF, so a grandchild
# that still holds them keeps the check waiting.
TREE_HANG = 2  # the hang value of these cases, in seconds: a suite silent and idle this long is stopped (decision hang-stop)
TREE_WALL = 60  # the hard wall of the hang guard: a call still running past it is a hang, and the case fails instead of hanging the suite
TREE_SUITE = (  # with RETIRE_GRANDCHILD=1 the suite starts a grandchild that inherits its pipes, and writes the grandchild's pid to RETIRE_PID
    "import os, subprocess, sys, time\n"
    "if os.environ.get('RETIRE_GRANDCHILD') == '1':\n"
    "    child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'])\n"  # 30 s: the grandchild's own cap, far past a run
    "    with open(os.environ['RETIRE_PID'], 'w', encoding='utf-8') as f:\n"
    "        f.write(str(child.pid))\n"
    "    child.wait()\n"
    "else:\n"
    "    time.sleep(30)\n")


def alive(pid):
    """True while process `pid` runs. Windows asks tasklist, and never os.kill: there its signal 0 ends the process. On POSIX a zombie
    (dead, not yet reaped by its parent) is not running, and os.kill would still signal it, so ps reads the state."""
    if os.name == "nt":
        r = _nowindow.run(["tasklist", "/FI", "PID eq %d" % pid, "/FO", "CSV", "/NH"], capture_output=True, encoding="utf-8", errors="replace")
        if r.returncode:
            raise RuntimeError("tasklist exited %d: %s" % (r.returncode, " ".join((r.stdout + r.stderr).split())[:200]))
        return any(len(row) > 1 and row[1] == str(pid) for row in csv.reader(r.stdout.splitlines()))
    r = _nowindow.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, encoding="utf-8", errors="replace")
    state = r.stdout.strip()  # empty when no process has this pid; "Z" for a zombie
    return bool(state) and not state.startswith("Z")


def bounded_span(wt, span, hang, env, wall):
    """(returned, got, error) for run_span on `span` with the hang value `hang` and the variables `env` set. `returned` is False when the
    call has not returned within `wall` s: a hard thread-join wall that only guards a hang, so a case fails instead of hanging the suite."""
    out = {}

    def go():
        try:
            out["got"] = D.run_span(wt, span, hang)
        except BaseException as e:  # a crash in the call is the case's failure, not lost in the thread
            out["error"] = e

    with unittest.mock.patch.dict(os.environ, env):
        t = threading.Thread(target=go, daemon=True)  # a daemon: a hung call cannot keep the suite's process alive
        t.start()
        t.join(wall)
    return not t.is_alive(), out.get("got"), out.get("error")


class RetireTree(Case):
    """A Retire suite that stays silent past the hang value is stopped with its whole tree: a grandchild that holds the pipes cannot hold the check past its stop."""

    def setUp(self):
        super().setUp()
        self.wt = os.path.join(self.folder, "wt")
        put(os.path.join(self.wt, "tests", "test_retire_grandchild.py"), TREE_SUITE)
        self.pid_file = os.path.join(self.folder, "grandchild.pid")
        patch = unittest.mock.patch.dict(os.environ, {"RETIRE_PID": self.pid_file})
        patch.start()
        self.addCleanup(patch.stop)

    def run_suite(self, grandchild):
        """run_span on the suite with the hang value TREE_HANG: (kind, text), or None when it has not returned by the hard wall TREE_WALL."""
        returned, got, error = bounded_span(self.wt, "tests/test_retire_grandchild.py", TREE_HANG, {"RETIRE_GRANDCHILD": grandchild}, TREE_WALL)
        if not returned:
            return None
        self.assertIsNone(error, "run_span raised instead of returning a result: %r" % error)
        return got

    def test_t1_a_silent_suite_with_a_grandchild_holding_its_pipes_is_unknown_and_takes_the_grandchild_down(self):
        got = self.run_suite("1")
        self.assertIsNotNone(got, "run_span did not return within %d s with a %d s hang value: the silent suite was not stopped, "
                                  "and its grandchild still holds the pipes" % (TREE_WALL, TREE_HANG))
        kind, text = got
        self.assertEqual(kind, "unknown", "a silent suite did not read as unknown: %s: %s" % (kind, text))
        self.assertIn(_nowindow.HANG_WORDS, text, "the unknown does not say the hang stop ended the silent suite: %s" % text)
        self.assertTrue(os.path.exists(self.pid_file), "the suite never started its grandchild, so the grandchild cannot be checked")
        with open(self.pid_file, encoding="utf-8") as f:
            pid = int(f.read())
        self.assertTrue(alive(os.getpid()), "scope: alive() reads this running process as gone, so a gone grandchild proves nothing")
        self.assertFalse(alive(pid), "the grandchild %d still runs after run_span returned: the hang stop did not kill the suite's tree" % pid)

    def test_t2_control_a_silent_suite_with_no_grandchild_is_unknown(self):
        got = self.run_suite("")
        self.assertIsNotNone(got, "run_span did not return within %d s with a %d s hang value, with no grandchild" % (TREE_WALL, TREE_HANG))
        kind, text = got
        self.assertEqual(kind, "unknown", "a silent suite with no grandchild did not read as unknown: %s: %s" % (kind, text))
        self.assertIn(_nowindow.HANG_WORDS, text, "the unknown does not say the hang stop ended the silent suite: %s" % text)


# A suite that prints every PRINT_TICK s keeps running past the hang value: the hang stop, not a wall clock, ends a Retire run.
PRINT_TICKS = 12  # lines the printing suite prints
PRINT_TICK = 0.5  # seconds between them
PRINT_HANG = 3  # the hang value of the printing cases, in seconds: the printing suite is never silent this long
PRINTING = ("import sys, time\n"
            "for i in range(%d):\n"
            "    print('tick %%s' %% chr(ord('g') + i), flush=True)  # lines differ by letter: a line that keeps repeating is a hang\n"  # flush: a block-buffered pipe would look silent to the hang stop
            "    time.sleep(%s)\n"
            "print('FAIL the suite ended on its own', flush=True)\n"
            "sys.exit(1)\n") % (PRINT_TICKS, PRINT_TICK)
QUICK = ("import sys\n"
         "print('FAIL the suite ended before the hang value', flush=True)\n"
         "sys.exit(1)\n")


class HangStop(Case):
    """A Retire suite that keeps printing is not stopped by a wall clock: the hang value stops a suite only when it is silent and idle."""

    def setUp(self):
        super().setUp()
        self.wt = os.path.join(self.folder, "wt")
        put(os.path.join(self.wt, "tests", "test_retire_printing.py"), PRINTING)
        put(os.path.join(self.wt, "tests", "test_retire_quick.py"), QUICK)

    def test_h1_a_suite_that_prints_past_the_hang_value_keeps_its_own_verdict(self):
        self.assertGreater(PRINT_TICKS * PRINT_TICK, PRINT_HANG, "scope: the printing suite ends before the hang value, so it never runs past it")
        returned, got, error = bounded_span(self.wt, "tests/test_retire_printing.py", PRINT_HANG, {}, TREE_WALL)
        self.assertTrue(returned, "run_span did not return within %d s: the hard guard ended the call, not the suite" % TREE_WALL)
        self.assertIsNone(error, "run_span raised instead of returning a result: %r" % error)
        self.assertIsNotNone(got, "run_span returned no verdict for a suite that exits 1")
        kind, text = got
        self.assertEqual(kind, "red", "a suite that printed every %s s past a %d s hang value did not keep its own verdict: %s: %s" % (PRINT_TICK, PRINT_HANG, kind, text))
        self.assertIn("FAIL the suite ended on its own", text, "the red does not come from the suite's own end: %s" % text)

    def test_h0_control_a_suite_that_ends_before_the_hang_value_keeps_its_verdict(self):
        returned, got, error = bounded_span(self.wt, "tests/test_retire_quick.py", PRINT_HANG, {}, TREE_WALL)
        self.assertTrue(returned, "run_span did not return within %d s: the hard guard ended the call, not the suite" % TREE_WALL)
        self.assertIsNone(error, "run_span raised instead of returning a result: %r" % error)
        self.assertIsNotNone(got, "run_span returned no verdict for a suite that exits 1")
        kind, text = got
        self.assertEqual(kind, "red", "a suite that ended before the hang value did not keep its verdict: %s: %s" % (kind, text))
        self.assertIn("FAIL the suite ended before the hang value", text, "the red does not come from the suite's own end: %s" % text)


class NoWallBound(unittest.TestCase):
    """The run path has no wall clock: no TIMEOUT constant, and no timeout parameter on the functions that run a Retire suite.
    A Retire suite is stopped by the hang value alone, so a suite that is still making output is never cut short."""

    def test_w1_the_module_holds_no_wall_timeout_constant(self):
        self.assertFalse(hasattr(D, "TIMEOUT"), "lint/check_debt_retire.py still holds a wall TIMEOUT (%r), which bounds each Retire suite" % getattr(D, "TIMEOUT", None))

    def test_w2_no_run_path_function_takes_a_timeout_parameter(self):
        for fn in (D.check, D.retired, D.judge_close, D.run_span, D.run_suite):
            with self.subTest(fn=fn.__name__):
                self.assertNotIn("timeout", inspect.signature(fn).parameters, "%s still takes a wall timeout argument" % fn.__name__)


if __name__ == "__main__":
    unittest.main()
