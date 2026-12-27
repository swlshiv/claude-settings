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
import glob
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per test run (lint/_test_temp.py)
sys.path.insert(0, os.path.join(HERE, "..", "testing"))
import tracked_tree  # noqa: E402  rm_tree clears read-only git objects (testing/tracked_tree.py)
sys.path.append(os.path.join(HERE, "..", "skills", "ci-hygiene"))
import pick_check  # noqa: E402  the home of which added file needs no test
import added_files  # noqa: E402  the home of REFUSES

MODULE = os.path.join(HERE, "added_files.py")
REFUSING = ("import sys; sys.path.insert(0, sys.argv[1]); import added_files; added_files.REFUSES = True; "
            "sys.exit(added_files.main([sys.argv[2]]))")
STUB = """import json, os, sys
path = sys.argv[sys.argv.index("--tests-for") + 1]
with open(os.environ["STUB_LOG"], "a", encoding="utf-8") as handle:
    handle.write(path + "\\n")
with open(os.environ["STUB_LOG"] + ".cwd." + str(os.getpid()), "w", encoding="utf-8") as handle:
    handle.write(os.getcwd() + "\\n")
if os.environ.get("STUB_WAIT"):
    os.replace(os.environ["STUB_LOG"] + ".cwd." + str(os.getpid()), os.environ["STUB_LOG"] + ".waiting")
    open(os.environ["STUB_WAIT"]).close()  # held until a writer opens the pipe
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
        self.tmpdir = os.path.join(self.temp, "tmp")  # the check's own temp root: no other run writes into it
        os.makedirs(self.tmpdir)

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
                              env=self.environment(event, **env))
        self.assertNotIn("Traceback", done.stderr, done.stderr)
        self.assert_no_temp_left()
        return done.returncode, done.stdout

    def environment(self, event, **env):
        return dict(dict(GIT_ENV, BASE_SHA="origin/main", GITHUB_EVENT_PATH=event, STUB_LOG=self.log,
                         TMPDIR=self.tmpdir, PYTHONDONTWRITEBYTECODE="1"), **env)

    def assert_no_temp_left(self):
        """No folder of the check is left in its temp root, and no folder that the picker ran in is left anywhere."""
        left = glob.glob(os.path.join(self.tmpdir, "added-files-*"))
        for marker in glob.glob(self.log + ".cwd.*") + glob.glob(self.log + ".waiting"):
            with open(marker, encoding="utf-8") as handle:
                folder = handle.read().strip()
            if os.path.exists(folder) and not os.path.samefile(folder, self.child):
                left.append(folder)
        self.assertEqual(left, [], "the check left its temp clone behind: %s" % left)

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
        self.commit({"web/blockers/blockers.html": "<p>Don't</p>\n"})
        warned = self.check()  # as shipped
        refused = self.check(refuses=True)
        self.assert_gap(warned[1], "web/blockers/blockers.html")
        self.assertRegex(warned[1], r"(?m)^::warning::added-files: .*web/blockers/blockers\.html",
                         "a gap that only warns is no warning on the run, so a lane does not see it")
        self.assertIn("picker", warned[1], "the message does not give the mend")
        self.assertEqual(warned[0], int(added_files.REFUSES), "the shipped exit on a gap does not follow REFUSES")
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
        page = "web/x.html"  # outside the design folder, where an .html file needs a test
        asked = (page, "docs/design/x/x.html", "docs/design/x/mockups/a.html", "web/.gitignore", "web/package-lock.json")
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

    def test_a_change_that_adds_only_markdown_starts_no_picker(self):
        self.commit({"docs/notes/a-note.md": "n\n"})
        code, out = self.check(refuses=True)
        self.assertEqual(out.splitlines(), ["added-files: the pull request adds no file that the test-pick row judges"])
        self.assertEqual((code, self.starts()), (0, []), out)

    def test_added_files_that_all_have_a_test_get_the_no_gap_line(self):
        self.commit({"ok.py": "o = 1\n", "rules.json": json.dumps({"ok.py": ["test_base.py"]})})
        code, out = self.check(refuses=True)
        self.assertEqual(out.splitlines(), ["added-files: 1 added file(s), no gap"])
        self.assertIn("ok.py", self.starts(), "the picker was not asked, so the line proves nothing")
        self.assertEqual(code, 0, out)

    def test_a_repo_with_no_picker_passes_with_one_line(self):
        self.child = self.repo("no-picker")
        self.commit({"new.html": "n\n"})
        code, out = self.check(refuses=True)
        lines = [line for line in out.splitlines() if line.strip()]
        self.assertEqual(len(lines), 1, "a repository with no picker does not get one line:\n" + out)
        self.assertRegex(lines[0], r"^added-files: ")
        self.assertEqual(code, 0, out)
        self.git("remote", "remove", "origin")
        code, out = self.check(refuses=True, BASE_SHA="main")
        self.assertEqual(len(out.splitlines()), 1, "a repository with no origin does not get one line:\n" + out)
        self.assertRegex(out, r"^added-files: n/a, .*no origin")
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
        os.remove(os.path.join(self.child, "bare.py"))  # main deletes a file after the fork: the lane did not add it
        self.commit({"mains_own.html": "m\n"})
        self.git("push", "-q", "origin", "main")
        self.git("checkout", "-q", "lane")
        before = self.git("rev-parse", "origin/HEAD", "origin/main", "HEAD")
        code, out = self.check(refuses=True)
        self.assert_gap(out, "new.html")
        self.assert_no_gap(out, "mains_own.html")
        self.assert_no_gap(out, "bare.py")
        self.assertEqual(code, 1, out)
        self.assertEqual(self.git("rev-parse", "origin/HEAD", "origin/main", "HEAD"), before,
                         "the check moved a ref of the checkout, which a lane shares with other worktrees")

    @unittest.skipUnless(hasattr(os, "mkfifo"), "SIGTERM and a named pipe are POSIX only")
    def test_a_check_stopped_by_sigterm_leaves_no_temp_clone(self):
        self.commit({"new.html": "n\n"})
        pipe = os.path.join(self.temp, "release")
        os.mkfifo(pipe)

        def release():
            try:
                os.close(os.open(pipe, os.O_WRONLY | os.O_NONBLOCK))
            except OSError:  # no picker is left waiting
                pass

        self.addCleanup(release)
        event = os.path.join(self.temp, "event.json")
        with open(event, "w", encoding="utf-8") as handle:
            json.dump({"pull_request": {"body": ""}}, handle)
        waiting = self.log + ".waiting"
        with open(os.path.join(self.temp, "out.log"), "w+", encoding="utf-8") as out:
            run = subprocess.Popen([sys.executable, MODULE, self.child], cwd=self.temp, stdout=out, stderr=out,
                                   env=self.environment(event, STUB_WAIT=pipe))
            self.addCleanup(run.wait)
            self.addCleanup(run.kill)
            end = time.monotonic() + 240  # a hang guard, far above the run
            while not os.path.exists(waiting) and run.poll() is None and time.monotonic() < end:
                time.sleep(0.02)
            out.seek(0)
            self.assertTrue(os.path.exists(waiting), "the picker never started:\n" + out.read())
            with open(waiting, encoding="utf-8") as handle:
                clone = handle.read().strip()
            self.assertIn("added-files-", clone, "the picker does not run in the check's temp clone")
            self.assertTrue(os.path.isdir(clone), "the temp clone is not there while the picker waits")
            run.send_signal(signal.SIGTERM)
            run.wait(timeout=240)
        self.assertNotEqual(run.returncode, 0, "a stopped check passes")
        self.assert_no_temp_left()

    def test_a_hidden_line_or_a_reason_of_dots_excuses_nothing(self):
        hidden = ("incomment.html", "infence.html", "intilde.html", "nested.html", "onedot.html", "dots.html",
                  "unclosed.html")
        shown = ("inline.html", "after_fence.html", "after_comment.html")
        self.commit({path: "x\n" for path in hidden + shown})

        def line(path, reason="read by eye..."):
            return "No test of its own: %s -- %s" % (path, reason)

        body = "\r\n".join([
            "Don't hide this: `<!--` opens a comment.", line("inline.html"),
            "```text", "<!-- an opener in a fence opens no comment", "```", line("after_fence.html"),
            "<!--", "```", "-->", line("after_comment.html"),
            "<!--", line("incomment.html"), "-->",
            "```", line("infence.html"), "```",
            "~~~md", line("intilde.html"), "~~~",
            "````", "```", line("nested.html"), "````",
            line("onedot.html", "."), line("dots.html", "..."),
            "<!--", line("unclosed.html")])
        code, out = self.check(body, refuses=True)
        for path in shown:
            with self.subTest(shown=path):
                self.assert_no_gap(out, path)
        for path in hidden:
            with self.subTest(hidden=path):
                self.assert_gap(out, path)
        self.assertEqual(code, 1, out)

    @unittest.skipIf(os.name == "nt", "Windows allows no newline in a file name")
    def test_an_added_file_whose_name_holds_a_newline_is_named(self):
        self.commit({"new\nline.html": "n\n", "plain.html": "p\n"})
        out = self.check(refuses=True)[1]
        self.assert_gap(out, "plain.html")
        self.assertRegex(out, r"(?m)^::warning::added-files: .*new(%0A|\\n)line\.html",
                         "the file with a newline in its name is passed over:\n" + out)

    def test_only_the_module_docstring_says_that_the_check_warns(self):
        def read(*parts):
            with open(os.path.join(HERE, "..", *parts), encoding="utf-8") as handle:
                return handle.read()

        action = read("actions", "claude-md-cites", "action.yml")
        step = [block for block in re.split(r"(?m)^    - name:", action) if "added_files.py\" " in block]
        self.assertEqual(len(step), 1, "the step that runs the check is gone")
        claim = re.compile(r"(?i)warns?\s+only|only\s+warns?|warns\s+while")
        said = {"the step's name": step[0].splitlines()[0],
                "the action's description": action.partition("\nruns:")[0].partition("Step 7")[2]}
        self.assertEqual({where: claim.findall(text) for where, text in said.items() if claim.search(text)}, {},
                         "these texts say the check warns, which the flip of REFUSES makes false")
        self.assertIn("warns while `REFUSES` is false", " ".join(added_files.__doc__.split()),
                      "the module's docstring does not say when the check warns")


if __name__ == "__main__":
    unittest.main()
