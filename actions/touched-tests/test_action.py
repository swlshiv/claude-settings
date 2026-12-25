"""Tests the touched-tests action on throwaway repos. `python3 actions/touched-tests/test_action.py`.
The action runs only the test files a pull request edits, over HEAD^1..HEAD of a merge checkout.

The names touched_tests.py provides, which these cases use:
- `main(argv=None, profiles=None) -> int`: argv is `--profile NAME`, `profiles` defaults to
  mutate_guard.REPLAY_PROFILES, the checkout is the working folder, and the return is the exit code (0 green, 1 red).
- Environment it reads: GITHUB_HEAD_REF and GITHUB_STEP_SUMMARY.
- Lines it prints, each from column 0: `PASS <path>` or `FAIL <path>` for each picked file, and
  `not run here: <path>, <path>` for the changed files it did not run."""
import json, os, re, subprocess, sys, unittest, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "lint"))
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
sys.path.insert(0, os.path.join(HERE, "..", "..", "hooks"))
import mutate_guard  # noqa: E402  REPLAY_PROFILES, the one home of a profile's keys
from workflow_steps import drop_comment  # noqa: E402  the one home of the workflow step reader
sys.path.insert(0, os.path.join(HERE, "..", "stable-mover"))
from test_proof_step import action_steps, run_text  # noqa: E402  the reader of a composite action's steps

RUN_FOLDER = _test_temp.run_folder()
SCRIPT = os.path.join(HERE, "touched_tests.py")
ACTION = os.path.join(HERE, "action.yml")
DRIVER = ("import json, sys; sys.path.insert(0, sys.argv[1]); import touched_tests; "
          "sys.exit(touched_tests.main(['--profile', sys.argv[3]], profiles={'fake': json.loads(sys.argv[2])}))")

PASSES = "print('ran')\n"
FAILS = "import sys\nprint('FAIL: the band is wrong')\nsys.exit(1)\n"
RAISES = "raise RuntimeError('boom')\n"
KILLED = "import os, signal\nos.kill(os.getpid(), getattr(signal, 'SIGKILL', signal.SIGTERM))\n"
HANGS = "import time\ntime.sleep(600)\n"
SKIP_LINE = "live-store: SKIPPED - no store on this machine"
POWERSHELL_SUITES = {
    "tests/green.ps1": "Write-Output 'ran'\nexit 0\n",
    "tests/exit_one.ps1": "Write-Output 'ran'\nexit 1\n",
    "tests/throws.ps1": "throw 'boom'\n",
    "tests/no_parse.ps1": "if (\n",
}


def profile(**over):
    """A real REPLAY_PROFILES entry, pointed at tests/ and this Python."""
    base = dict(mutate_guard.REPLAY_PROFILES["claude_settings"], code=r"^src/.*\.py$", tests=r"^tests/test_[^/]*\.py$",
                argv=[sys.executable, "{suite}"])
    return dict(base, **over)


def installs(package, code=0):
    """An install argv that makes node_modules/<package> in the install folder, or exits `code` instead."""
    if code:
        return [sys.executable, "-c", "raise SystemExit(%d)" % code]
    return [sys.executable, "-c", "import os, sys; os.makedirs(os.path.join(sys.argv[1], 'node_modules', %r))" % package,
            "{deps}"]


def fresh():
    folder = os.path.join(RUN_FOLDER, uuid.uuid4().hex)
    os.makedirs(folder)
    return folder


def environment(extra=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GITHUB_") and k != "VERDICT_HANG_SECONDS"}
    temp = fresh()
    env.update(TMPDIR=temp, TEMP=temp, TMP=temp, PYTHONDONTWRITEBYTECODE="1", GIT_AUTHOR_NAME="t",
               GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
    env.update(extra or {})
    return env


def git(repo, *args):
    subprocess.run(["git", "-C", repo, "-c", "core.hooksPath=%s" % os.devnull, *args], check=True,
                   capture_output=True, env=environment())


def put(repo, files):
    """Write each file. A None text removes it."""
    for path, text in files.items():
        full = os.path.join(repo, path)
        if text is None:
            os.remove(full)
            continue
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)


def merge_checkout(base, change):
    """A repo whose HEAD is the merge of a branch holding `change` into a main holding `base`."""
    repo = fresh()
    git(repo, "init", "-q", "-b", "main")
    put(repo, dict({"README.md": "base\n"}, **base))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "base")
    git(repo, "checkout", "-q", "-b", "topic")
    put(repo, change)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "change")
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "-m", "merge", "topic")
    return repo


