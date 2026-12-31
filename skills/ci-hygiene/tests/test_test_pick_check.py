#!/usr/bin/env python3
"""Cases for skills/ci-hygiene/pick_check.py. Standard library only, no network.

    python3 skills/ci-hygiene/tests/test_test_pick_check.py

    pick_check.py --root <repo> [--profile NAME | --profile-file JSON] [--count 20]

The contract the cases pin:

- Each planted defect of `.github/known-defects.json` under `--root` is judged: `pick-miss` (exit 1) when the pick for
  its file leaves out its catching suite, a path or a unittest name; unknown (exit 2) when its file or catcher cannot
  be read; one line when there is no list. `all: <reason>` with no suite beside it is every test. No path is asked twice.

- `--profile-file` is the seam for a test profile. It takes the same JSON object as `--profile-file` of
  hooks/mutate_guard.py (one profile, or `{"parts": {...}}`). With neither flag, the profile is the last part of
  the origin URL, without `.git`, with `-` read as `_`.
- The changes are the newest `--count` first-parent commits of origin's default branch. A change whose paths all
  end in `.md` is left out, and so is a merge of a `batch-*` branch.
- `select` runs in `--root`, once per changed path that is not `.md`. A line it prints is a test when its part
  before `::` matches the profile's `tests`. Every other line is ignored.
- A path is covered when it matches `tests`, or `select` lists a test for it. An uncovered path runs every test,
  so its change skips nothing.
- Report lines on stdout: `changes: N`, `skip-any: K of N`, `no-rule: <path>`, `shared: <path> <picked>/<all>`
  (more than half), `whole-tree: <suite>` or `whole-tree: none ...`, `select-failed: <path> ...`,
  `missing-test: <path>: <suite>`, `checked-by: <path> <check>`, `gone: <count>`, `every-test: <path>`.
- `--also <path>`, any number of times, picks each such path once and prints `also: <path> <picked>/<all> wide`,
  `... narrow`, `also: <path> no rule` (no part names a test for it) or `also: <path> gone` (HEAD does not hold it). A
  listed test that does not exist gives the `missing-test` line. It changes no other line.
- A config path that a shared check reads, with no pick, is `checked-by`, not `no-rule`, when the checkout runs
  that check. A changed path that HEAD does not hold is counted in `gone`. A profile's lockfile, and the manifest
  beside a `package-lock.json`, that picks every test is `every-test`, not `shared`.
- Stored red runs, `skills/ci-hygiene/red_runs/<run id>.json` under `--root`, are replayed for the profile that each
  names: `pick-miss` (exit 1) for a failed test outside the pick, also on a run that ran everything, `stale-case`
  (exit 2) for a stored test or changed path that is gone. claude_settings picks by the checkout's `queue_pick`, another
  profile by its `select`, with `.md` paths left out unless every change is `.md`. `--replay-only` replays them with no
  history read and prints `replayed: N`. With `--profile-file` one line says that stored runs were not replayed.
- A records-only change of claude_settings does not count the RECORD_FREE_SUITES its pick leaves out as always run.
- An unreadable run file or a failed picker prints one `ERROR` line beside the other lines: exit 1 with a real
  finding, else 2.
- An unread report, a failed select and a listed test that does not exist each exit non-zero. A report that could
  not be read prints a line that starts `ERROR`.
"""
import argparse
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(SKILL))
SCRIPT = os.path.join(SKILL, "pick_check.py")
sys.path.insert(0, os.path.join(REPO, "lint"))
sys.path.insert(0, os.path.join(REPO, "hooks"))
sys.path.insert(0, SKILL)
import _test_install  # noqa: E402  the installed copy and its pointer clone
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
import mutate_guard  # noqa: E402  the home of WHOLE_TREE_SUITES
import pick_check  # noqa: E402
import select_words  # noqa: E402

RUN_FOLDER = _test_temp.run_folder()
TESTS = ["t/test_%s.py" % letter for letter in "abcd"]
TESTS_PATTERN = r"(^|/)test_[^/]*\.py$"

# The fake select of a fixture: it logs the path it is asked about, then prints that path's lines. An int in the map
# is an exit code. The map and the log sit outside the fixture repository.
FAKE_SELECT = """\
import json, sys
path = sys.argv[-1]
with open(%(log)r, "a") as log:
    log.write(path + "\\n")
with open(%(picks)r) as handle:
    answer = json.load(handle).get(path, [])
if isinstance(answer, int):
    sys.exit(answer)
print("\\n".join(answer))
"""


def git(cwd, *args):
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
    return subprocess.run(["git", "-C", cwd] + list(args), env=env, check=True, capture_output=True, text=True,
                          encoding="utf-8").stdout


