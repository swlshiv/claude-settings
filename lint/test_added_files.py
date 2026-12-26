#!/usr/bin/env python3
"""Cases for lint/added_files.py. Standard library only, no network.

    python3 lint/test_added_files.py

The check names each file that a pull request adds and that the child's test picker has no test for.

    python3 lint/added_files.py <child root>    # env BASE_SHA: the base ref; the body is read as `aligned` reads it
    added_files.main([<child root>]) -> exit    # reads the module constant REFUSES at call time

The added files run from the merge base of BASE_SHA and HEAD to HEAD; a rename is no add. They go to
skills/ci-hygiene/pick_check.py as `--also`. A gap is a `no rule` or `missing test` of an added file, unless the body
holds `No test of its own: <path> -- <reason>` for it. A gap exits 1 only when REFUSES is true. A repo with no
profile, and a picker that cannot run, exit 0. A line of the check's own starts `added-files:`, alone or after
`::warning::`.

Each fixture child has a real bare origin named claude-settings.git, so pick_check takes that profile, whose select
is the child's own hooks/mutate_guard.py: here a stub that answers from rules.json and logs each start.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per test run (lint/_test_temp.py)
sys.path.insert(0, os.path.join(HERE, "..", "testing"))
import tracked_tree  # noqa: E402  rm_tree clears read-only git objects (testing/tracked_tree.py)
sys.path.append(os.path.join(HERE, "..", "skills", "ci-hygiene"))
import pick_check  # noqa: E402  the home of which added file needs no test

MODULE = os.path.join(HERE, "added_files.py")
REFUSING = ("import sys; sys.path.insert(0, sys.argv[1]); import added_files; added_files.REFUSES = True; "
            "sys.exit(added_files.main([sys.argv[2]]))")
STUB = """import json, os, sys
path = sys.argv[sys.argv.index("--tests-for") + 1]
with open(os.environ["STUB_LOG"], "a", encoding="utf-8") as handle:
    handle.write(path + "\\n")
if os.environ.get("STUB_BROKEN"):
    sys.exit(3)
with open("rules.json", encoding="utf-8") as handle:
    print("\\n".join(json.load(handle).get(path, [])))