def shallow(repo, depth):
    dest = os.path.join(fresh(), "clone")
    subprocess.run(["git", "clone", "-q", "--depth", str(depth), "file://" + repo.replace(os.sep, "/"), dest],
                   check=True, capture_output=True, env=environment())
    return dest


class ActionCase(unittest.TestCase):
    def run_action(self, repo, fake=None, env=None, name="fake"):
        """(exit code, output, job summary) of one run of the action in checkout `repo`."""
        self.assertTrue(os.path.isfile(SCRIPT), "actions/touched-tests/touched_tests.py is missing")
        summary = os.path.join(fresh(), "summary.md")
        done = subprocess.run([sys.executable, "-c", DRIVER, HERE, json.dumps(fake or profile()), name], cwd=repo,
                              env=environment(dict({"GITHUB_STEP_SUMMARY": summary}, **(env or {}))),
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace",
                              timeout=300)
        written = ""
        if os.path.exists(summary):
            with open(summary, encoding="utf-8") as handle:
                written = handle.read()
        return done.returncode, done.stdout, written

    def ran(self, output):
        """{path: "PASS" or "FAIL"} from the action's per-file lines."""
        return {path: word for word, path in re.findall(r"^(PASS|FAIL) (tests/\S+\.(?:py|ps1)|\w/tests/\S+\.py)", output, re.M)}


class PickCases(ActionCase):
    def test_only_an_edited_test_file_runs_and_a_pass_is_green(self):
        repo = merge_checkout({"tests/test_old.py": FAILS}, {"tests/test_a.py": PASSES})
        code, output, _ = self.run_action(repo)
        self.assertEqual(code, 0, output)
        self.assertEqual(self.ran(output), {"tests/test_a.py": "PASS"}, output)

    def test_a_deleted_test_is_not_picked(self):
        repo = merge_checkout({"tests/test_gone.py": PASSES}, {"tests/test_gone.py": None, "tests/test_a.py": PASSES})
        code, output, _ = self.run_action(repo)
        self.assertEqual(code, 0, "a deleted test was run\n" + output)
        self.assertEqual(self.ran(output), {"tests/test_a.py": "PASS"}, output)

    def test_each_changed_file_that_did_not_run_is_named(self):
        repo = merge_checkout({}, {"tests/test_a.py": PASSES, "src/app.py": "x = 1\n",
                                   "scripts/price-selftest.py": PASSES, "ios/tests/test_mac.py": FAILS})
        # A real `pick_only` part holds no argv: its suites cannot run here.
        parts = {"mac": {"tests": r"^ios/tests/test_[^/]*\.py$", "pick_only": True}, "linux": profile()}
        code, output, _ = self.run_action(repo, {"parts": parts})
        self.assertEqual(code, 0, output)
        self.assertEqual(self.ran(output), {"tests/test_a.py": "PASS"}, output)
        lines = [line for line in output.splitlines() if line.startswith("not run here:")]
        self.assertEqual(len(lines), 1, "want one 'not run here:' list\n" + output)
        self.assertIn("src/app.py", lines[0])
        self.assertIn("scripts/price-selftest.py", lines[0])
        self.assertIn("ios/tests/test_mac.py", lines[0])
        self.assertNotIn("tests/test_a.py", lines[0])

    def test_no_edited_test_is_green_and_says_this_run_proves_no_test(self):
        base = {"package-lock.json": "{}\n"}
        repo = merge_checkout(base, {"src/app.py": "x = 1\n"})
        code, output, summary = self.run_action(repo, profile(install=installs("pkg", code=3)))
        self.assertEqual(code, 0, "nothing was picked, so nothing is installed\n" + output)
        want = "no edited test file among 1 changed files; this run proves no test"
        self.assertIn(want, output)
        self.assertIn(want, summary, "the job summary does not say that no test ran")

    def test_a_batch_head_picks_nothing_and_says_so(self):
        repo = merge_checkout({}, {"tests/test_a.py": FAILS})
        code, output, _ = self.run_action(repo, env={"GITHUB_HEAD_REF": "batch-7"})
        self.assertEqual(code, 0, output)
        self.assertEqual(self.ran(output), {}, output)
        self.assertIn("batch-", output, "the run does not say why it picked nothing")
        code, output, _ = self.run_action(repo, env={"GITHUB_HEAD_REF": "feature"})
        self.assertEqual(code, 1, "a head that is no batch still runs its edited tests\n" + output)

    def test_a_checkout_without_both_parents_is_red_and_names_the_fetch_depth(self):
        repo = merge_checkout({}, {"tests/test_a.py": PASSES})
        code, output, _ = self.run_action(shallow(repo, 2))
        self.assertEqual((code, self.ran(output)), (0, {"tests/test_a.py": "PASS"}), output)
        one_parent = merge_checkout({}, {"tests/test_a.py": PASSES})
        git(one_parent, "checkout", "-q", "topic")
        for name, checkout in (("depth 1", shallow(repo, 1)), ("a commit that is no merge", one_parent)):
            code, output, _ = self.run_action(checkout)
            self.assertEqual(code, 1, "%s read as an empty pick\n%s" % (name, output))
            self.assertIn("fetch-depth: 2", output, name)


    def test_a_checkout_that_is_not_the_run_s_commit_is_red(self):
        """A checkout of the pull request's own head, whose tip is a merge of main: HEAD^1..HEAD is main's change."""
        repo = merge_checkout({}, {"tests/test_a.py": FAILS})
        git(repo, "checkout", "-q", "-b", "other", "main~1")
        put(repo, {"src/main.py": "x = 1\n"})
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "main moves")
        git(repo, "checkout", "-q", "topic")
        git(repo, "merge", "-q", "--no-ff", "-m", "merge main", "other")
        code, output, _ = self.run_action(shallow(repo, 2), env={"GITHUB_SHA": "1" * 40})
        self.assertEqual(code, 1, "the wrong checkout read as green, and the edited test never ran\n" + output)
        self.assertIn("fetch-depth: 2", output)
        self.assertIn("merge commit", output)
        right = merge_checkout({}, {"tests/test_a.py": PASSES})
        head = subprocess.run(["git", "-C", right, "rev-parse", "HEAD"], check=True, capture_output=True, text=True,
                              env=environment()).stdout.strip()
        for name, env in (("GITHUB_SHA is HEAD", {"GITHUB_SHA": head}), ("GITHUB_SHA is not set", {})):
            code, output, _ = self.run_action(right, env=env)
            self.assertEqual((code, self.ran(output)), (0, {"tests/test_a.py": "PASS"}), "%s\n%s" % (name, output))

    def test_an_unknown_profile_is_red_and_lists_the_known_names(self):
        repo = merge_checkout({}, {"tests/test_a.py": PASSES})
        code, output, _ = self.run_action(repo, name="nosuch")
        self.assertEqual(code, 1, output)
        self.assertRegex(output, r"nosuch.*known: fake")