class Fixture:
    """One repository with a base commit that holds TESTS, and a fake select outside it."""

    def __init__(self, name, picks, origin="fixture"):
        self.home = os.path.join(RUN_FOLDER, name)
        self.root = os.path.join(self.home, "repo")
        os.makedirs(self.root)
        self.log = os.path.join(self.home, "select.log")
        self.picks = os.path.join(self.home, "picks.json")
        with open(self.picks, "w", encoding="utf-8") as handle:
            json.dump(picks, handle)
        self.select = os.path.join(self.home, "fake_select.py")
        self.put(self.select, FAKE_SELECT % {"log": self.log, "picks": self.picks})
        self.number = 0
        git(self.root, "init", "-q", "-b", "main")
        owned = origin if "/" in origin else "o/" + origin
        git(self.root, "remote", "add", "origin", "https://example.invalid/%s.git" % owned)
        self.commit(TESTS, "base")

    def put(self, path, text):
        path = os.path.join(self.root, path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(text)

    def commit(self, paths, subject):
        for path in paths:
            self.put(path, "# %s\n" % subject)
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", subject)

    def squash(self, *paths):
        self.number += 1
        self.commit(paths, "change (#%d)" % self.number)

    def merge(self, branch, *commits):
        """A pull request merge of `branch`, one branch commit for each list of paths."""
        self.number += 1
        git(self.root, "checkout", "-q", "-b", branch)
        for index, paths in enumerate(commits):
            self.commit(paths, "%s %d" % (branch, index))
        git(self.root, "checkout", "-q", "main")
        git(self.root, "merge", "-q", "--no-ff", "-m", "Merge pull request #%d from o/%s" % (self.number, branch), branch)

    def remove(self, *paths):
        """One change that deletes `paths`."""
        for path in paths:
            os.remove(os.path.join(self.root, path))
        self.squash()

    def publish(self):
        git(self.root, "update-ref", "refs/remotes/origin/main", "main")
        git(self.root, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")

    def profile(self, value=None):
        """The path of a --profile-file: `value`, or one profile that runs the fake select."""
        path = os.path.join(self.home, "profile.json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(value or {"code": r"\.py$", "tests": TESTS_PATTERN,
                                "select": [sys.executable, self.select, "{path}"]}, handle)
        return path

    def asked(self):
        if not os.path.exists(self.log):
            return []
        with open(self.log, encoding="utf-8") as handle:
            return sorted(handle.read().split())


def run(root, *args, **extra):
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(extra)
    return subprocess.run([sys.executable, SCRIPT, "--root", root] + list(args), env=env, cwd=RUN_FOLDER,
                          capture_output=True, text=True, encoding="utf-8")


def lines(done, key):
    """The values of the report lines `key: value`, sorted."""
    return sorted(line[len(key) + 2:] for line in done.stdout.splitlines() if line.startswith(key + ": "))


class ReportCase(unittest.TestCase):
    def report(self, fixture, count, *extra):
        fixture.publish()
        done = run(fixture.root, "--count", str(count), *(extra or ("--profile-file", fixture.profile())))
        self.assertEqual(done.returncode, 0, "a complete report exits 0:\n%s%s" % (done.stdout, done.stderr))
        return done


class SkipAndRules(ReportCase):
    def test_skip_count_and_uncovered_paths(self):
        fixture = Fixture("skip", {
            "src/one.py": [TESTS[0], TESTS[1] + "::fam", "chatter the select also prints"],
            "src/all.py": TESTS,
            "src/bare.py": [],
            "data/rows.json": [],
            "conf/x.yml": [TESTS[0]],
        })
        fixture.squash("src/one.py", "conf/x.yml")      # both covered, `code` or not: skips
        fixture.squash("src/one.py", "data/rows.json")  # an uncovered path: skips nothing
        fixture.squash("src/bare.py")                   # a code file with an empty pick: skips nothing
        fixture.squash("src/all.py")                    # picks every test: skips nothing
        fixture.squash("src/one.py", "README.md")       # the .md path does not count: skips
        fixture.merge("lane", ["src/one.py"], ["data/rows.json"])  # one change, both commits: skips nothing
        done = self.report(fixture, 6)
        self.assertEqual(lines(done, "changes"), ["6"], done.stdout)
        self.assertEqual(lines(done, "skip-any"), ["2 of 6"], done.stdout)
        self.assertEqual(lines(done, "no-rule"), ["data/rows.json", "src/bare.py"], done.stdout)
        self.assertEqual(lines(done, "missing-test"), [], "a family line or a chatter line is no missing test")

    def test_a_changed_test_file_needs_no_rule(self):
        fixture = Fixture("testfile", {"src/bare.py": []})
        fixture.squash(TESTS[0])
        fixture.squash("src/bare.py")
        done = self.report(fixture, 2)
        self.assertEqual(lines(done, "no-rule"), ["src/bare.py"], done.stdout)
        self.assertEqual(lines(done, "skip-any"), ["1 of 2"], done.stdout)

    def test_a_shared_file_picks_more_than_half(self):
        fixture = Fixture("shared", {"src/hub.py": TESTS[:3], "src/half.py": TESTS[:2]})
        fixture.put("t/t7/group.py", "CHECKS = []\n")  # a suite
        fixture.put("t/t7/__init__.py", "# CHECKS = []\n")  # the profile's suite_filter says it is none
        fixture.commit([], "more tests")
        fixture.squash("src/hub.py")
        fixture.squash("src/half.py")
        fixture.squash("t/t7/group.py")
        fixture.squash("t/t7/__init__.py")
        profile = fixture.profile({"code": r"\.py$", "tests": TESTS_PATTERN + r"|^t/t7/[^/]+\.py$",
                                   "suite_filter": {"paths": r"^t/t7/", "keep": "defines_checks"},
                                   "select": [sys.executable, fixture.select, "{path}"]})
        done = self.report(fixture, 4, "--profile-file", profile)
        self.assertEqual(lines(done, "shared"), ["src/hub.py 3/5"],
                         "a file the suite_filter drops is no test:\n" + done.stdout)
        self.assertEqual(lines(done, "no-rule"), ["t/t7/__init__.py"], done.stdout)


def step(text, on="on: push\n", job=""):
    """A workflow whose one job has the steps `text`, under the trigger block `on`, with the further job key `job`."""
    return "%sjobs:\n  lint:\n    runs-on: ubuntu-latest\n%s    steps:\n%s" % (on, "    %s\n" % job if job else "", text)


ACTION = "      - uses: swlshiv/claude-settings/actions/%s@" + "a" * 40 + "\n"
ZIZMOR, CODE_CHECK = ACTION % "zizmor", ACTION % "code-check"


def both(key=""):
    """The two action steps, each with the step key `key`."""
    extra = "        %s\n" % key if key else ""
    return ZIZMOR + extra + CODE_CHECK + extra


VERSION_HOMES = [".tool-versions", ".python-version", ".nvmrc", ".node-version"]  # the tool-versions probe reads them
SCREENS_IOS = ".claude/screens-ios.json"
ALWAYS_CHECKED = [".claude/layout-extras.json", ".github/stamp.json", SCREENS_IOS] + VERSION_HOMES  # need no workflow step
CONFIG, DEPENDABOT = ".code-check.json", ".github/dependabot.yml"
BOTH = [CONFIG, DEPENDABOT]
ZIZMOR_READS = [".github/dependabot.yml", ".github/workflows/nightly.yaml", ".github/workflows/other.yml"]


def checked(done):
    """{path: check name} of the `checked-by` lines."""
    return dict((value.split(" ", 1) + [""])[:2] for value in lines(done, "checked-by"))


class CheckedElsewhere(ReportCase):
    def with_workflow(self, name, text, changed, picks=None, origin="fixture", files=()):
        """A fixture whose tracked workflow is `text`, with the other tracked `files` ({path: text}) and one change for
        each path of `changed`."""
        fixture = Fixture(name, picks or {}, origin=origin)
        fixture.put(".github/workflows/ci.yml", text)
        for path, content in dict(files).items():
            fixture.put(path, content)
        fixture.commit([], "add the workflow")
        for path in changed:
            fixture.squash(path)
        return fixture

    def test_a_config_a_shared_check_reads_is_checked_by_it(self):
        read = ALWAYS_CHECKED + ZIZMOR_READS + [".code-check.json"]
        unread = [".github/other.json", ".github/scripts/ci-scope.sh", ".github/workflows/notes.txt",
                  ".github/zizmor.yml", ".editorconfig", "src/bare.py", "sub/.code-check.json",
                  "sub/.github/workflows/ci.yml", ".claude/other.json", "x/.claude/shoot.json",
                  "x/.claude/screens-ios.json"] + ["sub/" + home for home in VERSION_HOMES]
        fixture = self.with_workflow("checked", step(ZIZMOR + CODE_CHECK), read + unread)
        fixture.squash(TESTS[0])
        done = self.report(fixture, len(read + unread) + 1)
        said = checked(done)
        self.assertEqual(sorted(said), sorted(read), "the wrong paths are checked-by:\n" + done.stdout)
        self.assertEqual(lines(done, "no-rule"), sorted(unread), "the wrong paths are no-rule:\n" + done.stdout)
        for paths, check in ((ZIZMOR_READS, "zizmor"), ([".code-check.json"], "code-check"),
                             ([".claude/layout-extras.json"], "layout"), ([".github/stamp.json"], r"\bci\b|merge"),
                             (VERSION_HOMES, "tool-versions"), ([SCREENS_IOS], "design|screen-check")):
            for path in paths:
                self.assertRegex(said[path], check, "%s names the wrong check:\n%s" % (path, done.stdout))
        self.assertEqual(lines(done, "skip-any"), ["1 of %d" % (len(read + unread) + 1)],
                         "a checked-by path still runs every test:\n" + done.stdout)

    def test_the_shoot_config_is_checked_with_no_workflow_step(self):
        config = ".claude/shoot.json"  # the design probe and bin/shoot read it; a session runs both
        done = self.report(self.with_workflow("shoot", step("      - run: make\n"), [config]), 1)
        said = checked(done)
        self.assertEqual((sorted(said), lines(done, "no-rule")), ([config], []),
                         "the shoot config is not checked-by:\n" + done.stdout)
        self.assertRegex(said[config], "design|shoot", "%s names the wrong check:\n%s" % (config, done.stdout))

    def test_a_workflow_check_excuses_only_when_a_step_runs_it(self):
        zizmor, code_check = [DEPENDABOT], [CONFIG]
        use = "swlshiv/claude-settings/actions/%s@v1"
        dollar = step("      - uses: $/actions/zizmor\n      - uses: $/actions/code-check\n")
        own = {"origin": "swlshiv/claude-settings",  # where `$/actions/` is claude-settings' own action
               "files": {"actions/%s/action.yml" % name: "runs:\n  using: composite\n"
                         for name in ("zizmor", "code-check")}}
        for name, text, excused in (
                ("dollar-in-claude-settings", dollar, BOTH),
                ("dollar-in-another-repo", dollar, []),
                ("another-owner", step("      - uses: someone/other/actions/zizmor@v1\n"), []),
                ("another-owners-fork", step("      - uses: someone/claude-settings/actions/zizmor@stable\n"), []),
                ("a-local-action", step("      - uses: ./.github/actions/code-check\n"), []),
                ("version-only", step("      - run: zizmor --version\n"), []),
                ("shared-actions", step(ZIZMOR + CODE_CHECK), code_check + zizmor),
                ("zizmor-only", step(ZIZMOR), zizmor),
                ("code-check-only", step(CODE_CHECK), code_check),
                ("upstream-action", step("      - uses: zizmorcore/zizmor-action@v1\n"), zizmor),
                ("run-step", step("      - run: pipx run zizmor .\n"), zizmor),
                ("lone-quote", step("      - name: Don't skip  # the audit\n        run: zizmor .\n"), zizmor),
                ("hash-in-string", step('      - run: |\n          echo "# /* //" && zizmor .\n'), zizmor),
                ("yaml-comments", step("      # - uses: %s\n      # run: zizmor .\n      - run: make  # uses: %s\n"
                                       % (use % "zizmor", use % "code-check")), []),
                ("shell-comment", step("      - run: |\n          # zizmor .\n          make  # zizmor .\n"), []),
                ("uses-in-a-block", step("      - run: |\n          echo '\n          uses: %s\n          uses: %s'\n"
                                         % (use % "zizmor", use % "code-check")), []),
                ("untracked", step("      - run: make\n"), [])):
            with self.subTest(workflow=name):
                fixture = self.with_workflow("runs-" + name, text, BOTH,
                                             **(own if name == "dollar-in-claude-settings" else {}))
                if name == "untracked":
                    fixture.put(".github/workflows/local.yml", step(ZIZMOR + CODE_CHECK))
                self.assert_excused(fixture, excused)

    def assert_excused(self, fixture, excused):
        """Of the two changes of BOTH, `excused` are checked-by and the rest are no-rule."""
        done = self.report(fixture, len(BOTH))
        self.assertEqual((sorted(checked(done)), lines(done, "no-rule")),
                         (sorted(excused), sorted(set(BOTH) - set(excused))), done.stdout)

    def test_a_step_that_cannot_run_or_fail_on_a_change_excuses_nothing(self):
        keys = (("if-false", "if: false"), ("if-false-expression", "if: ${{ false }}"),
                ("continue-on-error", "continue-on-error: true"))
        dead = [("step-" + name, step(both(key))) for name, key in keys]
        dead += [("job-" + name, step(both(), job=key)) for name, key in keys]
        dead += [("run-or-true", step("      - run: zizmor . || true\n"))]
        dead += [("on-" + name, step(both(), on=on)) for name, on in (
            ("dispatch", "on:\n  workflow_dispatch:\n"),
            ("dispatch-flow", "on: [workflow_dispatch]\n"),
            ("schedule", "on:\n  schedule:\n    - cron: '0 1 * * *'\n"),
            ("call-with-no-caller", "on:\n  workflow_call:\n"),
            ("trigger-in-a-comment", "on:\n  workflow_dispatch:  # not push:\n  # pull_request:\n"))]
        for name, text in dead:
            with self.subTest(workflow=name):
                self.assert_excused(self.with_workflow("dead-" + name, text, BOTH), [])

    def test_a_step_that_can_run_on_a_change_still_excuses(self):
        live = [("on-" + name, step(both(), on=on), {}) for name, on in (
            ("pull-request", "on:\n  pull_request:\n    branches: [main]\n"),
            ("pull-request-scalar", "on: pull_request\n"),
            ("push-flow", "on: [push]\n"),
            ("merge-group", "on:\n  merge_group:\n"),
            ("dispatch-and-pull-request", "on: [workflow_dispatch, pull_request]\n"))]
        off = "  off:\n    if: false\n    runs-on: x\n    steps:\n      - run: make\n"
        caller = "on: pull_request\njobs:\n  call:\n    uses: ./.github/workflows/ci.yml\n"
        live += [("if-not-cancelled", step(both("if: ${{ !cancelled() }}")), {}),
                 ("if-another", step(both("if: github.event_name == 'pull_request'")), {}),
                 ("beside-a-dead-job", step(both()) + off, {}),
                 ("called", step(both(), on="on:\n  workflow_call:\n"), {".github/workflows/caller.yml": caller})]
        for name, text, files in live:
            with self.subTest(workflow=name):
                self.assert_excused(self.with_workflow("live-" + name, text, BOTH, files=files), BOTH)

    def test_a_config_that_select_lists_a_test_for_keeps_its_grading(self):
        fixture = self.with_workflow("picked", step(ZIZMOR + CODE_CHECK),
                                     [".code-check.json", ".github/stamp.json", ".github/dependabot.yml"],
                                     {".code-check.json": TESTS[:3], ".github/stamp.json": TESTS[:1]})
        done = self.report(fixture, 3)
        self.assertEqual((sorted(checked(done)), lines(done, "shared"), lines(done, "no-rule")),
                         ([".github/dependabot.yml"], [".code-check.json 3/4"], []), done.stdout)

    def test_a_config_whose_only_listed_test_is_missing_is_not_excused(self):
        fixture = self.with_workflow("lost", step(ZIZMOR), [".github/stamp.json", ".claude/layout-extras.json"],
                                     {".github/stamp.json": ["t/test_gone.py"]})
        fixture.publish()
        done = run(fixture.root, "--count", "2", "--profile-file", fixture.profile())
        self.assertEqual((done.returncode, sorted(checked(done)), lines(done, "no-rule"), lines(done, "missing-test")),
                         (1, [".claude/layout-extras.json"], [".github/stamp.json"],
                          [".github/stamp.json: t/test_gone.py"]), done.stdout + done.stderr)


class DeletedPaths(ReportCase):
    def test_a_gone_path_that_picks_more_than_half_is_not_shared(self):
        for name, pick in (("more-than-half", TESTS[:3]), ("every-test", TESTS)):
            with self.subTest(pick=name):
                fixture = Fixture("gone-" + name, {"src/gone.py": pick, "src/held.py": pick})
                fixture.commit(["src/gone.py"], "add the file")
                fixture.remove("src/gone.py")
                fixture.squash("src/held.py")  # the control: the same pick at a path HEAD holds
                done = self.report(fixture, 2)
                self.assertEqual((lines(done, "shared"), lines(done, "gone")),
                                 (["src/held.py %d/4" % len(pick)], ["1"]), done.stdout)

    def test_a_path_that_head_does_not_hold_is_counted_as_gone(self):
        fixture = Fixture("deleted", {"src/one.py": [TESTS[0]]})
        fixture.commit(["src/old.py", "src/back.py", "src/held.py", ".github/stamp.json"], "add the files")
        fixture.remove("src/old.py")
        fixture.remove(".github/stamp.json", TESTS[3])
        fixture.remove("src/back.py")
        fixture.squash("src/back.py")  # deleted, then added again: present
        fixture.squash("src/held.py")
        fixture.squash("src/one.py")
        fixture.publish()
        os.remove(os.path.join(fixture.root, "src/held.py"))  # HEAD still holds it
        done = run(fixture.root, "--count", "6", "--profile-file", fixture.profile())
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(lines(done, "gone"), ["3"], done.stdout)
        self.assertEqual(lines(done, "no-rule"), ["src/back.py", "src/held.py"], done.stdout)
        self.assertEqual(lines(done, "checked-by"), [], "a deleted config is gone, not checked-by:\n" + done.stdout)
        self.assertEqual(lines(done, "skip-any"), ["1 of 6"], "a gone path makes no change easier to skip:\n" + done.stdout)


class Lockfiles(ReportCase):
    def test_a_lockfile_that_every_test_needs_is_not_shared(self):
        every = ["app/package-lock.json", "app/package.json", "requirements.txt"]
        wide = ["package.json", "pyproject.toml", "src/hub.py"]
        picks = {path: TESTS for path in every + wide}
        picks.update({"web/package-lock.json": TESTS[:3], "web/package.json": TESTS[:3], "bare/package-lock.json": []})
        fixture = Fixture("locks", picks)
        for path in sorted(picks):
            fixture.squash(path)
        select = [sys.executable, fixture.select, "{path}"]
        profile = fixture.profile({"parts": {
            name: {"code": r"\.py$", "tests": TESTS_PATTERN, "select": select, "lockfile": lockfile}
            for name, lockfile in (("app", "app/package-lock.json"), ("py", "requirements.txt"),
                                   ("web", "web/package-lock.json"), ("bare", "bare/package-lock.json"))}})
        done = self.report(fixture, len(picks), "--profile-file", profile)
        self.assertEqual(lines(done, "every-test"), every, done.stdout)
        self.assertEqual(lines(done, "shared"), sorted(["%s 4/4" % path for path in wide]
                                                       + ["web/package-lock.json 3/4", "web/package.json 3/4"]),
                         done.stdout)
        self.assertEqual(lines(done, "no-rule"), ["bare/package-lock.json"], done.stdout)


class WhichChanges(ReportCase):
    def test_newest_single_changes_of_the_default_branch(self):
        fixture = Fixture("which", {})
        fixture.squash("old.cfg")                          # older than the count
        fixture.squash("squashed.cfg")
        fixture.merge("claude/batch-notes", ["merged.cfg"])  # `batch` in a name does not mark an integration branch
        fixture.merge("batch-top", ["batched.cfg"])
        fixture.squash("README.md", "docs/a.md")
        fixture.publish()
        git(fixture.root, "checkout", "-q", "-b", "elsewhere")
        fixture.commit(["unmerged.cfg"], "not on the default branch")
        done = run(fixture.root, "--count", "2", "--profile-file", fixture.profile())
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(lines(done, "changes"), ["2"], done.stdout)
        self.assertEqual(lines(done, "no-rule"), ["merged.cfg", "squashed.cfg"], done.stdout)
        # A checkout behind origin lacks what the newest change added, so it cannot be judged.
        git(fixture.root, "checkout", "-q", "main")
        fixture.squash("t/test_e.py")
        fixture.publish()
        git(fixture.root, "checkout", "-q", "--detach", "main~1")
        done = run(fixture.root, "--count", "1", "--profile-file", fixture.profile())
        said = done.stdout + done.stderr
        self.assertEqual(done.returncode, 2, "a checkout behind origin is unread:\n" + said)
        self.assertRegex(said, r"(?im)^ERROR.*checkout")
        self.assertRegex(said, r"(?im)^ERROR.*(behind|stale)")
        self.assertEqual(lines(done, "skip-any"), [], done.stdout)

    def test_the_count_is_20_by_default(self):
        fixture = Fixture("twenty", {})
        for index in range(21):
            fixture.squash("f%02d.cfg" % index)
        fixture.publish()
        done = run(fixture.root, "--profile-file", fixture.profile())
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(lines(done, "changes"), ["20"], done.stdout)
        self.assertEqual(lines(done, "no-rule"), ["f%02d.cfg" % index for index in range(1, 21)], done.stdout)


class Cost(ReportCase):
    def files(self, root):
        found = []
        for folder, names, plain in os.walk(root):
            names[:] = [name for name in names if name != ".git"]
            found.extend(os.path.relpath(os.path.join(folder, name), root) for name in plain)
        return sorted(found)

    def test_one_select_per_changed_file_and_no_file_written(self):
        fixture = Fixture("cost", {"src/one.py": [TESTS[0]]})
        fixture.squash("src/one.py", "README.md")
        fixture.squash("src/one.py", "src/two.py")
        before = self.files(fixture.home)
        profile = fixture.profile()
        self.report(fixture, 2, "--profile-file", profile)
        self.assertEqual(fixture.asked(), ["src/one.py", "src/two.py"], "one select for each changed non-.md file")
        self.assertEqual(self.files(fixture.home), sorted(before + ["profile.json", "select.log"]),
                         "the check writes no file; only the fake select's log is new")

    def test_parts_share_one_select_and_join_their_tests(self):
        fixture = Fixture("parts", {"src/x.py": [TESTS[0], "js/x.test.mjs"]})
        fixture.commit(["js/x.test.mjs", "js/y.test.mjs", "js/z.test.mjs"], "more tests")
        fixture.squash("src/x.py")
        select = [sys.executable, fixture.select, "{path}"]
        profile = fixture.profile({"parts": {
            "py": {"code": r"\.py$", "tests": TESTS_PATTERN, "select": select},
            "js": {"code": r"\.mjs$", "tests": r"\.test\.mjs$", "select": select},
        }})
        done = self.report(fixture, 1, "--profile-file", profile)
        self.assertEqual(lines(done, "skip-any"), ["1 of 1"], done.stdout)
        self.assertEqual(lines(done, "shared"), [], "2 of the 7 tests of both parts is not more than half")
        self.assertEqual(fixture.asked(), ["src/x.py"])


# Each child profile with Swift in its repository: (profile, its select script, one test of its old parts, and rows of
# (changed product file, the suite that its select names)). The last changed file of each has no suite.
CHILD_PICKS = [
    ("mailaudit", None, "test/a.test.mjs", [  # its select is the shared picker, which runs for real
        ("native/ManifestKit/Sources/ManifestKit/Assign.swift",
         "native/ManifestKit/Tests/ManifestKitTests/AssignTests.swift"),
        ("native/Manifest/Views/Shell.swift", "native/ManifestUITests/ShellUITests.swift"),
        ("native/ManifestKit/Sources/ManifestKit/Bare.swift", None)]),
    ("home", None, "web/a.test.js", [  # its select is the shared picker, which runs for real
        ("ios/HomeApp/Climate.swift", "ios/HomeAppTests/tests/ClimateTests.swift"),
        ("ios/HomeApp/Bare.swift", None)]),
    ("degen", "scripts/tests-for.py", "tests/server/test_a.py", [
        ("native/DegenKit/Sources/DegenKit/Feed.swift", "native/DegenKit/Tests/DegenKitTests/FeedTests.swift"),
        ("native/Degen/Shell.swift", "native/DegenUITests/ShellUITests.swift"),
        ("app/src/feed.ts", "app/tests/feed.spec.ts"),
        ("native/DegenKit/Sources/DegenKit/Bare.swift", None)]),
    ("ios_adblock", None, "chrome/test/a.test.mjs", [  # its select is the shared picker, which runs for real
        ("ios/AdBlockKit/Sources/AdBlockKit/Rules.swift", "ios/AdBlockKit/Tests/AdBlockKitTests/RulesTests.swift"),
        ("ios/Shared/Lists.swift", "ios/Tests/ListsTests.swift"),
        ("ios/Shared/Bare.swift", None)]),
]


class ChildParts(ReportCase):
    """The real profile of a child. A child's own select is faked in its place; the shared picker reads `reads:` lines."""

    def test_a_swift_or_web_file_whose_select_names_its_test_needs_no_rule(self):
        for name, script, old_test, rows in CHILD_PICKS:
            with self.subTest(profile=name):
                picks = {path: [suite] for path, suite in rows if suite}
                fixture = Fixture("child-" + name, picks, origin=name)
                suites = [suite for _, suite in rows if suite]
                if script is None:
                    for path, suite in rows:
                        if suite:
                            fixture.put(suite, "// reads: %s\n" % path)
                    parts = mutate_guard.REPLAY_PROFILES[name]["parts"].values()
                    named = {suite for part in parts for suite in part.get("last_resort", [])}
                    named |= {suite for part in parts for entry in part.get("picks", {}).values() for suite in entry
                              if not suite.endswith("/")}  # the picker refuses a row that names a missing suite
                    for suite in sorted(named | {old_test}):
                        fixture.put(suite, "export const ok = 1;\n")
                    fixture.commit([], "tests")
                else:
                    fixture.put(script, FAKE_SELECT % {"log": fixture.log, "picks": fixture.picks})
                    fixture.commit([old_test] + suites, "tests and select")
                for path, _ in rows:
                    fixture.squash(path)
                done = self.report(fixture, len(rows), "--profile", name)
                self.assertEqual(lines(done, "no-rule"), sorted(path for path, suite in rows if not suite),
                                 "only the file whose select names no test has no rule:\n" + done.stdout)


# Python that runs pick_check where legacy-repos holds the design folder at art/drawn. Only that list moves a
# layout kind, and it sits in this repo's lint/layout.json, which no fixture repository can state.
MOVED_DESIGN = ("import os, runpy, sys; sys.argv = sys.argv[1:]; "
                "sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(sys.argv[0])), '..', '..', 'lint')); "
                "import layout; data = dict(layout.layout()); "
                "data['legacy-repos'] = {'o/held': {'design': 'art/drawn'}}; "
                "layout.layout = lambda: data; runpy.run_path(sys.argv[0], run_name='__main__')")


class Excused(ReportCase):
    def test_a_gitignore_a_mockup_and_a_lock_file_need_no_test(self):
        excused = [".gitignore", "web/.gitignore", "docs/design/mockups/big screen.html", "web/package-lock.json",
                   "server/uv.lock", "a/npm-shrinkwrap.json", "b/yarn.lock", "c/pnpm-lock.yaml", "d/poetry.lock",
                   "e/Cargo.lock", "f/Package.resolved"]
        named = ["src/lock.py", "src/gitignore.py", "web/index.html"]  # real source, beside them
        # An .html file anywhere below the design folder is a mockup, whatever its folders are named.
        excused += ["docs/design/step one/a b.html", "docs/design/x/deep/a.html", "docs/design/top.html"]
        named += ["docs/design/x/a.js", "docs/design/x/data.json", "docs/design/x/a.html.py",
                  "docs/designs/x/a.html", "src/docs/design/a.html"]
        fixture = Fixture("excused", {})
        fixture.squash(*excused + named)
        done = self.report(fixture, 1)
        with self.subTest(case="the design folder"):
            self.assertEqual(lines(done, "no-rule"), sorted(named), done.stdout)
        with self.subTest(case="a design folder the repo's layout moved"):
            fixture = Fixture("excused-moved", {})
            fixture.put(".claude/layout-extras.json",
                        json.dumps({"kinds": {"design": {"path": "art/drawn"}}, "rolled-out": True}))
            fixture.commit([], "the layout")
            fixture.squash("art/drawn/x/a.html", "art/other/x/a.html")
            fixture.publish()
            done = subprocess.run([sys.executable, "-c", MOVED_DESIGN, SCRIPT, "--root", fixture.root, "--count", "1",
                                   "--profile-file", fixture.profile()], cwd=RUN_FOLDER, capture_output=True,
                                  text=True, encoding="utf-8",
                                  env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")})
            self.assertEqual(done.returncode, 0, "a complete report exits 0:\n%s%s" % (done.stdout, done.stderr))
            self.assertEqual(lines(done, "no-rule"), ["art/other/x/a.html"], done.stdout)
        with self.subTest(case="a layout that cannot be read excuses nothing"):
            fixture = Fixture("excused-unread", {})
            fixture.put(".claude/layout-extras.json", "{not json")
            fixture.commit([], "a broken layout")
            fixture.squash("docs/design/x/a.html", "docs/design/mockups/a.html")
            done = self.report(fixture, 1)
            self.assertEqual(lines(done, "no-rule"), ["docs/design/mockups/a.html", "docs/design/x/a.html"], done.stdout)


# A select that notes each ask and each overlap: it holds a marker file in `folder` while it runs.
TIMED_SELECT = """\
import os, sys, time
if len([word for word in sys.argv[1:] if word != "--each"]) > 1:  # a run of many paths, answered with no `== ` line: each path is then asked alone
    print("harness/tests/a.test.mjs")
    sys.exit(0)
path, folder = sys.argv[-1], %(folder)r
mine = os.path.join(folder, "run-%%d" %% os.getpid())
open(mine, "w").close()
with open(os.path.join(folder, "asks"), "a") as log:
    log.write(path + "\\n")
gave_up = os.path.join(folder, "gave-up")
end = time.monotonic() + 10
seen = 1
while not os.path.exists(gave_up):
    seen = max(seen, sum(name.startswith("run-") for name in os.listdir(folder)))
    if seen > 1:
        break
    if time.monotonic() > end:
        open(gave_up, "w").close()
    time.sleep(0.02)
time.sleep(0.3)  # widens the window in which a further run would be seen
seen = max(seen, sum(name.startswith("run-") for name in os.listdir(folder)))
with open(os.path.join(folder, "seen"), "a") as log:
    log.write("%%d\\n" %% seen)
os.remove(mine)
print("harness/tests/a.test.mjs")
"""
Q_TEST = "harness/tests/a.test.mjs"
# Python that runs pick_check as on a machine of two cores.
TWO_CORES = ("import os, runpy, sys; os.cpu_count = lambda: 2; os.process_cpu_count = lambda: 2; "
             "sys.argv = sys.argv[1:]; runpy.run_path(sys.argv[0], run_name='__main__')")


# A picker that notes the paths of each run, and answers `all:` for one of them.
NOTING_PICKER = """\
import os, sys
paths = sys.argv[1:]
with open(%(log)r, "a") as log:
    log.write(" ".join(paths) + "\\n")
for path in paths:
    if len(paths) > 1:
        print("== " + path)
    print("all: cannot read it" if path == "src/odd.py" else "t/for_" + os.path.basename(path))
"""


# Two pickers that note the paths of each run. PLAIN prints no `== ` line, and with `refuses` takes one path only.
# HEADED prints a `== ` line for each path, also for one alone.
PLAIN_PICKER = """\
import os, sys
paths = sys.argv[1:]
with open(%(log)r, "a") as log:
    log.write(" ".join(paths) + "\\n")
if %(refuses)r and len(paths) > 1:
    sys.exit(2)
for path in paths:
    print("t/for_" + os.path.basename(path))
"""
HEADED_PICKER = """\
import os, sys
for path in sys.argv[1:]:
    print("== " + path)
    print("tests/test_" + os.path.basename(path))
"""


def picker(text):
    """(a folder, the command of a `{paths}` picker in it whose source is `text`)."""
    home = tempfile.mkdtemp(dir=RUN_FOLDER)
    script = os.path.join(home, "picker.py")
    with open(script, "w", encoding="utf-8") as handle:
        handle.write(text)
    return home, (sys.executable, script, "{paths}")


class Batched(unittest.TestCase):
    def test_a_paths_picker_with_no_header_lines_answers_as_one_ask_per_path(self):
        paths = ["src/b.py", "src/a.py"]
        want = {"src/b.py": (["t/for_b.py"], None), "src/a.py": (["t/for_a.py"], None)}
        for name, refuses in (("answers many as one union", False), ("refuses a second path", True)):
            with self.subTest(picker=name):
                log = os.path.join(tempfile.mkdtemp(dir=RUN_FOLDER), "runs")
                home, command = picker(PLAIN_PICKER % {"log": log, "refuses": refuses})
                with pick_check.Selects(home) as selects:
                    selects.ask_all(command, paths)
                    got = {path: selects.answer(command, path) for path in paths}
                self.assertEqual(got, want, "a `{paths}` picker with no `== ` line lost the answer of one ask per path")
                with open(log, encoding="utf-8") as handle:
                    self.assertEqual(sorted(handle.read().splitlines()), sorted(paths + [" ".join(paths)]),
                                     "not one run of many, then one run for each path")

    def test_a_paths_picker_asked_one_path_answers_without_its_header(self):
        home, command = picker(HEADED_PICKER)
        self.assertEqual(pick_check.select(home, command, "src/a.py"), (["tests/test_a.py"], None),
                         "the `== ` line of a `{paths}` picker is read as a line of the answer")

    def test_the_shared_picker_is_asked_once_for_many_paths(self):
        home = tempfile.mkdtemp(dir=RUN_FOLDER)
        log = os.path.join(home, "runs")
        os.makedirs(os.path.join(home, "lint"))
        for name in ("lint/shared_picker.py", "lint/own_picker.py"):
            with open(os.path.join(home, name), "w", encoding="utf-8") as handle:
                handle.write(NOTING_PICKER % {"log": log})
        paths = ["src/b.py", "src/odd.py", "src/a.py"]
        want = {"src/b.py": (["t/for_b.py"], None), "src/odd.py": (["all: cannot read it"], None),
                "src/a.py": (["t/for_a.py"], None)}

        def asked(command):
            if os.path.exists(log):
                os.remove(log)
            with pick_check.Selects(home) as selects:
                selects.ask_all(command, paths)
                got = {path: selects.answer(command, path) for path in paths}
            with open(log, encoding="utf-8") as handle:
                return got, sorted(handle.read().splitlines())

        with mock.patch.object(select_words, "SETTINGS_HOME", home):
            got, runs = asked((sys.executable, select_words.SHARED_PICKER, "{path}"))
            self.assertEqual(got, want, "a batched answer differs from the one-path answer, or `all:` spread")
            self.assertEqual(runs, [" ".join(paths)], "the shared picker was not asked once for all the paths")
            got, runs = asked((sys.executable, "{settings}/lint/own_picker.py", "{path}"))
            self.assertEqual(got, want, "another picker's answer differs")
            self.assertEqual(runs, sorted(paths), "another picker was not asked path by path")
            got, runs = asked((sys.executable, "{settings}/lint/own_picker.py", "{paths}"))
            self.assertEqual(got, want, "a `{paths}` picker's batched answer differs from the one-path answer")
            self.assertEqual(runs, [" ".join(paths)], "a `{paths}` picker was not asked once for all the paths")

    def test_a_long_list_of_paths_goes_out_in_runs_under_the_limit(self):
        limit = pick_check.MOST_PATH_CHARS
        # three of `short` pass the limit, two do not; `long` alone passes it
        short = ["src/%d%s.py" % (number, "s" * (limit // 3)) for number in range(5)]
        long = "src/%s.py" % ("l" * limit)
        paths = short[:3] + [long] + short[3:]
        log = os.path.join(tempfile.mkdtemp(dir=RUN_FOLDER), "runs")
        home, command = picker(NOTING_PICKER % {"log": log})
        with mock.patch.object(pick_check.mutate_shared, "job_count", return_value=1):  # the runs append to one log
            with pick_check.Selects(home) as selects:
                selects.ask_all(command, paths)
                got = {path: selects.answer(command, path) for path in paths}
        with open(log, encoding="utf-8") as handle:
            runs = sorted(line.split() for line in handle.read().splitlines())
        self.assertEqual([len(run) for run in runs if len(run) > 1 and sum(len(path) + 3 for path in run) - 3 >= limit],
                         [], "a run of this many paths passes the limit")
        self.assertEqual(sorted(path for run in runs for path in run), sorted(paths), "a path was not asked once")
        self.assertEqual(got, {path: (["t/for_" + os.path.basename(path)], None) for path in paths},
                         "a path did not get its own answer")
        self.assertEqual(runs, sorted([short[:2], [short[2]], [long], short[3:]]),
                         "the list was not cut into the fewest runs that the limit allows")


class SuiteReads(unittest.TestCase):
    """`is_test` reads the text of a suite that a `suite_filter` covers."""

    def reader(self, name, *filters):
        """(root, the parts, one for each filter, is_test) over two suites of t/t7, and the list of files read."""
        fixture = Fixture(name, {})
        fixture.put("t/t7/group.py", "CHECKS = []\n")
        fixture.put("t/t7/none.py", "# no checks\n")
        fixture.commit([], "suites")
        parts = [{"tests": r"^t/t7/[^/]+\.py$", **({"suite_filter": rule} if rule else {})} for rule in filters]
        real, read = pick_check.mutate_shared._file_at, []

        def noted(repo, sha, path):
            read.append(path)
            return real(repo, sha, path)

        patch = mock.patch.object(pick_check.mutate_shared, "_file_at", noted)
        patch.start()
        self.addCleanup(patch.stop)
        is_test, _ = pick_check.test_reader(fixture.root, parts)
        return parts, is_test, read

    def test_a_suite_is_read_once_in_a_run(self):
        rule = {"paths": r"^t/t7/", "keep": "defines_checks"}
        parts, is_test, read = self.reader("read-once", rule, dict(rule))
        for _ in ("one changed path", "a second that picks the same suites"):
            for part in parts:
                self.assertTrue(is_test(part, "t/t7/group.py"))
                self.assertFalse(is_test(part, "t/t7/none.py"))
        self.assertEqual(sorted(read), ["t/t7/group.py", "t/t7/none.py"], "a suite was read more than once in one run")

    def test_parts_with_different_filters_keep_their_own_answers(self):
        parts, is_test, _ = self.reader("own-answers", {"paths": r"^t/t7/", "keep": "defines_checks"},
                                        {"paths": r"^other/", "keep": "defines_checks"}, None)
        for order in (parts, parts[::-1]):
            self.assertEqual([is_test(part, "t/t7/none.py") for part in order],
                             [part is not parts[0] for part in order], "one part answered with another part's filter")


class SideBySide(ReportCase):
    def stored_q_max(self, name):
        """A q_max child whose two stored runs share their changed paths, and a select that notes its asks."""
        fixture = Fixture(name, {}, origin="q_max")
        folder = os.path.join(fixture.home, "marks")
        os.makedirs(folder)
        fixture.put("harness/tests-for.mjs", "import {spawnSync} from 'node:child_process';\n"
                    "process.exit(spawnSync(%s, [%s, ...process.argv.slice(2)], {stdio: 'inherit'}).status ?? 1);\n"
                    % (json.dumps(sys.executable), json.dumps(os.path.join(fixture.home, "timed.py"))))
        fixture.put(os.path.join(fixture.home, "timed.py"), TIMED_SELECT % {"folder": folder})
        paths = ["src/%d.ts" % number for number in range(4)]
        fixture.commit([Q_TEST] + paths, "tests, select and source")
        for run_id in (11, 12):
            stored(fixture, run_id, [["M", path] for path in paths], [Q_TEST], profile="q_max")
        return fixture, folder, paths

    def noted(self, folder, name):
        with open(os.path.join(folder, name), encoding="utf-8") as handle:
            return sorted(handle.read().split())

    def test_stored_runs_ask_select_once_for_each_distinct_path(self):
        fixture, folder, paths = self.stored_q_max("once")
        fixture.publish()
        done = run(fixture.root, "--replay-only")
        self.assertEqual((done.returncode, lines(done, "replayed")), (0, ["2"]), done.stdout + done.stderr)
        self.assertEqual(self.noted(folder, "asks"), paths, "two stored runs of the same paths")

    def test_stored_runs_are_judged_side_by_side(self):
        fixture, folder, _ = self.stored_q_max("beside")
        fixture.publish()
        done = run(fixture.root, "--replay-only")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertGreater(max(map(int, self.noted(folder, "seen"))), 1, "each select ran alone")

    def test_no_more_selects_run_at_once_than_the_cores(self):
        fixture, folder, _ = self.stored_q_max("cores")
        fixture.squash(*["src/%d.ts" % number for number in range(4, 12)])
        fixture.publish()
        env = dict(os.environ, MUTATE_JOBS="16")
        done = subprocess.run([sys.executable, "-c", TWO_CORES, SCRIPT, "--root", fixture.root, "--count", "1"],
                              env=env, cwd=RUN_FOLDER, capture_output=True, text=True, encoding="utf-8")
        self.assertIn("changes: 1", done.stdout, done.stdout + done.stderr)
        self.assertLessEqual(max(map(int, self.noted(folder, "seen"))), 2, "more selects at once than two cores")

    def test_side_by_side_prints_what_a_serial_run_prints(self):
        picks = {"src/first.py": [TESTS[0]], "src/fails.py": 3, "src/slow.py": [TESTS[1]], "src/also.py": 4,
                 "src/last.py": []}
        fixture = Fixture("same", picks)
        for path in ("src/last.py", "src/also.py", "src/slow.py", "src/fails.py", "src/first.py"):
            fixture.squash(path)  # newest first: first, fails, slow, also, last
        fixture.publish()
        said = {}
        for jobs in ("1", "4"):
            done = subprocess.run([sys.executable, SCRIPT, "--root", fixture.root, "--profile-file", fixture.profile()],
                                  env=dict(os.environ, MUTATE_JOBS=jobs), cwd=RUN_FOLDER, capture_output=True,
                                  text=True, encoding="utf-8")
            said[jobs] = (done.returncode, done.stdout.splitlines())
        self.assertEqual(said["4"], said["1"])
        self.assertEqual([line.split(" ")[1] for line in said["4"][1] if line.startswith("select-failed: ")],
                         ["src/fails.py", "src/also.py"], "the failures are not in the order of the changes")

    def test_a_slow_select_adds_no_line_to_the_report(self):
        fixture = Fixture("beat", {"src/one.py": [TESTS[0]], "src/bare.py": []})
        fixture.squash("src/one.py", "src/bare.py")
        fixture.publish()
        slow = os.path.join(fixture.home, "slow_select.py")
        fixture.put(slow, "import runpy, time\ntime.sleep(3)  # longer than the heartbeat of one second\n"
                    "runpy.run_path(%r, run_name='__main__')\n" % fixture.select)
        said = []
        for script in (fixture.select, slow):
            profile = fixture.profile({"code": r"\.py$", "tests": TESTS_PATTERN,
                                       "select": [sys.executable, script, "{path}"]})
            done = run(fixture.root, "--count", "1", "--profile-file", profile,
                       VERDICT_HEARTBEAT="1", VERDICT_HANG_SECONDS="600")  # a beat needs the hang stop on
            self.assertEqual((done.returncode, lines(done, "no-rule")), (0, ["src/bare.py"]), done.stdout + done.stderr)
            said.append(done.stdout.splitlines())
        self.assertEqual(said[1], said[0], "the wait for a slow select printed a line into the report")

    @unittest.skipIf(os.name == "nt", "a POSIX signal stops the run")
    def test_a_stopped_run_leaves_no_select_running(self):
        fixture = Fixture("stopped", {})
        pids = os.path.join(fixture.home, "pids")
        fixture.put(fixture.select + ".slow", "import os, time\nwith open(%r, 'a') as log:\n"
                    "    log.write('%%d\\n' %% os.getpid())\ntime.sleep(120)\n" % pids)
        fixture.squash("src/one.py", "src/two.py")
        fixture.publish()
        profile = fixture.profile({"code": r"\.py$", "tests": TESTS_PATTERN,
                                   "select": [sys.executable, fixture.select + ".slow", "{path}"]})

        def started():
            if not os.path.exists(pids):
                return []
            with open(pids, encoding="utf-8") as handle:
                return [int(word) for word in handle.read().split()]

        def alive(pid):
            try:
                with open("/proc/%d/stat" % pid, encoding="utf-8") as handle:
                    return handle.read().rsplit(")", 1)[1].split()[0] != "Z"
            except FileNotFoundError:
                if os.path.isdir("/proc/self"):
                    return False
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                return False
            return True

        def wait_for(done):
            end = time.monotonic() + 30
            while not done() and time.monotonic() < end:
                time.sleep(0.05)
            return done()

        with tempfile.TemporaryFile(dir=RUN_FOLDER) as sink:
            check = subprocess.Popen([sys.executable, SCRIPT, "--root", fixture.root, "--profile-file", profile],
                                     cwd=RUN_FOLDER, stdout=sink, stderr=sink)
            try:
                self.assertTrue(wait_for(lambda: len(started()) >= 1), "no select started")
                check.send_signal(signal.SIGTERM)
                self.assertTrue(wait_for(lambda: check.poll() is not None), "the stopped check did not end")
                self.assertTrue(wait_for(lambda: not any(map(alive, started()))), "a select outlived the stopped run")
            finally:
                for pid in [check.pid] + started():  # this case's own processes
                    if alive(pid):
                        os.kill(pid, signal.SIGKILL)
                check.wait()


class AlsoPaths(ReportCase):
    """`--also <path>`: a path picked like a changed one and judged like `shared`, in a line of its own."""

    def test_also_judges_a_path_and_joins_no_other_count(self):
        fixture = Fixture("also", {"src/hub.py": TESTS[:3], "src/my hub.py": TESTS, "src/half.py": TESTS[:2],
                                   "src/one.py": [TESTS[0], "cover/test_e.py"], "src/bare.py": [],
                                   "src/stale.py": ["t/test_gone.py"],
                                   "src/odd.py": ["all: the map is stale"]})
        fixture.commit(["src/hub.py", "src/my hub.py", "src/half.py", "src/bare.py", "src/stale.py", "cover/test_e.py",
                        "src/odd.py"],
                       "old files")
        fixture.squash("src/one.py")  # the one change judged: no --also path is in it
        fixture.publish()
        select = [sys.executable, fixture.select, "{path}"]
        profile = fixture.profile({"parts": {
            "app": {"code": r"\.py$", "tests": r"^t/test_[^/]*\.py$", "select": select},
            "cover": {"code": r"\.py$", "tests": r"^cover/", "select": select, "pick_only": True}}})
        asked = ["src/hub.py", "src/my hub.py", "src/half.py", "src/nope.py", "src/bare.py", "src/odd.py"]
        plain = run(fixture.root, "--count", "1", "--profile-file", profile)
        done = run(fixture.root, "--count", "1", "--profile-file", profile,
                   *[word for path in asked for word in ("--also", path)])
        self.assertEqual((plain.returncode, done.returncode), (0, 0), done.stdout + done.stderr)
        with self.subTest(case="a listed test that is gone"):
            stale = run(fixture.root, "--count", "1", "--profile-file", profile, "--also", "src/stale.py")
            self.assertEqual((stale.returncode, lines(stale, "missing-test")), (1, ["src/stale.py: t/test_gone.py"]),
                             "an --also path got no missing-test line:\n" + stale.stdout)
        # A path that no part names a test for runs every test: it is not narrow.
        self.assertEqual(lines(done, "also"), ["src/bare.py no rule", "src/half.py 2/4 narrow", "src/hub.py 3/4 wide",
                                               "src/my hub.py 4/4 wide", "src/nope.py gone",
                                               "src/odd.py no rule"], done.stdout)
        # A path that the picker answered `all:` for says why, as a changed path does.
        self.assertEqual([note for note in lines(done, "note") if note.startswith("src/")], ["src/odd.py all: the map is stale"],
                         done.stdout)
        self.assertEqual([line for line in done.stdout.splitlines() if not line.startswith(("also: ", "note: src/odd.py "))],
                         plain.stdout.splitlines(), "an --also path changed another line of the report")
        self.assertIn("also", pick_check.LINE_KINDS, "the probe reads a kind outside LINE_KINDS as unknown")

    def test_a_path_that_a_change_touched_is_selected_once(self):
        fixture = Fixture("also-once", {"src/hub.py": TESTS[:3], "src/old.py": TESTS[:3]})
        fixture.commit(["src/old.py"], "an old file")
        fixture.squash("src/hub.py")
        done = self.report(fixture, 1, "--profile-file", fixture.profile(),
                           "--also", "src/hub.py", "--also", "src/old.py", "--also", "src/old.py")
        self.assertEqual(fixture.asked(), ["src/hub.py", "src/old.py"], "each path is selected once")
        self.assertEqual((lines(done, "also"), lines(done, "shared")),
                         (["src/hub.py 3/4 wide", "src/old.py 3/4 wide"], ["src/hub.py 3/4"]), done.stdout)

    def test_a_failed_select_of_an_also_path_gives_it_no_verdict(self):
        fixture = Fixture("also-fails", {"src/old.py": 37, "src/one.py": [TESTS[0]]})
        fixture.commit(["src/old.py"], "an old file")
        fixture.squash("src/one.py")
        fixture.publish()
        done = run(fixture.root, "--count", "1", "--profile-file", fixture.profile(), "--also", "src/old.py")
        said = done.stdout + done.stderr
        self.assertEqual(done.returncode, 1, said)
        failed = lines(done, "select-failed")
        self.assertEqual(len(failed), 1, said)
        self.assertRegex(failed[0], r"^src/old\.py .*\b37\b", said)
        self.assertEqual(lines(done, "also"), [], "an unread path is neither wide, narrow nor gone")


class EveryCodeFile(ReportCase):
    """`--every-code-file`: each code file that HEAD holds is judged, whether or not a change holds it."""

    def test_each_code_file_is_asked_once_and_a_narrow_one_adds_no_line(self):
        fixture = Fixture("every", {"src/one.py": [TESTS[0]], "src/old.py": [TESTS[1]]})
        fixture.commit(["src/old.py", "docs/design/sketch.py", "data/rows.json"], "old files")
        fixture.squash("src/one.py")  # the one change judged
        profile = fixture.profile()
        plain = self.report(fixture, 1, "--profile-file", profile)
        os.remove(fixture.log)
        done = self.report(fixture, 1, "--profile-file", profile, "--every-code-file")
        self.assertEqual(fixture.asked(), ["src/old.py", "src/one.py"],
                         "a test, a design sketch or a data file was asked, or a path was not asked once")
        self.assertEqual(lines(done, "every-code-file"),
                         ["2 asked; not asked: 4 tests, 2 other paths (data, SQL, templates, the design folder)"],
                         done.stdout)
        self.assertEqual([line for line in done.stdout.splitlines() if not line.startswith("every-code-file: ")],
                         plain.stdout.splitlines(), "the flag changed another line of the report")

    def test_an_excel_macro_is_not_asked_for_a_test(self):
        fixture = Fixture("every-vba", {"src/one.py": [TESTS[0]]})
        fixture.commit(["vba/Module1.bas", "vba/Sheet.cls", "vba/Form.frm"], "macros")
        fixture.squash("src/one.py")
        self.report(fixture, 1, "--profile-file", fixture.profile(), "--every-code-file")
        self.assertEqual(fixture.asked(), ["src/one.py"], "a macro was asked for a test")

    def test_a_failed_select_of_an_unchanged_code_file_keeps_the_skip_score(self):
        fixture = Fixture("every-fails", {"src/old.py": 37, "src/one.py": [TESTS[0]]})
        fixture.commit(["src/old.py"], "an old file")
        fixture.squash("src/one.py")
        fixture.publish()
        done = run(fixture.root, "--count", "1", "--profile-file", fixture.profile(), "--every-code-file")
        said = done.stdout + done.stderr
        self.assertEqual(done.returncode, 1, said)
        self.assertEqual([line.split(" ")[0] for line in lines(done, "select-failed")], ["src/old.py"], said)
        self.assertEqual(lines(done, "skip-any"), ["1 of 1"], "a file that no change holds dropped the score:\n" + said)
        self.assertNotIn("ERROR", done.stdout, "a file that no change holds gave the history's error:\n" + said)

    def test_replay_only_takes_no_every_code_file(self):
        fixture = Fixture("every-replay", {})
        fixture.publish()
        done = run(fixture.root, "--profile-file", fixture.profile(), "--replay-only", "--every-code-file")
        said = done.stdout + done.stderr
        self.assertEqual(done.returncode, 2, "--replay-only took --every-code-file:\n" + said)
        self.assertIn("--replay-only asks about no code file", done.stderr, said)


class WhichRoot(ReportCase):
    def test_a_subfolder_as_root_is_not_a_different_report(self):
        fixture = Fixture("below", {"src/one.py": [TESTS[0]], "src/bare.py": []})
        fixture.squash("src/one.py", "sub_area/test_z.py")  # a test below the subfolder, so it can report alone
        fixture.squash("src/bare.py")
        profile = fixture.profile()
        whole = self.report(fixture, 2, "--profile-file", profile)
        done = run(os.path.join(fixture.root, "sub_area"), "--count", "2", "--profile-file", profile)
        if done.returncode == 2:
            self.assertRegex(done.stdout + done.stderr, r"(?m)^ERROR.*sub_area")
        else:
            self.assertEqual((done.returncode, done.stdout), (0, whole.stdout),
                             "a --root below the repository root gives the root's report, or exit 2 naming it")


class ProfileParts(unittest.TestCase):
    """`profile_of` leaves out a part that names no product file; every other part needs `tests` and `select`."""

    def read(self, name=None, path=None):
        return pick_check.profile_of(argparse.Namespace(profile=name, profile_file=path, root=None))[1]

    def parts_of(self, name):
        try:
            return self.read(name=name)
        except pick_check.Unread as error:
            self.fail("profile_of cannot read %s: %s" % (name, error))

    def assert_file_unread(self, name, profile):
        path = os.path.join(RUN_FOLDER, name + ".json")
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(profile, handle)
        with self.assertRaises(pick_check.Unread, msg="%s was read" % name):
            self.read(path=path)

    def test_every_replay_profile_can_be_read(self):
        for name in mutate_guard.REPLAY_PROFILES:
            with self.subTest(profile=name):
                self.parts_of(name)

    def test_banchi_reads_without_its_no_product_parts(self):
        parts = mutate_guard.REPLAY_PROFILES["banchi"]["parts"]
        self.assertEqual(self.parts_of("banchi"), [parts.get(name) for name in ("ts", "py", "browser", "scripts")],
                         "banchi's parts read are not ts, py, browser and scripts")

    def test_a_product_part_without_select_is_unread(self):
        good = {"code": r"\.py$", "tests": TESTS_PATTERN, "select": ["true"]}
        self.assert_file_unread("no-select", {"parts": {"good": good, "bad": {"code": r"\.mjs$", "tests": TESTS_PATTERN}}})

    def test_a_profile_of_no_product_parts_only_is_unread(self):
        code = mutate_guard.REPLAY_PROFILES["banchi"]["parts"]["selftest_py"]["code"]
        for name, extra in (("no-product", {}), ("no-product-select", {"select": ["true"]})):
            with self.subTest(part=name):
                self.assert_file_unread(name, {"parts": {"selftest": dict(extra, code=code, tests=TESTS_PATTERN)}})


class WhichProfile(ReportCase):
    def claude_like(self, name, origin):
        fixture = Fixture(name, {"src/one.py": [TESTS[0]]}, origin=origin)
        with open(fixture.select, encoding="utf-8") as handle:
            fixture.put("hooks/mutate_guard.py", handle.read())
        fixture.commit([], "add the fixture's select")
        fixture.squash("src/one.py")
        return fixture

    def whole_tree(self, done):
        self.assertEqual(lines(done, "whole-tree"), sorted(mutate_guard.WHOLE_TREE_SUITES), done.stdout)

    def test_the_origin_name_picks_the_claude_settings_profile(self):
        fixture = self.claude_like("by-origin", "claude-settings")
        fixture.publish()
        done = run(fixture.root, "--count", "1")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(fixture.asked(), ["src/one.py"], "the profile's own select runs in --root")
        self.whole_tree(done)
        for key in ("pick-miss", "stale-case"):
            self.assertEqual(lines(done, key), [], "a repository with no stored run has no %s line" % key)

    def test_a_named_profile_wins_over_the_origin_name(self):
        fixture = self.claude_like("named", "something-else")
        done = self.report(fixture, 1, "--profile", "claude_settings")
        self.whole_tree(done)

    def test_another_profile_has_no_whole_tree_list(self):
        fixture = Fixture("no-list", {"src/one.py": [TESTS[0]]})
        fixture.squash("src/one.py")
        stored(fixture, 601, [["M", "src/one.py"]], [TESTS[1]], profile="fixture")
        done = self.report(fixture, 1)
        self.assertEqual(len([line for line in done.stdout.splitlines()
                              if "stored" in line.lower() and "not replayed" in line.lower()]), 1,
                         "with --profile-file one line says the stored runs were not replayed:\n" + done.stdout)
        self.assertEqual(lines(done, "pick-miss"), [], done.stdout)
        said = lines(done, "whole-tree")
        self.assertEqual(len(said), 1, done.stdout)
        self.assertTrue(said[0].startswith("none"), done.stdout)


def defect(ident, path, suite, argv=None):
    """One entry of `.github/known-defects.json`: the defect of `path` that the run of `suite` catches."""
    # copy-of: hooks/test_mutate_ci.py: its helper takes the old and new text and plants them in calc.py for a real replay, and an import of it loads two more suites
    return {"id": ident, "name": ident, "file": path, "old": "a", "new": "b", "argv": argv or ["python3", suite],
            "classify": "fail_line"}


def dotted(ident, path, suite):
    """`defect` whose catcher is a unittest name in place of a path."""
    name = suite[:-len(".py")].replace("/", ".") + ".Class.test_y"
    return defect(ident, path, suite, ["python3", "-m", "unittest", name])


class KnownDefects(unittest.TestCase):
    """The pick for the file of each planted defect of `.github/known-defects.json` holds the suite that catches it."""

    def judged(self, name, picks, defects, parts=False, changed="src/a.py", tracked=()):
        """The finished check of a fixture whose one change is `changed`. `defects` is the list, raw text, or None for no
        file. With `parts`, the profile is a `parts` one. `tracked` names more files the fixture holds."""
        fixture = Fixture(name, picks)
        if defects is not None:
            fixture.put(".github/known-defects.json", defects if isinstance(defects, str) else json.dumps(defects))
        fixture.commit(["src/b.py", *tracked], "the source and the defects")
        fixture.squash(changed)
        fixture.publish()
        profile = None
        if parts:
            profile = {"parts": {"py": {"code": r"\.py$", "tests": TESTS_PATTERN,
                                        "select": [sys.executable, fixture.select, "{path}"]}}}
        return fixture, run(fixture.root, "--count", "1", "--profile-file", fixture.profile(profile))

    def test_a_pick_without_the_catching_suite_is_a_miss(self):
        # src/a.py is changed and holds defects; src/b.py holds one and is in no judged change.
        fixture, done = self.judged("defects-miss", {"src/a.py": [TESTS[0], TESTS[2]], "src/b.py": [TESTS[0]]}, [
            defect("held", "src/a.py", TESTS[0]), dotted("held-dotted", "src/a.py", TESTS[2]),
            defect("lost", "src/b.py", TESTS[1]), dotted("lost-dotted", "src/a.py", TESTS[3])], parts=True)
        said = done.stdout + done.stderr
        misses = lines(done, "pick-miss")
        self.assertEqual((done.returncode, len(misses)), (1, 2), "two catchers are outside their pick:\n" + said)
        for miss, ident, path, suite in zip(sorted(misses, key=lambda line: "lost-dotted" in line),
                                            ("lost", "lost-dotted"), ("src/b.py", "src/a.py"),
                                            ("test_b", "test_d")):
            for part in (ident, path, suite):
                self.assertIn(part, miss, "a miss names the defect, the file and the suite:\n" + said)
        self.assertEqual(fixture.asked(), ["src/a.py", "src/b.py"], "the picker starts once for each path")

    def test_a_defect_that_cannot_be_read_is_unknown(self):
        no_file, no_argv = defect("no-file", "src/a.py", TESTS[0]), defect("no-argv", "src/a.py", TESTS[0])
        del no_file["file"], no_argv["argv"]
        for name, defects in (("no-file", [no_file]), ("no-argv", [no_argv]),
                              ("no-suite", [defect("no-suite", "src/a.py", "", ["make", "check"])]),
                              ("known-defects", "[{")):
            with self.subTest(defect=name):
                _, done = self.judged("defects-" + name, {"src/a.py": [TESTS[0]]}, defects)
                said = done.stdout + done.stderr
                self.assertEqual((done.returncode, lines(done, "pick-miss")), (2, []),
                                 "unknown is no pass and no miss:\n" + said)
                self.assertRegex(done.stdout, r"(?m)^(stale-case|ERROR)\b.*%s" % name, said)
        with self.subTest(defect="none: words that name no file"):
            # A case name, a `-k` filter and an output folder sit beside the suite, and none is a gone catcher.
            words = (("case-name", ["KnownDefects.test_case"]), ("k-filter", ["-k", "TestX.test_y"]),
                     ("out-folder", ["--out", "/tmp/test_out"]))
            _, done = self.judged("defects-words", {"src/a.py": [TESTS[0]]},
                                  [defect(ident, "src/a.py", "", ["python3", TESTS[0]] + more) for ident, more in words])
            self.assertEqual((done.returncode, lines(done, "stale-case")), (0, []), done.stdout + done.stderr)

    def test_a_start_script_is_no_catcher(self):
        _, done = self.judged("defects-script", {"src/a.py": [TESTS[0]]},
                              [defect("by-script", "src/a.py", "", ["bash", "tools/run.sh"])], tracked=["tools/run.sh"])
        said = done.stdout + done.stderr
        stale = lines(done, "stale-case")
        self.assertEqual((done.returncode, len(stale), lines(done, "pick-miss")), (2, 1, []),
                         "an argv that names no test of the profile has no catcher:\n" + said)
        self.assertIn("by-script", stale[0], said)

    def test_no_defect_file_is_said_in_one_line(self):
        _, done = self.judged("defects-none", {"src/a.py": [TESTS[0]]}, None)
        said = [line for line in done.stdout.splitlines() if "defect" in line]
        self.assertEqual((done.returncode, len(said)), (0, 1), done.stdout + done.stderr)
        self.assertIn(said[0].split(":")[0], pick_check.LINE_KINDS, "a line of another kind reads as unknown")

    def test_an_all_line_with_no_suite_means_every_test(self):
        for name, answer, code, misses in (
                ("alone", ["all: the map is stale"], 0, 0),
                ("beside-a-suite", ["all: the map is stale", TESTS[0]], 1, 1),
                ("family-of-all", ["all::family"], 1, 1),
                ("beside-chatter", ["all: the map is stale", "chatter the select also prints"], 0, 0),
                ("beside-a-line-outside-the-tests", ["all: the map is stale", "src/b.py"], 0, 0),
                ("beside-a-gone-suite", ["all: the map is stale", "t/test_gone.py"], 1, 0)):  # 1: missing-test
            with self.subTest(answer=name):
                _, done = self.judged("defects-all-" + name, {"src/a.py": answer}, [defect("d", "src/a.py", TESTS[1])])
                said = done.stdout + done.stderr
                self.assertEqual((done.returncode, len(lines(done, "pick-miss"))), (code, misses), said)
                if name == "alone":
                    self.assertIn("the map is stale", done.stdout, "the reason of `all:` is printed:\n" + said)
        with self.subTest(answer="for-a-changed-test-file"):
            _, done = self.judged("defects-all-test", {TESTS[0]: ["all: the map is stale"]}, None, changed=TESTS[0])
            self.assertEqual((done.returncode, lines(done, "no-rule")), (0, []),
                             "a test file picks itself:\n" + done.stdout + done.stderr)


# A fixture's hooks/mutate_guard.py for stored runs: `queue_pick` answers from `picks`, and as the profile's select it
# lists every test, so a replay that asks the select finds no miss.
FAKE_QUEUE = """\
import os
PICKS = %(picks)r
WHOLE_TREE_SUITES = %(whole)r
RECORD_FREE_SUITES = %(free)r
def queue_pick(changes, root):
    if os.path.realpath(root) != os.path.dirname(os.path.dirname(os.path.realpath(__file__))):
        raise AssertionError("queue_pick got another root: " + root)
    if any(path == "src/boom.py" for status, path in changes):
        raise RuntimeError("the picker failed")
    return sorted({test for status, path in changes for test in PICKS.get(path, [])})
if __name__ == "__main__":
    print("\\n".join(%(tests)r))
"""


def stored(fixture, run_id, changes, failed, ran_all=False, profile="claude_settings"):
    """Write one stored red run into the fixture's checkout."""
    path = os.path.join(fixture.root, "skills", "ci-hygiene", "red_runs", "%d.json" % run_id)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        # copy-of: lint/test_compliance_probes.py: each suite writes the run file pick_check.py reads, and neither imports the other's fixtures
        json.dump({"profile": profile, "run": run_id, "event": "merge_group", "ran_all": ran_all,
                   "changes": changes, "failed": failed}, handle)
    return path


class StoredRuns(unittest.TestCase):
    FREE = mutate_guard.RECORD_FREE_SUITES[0]  # left out of a records-only queue run
    ALWAYS = next(suite for suite in mutate_guard.WHOLE_TREE_SUITES if suite not in mutate_guard.RECORD_FREE_SUITES)
    RECORDS = ["docs/%s/r.md" % kind for kind in ("decisions", "debts", "notes", "plans")]

    def fixture(self, name):
        """A claude_settings checkout whose queue_pick gives TESTS[0] for src/one.py and FREE for docs/notes/picked.md,
        and raises for src/boom.py."""
        fixture = Fixture(name, {}, origin="claude-settings")
        fixture.put("hooks/mutate_guard.py", FAKE_QUEUE % {
            "picks": {"src/one.py": [TESTS[0]], "docs/notes/picked.md": [self.FREE]},
            "whole": [self.ALWAYS, self.FREE], "free": [self.FREE], "tests": TESTS})
        fixture.commit(["src/one.py", "src/boom.py", self.ALWAYS, self.FREE], "sources")
        fixture.publish()
        return fixture

    def said(self, done, code, miss=(), stale=()):
        text = done.stdout + done.stderr
        self.assertEqual(lines(done, "pick-miss"), sorted(miss), text)
        self.assertEqual(lines(done, "stale-case"), sorted(stale), text)
        self.assertEqual(done.returncode, code, text)

    def test_a_failed_test_the_queue_pick_omits_is_a_miss(self):
        fixture = self.fixture("miss")
        change = [["M", "src/one.py"]]
        missed = stored(fixture, 101, change, [TESTS[1]])
        stored(fixture, 102, change, [TESTS[0]])                 # the pick holds it
        stored(fixture, 103, change, [TESTS[2]], ran_all=True)   # a run that ran everything is judged the same
        stored(fixture, 104, change, [self.ALWAYS])              # it runs on every run
        everything = "103: " + TESTS[2]
        self.said(run(fixture.root, "--count", "1"), 1, miss=["101: " + TESTS[1], everything])
        os.remove(missed)
        self.said(run(fixture.root, "--count", "1"), 1, miss=[everything])

    def test_a_records_only_change_does_not_count_the_record_free_suites(self):
        fixture = self.fixture("records")
        unmapped, outside, picked = "docs/decisions/agent-model-cap.md", "docs/map/m.md", "docs/notes/picked.md"
        fixture.commit(self.RECORDS + [unmapped, outside, picked], "records")
        fixture.publish()
        note = [["M", "docs/notes/r.md"]]
        stored(fixture, 701, note, [self.FREE])
        stored(fixture, 702, [["M", path] for path in self.RECORDS], [self.FREE])
        stored(fixture, 703, note, [self.ALWAYS])                        # a record can turn it red: it runs
        stored(fixture, 704, note + [["M", "src/one.py"]], [self.FREE])  # not records only
        stored(fixture, 705, [["M", unmapped]], [self.FREE])             # ci-scope.sh runs every suite for it
        stored(fixture, 706, [["M", outside]], [self.FREE])              # a .md outside the record folders
        stored(fixture, 707, [["M", picked]], [self.FREE])               # the pick holds it
        self.said(run(fixture.root, "--count", "1"), 1, miss=["701: " + self.FREE, "702: " + self.FREE])

    def test_a_failed_picker_keeps_the_other_lines(self):
        fixture = self.fixture("picker")
        stored(fixture, 311, [["M", "src/boom.py"]], [TESTS[1]])
        stored(fixture, 312, [["M", "src/one.py"]], ["t/test_gone.py"])
        done = run(fixture.root, "--count", "1")
        self.said(done, 2, stale=["312: t/test_gone.py"])
        self.assertEqual(lines(done, "changes"), ["1"], done.stdout)
        self.assertEqual(len([line for line in done.stdout.splitlines() if line.startswith("ERROR ")]), 1, done.stdout)

    def test_a_stored_test_or_path_that_is_gone_is_unknown(self):
        fixture = self.fixture("stale")
        stored(fixture, 201, [["M", "src/one.py"]], ["t/test_gone.py"])
        stored(fixture, 202, [["M", "src/gone.py"]], [TESTS[0]])
        stored(fixture, 203, [["D", "src/deleted.py"], ["M", "src/one.py"]], [TESTS[0]])  # a D path is meant to be gone
        self.said(run(fixture.root, "--count", "1"), 2, stale=["201: t/test_gone.py", "202: src/gone.py"])

    def test_an_unreadable_or_incomplete_run_file_is_unknown(self):
        for name, text in (("garbled", "{"), ("incomplete", '{"profile": "claude_settings", "run": 301}')):
            with self.subTest(name):
                fixture = self.fixture(name)
                with open(stored(fixture, 301, [], []), "w", encoding="utf-8") as handle:
                    handle.write(text)
                missed = stored(fixture, 302, [["M", "src/one.py"]], [TESTS[1]])
                for code, miss in ((1, ["302: " + TESTS[1]]), (2, [])):  # then with no finding left
                    done = run(fixture.root, "--count", "1")
                    said = done.stdout + done.stderr
                    self.said(done, code, miss=miss)
                    self.assertEqual(lines(done, "changes"), ["1"], said)
                    errors = [line for line in said.splitlines() if line.startswith("ERROR ")]
                    self.assertEqual(len(errors), 1, said)
                    self.assertIn("301.json", errors[0])
                    if miss:
                        os.remove(missed)

    def test_replay_only_reads_no_history_and_writes_no_file(self):
        fixture = self.fixture("only")
        stored(fixture, 401, [["M", "src/one.py"]], [TESTS[1]])
        stored(fixture, 402, [["M", "src/one.py"]], [TESTS[0]])
        git(fixture.root, "update-ref", "-d", "refs/remotes/origin/main")
        before = Cost.files(self, fixture.home)
        done = run(fixture.root, "--replay-only")
        self.said(done, 1, miss=["401: " + TESTS[1]])
        self.assertEqual(lines(done, "replayed"), ["2"], done.stdout)
        self.assertEqual(Cost.files(self, fixture.home), before, "the replay writes no file")

    def test_another_profile_picks_by_its_select_and_reads_only_its_own_runs(self):
        unit = ["app/tests/unit/%s.unit.ts" % letter for letter in "ab"]
        fixture = Fixture("other-profile", {}, origin="banchi")
        fixture.put("scripts/tests-for.py", "import sys\nif not sys.argv[-1].endswith('.md'):\n    print(%r)\n" % unit[0])
        fixture.commit(unit + ["app/src/x.ts", "notes.md"], "sources")
        fixture.publish()
        change = [["M", "app/src/x.ts"]]
        stored(fixture, 501, change, [unit[1]], profile="banchi")
        stored(fixture, 502, change, [unit[0]], profile="banchi")
        stored(fixture, 503, [["M", unit[1]]], [unit[1]], profile="banchi")  # a changed test file is in its own pick
        stored(fixture, 504, [["M", "src/elsewhere.py"]], ["t/test_elsewhere.py"])  # another profile's run
        stored(fixture, 505, change + [["M", "notes.md"]], [unit[1]], profile="banchi")  # the .md path is left out
        stored(fixture, 506, [["M", "notes.md"]], [unit[1]], profile="banchi")  # all .md: kept, so its pick is every test
        self.said(run(fixture.root, "--count", "1"), 1, miss=["501: " + unit[1], "505: " + unit[1]])


class RealTree(unittest.TestCase):
    def test_every_stored_run_of_this_repository_replays_clean(self):
        folder = os.path.join(SKILL, "red_runs")
        files = [name for name in os.listdir(folder) if name.endswith(".json")] if os.path.isdir(folder) else []
        self.assertTrue(files, "no stored run in %s" % folder)
        done = run(REPO, "--profile", "claude_settings", "--replay-only")
        said = done.stdout + done.stderr
        self.assertEqual(done.returncode, 0, said)
        self.assertEqual(lines(done, "pick-miss") + lines(done, "stale-case"), [], said)
        self.assertEqual(lines(done, "replayed"), [str(len(files))], said)


class UnknownIsNotAPass(unittest.TestCase):
    def assertUnread(self, done, *named):
        said = done.stdout + done.stderr
        self.assertNotEqual(done.returncode, 0, said)
        errors = [line for line in said.splitlines() if line.startswith("ERROR")]
        self.assertTrue(errors, "no ERROR line:\n" + said)
        for word in named:
            self.assertIn(word, "\n".join(errors).lower().replace("-", "_"), said)
        self.assertEqual(lines(done, "skip-any"), [], "an unread report prints no score")

    def broken(self, name, picks):
        fixture = Fixture(name, picks)
        fixture.squash("src/one.py")
        fixture.publish()
        return fixture

    def test_a_repo_with_no_profile(self):
        fixture = self.broken("unknown", {})
        git(fixture.root, "remote", "set-url", "origin", "https://example.invalid/o/nobody-home.git")
        self.assertUnread(run(fixture.root, "--count", "1"), "profile", "nobody_home")

    def test_a_malformed_suite_filter(self):
        fixture = self.broken("bad-filter", {})
        for rule in ({"paths": r"^t/", "keep": "no_such_filter"},
                     "x",
                     ["x"],
                     {"paths": 1, "keep": "defines_checks"},
                     {"paths": r"^t/", "keep": ["defines_checks"]}):
            with self.subTest(suite_filter=rule):
                profile = fixture.profile({"code": r"\.py$", "tests": TESTS_PATTERN, "suite_filter": rule,
                                           "select": [sys.executable, fixture.select, "{path}"]})
                done = run(fixture.root, "--count", "1", "--profile-file", profile)
                self.assertEqual(done.returncode, 2, "an unread profile exits 2, not a crash's 1:\n" + done.stderr)
                self.assertUnread(done)

    def test_a_folder_with_no_git_history(self):
        fixture = Fixture("unversioned", {})
        bare = os.path.join(fixture.home, "plain")
        os.makedirs(bare)
        # GIT_CEILING_DIRECTORIES is stripped with the other GIT_ variables; the run folder sits in no repository.
        self.assertUnread(run(bare, "--profile-file", fixture.profile()), "git")

    def test_a_history_with_no_change_to_judge(self):
        fixture = Fixture("docsonly", {})
        git(fixture.root, "checkout", "-q", "--orphan", "docs")
        git(fixture.root, "rm", "-q", "-r", "-f", ".")
        fixture.commit(["README.md"], "first")
        fixture.commit(["README.md"], "second")
        git(fixture.root, "branch", "-q", "-M", "docs", "main")
        fixture.publish()
        self.assertUnread(run(fixture.root, "--profile-file", fixture.profile()), "change")

    def test_a_select_that_exits_non_zero(self):
        fixture = Fixture("exits", {"src/one two.py": 37})
        fixture.squash("src/one two.py")
        fixture.publish()
        done = run(fixture.root, "--count", "1", "--profile-file", fixture.profile())
        self.assertNotEqual(done.returncode, 0, done.stdout + done.stderr)
        said = lines(done, "select-failed")
        self.assertEqual(len(said), 1, done.stdout + done.stderr)
        self.assertIn("src/one two.py", said[0])
        self.assertRegex(said[0], r"\b37\b")
        self.assertEqual(lines(done, "no-rule"), [], "a failed select leaves the path's rule unknown, not absent")

    def test_a_select_script_that_is_gone(self):
        fixture = self.broken("gone", {})
        profile = fixture.profile({"code": r"\.py$", "tests": TESTS_PATTERN,
                                   "select": [sys.executable, "tools/tests-for-moved.py", "{path}"]})
        done = run(fixture.root, "--count", "1", "--profile-file", profile)
        self.assertNotEqual(done.returncode, 0, done.stdout + done.stderr)
        said = lines(done, "select-failed")
        self.assertEqual(len(said), 1, done.stdout + done.stderr)
        self.assertIn("tools/tests-for-moved.py", said[0])

    def test_a_listed_test_that_does_not_exist(self):
        fixture = self.broken("missing", {"src/one.py": [TESTS[0], "t/test_gone.py"]})
        done = run(fixture.root, "--count", "1", "--profile-file", fixture.profile())
        self.assertEqual(lines(done, "missing-test"), ["src/one.py: t/test_gone.py"], done.stdout + done.stderr)
        self.assertNotEqual(done.returncode, 0, done.stdout)


class InstalledCopy(unittest.TestCase):
    """An installed copy holds no testing/ folder, so a run from it hands over to the pointer clone's script."""

    def test_a_run_from_an_installed_copy_runs_the_clones_script(self):
        copy = _test_install.installed_copy(RUN_FOLDER)
        script = "skills/ci-hygiene/pick_check.py"
        for pointer, args in (("good", ["--root", "a child"]), ("none", ["--root", RUN_FOLDER])):
            with self.subTest(pointer=pointer):
                env = _test_install.pointer_env(RUN_FOLDER, script, pointer)
                done = subprocess.run([sys.executable, os.path.join(copy, *script.split("/")), *args], env=env,
                                      cwd=RUN_FOLDER, capture_output=True, text=True, timeout=120)
                said = [line for line in (done.stdout + done.stderr).splitlines() if line.strip()]
                if pointer == "good":
                    self.assertEqual((done.returncode, done.stdout),
                                     (_test_install.STUB_EXIT, "CLONE %r\n" % args), done.stderr[-600:])
                else:
                    self.assertEqual((done.returncode, len(said)), (2, 1), said[-5:])
                    self.assertIn("claude-settings", said[0])


if __name__ == "__main__":
    unittest.main()