"""
# What main holds: a ruled file, a file with no rule, and a file whose rule names a gone test.
BASE = {"hooks/mutate_guard.py": STUB, "test_base.py": "", "ruled.py": "r = 1\n", "bare.py": "b = 1\n",
        "oldgone.py": "g = 1\n", "moved.py": "".join("m%d = %d\n" % (n, n) for n in range(20)),
        "rules.json": json.dumps({"ruled.py": ["test_base.py"], "oldgone.py": ["test_gone_old.py"],
                                  "tool.py": ["test_gone.py"]})}

GIT_ENV = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull, GIT_AUTHOR_NAME="t",
               GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
for _name in list(GIT_ENV):
    if (_name.startswith("GIT_") and not _name.startswith(("GIT_CONFIG_", "GIT_AUTHOR_", "GIT_COMMITTER_"))) \
            or _name.startswith(("GITHUB_", "STUB_")) or _name in ("BASE_SHA", "HEAD_SHA", "PR_BODY", "CI"):
        del GIT_ENV[_name]  # the outer run's repo, base and body never reach a fixture or a case

RUN_FOLDER = None


def setUpModule():
    global RUN_FOLDER
    RUN_FOLDER = _test_temp.run_folder()


def tearDownModule():
    if RUN_FOLDER and os.path.isdir(RUN_FOLDER):
        tracked_tree.rm_tree(RUN_FOLDER)  # test-temp-standard: teardown removes the run folder


class AddedFiles(unittest.TestCase):
    """A child on branch `lane`, cut from main, whose origin/HEAD is main."""

    def setUp(self):
        self.temp = tempfile.mkdtemp(dir=RUN_FOLDER, prefix="af_")
        self.addCleanup(tracked_tree.rm_tree, self.temp)
        self.log = os.path.join(self.temp, "picker.log")
        self.child = self.repo("claude-settings")

    def git(self, *args, root=None):
        done = subprocess.run(["git", *args], cwd=root or self.child, env=GIT_ENV, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, "git %s: %s" % (" ".join(args), done.stderr))
        return done.stdout.strip()

    def repo(self, name):
        """A child whose origin is a bare repository called `name`, on a `lane` branch at main."""
        self.bare = os.path.join(self.temp, "remote", name + ".git")
        root = os.path.join(self.temp, "child-" + name)
        os.makedirs(self.bare)
        os.makedirs(root)
        self.git("init", "-q", "--bare", "-b", "main", root=self.bare)
        self.git("init", "-q", "-b", "main", root=root)
        self.git("remote", "add", "origin", self.bare, root=root)
        self.commit(BASE, root=root)
        self.git("push", "-q", "origin", "main", root=root)
        self.git("remote", "set-head", "origin", "main", root=root)
        self.git("checkout", "-qb", "lane", root=root)
        return root

    def commit(self, files, root=None):
        root = root or self.child
        for rel, text in files.items():
            path = os.path.join(root, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(text)
        self.git("add", "-A", root=root)
        self.git("commit", "-qm", "c", root=root)

    def check(self, body="", refuses=False, **env):
        """(exit, stdout) of the check on the child. With no module nothing judges an added file: the run says nothing
        and passes, so each case fails on what was not said."""
        if not os.path.isfile(MODULE):
            return 0, ""
        event = os.path.join(self.temp, "event.json")
        with open(event, "w", encoding="utf-8") as handle:
            json.dump({"pull_request": {"body": body}}, handle)
        argv = [sys.executable, "-c", REFUSING, HERE, self.child] if refuses else [sys.executable, MODULE, self.child]
        done = subprocess.run(argv, cwd=self.temp, capture_output=True, text=True, timeout=300,
                              env=dict(GIT_ENV, BASE_SHA="origin/main", GITHUB_EVENT_PATH=event, STUB_LOG=self.log,
                                       PYTHONDONTWRITEBYTECODE="1", **env))
        self.assertNotIn("Traceback", done.stderr, done.stderr)
        return done.returncode, done.stdout

    def starts(self):
        if not os.path.exists(self.log):
            return []
        with open(self.log, encoding="utf-8") as handle:
            return handle.read().splitlines()

    @staticmethod
    def gaps(out, path):
        """The lines of `out` that call `path` a gap."""
        return [line for line in out.splitlines() if path in line and ("no rule" in line or "missing test" in line)]

    def assert_gap(self, out, path):
        self.assertTrue(self.gaps(out, path), "the added file %s, which has no test, is not named:\n%s" % (path, out))

    def assert_no_gap(self, out, path):
        self.assertEqual(self.gaps(out, path), [], "%s is named as a gap:\n%s" % (path, out))

    def test_an_added_page_with_no_rule_is_named_and_only_warns_until_it_refuses(self):
        self.commit({"docs/design/blockers/blockers.html": "<p>Don't</p>\n"})
        warned = self.check()
        refused = self.check(refuses=True)
        self.assert_gap(warned[1], "docs/design/blockers/blockers.html")
        self.assertRegex(warned[1], r"(?m)^::warning::added-files: .*docs/design/blockers/blockers\.html",
                         "a gap that only warns is no warning on the run, so a lane does not see it")
        self.assertIn("picker", warned[1], "the message does not give the mend")
        self.assertEqual(warned[0], 0, "the first release fails the step, but it only warns")
        self.assertEqual(refused[0], 1, "with REFUSES true a gap does not fail the step:\n" + refused[1])
        self.assertEqual(refused[1], warned[1], "the two releases print different text")

    def test_an_added_file_whose_rule_names_a_gone_test_is_named(self):
        self.commit({"tool.py": "t = 1\n"})
        code, out = self.check(refuses=True)
        self.assertTrue([line for line in self.gaps(out, "tool.py") if "missing test" in line],
                        "tool.py is not named with a missing test:\n" + out)
        self.assertIn("test_gone.py", out, "the gone test is not named")
        self.assertEqual(code, 1, out)

    def test_only_a_line_with_a_reason_for_that_path_lets_it_pass(self):
        self.commit({"my page.html": "a\n", "bare_line.html": "b\n"})
        excused = "No test of its own: my page.html -- a fixed page, read by eye"
        code, out = self.check("Text.\r\n%s\r\nNo test of its own: bare_line.html\r\nNo test of its own: "
                               "bare_line.html -- \r\nNo test of its own: other.html -- not added here\r\n" % excused,
                               refuses=True)
        self.assert_gap(out, "bare_line.html")
        self.assert_no_gap(out, "my page.html")
        self.assertEqual(code, 1, out)
        code, out = self.check("%s\nNo test of its own: bare_line.html -- generated by the build\n" % excused,
                               refuses=True)
        self.assert_no_gap(out, "bare_line.html")
        self.assertEqual(code, 0, "each added file has a reason, and the step fails:\n" + out)

    def test_an_old_file_changed_or_renamed_is_not_named(self):
        self.git("mv", "moved.py", "renamed.py")
        self.git("config", "diff.renames", "false")  # a repository's setting must not turn the rename into an add
        self.commit({"bare.py": "b = 2\n", "oldgone.py": "g = 2\n", "ruled.py": "r = 2\n", "new.html": "n\n"})
        code, out = self.check(refuses=True)
        self.assert_gap(out, "new.html")
        for path in ("bare.py", "oldgone.py", "ruled.py", "moved.py", "renamed.py"):
            self.assert_no_gap(out, path)
        self.assertEqual(code, 1, out)

    def test_an_added_file_is_named_only_where_the_test_pick_row_calls_it_a_gap(self):
        page = "docs/design/x/x.html"
        asked = (page, "docs/design/x/mockups/a.html", "web/.gitignore", "web/package-lock.json")
        # The row reads no `.md` change, and counts a config path that a shared check reads as checked, not as no-rule.
        never = ("docs/notes/a-note.md", ".github/stamp.json")
        self.commit({path: "x\n" for path in asked + never})
        exempt = [path for path in asked if pick_check.needs_no_test(self.child, path)]
        self.assertNotIn(page, exempt, "pick_check now exempts the page, so this case has no gap to name")
        self.assertTrue(exempt, "pick_check exempts none of these files, so this case proves no exemption")
        code, out = self.check(refuses=True)
        for path in asked:
            if path not in exempt:
                self.assert_gap(out, path)
        for path in exempt + list(never):
            self.assert_no_gap(out, path)
        self.assertEqual(code, 1, out)

    def test_a_change_that_adds_no_file_starts_no_picker(self):
        self.commit({"bare.py": "b = 2\n"})
        code, out = self.check(refuses=True)
        self.assertEqual((code, self.starts()), (0, []), "a change with no added file started the picker:\n" + out)
        self.commit({"new.html": "n\n"})
        out = self.check()[1]
        self.assert_gap(out, "new.html")
        self.assertIn("new.html", self.starts(), "the control did not start the picker")

    def test_a_repo_with_no_picker_passes_with_one_line(self):
        self.child = self.repo("no-picker")
        self.commit({"new.html": "n\n"})
        code, out = self.check(refuses=True)
        lines = [line for line in out.splitlines() if line.strip()]
        self.assertEqual(len(lines), 1, "a repository with no picker does not get one line:\n" + out)
        self.assertRegex(lines[0], r"^added-files: ")
        self.assertEqual(code, 0, out)

    def test_a_picker_that_cannot_run_warns_once_and_passes(self):
        self.commit({"new.html": "n\n"})
        code, out = self.check(refuses=True, STUB_BROKEN="1")
        warnings = [line for line in out.splitlines() if line.startswith("::warning")]
        self.assertEqual(len(warnings), 1, "a broken picker does not give one warning:\n" + out)
        self.assertIn("not judged", warnings[0])
        self.assert_no_gap(out, "new.html")
        self.assertEqual(code, 0, "a broken picker fails the step:\n" + out)

    def test_a_pull_request_checkout_with_no_origin_head_is_still_judged(self):
        self.commit({"new.html": "n\n"})
        self.git("push", "-q", "origin", "lane")
        self.git("checkout", "-q", "--detach", "main")
        self.git("merge", "-q", "--no-ff", "-m", "merge", "lane")
        self.git("push", "-q", "origin", "HEAD:refs/pull/1/merge")
        # As actions/checkout does it: init, then a fetch with its own refspecs, which makes no origin/HEAD.
        self.child = os.path.join(self.temp, "workspace")
        os.makedirs(self.child)
        self.git("init", "-q")
        self.git("remote", "add", "origin", self.bare)
        self.git("fetch", "-q", "origin", "+refs/heads/*:refs/remotes/origin/*",
                 "+refs/pull/1/merge:refs/remotes/pull/1/merge")
        self.git("checkout", "-q", "--force", "refs/remotes/pull/1/merge")
        self.assertEqual(self.git("for-each-ref", "refs/remotes/origin/HEAD"), "", "the fixture has an origin/HEAD")
        code, out = self.check(refuses=True)
        self.assert_gap(out, "new.html")
        self.assertEqual(code, 1, out)

    def test_a_lane_behind_the_default_branch_is_still_judged_on_its_own_files(self):
        self.commit({"new.html": "n\n"})
        self.git("checkout", "-q", "main")
        self.commit({"mains_own.html": "m\n"})
        self.git("push", "-q", "origin", "main")
        self.git("checkout", "-q", "lane")
        before = self.git("rev-parse", "origin/HEAD", "origin/main", "HEAD")
        code, out = self.check(refuses=True)
        self.assert_gap(out, "new.html")
        self.assert_no_gap(out, "mains_own.html")
        self.assertEqual(code, 1, out)
        self.assertEqual(self.git("rev-parse", "origin/HEAD", "origin/main", "HEAD"), before,
                         "the check moved a ref of the checkout, which a lane shares with other worktrees")


if __name__ == "__main__":
    unittest.main()