class RunCases(ActionCase):
    def test_a_failing_file_is_red_and_every_other_file_still_runs(self):
        repo = merge_checkout({}, {"tests/test_a.py": FAILS, "tests/test_b.py": PASSES})
        code, output, _ = self.run_action(repo)
        self.assertEqual(code, 1, "a failing file's exit code was ignored\n" + output)
        self.assertEqual(self.ran(output), {"tests/test_a.py": "FAIL", "tests/test_b.py": "PASS"}, output)
        self.assertIn("FAIL: the band is wrong", output, "the failing file's own output is not shown")

    def test_a_crash_is_red(self):
        for name, text in (("a traceback", RAISES), ("a killed process", KILLED)):
            code, output, _ = self.run_action(merge_checkout({}, {"tests/test_a.py": text}))
            self.assertEqual((code, self.ran(output)), (1, {"tests/test_a.py": "FAIL"}), "%s\n%s" % (name, output))

    def test_a_hang_is_stopped_and_red(self):
        repo = merge_checkout({}, {"tests/test_a.py": HANGS})
        code, output, _ = self.run_action(repo, env={"VERDICT_HANG_SECONDS": "5"})
        self.assertEqual((code, self.ran(output)), (1, {"tests/test_a.py": "FAIL"}), output)

    def test_a_suites_own_skip_is_printed_on_a_pass(self):
        repo = merge_checkout({}, {"tests/test_a.py": "print(%r)\n" % SKIP_LINE})
        code, output, _ = self.run_action(repo)
        self.assertEqual(code, 0, output)
        self.assertIn(SKIP_LINE, output.splitlines(), "the skip is hidden, so it reads as a run")

    def test_the_tests_get_no_github_variables(self):
        leak = ("import os, sys\nfound = sorted(k for k in os.environ if k.startswith('GITHUB_'))\n"
                "if found:\n    print('FAIL: the test can read %s' % found)\n    sys.exit(1)\n")
        repo = merge_checkout({}, {"tests/test_a.py": leak})
        code, output, _ = self.run_action(repo, env={"GITHUB_TOKEN": "not-a-token", "GITHUB_WORKSPACE": repo})
        self.assertEqual((code, self.ran(output)), (0, {"tests/test_a.py": "PASS"}), output)


@unittest.skipUnless(os.name == "nt", "Windows PowerShell runs on Windows only")
class PowerShellCases(ActionCase):
    def test_the_exit_code_of_a_ps1_suite_decides(self):
        argv = mutate_guard.REPLAY_PROFILES["tile_windows"]["argv"]
        repo = merge_checkout({}, POWERSHELL_SUITES)
        code, output, _ = self.run_action(repo, profile(tests=r"^tests/[^/]+\.ps1$", argv=argv))
        self.assertEqual(self.ran(output), {"tests/green.ps1": "PASS", "tests/exit_one.ps1": "FAIL",
                                            "tests/throws.ps1": "FAIL", "tests/no_parse.ps1": "FAIL"}, output)
        self.assertEqual(code, 1, output)


class InstallCases(ActionCase):
    def test_the_packages_of_every_part_are_installed_when_one_part_is_picked(self):
        parts = {name: profile(tests=r"^%s/tests/test_[^/]*\.py$" % name, install=installs("pkg-" + name),
                               lockfile=name + "/package-lock.json") for name in ("a", "b")}
        needs = ("import os, sys\nfor path in ('a/node_modules/pkg-a', 'b/node_modules/pkg-b'):\n"
                 "    if not os.path.isdir(path):\n        print('FAIL: not installed: ' + path)\n        sys.exit(1)\n")
        repo = merge_checkout({"a/package-lock.json": "{}\n", "b/package-lock.json": "{}\n"},
                              {"a/tests/test_a.py": needs})
        code, output, _ = self.run_action(repo, {"parts": parts})
        self.assertEqual((code, self.ran(output)), (0, {"a/tests/test_a.py": "PASS"}), output)

    def test_a_failed_install_is_red(self):
        repo = merge_checkout({"package-lock.json": "{}\n"}, {"tests/test_a.py": PASSES})
        code, output, _ = self.run_action(repo, profile(install=installs("pkg", code=3)))
        self.assertEqual(code, 1, output)
        self.assertNotIn("PASS", self.ran(output).values(), output)
        self.assertIn("install", output.lower(), "the red does not name the install")


class ActionFileCases(unittest.TestCase):
    def test_the_action_takes_the_profile_and_runs_the_script(self):
        self.assertTrue(os.path.isfile(ACTION), "actions/touched-tests/action.yml is missing")
        with open(ACTION, encoding="utf-8") as handle:
            text = handle.read()
        block = re.search(r"^inputs:\n((?:[ #].*\n|\n)+)", text, re.M)
        self.assertTrue(block, "action.yml declares no inputs")
        self.assertEqual(re.findall(r"^  ([\w-]+):", block.group(1), re.M), ["profile"])
        self.assertIn("touched_tests.py", text)
        self.assertIn("--profile", text)

    def test_a_windows_runner_starts_python_and_never_python3(self):
        """A Windows runner may answer `python3` with the Microsoft Store alias."""
        with open(ACTION, encoding="utf-8") as handle:
            steps = action_steps(handle.read())
        found = []
        for step in steps:
            # Only the `shell:` launcher and the `run:` text: a step's raw text holds the comment above the next step.
            run = run_text(step) or ""
            starts = (re.findall(r"^      shell:[ \t]*(python3?)\b", step, re.M)
                      + re.findall(r"(?m)(?:^|[;&|])[ \t]*(python3?)\b", run))
            if not starts:
                continue
            guard = re.search(r"^      if:(.*)$", step, re.M)
            found.append((drop_comment(guard.group(1).strip()) if guard else None, starts, '"$TOOL" --profile' in run))
        self.assertEqual(sorted(found, key=repr), [("runner.os != 'Windows'", ["python3", "python3"], True),
                                                   ("runner.os == 'Windows'", ["python", "python"], True)],
                         "action.yml does not split its Python starts by runner.os")


if __name__ == "__main__":
    unittest.main()
