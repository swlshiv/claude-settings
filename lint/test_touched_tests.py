#!/usr/bin/env python3
"""CLI tests for the touched-test selector (.github/scripts/touched-tests.py).

Each case builds a scratch git repo under this run's folder: it commits a base, commits the changed
paths on top, runs the selector in that checkout with BASE_SHA set, and reads the name=value lines the
selector wrote to $GITHUB_OUTPUT. TOUCHED_TESTS overrides the script path (for a successor).

The selector's HEAVY and NEEDS_SETUP lists are read from the script's own constants, never copied here.
The script keeps its main() under an `if __name__ == "__main__":` guard, so importing it for those
constants runs nothing.

Output names pinned (the selector writes them to $GITHUB_OUTPUT):
  files  a JSON list of the test files to run
  any    true when files is non-empty, else false
  files_windows  a JSON list of the test files the Windows job runs
  files_macos    a JSON list of the test files the macOS job runs
  matrix         {"include": [{"os", "files": [path]}]}, one entry per OS with files
  commands_windows, commands_macos, commands_linux   {path: cmd} over that OS's files; cmd is the interpreter the run line names

Run with:  python3 lint/test_touched_tests.py -v
"""
import ast
import contextlib
import fnmatch
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
import uuid
from textwrap import dedent
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _test_blobless  # noqa: E402  the one home of the blobless clone and of the skip rule for an old file
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
sys.path.insert(0, os.path.join(HERE, "..", "testing"))
import tracked_tree  # noqa: E402  copies tracked folders into a scratch repo; rm_tree removes the run folder
sys.path.append(os.path.join(HERE, "..", "hooks"))
import _nowindow  # noqa: E402  run_until_hang: stops a child on a hang, not on total time
import test_lane_touched_fetch as lane  # noqa: E402  the one home of the harness that runs a workflow step
from workflow_steps import (MERGE_CONFIG, SuiteStep, _IfParser, job_block, job_if, job_re, lint_family, picked_outs,  # noqa: E402
    run_body, step_blocks, step_env, step_key, step_starts, suite_paths)  # the one home of the step parser
SCRIPT = os.environ.get("TOUCHED_TESTS") or os.path.join(HERE, "..", ".github", "scripts", "touched-tests.py")
# The reason keys a skipped line carries: a word from each bucket's reason, never a whole sentence.
HEAVY_KEY = re.compile(r"heavy|shard", re.IGNORECASE)
NEEDS_SETUP_KEY = re.compile(r"needs", re.IGNORECASE)
WINDOWS_KEY = re.compile(r"windows", re.IGNORECASE)
MACOS_KEY = re.compile(r"macos", re.IGNORECASE)
NO_JOB_KEY = re.compile(r"\bno\b.*\bjob runs it", re.IGNORECASE)  # "no CI job runs it", or a worded "no Windows or macOS job runs it"
# The per-OS output names: one JSON list for the Windows job and one for the macOS job.
OS_KEYS = ("files_windows", "files_macos")
# The suites a Linux job runs after setup the draft Linux leg does not do, each with the word its skip line must name for that setup.
LINUX_SETUP_SUITES = {
    "actions/code-check/test_action.py": "pinned tools",
    "lint/test_zero_case_runs.py": "tsc",
    "lint/test_retired_names.py": "history",
    "lint/test_check_comment_narration.py": "tsc",
}
# The suites whose setup the draft Linux leg does itself (`npm ci`), so it lists and runs them.
LINUX_INSTALL_SUITES = ("hooks/test_mutate_replay.py", "hooks/test_mutate_js.py")
CI_PATH = ".github/workflows/checks.yml"
# The checks.yml the derivation cases commit in place of the real one. Each runner names one test: the Windows job
# test_a, the Linux job test_b, the macOS job test_c. A test named by none of them is in no job.
FIXTURE_CI = """name: fixture checks
on: pull_request
jobs:
  windows:
    runs-on: windows-latest
    steps:
      - run: python3 lint/test_a.py
  linux:
    runs-on: ubuntu-latest
    steps:
      - run: python3 lint/test_b.py
  macos:
    runs-on: macos-latest
    steps:
      - run: python3 lint/test_c.py
"""


def git(cwd, *args):
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"git {args[0]} failed in a fixture: {r.stderr.strip()}")
    return r.stdout.strip()


def write(root, rel, text):
    full = os.path.join(root, *rel.split("/"))
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:  # a real test_merge.py holds characters the Windows code page lacks
        f.write(text)


def covers(entries, path):
    """True when one entry of a selector list names `path`, as a path or as a glob."""
    return any(fnmatch.fnmatchcase(path, entry) for entry in entries)


def named(stdout, path, key):
    """True when one line of the selector's stdout names `path` and carries the reason key `key`."""
    return any(path in line and key.search(line) for line in stdout.splitlines())


def candidate_named(stdout, path):
    """True when a `touched`, `added` or `deleted` line of the selector's stdout names `path` among the candidates after its arrow."""
    return any(line.startswith(("touched ", "added ", "deleted ")) and path in line.split(" -> ", 1)[-1].split(", ")
               for line in stdout.splitlines() if " -> " in line)


def skipped_on(stdout, path, key):
    """True when a skip line names `path` and the reason key `key`. A run or touched line never counts as a skip."""
    return any(path in line and key.search(line) and not line.startswith(("run ", "touched "))
               for line in stdout.splitlines())


def ci_for(paths):
    """A checks.yml whose windows-latest job runs each of `paths`, so the derivation selects them on Windows."""
    steps = "".join(f"      - run: python3 {p}\n" for p in paths)
    return "name: fixture checks\non: pull_request\njobs:\n  windows:\n    runs-on: windows-latest\n    steps:\n" + steps


def linux_checks(paths):
    """A checks.yml whose ubuntu-latest job runs each of `paths`, in the order given, so the derivation selects them on the Linux leg."""
    steps = "".join(f"      - run: python3 {p}\n" for p in paths)
    return "name: fixture checks\non: pull_request\njobs:\n  linux:\n    runs-on: ubuntu-latest\n    steps:\n" + steps


def with_checks(base, text):
    """`base` with `text` as the checks.yml the selector reads, in place of the real one."""
    out = dict(base)
    out[CI_PATH] = text
    return out


def with_ci(base, paths=None):
    """`base` with a checks.yml in place of the real one. With `paths`, its windows job runs each of them. Without,
    the fixture checks.yml runs test_a (Windows), test_b (Linux) and test_c (macOS)."""
    return with_checks(base, ci_for(paths) if paths is not None else FIXTURE_CI)


class SelectorBase(unittest.TestCase):
    """The fixture and the output readers that every selector case class shares. It holds no case."""

    @classmethod
    def setUpClass(cls):
        cls.run_dir = _test_temp.run_folder()

    @classmethod
    def tearDownClass(cls):
        tracked_tree.rm_tree(cls.run_dir)

    def fixture(self, base, change=None, delete=(), steps=(), main_moves=None):
        """A scratch repo under the run folder. `base` ({path: text}) is committed first. Each dict of `steps` is then committed
        in turn: the earlier commits a green head may name. Then `change` is written and the paths in `delete` are removed, in one
        head commit. The commits after base are `git rev-list --reverse base..HEAD`. -> (repo, base sha, GITHUB_OUTPUT path).
        The repo holds the real .github/scripts and .github/workflows, so a selector that reads them finds them.
        With `main_moves` ({path: text}), `change` is the pull request's one commit on its own branch, main gets `main_moves` as
        one commit after base, and HEAD is the merge of the two: the checkout a pull request job makes. No `steps` or `delete`."""
        case = tempfile.mkdtemp(dir=self.run_dir)
        repo = os.path.join(case, "repo")
        os.makedirs(repo)
        git(repo, "init", "-q")
        for key, value in (("user.email", "t@t"), ("user.name", "t"), ("commit.gpgsign", "false"),
                           ("gc.auto", "0"), ("maintenance.auto", "false")):
            git(repo, "config", key, value)
        tracked_tree.copy_tracked(repo, ".github/scripts", ".github/workflows")
        for rel, text in base.items():
            write(repo, rel, text)
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "base")
        base_sha = git(repo, "rev-parse", "HEAD")
        if main_moves is not None:
            self.assertFalse(steps or delete, "a merged fixture takes no steps and no delete")
            main = git(repo, "rev-parse", "--abbrev-ref", "HEAD")
            git(repo, "switch", "-q", "-c", "pull-request")
            for rel, text in (change or {}).items():
                write(repo, rel, text)
            git(repo, "add", "-A")
            git(repo, "commit", "-qm", "pull request")
            git(repo, "switch", "-q", main)
            for rel, text in main_moves.items():
                write(repo, rel, text)
            git(repo, "add", "-A")
            git(repo, "commit", "-qm", "main moves on")
            git(repo, "merge", "-q", "--no-ff", "-m", "merge", "pull-request")
            return repo, base_sha, os.path.join(case, "github-output.txt")
        for step in steps:
            for rel, text in step.items():
                write(repo, rel, text)
            git(repo, "add", "-A")
            git(repo, "commit", "-qm", "step", "--allow-empty")
        for rel, text in (change or {}).items():
            write(repo, rel, text)
        for rel in delete:
            os.remove(os.path.join(repo, *rel.split("/")))
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "head", "--allow-empty")
        # Each path in `delete` must read as D in the diff the selector sees, so a delete case probes a delete and nothing else.
        diff = set(git(repo, "diff", "--name-status", "--no-renames", f"{base_sha}...HEAD").splitlines())
        for rel in delete:
            self.assertIn(f"D\t{rel}", diff, f"the fixture does not delete {rel} in its diff: {sorted(diff)}")
        return repo, base_sha, os.path.join(case, "github-output.txt")

    def select(self, repo, base_sha, out, green_head=None, pr_head=None):
        """Run the selector in `repo` with BASE_SHA set to `base_sha` (None leaves it unset), GREEN_HEAD and PR_HEAD set to
        the values given (None leaves each unset, "" sets it empty). An inherited copy of each is stripped first.
        -> (CompletedProcess, outputs). The scope check comes first: with the script absent, every case fails on this one named cause."""
        self.assertTrue(os.path.isfile(SCRIPT), f"the selector is absent: {SCRIPT} does not exist")
        env = {k: v for k, v in os.environ.items() if k not in ("BASE_SHA", "GREEN_HEAD", "PR_HEAD")}
        env["GITHUB_OUTPUT"] = out
        if base_sha is not None:
            env["BASE_SHA"] = base_sha
        if green_head is not None:
            env["GREEN_HEAD"] = green_head
        if pr_head is not None:
            env["PR_HEAD"] = pr_head
        r = subprocess.run([sys.executable, SCRIPT], cwd=repo, env=env, capture_output=True, text=True)
        outputs = {}
        if os.path.isfile(out):
            with open(out) as f:
                for line in f.read().splitlines():
                    if "=" in line:
                        key, value = line.split("=", 1)
                        outputs[key] = value
        return r, outputs

    def listed(self, base, change=None, delete=()):
        """Run the selector on a fixture with a readable diff. -> (sorted files, stdout). The scope is checked first:
        the run exited 0, wrote both outputs, and any agrees with files."""
        repo, sha, out = self.fixture(base, change, delete)
        r, outputs = self.select(repo, sha, out)
        self.assertEqual(r.returncode, 0, f"the selector exited {r.returncode} on a readable diff:\n{r.stdout}{r.stderr}")
        self.assertIn("files", outputs, f"no files= line in GITHUB_OUTPUT: {outputs}")
        self.assertIn("any", outputs, f"no any= line in GITHUB_OUTPUT: {outputs}")
        try:
            files = json.loads(outputs["files"])
        except ValueError:
            self.fail(f"files= is not JSON: {outputs['files']!r}")
        self.assertIsInstance(files, list, f"files= is not a JSON list: {outputs['files']!r}")
        self.assertEqual(outputs["any"], "true" if files else "false", f"any disagrees with files: {outputs}")
        return sorted(files), r.stdout

    def selector_module(self):
        """The selector loaded as a module, for its constants and its candidates(). The script is loaded, never copied here."""
        spec = importlib.util.spec_from_file_location("touched_tests", SCRIPT)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def constant(self, name):
        """The list the selector holds as its constant `name`. The script is loaded for it, never copied here."""
        value = getattr(self.selector_module(), name, None)
        self.assertIsNotNone(value, f"the selector has no {name} constant")
        return list(value)

    def json_list(self, text, key):
        """The JSON list one output line holds. A value that is not a JSON list fails the case by name."""
        try:
            value = json.loads(text)
        except ValueError:
            self.fail(f"{key}= is not JSON: {text!r}")
        self.assertIsInstance(value, list, f"{key}= is not a JSON list: {text!r}")
        return value

    def json_value(self, text, key):
        """The JSON value one output line holds. A value that does not parse fails the case by name."""
        try:
            return json.loads(text)
        except ValueError:
            self.fail(f"{key}= is not JSON: {text!r}")

    def run_outputs(self, base, change=None, delete=()):
        """Run the selector on a fixture with a readable diff. -> (outputs, stdout). The scope is checked first: exit 0."""
        repo, sha, out = self.fixture(base, change, delete)
        r, outputs = self.select(repo, sha, out)
        self.assertEqual(r.returncode, 0, f"the selector exited {r.returncode} on a readable diff:\n{r.stdout}{r.stderr}")
        return outputs, r.stdout

    def os_lists(self, outputs):
        """-> (sorted files_windows, sorted files_macos). Fails by name when the selector wrote no per-OS list."""
        lists = {}
        for key in OS_KEYS:
            self.assertIn(key, outputs, f"the selector writes no {key}= line, so the per-OS lists are not built: {outputs}")
            lists[key] = sorted(self.json_list(outputs[key], key))
        return lists["files_windows"], lists["files_macos"]

    def windows_shards(self, outputs, paths):
        """The windows-latest matrix entries, one per Windows shard (owner, 07:56 CST Dec 14 2026: "yeah split them"). The count is one
        job per item up to WINDOWS_SHARDS. Each entry is named `windows-latest, shard n of N`, N the count, and the shards hold `paths`
        (the Windows pick's items), each in exactly one shard. -> the shards, each as its sorted list of items."""
        self.assertIn("matrix", outputs, f"no matrix= line in GITHUB_OUTPUT: {outputs}")
        named = [e for e in self.json_value(outputs["matrix"], "matrix")["include"] if e.get("os") == "windows-latest"]
        count = len(named)
        for n, entry in enumerate(named, 1):
            self.assertEqual(entry.get("name"), f"windows-latest, shard {n} of {count}", f"a Windows matrix entry is not shard {n} of {count}: {entry}")
        limit = getattr(self.selector_module(), "WINDOWS_SHARDS", None)
        self.assertIsNotNone(limit, "the selector has no WINDOWS_SHARDS, so the Windows leg is not split into shards")
        self.assertEqual(count, min(len(paths), limit),
                         f"the Windows leg has {count} job(s) for {len(paths)} item(s), not one job per item up to the shard count: {outputs['matrix']}")
        shards = [sorted(self.json_list(e.get("files", "[]"), "files")) for e in named]
        for shard in shards:
            self.assertTrue(shard, f"a windows-latest shard holds no item, so a job starts for nothing: {outputs['matrix']}")
        self.assertEqual(sorted(sum(shards, [])), sorted(paths), f"the Windows shards do not hold each item exactly once: {shards}")
        return shards

    def per_os(self, base, change=None, delete=()):
        """-> (sorted files_windows, sorted files_macos, stdout) for a fixture with a readable diff."""
        outputs, stdout = self.run_outputs(base, change, delete)
        windows, macos = self.os_lists(outputs)
        return windows, macos, stdout

    def placed(self, base, change=None, delete=()):
        """-> (sorted files_windows, sorted files_macos, sorted Linux files, stdout) for a fixture with a readable diff. The Linux
        files are the keys of commands_linux, the Linux leg's own command map."""
        outputs, stdout = self.run_outputs(base, change, delete)
        windows, macos = self.os_lists(outputs)
        return windows, macos, sorted(self.commands_of(outputs, "commands_linux")), stdout

    def assert_reached_not_listed(self, base, change, test, delete=()):
        """A test a change reaches but the pull request does not edit, in a checks.yml with no Linux job that runs it: the selector
        names `test` as a candidate in its `touched` log line, and neither the Windows list nor the Linux leg lists it. macOS keeps
        its own rule, so files_macos is not read here."""
        windows, _, linux, stdout = self.placed(base, change, delete)
        self.assertTrue(candidate_named(stdout, test), f"the log names {test} as no candidate of the change, so this case probes nothing")
        self.assertNotIn(test, windows, f"{test} is reached, not edited, and files_windows lists it: {windows}")
        self.assertNotIn(test, linux, f"{test} is reached, not edited, and the Linux leg lists it: {linux}")

    def include_entries(self, matrix_text):
        """The matrix's include entries, each as {os, files}. The workflow reads files as text, so files must be a
        string that decodes to a sorted JSON list of path strings. -> the decoded lists."""
        matrix = self.json_value(matrix_text, "matrix")
        self.assertIsInstance(matrix, dict, f"matrix= is not a JSON object: {matrix_text!r}")
        include = matrix.get("include")
        self.assertIsInstance(include, list, f"matrix has no include list: {matrix_text!r}")
        entries = []
        for entry in include:
            self.assertIsInstance(entry, dict, f"a matrix entry is not an object: {entry!r}")
            files = entry.get("files")
            self.assertIsInstance(files, str, f"a matrix entry's files is not text, as the workflow reads it: {entry!r}")
            decoded = self.json_value(files, "matrix files")
            self.assertIsInstance(decoded, list, f"a matrix entry's files does not decode to a JSON list: {entry!r}")
            for item in decoded:
                self.assertIsInstance(item, str, f"a matrix file is not a path string: {item!r}")
            self.assertEqual(decoded, sorted(decoded), f"a matrix entry's files is not sorted: {entry!r}")
            entries.append({"os": entry.get("os"), "files": decoded})
        return sorted(entries, key=lambda e: str(e["os"]))

    def commands_of(self, outputs, key):
        """The per-OS output `key` (commands_windows or commands_macos): a JSON object {path: cmd} over that OS's files."""
        self.assertIn(key, outputs, f"no {key}= line in GITHUB_OUTPUT: {outputs}")
        commands = self.json_value(outputs[key], key)
        self.assertIsInstance(commands, dict, f"{key}= is not a JSON object: {outputs[key]!r}")
        return commands

    def use_table(self, table_text=None):
        """-> the module, with its SECONDS_TABLE set to a fixture written from `table_text` (the TABLE dict as JSON when None)."""
        module = self.selector_module()
        table = os.path.join(tempfile.mkdtemp(dir=self.run_dir), "suite-seconds.json")
        with open(table, "w", encoding="utf-8") as f:
            f.write(json.dumps(self.TABLE) if table_text is None else table_text)
        module.SECONDS_TABLE = table
        return module

    def exits_1(self, base, change=None, delete=()):
        """Run the selector on a checks.yml it cannot read. -> its stderr. The run exits 1 and writes no output."""
        repo, sha, out = self.fixture(base, change, delete)
        r, outputs = self.select(repo, sha, out)
        self.assertEqual(r.returncode, 1, f"the selector exited {r.returncode}, not 1, on a checks.yml it cannot read:\n{r.stderr}")
        self.assertEqual(outputs, {}, f"the selector wrote output on its exit 1: {outputs}")
        return r.stderr


# A change or a delete of a path in the script's GUARD_TRIGGERS runs the whole guard suite on the Linux leg (decision
# draft-until-reviewed), so the guard cases run before the ready mark. Each GUARD_SHARD value of checks-guard to checks-guard-4
# gets one entry. Windows and macOS keep the HEAVY skip. Any other hooks/ file gets the default selection. The trigger list and the
# suite's path are read from the script (guard_triggers, guard_suite and guard_shards), never copied here.
GUARD_CORE = "hooks/guard_core.py"
# The owner approved this trigger at 10:03 CST Dec 10, 2026. Its row is explicit, so a list that lacks it fails by name.
QUESTION_FORM = "hooks/question_form.py"
# The suite imports guard_core, so the selector reads it as a candidate of that module and logs its HEAVY skip.
GUARD_SUITE_TEXT = "import guard_core  # noqa: E402\n\n\ndef test_guard_core():\n    assert guard_core\n"


def guard_checks():
    """A checks.yml that runs hooks/test_guard.py on Windows, on macOS, and on each Linux shard as checks-guard to checks-guard-4 do."""
    jobs = []
    for i in range(1, 5):
        job = "checks-guard" if i == 1 else f"checks-guard-{i}"
        jobs.append(f"  {job}:\n    runs-on: ubuntu-latest\n    steps:\n      - name: Guard fixture suite (shard {i} of 4)\n"
                    f"        env:\n          GUARD_SHARD: {i}/4\n        run: python3 hooks/test_guard.py\n")
    return ("name: fixture checks\non: pull_request\njobs:\n"
            "  windows:\n    runs-on: windows-latest\n    steps:\n      - run: python hooks/test_guard.py\n"
            + "".join(jobs)
            + "  macos:\n    runs-on: macos-latest\n    steps:\n      - run: python3 hooks/test_guard.py\n")


class Selector(SelectorBase):
    """The selector's cases over the scratch repos that fixture() builds."""

    def test_control_the_fixture_diff_names_the_changed_path(self):
        """Green control: with no selector, the fixture's own diff still holds the path it changed, so each red case
        is the selector's failure and not the fixture's. It asserts nothing about the selector."""
        path = "skills/alpha/tests/a.test.mjs"
        repo, sha, _ = self.fixture({path: "old\n"}, {path: "new\n"})
        self.assertEqual(git(repo, "diff", "--name-only", "--no-renames", f"{sha}...HEAD").split(), [path],
                         "the fixture's diff does not hold the changed path")
        self.assertTrue(os.path.isdir(os.path.join(repo, ".github", "workflows")), "the fixture did not copy .github/workflows")

    def test_touched_skill_test_is_listed(self):
        path = "skills/alpha/tests/a.test.mjs"
        files, stdout = self.listed(with_ci({path: "old\n"}, [path]), {path: "new\n"})
        self.assertEqual(files, [path], "a touched skill test was not listed")
        self.assertIn(path, stdout, "the log does not name the listed test")

    def test_each_test_file_pattern_is_listed(self):
        paths = ["skills/alpha/tests/a.test.mjs", "skills/alpha/tests/b.test.js", "lint/test_c.py",
                 "lint/test_d.sh", "lint/e.test.sh"]
        files, _ = self.listed(with_ci({p: "old\n" for p in paths}, paths), {p: "new\n" for p in paths})
        self.assertEqual(files, sorted(paths), "a test-file pattern is missing from the list, or a path is listed twice")

    def test_source_with_sibling_test_names_that_test(self):
        """A source's sibling test is named when the source is touched, deleted, or renamed away. A deleted or renamed-away
        source selects by its old name, and that test is still at HEAD. The sibling is reached, not edited, so no leg lists it."""
        test = "lint/test_check_foo.py"
        base = with_ci({"lint/check_foo.py": "old\n", test: "old\n"}, [test])
        arms = (("touched", {"lint/check_foo.py": "new\n"}, ()),
                ("deleted", None, ("lint/check_foo.py",)),
                ("renamed", {"lint/check_bar.py": "old\n"}, ("lint/check_foo.py",)))
        for label, change, delete in arms:
            with self.subTest(label):
                self.assert_reached_not_listed(base, change, test, delete)

    def test_source_without_a_test_lists_nothing(self):
        files, _ = self.listed({"lint/check_bare.py": "old\n"}, {"lint/check_bare.py": "new\n"})
        self.assertEqual(files, [], "a source with no test file listed something")

    def test_mjs_source_names_the_test_in_its_tests_folder(self):
        test = "lint/tests/foo.test.mjs"
        self.assert_reached_not_listed(with_ci({test: "old\n", "lint/foo.mjs": "old\n"}, [test]), {"lint/foo.mjs": "new\n"}, test)

    def test_plain_english_map_script_lists_every_map_test(self):
        tests = [f"skills/plain-english-map/tests/{n}.test.mjs" for n in ("a", "b", "c")]
        script = "skills/plain-english-map/scripts/build.mjs"
        files, _ = self.listed({p: "old\n" for p in tests + [script]}, {script: "new\n"})
        self.assertEqual(files, tests, "a plain-english-map script did not list the whole tests folder")

    def test_plain_english_map_markdown_lists_nothing(self):
        md = "skills/plain-english-map/SKILL.md"
        files, _ = self.listed({md: "old\n", "skills/plain-english-map/tests/a.test.mjs": "old\n"}, {md: "new\n"})
        self.assertEqual(files, [], "a .md under the map skill listed a test")

    def test_docs_only_change_lists_nothing(self):
        docs = {"README.md": "old\n", "docs/notes.md": "old\n"}
        files, _ = self.listed(docs, {p: "new\n" for p in docs})
        self.assertEqual(files, [], "a docs-only change listed a test")

    def test_helper_in_a_tests_folder_names_every_test_in_that_folder(self):
        mine = ["skills/alpha/tests/a.test.mjs", "skills/alpha/tests/b.test.mjs"]
        helper = "skills/alpha/tests/helpers.mjs"
        other = "skills/beta/tests/z.test.mjs"
        # The sibling folder's test is named by a job too, so only the folder rule keeps it out of the log's candidates.
        base = with_ci({p: "old\n" for p in mine + [helper, other]}, mine + [other])
        windows, _, linux, stdout = self.placed(base, {helper: "new\n"})
        for test in mine:
            self.assertTrue(candidate_named(stdout, test), f"a helper in a tests folder does not name {test} as a candidate: {stdout!r}")
        self.assertFalse(candidate_named(stdout, other), f"a helper named {other}, a test of another folder, as a candidate")
        self.assertEqual(windows + linux, [], "a helper's reached tests are listed on a leg, though no pull request edits them")

    def test_heavy_suite_touched_is_not_listed_and_is_named(self):
        suite = "hooks/test_guard.py"
        files, stdout = self.listed({suite: "old\n"}, {suite: "new\n"})
        self.assertTrue(covers(self.constant("HEAVY"), suite), "the selector's HEAVY constant does not name hooks/test_guard.py")
        self.assertNotIn(suite, files, "a HEAVY suite was listed for a lane push")
        self.assertTrue(named(stdout, suite, HEAVY_KEY), "the log does not name the HEAVY suite with its reason")

    def test_guard_section_file_touched_names_the_heavy_guard_suite(self):
        # A section file is a part of hooks/test_guard.py. Its change runs in that suite's shard jobs, so the
        # selector lists no file of the section folder and names hooks/test_guard.py with its HEAVY reason.
        section = "tests/guard/s00442-misc.py"
        files, stdout = self.listed({section: "old\n", self.guard_suite(): GUARD_SUITE_TEXT}, {section: "new\n"})
        self.assertNotIn(section, files, "a section file was listed for a lane push")
        self.assertTrue(named(stdout, "hooks/test_guard.py", HEAVY_KEY),
                        "the log does not name hooks/test_guard.py with its HEAVY reason for a section file change")

    def guard_triggers(self):
        """The paths the selector's GUARD_TRIGGERS names, read from the script and never copied here."""
        return self.constant("GUARD_TRIGGERS")

    def guard_suite(self):
        """The path the selector's GUARD_SUITE names, read from the script and never copied here."""
        value = getattr(self.selector_module(), "GUARD_SUITE", None)
        self.assertIsInstance(value, str, f"the selector's GUARD_SUITE is {value!r}, not a path")
        return value

    def guard_base(self):
        """The base of the guard cases: each guard trigger, the question_form trigger, and the suite, under a checks.yml that runs the
        suite on each OS. question_form is in the base, so a change to it is a modify and not an add."""
        base = {module: "old\n" for module in self.guard_triggers()}
        base[QUESTION_FORM] = "old\n"
        base[self.guard_suite()] = GUARD_SUITE_TEXT
        return with_checks(base, guard_checks())

    def guard_entries(self, outputs):
        """The ubuntu-latest matrix entries that list the guard suite, each as {name, files, commands, env} with its JSON text
        decoded. An entry with no env holds {}."""
        self.assertIn("matrix", outputs, f"no matrix= line in GITHUB_OUTPUT: {outputs}")
        suite = self.guard_suite()
        entries = []
        for entry in self.json_value(outputs["matrix"], "matrix")["include"]:
            if entry.get("os") != "ubuntu-latest" or suite not in self.json_list(entry.get("files", "[]"), "files"):
                continue
            entries.append({"name": entry.get("name"), "files": self.json_list(entry["files"], "files"),
                            "commands": self.json_value(entry.get("commands", "{}"), "commands"),
                            "env": self.json_value(entry.get("env", "{}"), "env")})
        return entries

    def test_a_guard_trigger_change_names_the_guard_suite_and_lists_it_on_no_linux_shard(self):
        """A change to a guard trigger, or a delete of one, puts no Linux shard of the whole guard suite in the draft run. The suite is
        reached, not edited, so the draft run leaves it to the batch. The trigger list itself is pinned to its ten paths."""
        suite = self.guard_suite()
        # The change arm has an explicit row for hooks/question_form.py. It fails by name while the script's list lacks that path.
        for module in dict.fromkeys([*self.guard_triggers(), QUESTION_FORM]):
            with self.subTest(module=module, change=True):
                outputs, stdout = self.run_outputs(self.guard_base(), {module: "new\n"})
                self.assertIn(f"touched {module}", stdout, f"the selector did not read the change to {module}, so this case probes nothing")
                self.assertEqual(self.guard_entries(outputs), [],
                                 f"a change to {module} lists {suite} on a Linux shard, though the suite is reached, not edited: "
                                 f"{outputs.get('matrix')}")
        # A deleted trigger counts as touched, so every trigger here is a delete row, hooks/guard.py included.
        for module in self.guard_triggers():
            with self.subTest(module=module, delete=True):
                outputs, _ = self.run_outputs(self.guard_base(), delete=[module])
                self.assertEqual(self.guard_entries(outputs), [],
                                 f"a delete of {module} lists {suite} on a Linux shard, though the suite is reached, not edited: "
                                 f"{outputs.get('matrix')}")
        # The loops read the list from the script, so they cannot see a dropped or an added path. This pins the ruled set: nine guard
        # modules and hooks/question_form.py. Its home is decision draft-until-reviewed, ruling 106a.
        ruled = {
            "hooks/guard_core.py", "hooks/guard.py", "hooks/override.py",
            "hooks/guard_agent_spawn.py", "hooks/guard_brief.py", "hooks/guard_throwaway.py",
            "hooks/guard_review_policy.py", "hooks/guard_lane_start.py", "hooks/guard_pages.py",
            "hooks/question_form.py",
        }
        triggers = self.guard_triggers()
        self.assertEqual(len(triggers), len(set(triggers)), f"the selector's GUARD_TRIGGERS repeats a path: {triggers}")
        self.assertEqual(set(triggers), ruled,
                         f"the selector's GUARD_TRIGGERS is not the ruled ten paths of decision draft-until-reviewed, ruling 106a: "
                         f"missing {sorted(ruled - set(triggers))}, extra {sorted(set(triggers) - ruled)}")

    def test_each_linux_guard_entry_of_an_edited_section_names_its_file_its_command_and_its_section(self):
        """A reached change gets no Linux shard entry, so no shard value (one per shard, GUARD_SHARD as the env) is listed. The
        shape checked is read from the matrix, so it holds whether or not the selector keeps guard_entries. An edited section
        file's Linux guard-suite entry lists only the suite, runs it with python3, carries GUARD_SECTIONS set to the edited file
        and no other env key, and has a unique name with the ubuntu token the merge tool reads. The entry must exist: an empty
        list would check nothing."""
        suite = self.guard_suite()
        section = "tests/guard/s43885-agent-full-lint.py"
        base = {**self.guard_base(), section: "# section 43885\nFAMILY = \"agent-full-lint\"\nx = 0\n"}
        outputs, stdout = self.run_outputs(base, {section: "# section 43885\nFAMILY = \"agent-full-lint\"\nx = 1\n"})
        self.assertIn(f"touched {section}", stdout, f"the selector did not read the change to {section}, so this case probes nothing")
        entries = self.guard_entries(outputs)
        self.assertTrue(entries, f"an edited {section} gives no Linux entry for {suite}, so its shape is not checked: {outputs.get('matrix')}")
        names = [str(e["name"]) for e in entries]
        self.assertEqual(len(set(names)), len(names), f"two guard entries share a name, so their checks collide: {names}")
        self.assertTrue(all(name.startswith("ubuntu-latest") for name in names),
                        f"a guard entry name lacks the ubuntu token the merge tool reads (run (ubuntu...)): {names}")
        for entry in entries:
            with self.subTest(name=entry["name"]):
                self.assertEqual(entry["files"], [suite], f"the entry {entry['name']} does not list only {suite}: {entry}")
                self.assertEqual(entry["commands"], {suite: "python3"},
                                 f"the entry {entry['name']} does not name the Linux command of {suite}: {entry}")
                self.assertEqual(entry["env"], {"GUARD_SECTIONS": section},
                                 f"the entry {entry['name']} does not carry GUARD_SECTIONS={section} as its only env: {entry}")

    def test_a_guard_trigger_change_keeps_the_heavy_skip_on_windows_and_macos(self):  # control: green on the old code
        suite = self.guard_suite()
        for module in self.guard_triggers():
            with self.subTest(module=module):
                windows, macos, stdout = self.per_os(self.guard_base(), {module: "new\n"})
                self.assertIn(f"touched {module}", stdout, f"the selector did not read the change to {module}, so this case probes nothing")
                self.assertNotIn(suite, windows, f"{suite} is listed for Windows, which is HEAVY, for a change to {module}: {windows}")
                self.assertNotIn(suite, macos, f"{suite} is listed for macOS, which is HEAVY, for a change to {module}: {macos}")
                if module == GUARD_CORE:
                    # Only guard_core is named in the log: the suite imports it, so the selector reads the suite as its candidate.
                    self.assertTrue(any(suite in line for line in stdout.splitlines()),
                                    f"the selector does not read {suite} for a change to {module}, so this case probes nothing")
                    self.assertTrue(skipped_on(stdout, suite, HEAVY_KEY), f"the log has no skip line for {suite} with its HEAVY reason")

    def test_a_change_to_another_hook_lists_no_whole_guard_suite_on_linux(self):  # control: green on the old code
        suite = self.guard_suite()
        for module in ("hooks/guard_stream.py", "hooks/ci_wake.py"):
            for delete in (False, True):
                with self.subTest(module=module, delete=delete):
                    base = self.guard_base()
                    base[module] = "old\n"
                    if delete:
                        outputs, _ = self.run_outputs(base, delete=[module])
                    else:
                        outputs, stdout = self.run_outputs(base, {module: "new\n"})
                        self.assertIn(f"touched {module}", stdout, f"the selector did not read the change to {module}, so this case probes nothing")
                    self.assertEqual(self.guard_entries(outputs), [],
                                     f"a {'delete' if delete else 'change'} of {module} lists {suite} on Linux, though only the GUARD_TRIGGERS "
                                     f"paths do: {outputs.get('matrix')}")

    def test_a_guard_module_change_lists_the_never_raise_suite_on_linux_only(self):
        """A change to a guard module (GUARD_TRIGGERS, or hooks/guard*.py) lists hooks/test_checks_never_raise.py on the Linux leg,
        which fuzzes every guard check. A change to another hook does not list it there. Windows and macOS do not list it for a guard
        change either."""
        never_raise = "hooks/test_checks_never_raise.py"
        # The suite imports guard_core, so a change to that module reaches it. hooks/guard_stream.py is no import of it, so the rule
        # must name it by the hooks/guard*.py pattern, not by an import.
        text = "import guard_core  # noqa: E402\n\n\ndef test_checks_never_raise():\n    assert guard_core\n"
        for module in ("hooks/guard_core.py", "hooks/guard_stream.py"):
            with self.subTest(module=module):
                base = with_checks({never_raise: text, module: "old\n"}, linux_checks([never_raise]))
                windows, macos, linux, stdout = self.placed(base, {module: "new\n"})
                self.assertIn(f"touched {module}", stdout, f"the selector did not read the change to {module}, so this case probes nothing")
                self.assertIn(never_raise, linux, f"a change to {module} does not list {never_raise} on the Linux leg: {linux}")
                self.assertNotIn(never_raise, windows, f"a change to {module} lists {never_raise} on Windows: {windows}")
                self.assertNotIn(never_raise, macos, f"a change to {module} lists {never_raise} on macOS: {macos}")
        with self.subTest(module="hooks/daily_note.py"):  # control: green on the old code, since no guard module changes
            base = with_checks({never_raise: text, "hooks/daily_note.py": "old\n"}, linux_checks([never_raise]))
            _, _, linux, stdout = self.placed(base, {"hooks/daily_note.py": "new\n"})
            self.assertIn("touched hooks/daily_note.py", stdout, "the selector did not read the change to hooks/daily_note.py, so this case probes nothing")
            self.assertNotIn(never_raise, linux, f"a change to another hook lists {never_raise} on the Linux leg: {linux}")

    def test_a_merge_family_change_lists_the_split_loader_suite_on_linux_not_windows(self):
        """merge/test_merge_split_loader.py reads merge.py, each family file and each merge test file as text, so a change to one lists
        it on the Linux leg. It names no new family file, so the rule must reach one by its pattern. A Windows job of the fixture runs
        the suite too, and its leg still leaves a suite no one edited to the merge queue."""
        loader = "merge/test_merge_split_loader.py"
        text = "def test_loader():\n    assert True\n"
        both = linux_checks([loader]) + f"  windows:\n    runs-on: windows-latest\n    steps:\n      - run: python3 {loader}\n"
        for path in ("merge/merge.py", "merge/merge_new_family.py", "merge/test_new_family.py"):
            with self.subTest(path=path):
                base = with_checks({loader: text, path: "old = 1\n"}, both)
                windows, _, linux, stdout = self.placed(base, {path: "new = 1\n"})
                self.assertIn(f"touched {path}", stdout, f"the selector did not read the change to {path}, so this case probes nothing")
                self.assertIn(loader, linux, f"a change to {path} does not list {loader} on the Linux leg: {linux}")
                self.assertNotIn(loader, windows, f"a change to {path} lists {loader} on Windows: {windows}")
        with self.subTest(path="merge/launch.py"):  # control: green on the old code, since the suite never reads this file
            base = with_checks({loader: text, "merge/launch.py": "old = 1\n"}, linux_checks([loader]))
            _, _, linux, stdout = self.placed(base, {"merge/launch.py": "new = 1\n"})
            self.assertIn("touched merge/launch.py", stdout, "the selector did not read the change to merge/launch.py, so this case probes nothing")
            self.assertNotIn(loader, linux, f"a change to merge/launch.py lists {loader} on the Linux leg: {linux}")

    def test_linux_command_gives_a_command_or_the_reason_linux_cannot_run_the_file(self):
        """linux_command(path) is the one home of whether the Linux leg can run a whole file: (command, None) or (None, why)."""
        plain, heavy, setup, linux_setup, env_led, unnamed, windows_only = (
            "lint/test_alpha.py", "merge/test_merge.py", "lint/test_shoot.mjs", "actions/code-check/test_action.py",
            "lint/test_env.py", "lint/test_unnamed.py", "lint/test_win.py")
        product = "lint/check_alpha.py"  # a Linux job runs it, and it is no test file
        map_test = "skills/plain-english-map/tests/typescript-home.test.mjs"  # needs the root npm install
        node_test = "testing/skip-locally-fail-in-ci.test.mjs"  # a node test that needs none
        node_runs = "".join(f"      - run: node --test {p}\n" for p in (map_test, node_test))
        checks = linux_checks([plain, heavy, setup, linux_setup, product]) + node_runs + (
            f"      - run: MODE=1 python3 {env_led}\n  windows:\n    runs-on: windows-latest\n    steps:\n      - run: python3 {windows_only}\n")
        files = {p: "x\n" for p in (plain, heavy, setup, linux_setup, env_led, unnamed, windows_only, product, map_test, node_test)}
        repo, _, _ = self.fixture(dict(files, **{".github/workflows/checks.yml": checks}))
        module = self.selector_module()
        self.assertTrue(callable(getattr(module, "linux_command", None)), "the selector has no linux_command")
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(repo)
        self.assertEqual(module.linux_command(plain), ("python3", None))
        self.assertEqual(module.linux_command(node_test), ("node --test", None))
        with self.subTest(path=map_test):
            command, why = module.linux_command(map_test)
            self.assertIsNone(command, f"{map_test} has a Linux command, though a red run on Linux has no npm install for it")
            self.assertIn("npm", (why or "").lower(), f"the reason does not name the npm install: {why!r}")
        for path in (heavy, setup, linux_setup, env_led, unnamed, windows_only, product):
            with self.subTest(path=path):
                command, why = module.linux_command(path)
                self.assertIsNone(command, f"{path} has a Linux command, though the Linux leg cannot run it")
                self.assertTrue(why, f"{path} is refused with no reason")

    def test_needs_setup_suite_touched_is_not_listed_and_is_named(self):
        page = "skills/alpha/tests/page.test.mjs"
        files, stdout = self.listed({page: "old\n"}, {page: "new\n"})
        self.assertTrue(covers(self.constant("NEEDS_SETUP"), page),
                        "the selector's NEEDS_SETUP constant does not cover a browser suite named page.test.mjs")
        self.assertNotIn(page, files, "a NEEDS_SETUP suite was listed for a lane push")
        self.assertTrue(named(stdout, page, NEEDS_SETUP_KEY), "the log does not name the NEEDS_SETUP suite with its reason")

    def test_deleted_test_is_not_listed(self):
        """A deleted test file is not listed, though a CI job named it at base: it does not exist at HEAD."""
        gone = "skills/alpha/tests/gone.test.mjs"
        files, _ = self.listed(with_ci({gone: "old\n"}, [gone]), delete=[gone])
        self.assertEqual(files, [], "a deleted test file was listed, though it does not exist at HEAD")

    def test_missing_base_sha_exits_nonzero(self):
        repo, _, out = self.fixture({"lint/check_foo.py": "old\n"}, {"lint/check_foo.py": "new\n"})
        r, outputs = self.select(repo, None, out)
        self.assertNotEqual(r.returncode, 0, f"no BASE_SHA exited 0:\n{r.stdout}{r.stderr}")
        self.assertNotEqual(outputs.get("any"), "false", "no BASE_SHA wrote any=false: an unknown diff reads as nothing to run")

    def test_unreadable_base_sha_exits_nonzero(self):
        repo, _, out = self.fixture({"lint/check_foo.py": "old\n"}, {"lint/check_foo.py": "new\n"})
        r, outputs = self.select(repo, "0" * 40, out)
        self.assertNotEqual(r.returncode, 0, f"an unreadable BASE_SHA exited 0:\n{r.stdout}{r.stderr}")
        self.assertNotEqual(outputs.get("any"), "false", "an unreadable BASE_SHA wrote any=false: an unknown diff reads as nothing to run")

    def test_powershell_test_is_listed_for_windows_only(self):
        """A touched *.test.ps1 runs on Windows only: it is in files_windows and not in files_macos."""
        path = "install-set.test.ps1"  # run by the real checks.yml's Windows job, so the fixture's checks.yml names it there
        windows, macos, stdout = self.per_os({path: "old\n"}, {path: "new\n"})
        self.assertIn(path, windows, "a touched *.test.ps1 is not in files_windows")
        self.assertNotIn(path, macos, "a touched *.test.ps1 is in files_macos, where it cannot run")
        self.assertIn(path, stdout, "the log does not name the touched *.test.ps1")

    def test_mjs_source_lists_its_sibling_test_stem_mjs(self):
        test = "actions/stamp/test_stamp.mjs"
        files, _ = self.listed({test: "old\n", "actions/stamp/stamp.mjs": "old\n"}, {"actions/stamp/stamp.mjs": "new\n"})
        self.assertEqual(files, [test], "a touched stamp.mjs did not list its sibling test_stamp.mjs")

    def test_sh_source_lists_its_sibling_test_stem_sh(self):
        test = "merge/test_install_from_main.sh"
        files, _ = self.listed({test: "old\n", "merge/install_from_main.sh": "old\n"}, {"merge/install_from_main.sh": "new\n"})
        self.assertEqual(files, [test], "a touched install_from_main.sh did not list its sibling test_install_from_main.sh")

    def test_a_test_no_windows_job_runs_is_left_out_of_files_windows_with_a_reason(self):
        """The real checks.yml runs these two on no Windows job (a Linux job, and the macOS job for one), so they are not
        in files_windows, and the log names each one as skipped on Windows."""
        paths = ["merge/test_install_from_main.sh", "hooks/test_cloud_setup.sh"]
        windows, _, stdout = self.per_os({p: "old\n" for p in paths}, {p: "new\n" for p in paths})
        for path in paths:
            self.assertNotIn(path, windows, f"{path} is in files_windows, though no Windows job runs it")
            self.assertTrue(skipped_on(stdout, path, WINDOWS_KEY), f"the log does not name {path} as skipped on Windows")

    # The derivation cases commit FIXTURE_CI, so the lists follow that checks.yml, not a list in the selector.
    def test_windows_list_follows_checks_yml_not_a_hand_list(self):
        """A test only the Linux job runs is not in files_windows, and the log names it as skipped on Windows."""
        a, b = "lint/test_a.py", "lint/test_b.py"
        windows, _, stdout = self.per_os(with_ci({a: "old\n", b: "old\n"}), {a: "new\n", b: "new\n"})
        self.assertEqual(windows, [a], "files_windows is not the Windows job's tests: a Linux-only test is in it")
        self.assertTrue(skipped_on(stdout, b, WINDOWS_KEY), f"the log does not name {b} as skipped on Windows")

    def test_a_test_no_ci_job_runs_is_left_out_of_both_lists_with_a_reason(self):
        """A test named by no job is in neither list, and the log says no CI job runs it. It is not dropped silently."""
        d = "lint/test_d.py"
        windows, macos, stdout = self.per_os(with_ci({}), {d: "new\n"})
        self.assertEqual(windows, [], "files_windows lists a test no CI job runs")
        self.assertEqual(macos, [], "files_macos lists a test no CI job runs")
        self.assertTrue(skipped_on(stdout, d, NO_JOB_KEY), f"the log does not name {d} with the reason no CI job runs it")

    def test_matrix_has_one_entry_per_os_with_files(self):
        """The matrix is the include entries built from files_windows and files_macos: one per OS with a non-empty list."""
        a, c = "lint/test_a.py", "lint/test_c.py"
        outputs, _ = self.run_outputs(with_ci({a: "old\n", c: "old\n"}), {a: "new\n", c: "new\n"})
        windows, macos = self.os_lists(outputs)
        self.assertEqual(windows, [a], "files_windows names a test no Windows job runs")
        self.assertEqual(macos, [c], "files_macos names a test no macOS job runs")
        self.assertIn("matrix", outputs, f"no matrix= line in GITHUB_OUTPUT: {outputs}")
        built = [{"os": name, "files": listed} for name, listed in (("windows-latest", windows), ("macos-latest", macos)) if listed]
        self.assertEqual(self.include_entries(outputs["matrix"]), sorted(built, key=lambda e: e["os"]),
                         "matrix is not the include entries built from files_windows and files_macos")
        # The fixture's run lines name python3 for each file: a on Windows, c on macOS.
        self.assertEqual(self.commands_of(outputs, "commands_windows"), {a: "python3"},
                         "commands_windows does not name the Windows file's command from its run line")
        self.assertEqual(self.commands_of(outputs, "commands_macos"), {c: "python3"},
                         "commands_macos does not name the macOS file's command from its run line")

    def test_matrix_is_empty_when_nothing_is_selected(self):
        """A touched test no CI job runs selects nothing, so the matrix is {"include": []}."""
        outputs, _ = self.run_outputs(with_ci({}), {"lint/test_d.py": "new\n"})
        self.assertIn("matrix", outputs, f"no matrix= line in GITHUB_OUTPUT: {outputs}")
        self.assertEqual(self.json_value(outputs["matrix"], "matrix"), {"include": []},
                         "a touched test no CI job runs still put an entry in the matrix")

    def test_a_test_only_a_windows_job_runs_is_absent_from_files_macos(self):
        """A test only the Windows job runs is in files_windows, is absent from files_macos, and the log names it as
        skipped on macOS."""
        a = "lint/test_a.py"
        windows, macos, stdout = self.per_os(with_ci({a: "old\n"}), {a: "new\n"})
        self.assertIn(a, windows, "a Windows-only test is not in files_windows")
        self.assertNotIn(a, macos, "a Windows-only test is in files_macos, though no macOS job runs it")
        self.assertTrue(skipped_on(stdout, a, MACOS_KEY), f"the log does not name {a} as skipped on macOS")

    # R61 part 4: the macOS leg of a draft lane runs only for a file whose subject is macOS. This fixture's macOS job runs a
    # shared suite (hooks/test_ci_wake.py) and the launchd installer's suite, so the lists are the filter's, not checks.yml's.
    MAC_BOTH_CI = dedent("""\
        name: fixture checks
        on: pull_request
        jobs:
          macos:
            runs-on: macos-latest
            steps:
              - run: python3 hooks/test_ci_wake.py
              - run: python3 janitor/test_install_launchd.py
        """)

    def test_a_shared_test_the_macos_job_runs_is_left_out_of_files_macos_with_a_reason(self):
        """hooks/test_ci_wake.py is a suite for every OS. The macOS job runs it, but a lane that touches only it touches no
        macOS subject, so it is absent from files_macos and the log names it as skipped on macOS."""
        shared = "hooks/test_ci_wake.py"
        _, macos, stdout = self.per_os(with_checks({shared: "old\n", "janitor/test_install_launchd.py": "old\n"}, self.MAC_BOTH_CI),
                                       {shared: "new\n"})
        self.assertNotIn(shared, macos, f"{shared} is in files_macos, though it is not a macOS subject")
        self.assertTrue(skipped_on(stdout, shared, MACOS_KEY), f"the log does not name {shared} as skipped on macOS")

    def test_a_product_file_outside_macos_lists_no_macos_test(self):
        """A change to hooks/ci_wake.py selects its test hooks/test_ci_wake.py. That is no macOS subject, so files_macos
        does not list it."""
        shared = "hooks/test_ci_wake.py"
        base = {shared: "old\n", "hooks/ci_wake.py": "old\n", "janitor/test_install_launchd.py": "old\n"}
        _, macos, stdout = self.per_os(with_checks(base, self.MAC_BOTH_CI), {"hooks/ci_wake.py": "new\n"})
        self.assertNotIn(shared, macos, f"a change to hooks/ci_wake.py lists {shared} in files_macos")
        self.assertTrue(skipped_on(stdout, shared, MACOS_KEY), f"the log does not name {shared} as skipped on macOS")

    def test_a_macos_subject_test_stays_in_files_macos(self):
        """janitor/test_install_launchd.py tests the launchd installer, a macOS subject: it stays in files_macos."""
        mac = "janitor/test_install_launchd.py"
        _, macos, _ = self.per_os(with_checks({mac: "old\n", "hooks/test_ci_wake.py": "old\n"}, self.MAC_BOTH_CI), {mac: "new\n"})
        self.assertIn(mac, macos, f"{mac} tests the launchd installer, a macOS subject, and is not in files_macos")

    def test_a_product_file_with_macos_code_lists_its_macos_test(self):
        """A change to janitor/install_launchd.py, the macOS installer, selects janitor/test_install_launchd.py, which runs
        on macOS. The shared suite is not selected, so files_macos holds the installer's test alone."""
        mac = "janitor/test_install_launchd.py"
        base = {mac: "old\n", "janitor/install_launchd.py": "old\n", "hooks/test_ci_wake.py": "old\n"}
        _, macos, _ = self.per_os(with_checks(base, self.MAC_BOTH_CI), {"janitor/install_launchd.py": "new\n"})
        self.assertEqual(macos, [mac], "a change to the macOS installer does not list its macOS test alone")

    # A hooks test is a macOS subject, whatever its name, when its own text names a macOS thing (darwin, macos,
    # launchd, uname -s, Darwin or xcrun). The selector reads the file to tell.
    MAC_HOOK_CI = dedent("""\
        name: fixture checks
        on: pull_request
        jobs:
          macos:
            runs-on: macos-latest
            steps:
              - run: python3 hooks/test_wrappers.py
              - run: python3 hooks/test_pure_helpers.py
        """)

    def test_a_hooks_test_that_fakes_a_darwin_uname_stays_in_files_macos(self):
        """hooks/test_wrappers.py fakes a Darwin uname for install.sh. Its own text names uname -s and Darwin, so it is a
        macOS subject whatever its name, and it stays in files_macos."""
        wrappers = "hooks/test_wrappers.py"
        base = {wrappers: "old\n", "hooks/test_pure_helpers.py": "old\n"}
        _, macos, _ = self.per_os(with_checks(base, self.MAC_HOOK_CI),
                                  {wrappers: 'uname_stub=$(uname -s)  # fakes Darwin for install.sh\n'})
        self.assertIn(wrappers, macos, f"{wrappers} fakes a Darwin uname, so it is a macOS subject, and is not in files_macos")

    def test_a_plain_pure_python_hooks_test_is_left_off_the_macos_leg(self):
        """hooks/test_pure_helpers.py has no macOS word in its text, so it is a shared suite: files_macos does not list it."""
        plain = "hooks/test_pure_helpers.py"
        base = {plain: "old\n", "hooks/test_wrappers.py": "old\n"}
        _, macos, _ = self.per_os(with_checks(base, self.MAC_HOOK_CI), {plain: "def test_add():\n    assert 1 + 1 == 2\n"})
        self.assertNotIn(plain, macos, f"{plain} has no macOS word, yet files_macos lists it")

    # Row 2: a .ps1 source maps to its own .test.ps1 and <stem>-*.test.ps1 beside it.
    def test_a_ps1_source_names_its_test_and_its_dash_tests(self):
        base = {"tool.ps1": "old\n", "tool.test.ps1": "old\n", "tool-no-gap.test.ps1": "old\n"}
        text = dedent("""\
            name: fixture checks
            on: pull_request
            jobs:
              windows:
                runs-on: windows-latest
                steps:
                  - shell: powershell
                    run: powershell -NoProfile -File tool.test.ps1
                  - shell: powershell
                    run: powershell -NoProfile -File tool-no-gap.test.ps1
            """)
        windows, _, linux, stdout = self.placed(with_checks(base, text), {"tool.ps1": "new\n"})
        for test in ("tool-no-gap.test.ps1", "tool.test.ps1"):
            self.assertTrue(candidate_named(stdout, test), f"tool.ps1 does not name {test} as a candidate: {stdout!r}")
        self.assertEqual(windows + linux, [], "install.ps1's reached tests are listed on a leg, though no pull request edits them")

    # Row 2: a .sh source maps to its .test.sh beside it, as well as test_<stem>.sh.
    def test_a_sh_source_also_names_its_dot_test_sh(self):
        base = {"merge/install_from_main.sh": "old\n", "merge/install_from_main.test.sh": "old\n",
                "merge/test_install_from_main.sh": "old\n"}
        text = dedent("""\
            name: fixture checks
            on: pull_request
            jobs:
              windows:
                runs-on: windows-latest
                steps:
                  - run: sh merge/install_from_main.test.sh
                  - run: sh merge/test_install_from_main.sh
            """)
        windows, _, linux, stdout = self.placed(with_checks(base, text), {"merge/install_from_main.sh": "new\n"})
        for test in ("merge/install_from_main.test.sh", "merge/test_install_from_main.sh"):
            self.assertTrue(candidate_named(stdout, test), f"install_from_main.sh does not name {test} as a candidate: {stdout!r}")
        self.assertEqual(windows + linux, [], "install_from_main.sh's reached tests are listed on a leg, though no pull request edits them")

    # Row 2 control: a tools/*.ps1 with no test beside it stays unmapped, and the log says so. This passes before the fix.
    def test_a_ps1_tool_with_no_test_beside_it_maps_to_nothing(self):
        windows, macos, stdout = self.per_os(with_ci({"tools/fmt.ps1": "old\n"}), {"tools/fmt.ps1": "new\n"})
        self.assertEqual(windows + macos, [], "a tools/*.ps1 with no test beside it listed a test")
        self.assertIn("no test file maps to it", stdout, "the log does not say the tools/*.ps1 maps to no test")

    # Row 3: a touched mods/<mod>/ source maps to every mods/<mod>/**/*.test.mjs, not node_modules.
    def test_a_mods_source_names_every_mod_test_but_not_node_modules(self):
        base = {"mods/plain-diff/check.mjs": "old\n", "mods/plain-diff/tests/a.test.mjs": "old\n",
                "mods/plain-diff/sub/b.test.mjs": "old\n", "mods/plain-diff/node_modules/pkg/c.test.mjs": "old\n"}
        text = dedent("""\
            name: fixture checks
            on: pull_request
            jobs:
              windows:
                runs-on: windows-latest
                steps:
                  - run: node mods/plain-diff/tests/a.test.mjs
                  - run: node mods/plain-diff/sub/b.test.mjs
                  - run: node mods/plain-diff/node_modules/pkg/c.test.mjs
            """)
        windows, _, linux, stdout = self.placed(with_checks(base, text), {"mods/plain-diff/check.mjs": "new\n"})
        for test in ("mods/plain-diff/sub/b.test.mjs", "mods/plain-diff/tests/a.test.mjs"):
            self.assertTrue(candidate_named(stdout, test), f"a touched mods/<mod>/ source does not name {test} as a candidate: {stdout!r}")
        self.assertFalse(candidate_named(stdout, "mods/plain-diff/node_modules/pkg/c.test.mjs"),
                         "a touched mods/<mod>/ source names a test under node_modules")
        self.assertEqual(windows + linux, [], "a touched mods/<mod>/ source's reached tests are listed on a leg, though no pull request edits them")

    # Row 4: a trailing comment on runs-on does not hide the runner. The unquoted form passes before the fix.
    def test_a_runner_with_a_trailing_comment_is_read(self):
        a = "lint/test_a.py"
        text = dedent("""\
            name: fixture checks
            on: pull_request
            jobs:
              windows:
                runs-on: windows-latest  # the Windows runner
                steps:
                  - run: python3 lint/test_a.py
            """)
        windows, _, _ = self.per_os(with_checks({a: "old\n"}, text), {a: "new\n"})
        self.assertEqual(windows, [a], "a trailing comment on an unquoted runs-on hid the runner")

    # Row 4: a comment after a quoted runner is cut outside the quotes, so the runner is read.
    def test_a_quoted_runner_with_a_trailing_comment_is_read(self):
        a = "lint/test_a.py"
        text = dedent("""\
            name: fixture checks
            on: pull_request
            jobs:
              windows:
                runs-on: "windows-latest"  # the Windows runner
                steps:
                  - run: python3 lint/test_a.py
            """)
        windows, _, _ = self.per_os(with_checks({a: "old\n"}, text), {a: "new\n"})
        self.assertEqual(windows, [a], "a comment after a quoted runs-on was not cut, so the runner was not read")

    # Row 5: a flow-style step in a job the selector reads exits 1, naming its line. It is never misread in silence.
    def test_a_flow_style_step_exits_1_naming_its_line(self):
        a = "lint/test_a.py"
        text = dedent("""\
            name: fixture checks
            on: pull_request
            jobs:
              windows:
                runs-on: windows-latest
                steps:
                  - { run: python3 lint/test_a.py }
            """)
        n = next(i for i, line in enumerate(text.splitlines(), 1) if line.lstrip().startswith("- {"))
        stderr = self.exits_1(with_checks({a: "old\n"}, text), {a: "new\n"})
        self.assertIn(f"line {n}", stderr, f"the exit does not name the flow step's line {n}: {stderr}")

    # Row 5: a powershell step names lint\test_x.py. The backslash reads as a slash there, so the test runs on Windows.
    def test_a_powershell_step_naming_a_backslash_path_is_eligible_on_windows(self):
        a = "lint/test_x.py"
        text = dedent("""\
            name: fixture checks
            on: pull_request
            jobs:
              windows:
                runs-on: windows-latest
                steps:
                  - shell: powershell
                    run: python lint\\test_x.py
            """)
        windows, _, _ = self.per_os(with_checks({a: "old\n"}, text), {a: "new\n"})
        self.assertEqual(windows, [a], "a powershell step's backslash path was not read as lint/test_x.py")

    # Row 6: each exit-1 branch exits 1 with no output, and names what it could not read.
    def test_exit_1_when_runs_on_is_a_matrix_expression(self):
        a = "lint/test_a.py"
        text = dedent("""\
            name: fixture checks
            on: pull_request
            jobs:
              matrix-os:
                runs-on: ${{ matrix.os }}
                steps:
                  - run: python3 lint/test_a.py
            """)
        stderr = self.exits_1(with_checks({a: "old\n"}, text), {a: "new\n"})
        self.assertIn("matrix-os", stderr, f"the exit does not name the job with the matrix runs-on: {stderr}")

    def test_exit_1_when_runs_on_is_a_list(self):
        a = "lint/test_a.py"
        text = dedent("""\
            name: fixture checks
            on: pull_request
            jobs:
              list-os:
                runs-on: [self-hosted, windows]
                steps:
                  - run: python3 lint/test_a.py
            """)
        stderr = self.exits_1(with_checks({a: "old\n"}, text), {a: "new\n"})
        self.assertIn("list-os", stderr, f"the exit does not name the job with the list runs-on: {stderr}")

    def test_exit_1_when_a_job_has_no_runs_on(self):
        """A reusable job (`uses:`) has no runs-on this can read."""
        a = "lint/test_a.py"
        text = dedent("""\
            name: fixture checks
            on: pull_request
            jobs:
              reusable:
                uses: ./.github/workflows/reusable.yml
            """)
        stderr = self.exits_1(with_checks({a: "old\n"}, text), {a: "new\n"})
        self.assertIn("reusable", stderr, f"the exit does not name the job with no runs-on: {stderr}")

    def test_exit_1_when_checks_yml_has_no_jobs(self):
        a = "lint/test_a.py"
        text = dedent("""\
            name: fixture checks
            on: pull_request
            """)
        stderr = self.exits_1(with_checks({a: "old\n"}, text), {a: "new\n"})
        self.assertIn("checks.yml", stderr, f"the exit does not name the checks.yml with no jobs: {stderr}")

    def test_exit_1_when_checks_yml_is_indented_with_a_tab(self):
        a = "lint/test_a.py"
        text = ("name: fixture checks\non: pull_request\njobs:\n  windows:\n\truns-on: windows-latest\n"
                "    steps:\n      - run: python3 lint/test_a.py\n")
        stderr = self.exits_1(with_checks({a: "old\n"}, text), {a: "new\n"})
        self.assertIn("checks.yml", stderr, f"the exit does not name the checks.yml indented with a tab: {stderr}")

    def test_exit_1_when_checks_yml_is_missing_at_head(self):
        a = "lint/test_a.py"
        stderr = self.exits_1({a: "old\n"}, {a: "new\n"}, delete=[CI_PATH])
        self.assertIn("checks.yml", stderr, f"the exit does not name a checks.yml missing at HEAD: {stderr}")

    # Row 7: each file's cmd is the command its run line names before the path.
    def test_commands_name_each_files_command_from_its_run_line(self):
        files = ["merge/test_y.sh", "lint/z.test.mjs", "skills/alpha/tests/a.test.mjs"]
        text = dedent("""\
            name: fixture checks
            on: pull_request
            jobs:
              windows:
                runs-on: windows-latest
                steps:
                  - run: sh merge/test_y.sh
                  - run: node lint/z.test.mjs
                  - run: node --test skills/alpha/tests/a.test.mjs
            """)
        outputs, _ = self.run_outputs(with_checks({p: "old\n" for p in files}, text), {p: "new\n" for p in files})
        self.windows_shards(outputs, files)
        self.assertEqual(self.commands_of(outputs, "commands_windows"), {
            "lint/z.test.mjs": "node",
            "merge/test_y.sh": "sh",
            "skills/alpha/tests/a.test.mjs": "node --test",
        }, "commands_windows does not name each file's command from its run line")

    # Row 7: a file mod-tests.sh runs keeps that script's form: node for a mods test, node --test for a map skill test.
    def test_a_runner_script_file_keeps_the_script_form(self):
        mods, skill = "mods/plain-diff/tests/a.test.mjs", "skills/plain-english-map/tests/b.test.mjs"
        text = dedent("""\
            name: fixture checks
            on: pull_request
            jobs:
              windows:
                runs-on: windows-latest
                steps:
                  - run: bash .github/scripts/mod-tests.sh
            """)
        outputs, _ = self.run_outputs(with_checks({mods: "old\n", skill: "old\n"}, text), {mods: "new\n", skill: "new\n"})
        self.windows_shards(outputs, [mods, skill])
        self.assertEqual(self.commands_of(outputs, "commands_windows"), {mods: "node", skill: "node --test"},
                         "a runner-script file did not keep the script's own command form")

    def line_of(self, text, needle):
        """The 1-based number of the first line of `text` that holds `needle`."""
        return next(i for i, line in enumerate(text.splitlines(), 1) if needle in line)

    # F2: the command is the interpreter alone. An env prefix or a word before the interpreter cannot be read: exit 1.
    def test_an_env_prefix_before_node_exits_1_naming_its_line(self):
        a = "lint/test_x.mjs"
        text = dedent("""\
            name: fixture checks
            on: pull_request
            jobs:
              windows:
                runs-on: windows-latest
                steps:
                  - run: FOO=x node lint/test_x.mjs
            """)
        stderr = self.exits_1(with_checks({a: "old\n"}, text), {a: "new\n"})
        self.assertIn(f"line {self.line_of(text, 'FOO=x')}", stderr, f"the exit does not name the env-prefixed run line: {stderr}")

    def test_an_env_prefix_before_python3_exits_1_naming_its_line(self):
        a = "lint/test_y.py"
        text = dedent("""\
            name: fixture checks
            on: pull_request
            jobs:
              windows:
                runs-on: windows-latest
                steps:
                  - run: PYTHONPATH=. python3 lint/test_y.py
            """)
        stderr = self.exits_1(with_checks({a: "old\n"}, text), {a: "new\n"})
        self.assertIn(f"line {self.line_of(text, 'PYTHONPATH')}", stderr,
                      f"the exit does not name the env-prefixed python3 run line: {stderr}")

    # A Linux job's line with a leading VAR=value needs its job's setup, as NEEDS_SETUP's suites do: the job sets up what the
    # line uses, and the draft leg does not. The leg skips the line with its reason, the full checks job runs it, and the
    # selector does not exit 1 on it.
    def assert_linux_leg_skips(self, outputs, stdout, path):
        """The Linux leg lists no `path`, and the log skips `path` on Linux with a reason that names what it needs (NEEDS_SETUP_KEY)."""
        self.assertIn("matrix", outputs, f"no matrix= line in GITHUB_OUTPUT: {outputs}")
        entries = {e["os"]: e["files"] for e in self.include_entries(outputs["matrix"])}
        self.assertNotIn(path, entries.get("ubuntu-latest", []),
                         f"the Linux leg lists {path}, though its run line needs setup the leg lacks: {outputs['matrix']}")
        self.assertTrue(skipped_on(stdout, path, NEEDS_SETUP_KEY),
                        f"the log does not skip {path} on Linux with a reason that names what it needs: {stdout}")

    def test_a_linux_env_prefix_before_node_is_skipped_on_the_leg_with_its_reason(self):
        a = "lint/test_x.mjs"
        text = dedent("""\
            name: fixture checks
            on: pull_request
            jobs:
              linux:
                runs-on: ubuntu-latest
                steps:
                  - run: NODE_PATH="$PWD/x" node lint/test_x.mjs
            """)
        outputs, stdout = self.run_outputs(with_checks({a: "old\n"}, text), {a: "new\n"})
        self.assert_linux_leg_skips(outputs, stdout, a)

    def test_each_known_setup_suite_is_skipped_on_the_leg_naming_its_setup(self):
        # Each suite needs setup its checks job gives it and the draft leg does not. The leg skips it, and the skip line names that
        # setup. hooks/test_mutate_ci.py is not listed: its profiles install nothing, and no case in it runs a typescript suite.
        for suite, word in LINUX_SETUP_SUITES.items():
            with self.subTest(suite=suite):
                text = dedent(f"""\
                    name: fixture checks
                    on: pull_request
                    jobs:
                      checks:
                        runs-on: ubuntu-latest
                        steps:
                          - run: python3 {suite}
                    """)
                outputs, stdout = self.run_outputs(with_checks({suite: "old\n"}, text), {suite: "new\n"})
                self.assert_linux_leg_skips(outputs, stdout, suite)
                self.assertTrue(skipped_on(stdout, suite, re.compile(re.escape(word))),
                                f"the Linux skip of {suite} does not name its setup ({word!r}): {stdout}")

    def run_job_steps(self):
        """The steps of the lane workflow's run job, in file order."""
        with open(os.path.join(REPO_ROOT, ".github", "workflows", "lane-touched-tests.yml"), encoding="utf-8") as f:
            return step_blocks(job_block(f.read(), "run"))

    def installs_on(self, files_text):
        """True when a step of the lane workflow's run job that runs `npm ci` starts for a matrix entry whose `files` is
        `files_text`. Each such step's own if: is read from the workflow file."""
        steps = [s for s in self.run_job_steps() if "npm ci" in (run_body(s) or "")]
        self.assertTrue(steps, "no step of the lane workflow's run job runs `npm ci`, so this case probes nothing")
        conditions = [re.fullmatch(r"\$\{\{(.*)\}\}", (step_key(s, "if") or "").strip()) for s in steps]
        self.assertTrue(all(conditions), f"an `npm ci` step has no if: expression, so every leg pays for the install: {steps}")
        return any(_IfParser(c.group(1).strip(), {"matrix.files": files_text}).parse() for c in conditions)

    def linux_pick(self, suite):
        """Edit `suite` alone. -> (the `files` text of the Linux entry that lists it, or None, and the selector's stdout)."""
        outputs, stdout = self.run_outputs(with_checks({suite: "old\n"}, linux_checks([suite])), {suite: "new\n"})
        include = self.json_value(outputs["matrix"], "matrix")["include"]
        return next((e["files"] for e in include if e["os"] == "ubuntu-latest" and suite in json.loads(e["files"])), None), stdout

    def test_an_edited_mutate_suite_is_listed_on_linux_and_its_leg_installs_its_packages(self):
        for suite in LINUX_INSTALL_SUITES:
            with self.subTest(suite=suite):
                files, stdout = self.linux_pick(suite)
                self.assertIsNotNone(files, f"the Linux leg does not list the edited {suite}: {stdout}")
                self.assertNotIn(f"skip {suite} on Linux", stdout, f"the log skips the listed {suite} on Linux")
                self.assertTrue(self.installs_on(files), f"the Linux leg that lists {suite} runs no `npm ci` step")
        steps = self.run_job_steps()
        installs = [i for i, s in enumerate(steps) if "npm ci" in (run_body(s) or "")]
        runs = [i for i, s in enumerate(steps) if "FILES" in step_env(s)]  # a step that runs tests reads FILES
        self.assertTrue(runs, "no step of the lane workflow's run job reads FILES, so the order has nothing to probe")
        self.assertLess(max(installs), min(runs), "an `npm ci` step comes after a step that runs the tests")

    def test_the_lane_leg_installs_packages_only_for_a_pick_that_needs_them(self):  # control: green on the old code
        map_test = "skills/plain-english-map/tests/a.test.mjs"
        self.assertTrue(self.installs_on(json.dumps([map_test])), "a map skill pick runs no `npm ci` step")
        for other in ("lint/test_a.py", "hooks/test_mutate_shared.py", "hooks/test_mutate_ci.py"):
            with self.subTest(pick=other):
                files, stdout = self.linux_pick(other)
                self.assertIsNotNone(files, f"the Linux leg does not list {other}, so this case probes nothing: {stdout}")
                self.assertFalse(self.installs_on(files), f"a leg that lists only {other} pays for `npm ci`")

    def test_a_linux_env_prefix_with_no_interpreter_exits_1_naming_its_line(self):  # control: green on the old code, which exits 1 on any env word
        a = "lint/test_x.mjs"
        text = dedent("""\
            name: fixture checks
            on: pull_request
            jobs:
              linux:
                runs-on: ubuntu-latest
                steps:
                  - run: FOO=1 ./run lint/test_x.mjs
            """)
        stderr = self.exits_1(with_checks({a: "old\n"}, text), {a: "new\n"})
        self.assertIn(f"line {self.line_of(text, 'FOO=1')}", stderr,
                      f"the exit does not name the Linux run line that has no interpreter: {stderr}")

    def test_a_cd_prefix_before_node_exits_1_naming_its_line(self):
        a = "lint/test_z.mjs"
        text = dedent("""\
            name: fixture checks
            on: pull_request
            jobs:
              windows:
                runs-on: windows-latest
                steps:
                  - run: cd a && node lint/test_z.mjs
            """)
        stderr = self.exits_1(with_checks({a: "old\n"}, text), {a: "new\n"})
        self.assertIn(f"line {self.line_of(text, 'cd a')}", stderr, f"the exit does not name the cd-prefixed run line: {stderr}")

    # F1: a one-line flow sequence of steps is not read: exit 1, naming the steps line.
    def test_a_one_line_flow_steps_list_exits_1_naming_its_line(self):
        a = "lint/test_a.py"
        text = dedent("""\
            name: fixture checks
            on: pull_request
            jobs:
              windows:
                runs-on: windows-latest
                steps: [{run: python3 lint/test_a.py}]
            """)
        stderr = self.exits_1(with_checks({a: "old\n"}, text), {a: "new\n"})
        self.assertIn(f"line {self.line_of(text, 'steps:')}", stderr,
                      f"the exit does not name the one-line flow steps: {stderr}")

    # F3: one test run under two interpreters. Each OS's commands output names its own interpreter.
    def test_each_os_names_its_own_command_for_a_test_both_run(self):
        a = "lint/test_a.py"
        text = dedent("""\
            name: fixture checks
            on: pull_request
            jobs:
              windows:
                runs-on: windows-latest
                steps:
                  - run: python lint/test_a.py
              macos:
                runs-on: macos-latest
                steps:
                  - run: python3 lint/test_a.py
            """)
        outputs, _ = self.run_outputs(with_checks({a: "old\n"}, text), {a: "new\n"})
        windows, macos = self.os_lists(outputs)
        self.assertEqual(windows, [a], "files_windows does not list the test the Windows job runs")
        self.assertEqual(macos, [a], "files_macos does not list the test the macOS job runs")
        self.assertEqual(self.commands_of(outputs, "commands_windows"), {a: "python"},
                         "commands_windows does not name the Windows job's interpreter")
        self.assertEqual(self.commands_of(outputs, "commands_macos"), {a: "python3"},
                         "commands_macos does not name the macOS job's interpreter")

    # The draft run's Linux leg runs the narrow pick. A test the ubuntu-latest job runs gets a matrix entry for that OS and a
    # commands_linux line with the command its run line names. The Windows entry is the control.
    def test_a_test_the_ubuntu_job_runs_gets_an_ubuntu_matrix_entry_and_a_linux_command(self):
        a, b = "lint/test_a.py", "lint/test_b.py"  # FIXTURE_CI: the windows job runs a, the linux job runs b
        outputs, _ = self.run_outputs(with_ci({a: "old\n", b: "old\n"}), {a: "new\n", b: "new\n"})
        self.assertIn("matrix", outputs, f"no matrix= line in GITHUB_OUTPUT: {outputs}")
        entries = {e["os"]: e["files"] for e in self.include_entries(outputs["matrix"])}
        self.assertEqual(entries.get("windows-latest"), [a], f"the windows matrix entry is not the Windows job's test: {outputs['matrix']}")
        self.assertEqual(entries.get("ubuntu-latest"), [b],
                         f"the matrix has no ubuntu-latest entry for the test the Linux job runs: {outputs['matrix']}")
        self.assertEqual(self.commands_of(outputs, "commands_linux"), {b: "python3"},
                         "commands_linux does not name the Linux job's test with the command its run line names")

    # The Linux leg is sharded, and each shard is one matrix entry. A sharded entry's job name carries the ubuntu token and its
    # shard, and the entry has its own commands map.
    def linux_entries(self, outputs):
        """The ubuntu-latest entries of the matrix. Each entry's files and commands are JSON text."""
        self.assertIn("matrix", outputs, f"no matrix= line in GITHUB_OUTPUT: {outputs}")
        include = json.loads(outputs["matrix"])["include"]
        return [e for e in include if e.get("os") == "ubuntu-latest"]

    def test_the_linux_leg_has_one_named_shard_count_of_six(self):
        value = getattr(self.selector_module(), "LINUX_SHARDS", None)
        self.assertEqual(value, 6, f"the selector's LINUX_SHARDS is {value!r}, not the six shards the Linux leg is sharded into")

    def test_a_linux_pick_of_seven_splits_into_six_shards_balanced_by_seconds(self):
        paths = [f"zz/test_{c}.py" for c in "abcdefg"]
        long = (paths[0], paths[6])  # a split by sorted position puts the first and the seventh in one shard
        with open(os.path.join(ROOT, ".github", "scripts", "suite-seconds.json"), encoding="utf-8") as f:
            table = json.load(f)
        rows = {p: {"s": 600 if p in long else 10} for p in paths}
        module = self.use_table(json.dumps(dict(table, files={**table["files"], **rows})))
        entries = module.linux_entries(paths, {p: "python3" for p in paths})
        self.assertEqual([e["name"] for e in entries], [f"ubuntu-latest, shard {n} of 6" for n in range(1, 7)],
                         f"the Linux pick of seven is not six named shards: {entries}")
        shards = [json.loads(e["files"]) for e in entries]
        self.assertEqual(sorted(sum(shards, [])), paths, f"the shards do not hold each suite of the pick exactly once: {shards}")
        self.assertFalse(any(set(long) <= set(shard) for shard in shards),
                         f"the two long suites share a shard, so the split is not by seconds: {shards}")
        for entry, files in zip(entries, shards):
            self.assertEqual(json.loads(entry["commands"]), {f: "python3" for f in files},
                             f"{entry['name']} does not carry a commands map for its own files: {entry}")

    def test_a_linux_pick_of_one_gives_exactly_one_linux_entry(self):  # control: green on the old code
        a = "lint/test_a.py"
        outputs, _ = self.run_outputs(with_checks({a: "old\n"}, linux_checks([a])), {a: "new\n"})
        entries = self.linux_entries(outputs)
        self.assertEqual(len(entries), 1, f"a Linux pick of one gave {len(entries)} Linux entries: {outputs['matrix']}")
        self.assertEqual(json.loads(entries[0]["files"]), [a], f"the one Linux entry does not hold the picked suite: {outputs['matrix']}")

    # F4: a mod source with no sibling test lists the mod's tests by the lint form, mods/<mod>/**/*.test.mjs.
    def test_a_mod_source_with_no_sibling_test_names_the_mods_tests(self):
        base = {"mods/m/check.mjs": "old\n", "mods/m/tests/a.test.mjs": "old\n",
                "mods/m/sub/deep/b.test.mjs": "old\n", "mods/other/c.test.mjs": "old\n"}
        text = dedent("""\
            name: fixture checks
            on: pull_request
            jobs:
              windows:
                runs-on: windows-latest
                steps:
                  - run: node mods/m/tests/a.test.mjs
                  - run: node mods/m/sub/deep/b.test.mjs
                  - run: node mods/other/c.test.mjs
            """)
        windows, _, linux, stdout = self.placed(with_checks(base, text), {"mods/m/check.mjs": "new\n"})
        for test in ("mods/m/sub/deep/b.test.mjs", "mods/m/tests/a.test.mjs"):
            self.assertTrue(candidate_named(stdout, test), f"a touched mods/m/ source does not name {test} as a candidate: {stdout!r}")
        self.assertFalse(candidate_named(stdout, "mods/other/c.test.mjs"), "a touched mods/m/ source names another mod's test")
        self.assertEqual(windows + linux, [], "a touched mods/m/ source's reached tests are listed on a leg, though no pull request edits them")

    # Item 1: a touched mods/<mod>/ source selects that mod's check.mjs, which mod-tests.sh runs with node. The negatives
    # are a check.mjs in another mod, one under node_modules, and a file named precheck.mjs.
    def test_a_touched_mod_source_selects_its_check_mjs(self):
        base = {"mods/m/check.mjs": "old\n", "mods/m/lib.mjs": "old\n", "mods/m/tests/a.test.mjs": "old\n",
                "mods/other/check.mjs": "old\n", "mods/m/node_modules/x/check.mjs": "old\n", "mods/m/precheck.mjs": "old\n"}
        text = dedent("""\
            name: fixture checks
            on: pull_request
            jobs:
              windows:
                runs-on: windows-latest
                steps:
                  - run: bash .github/scripts/mod-tests.sh
            """)
        windows, _, linux, stdout = self.placed(with_checks(base, text), {"mods/m/lib.mjs": "new\n"})
        self.assertTrue(candidate_named(stdout, "mods/m/check.mjs"), "a touched mods/m/ source does not name mods/m/check.mjs as a candidate")
        self.assertNotIn("mods/m/check.mjs", windows, "mods/m/check.mjs is reached, not edited, and files_windows lists it")
        self.assertNotIn("mods/m/check.mjs", linux, "mods/m/check.mjs is reached, not edited, and the Linux leg lists it")
        self.assertFalse(candidate_named(stdout, "mods/other/check.mjs"), "a touched mods/m/ source named another mod's check.mjs")
        self.assertFalse(candidate_named(stdout, "mods/m/node_modules/x/check.mjs"),
                         "a touched mods/m/ source named a check.mjs under node_modules")
        self.assertFalse(candidate_named(stdout, "mods/m/precheck.mjs"), "a file named precheck.mjs was named as a check.mjs")

    # Item 2: a job-level defaults block exits 1, naming its line, with no output: a default shell changes how a step reads.
    def test_a_job_level_defaults_exits_1_naming_its_line(self):
        a = "lint/test_a.py"
        text = dedent("""\
            name: fixture checks
            on: pull_request
            jobs:
              windows:
                runs-on: windows-latest
                defaults:
                  run:
                    shell: bash
                steps:
                  - run: python3 lint/test_a.py
            """)
        stderr = self.exits_1(with_checks({a: "old\n"}, text), {a: "new\n"})
        self.assertIn(f"line {self.line_of(text, 'defaults:')}", stderr,
                      f"the exit does not name the job-level defaults line: {stderr}")
        # Item 3: a near miss to the hang-shell wrapper with no shell name is refused the same way. Each names another shell, sets a
        # key beside the wrapper, or puts the wrapper's path where the reader does not read it as the wrapper.
        wrapper = "python3 -I -c \"import runpy; runpy.run_path('bin/hang-shell', run_name='__main__')\" {0}"
        near_misses = {
            "a named shell after the wrapper": ["shell: " + wrapper.replace("{0}", "bash {0}")],
            "a working-directory beside the wrapper": ["shell: " + wrapper, "working-directory: lint"],
            "the path outside the snippet's quotes": ["shell: python3 -I -c \"import runpy\" bin/hang-shell {0}"],
            "the wrapper with no -c snippet": ["shell: python3 -I bin/hang-shell {0}"],
            "bash on the path": ["shell: bash bin/hang-shell {0}"],
            "a -c snippet that prints the path and never runs it": ["shell: python3 -I -c \"print('bin/hang-shell')\" {0}"],
            "runpy runs the path with no run_name, so main never runs": ["shell: python3 -I -c \"import runpy; runpy.run_path('bin/hang-shell')\" {0}"],
        }
        for label, default_lines in near_misses.items():
            with self.subTest(near_miss=label):
                near = self.job_default_workflow(default_lines)
                stderr = self.exits_1(with_checks({a: "old\n"}, near), {a: "new\n"})
                self.assertIn(f"line {self.line_of(near, 'defaults:')}", stderr,
                              f"the exit does not name the job-level defaults line for {label}: {stderr}")

    # Item 2: a workflow-level defaults block exits 1, naming its line, with no output.
    def test_a_workflow_level_defaults_exits_1_naming_its_line(self):
        a = "lint/test_a.py"
        text = dedent("""\
            name: fixture checks
            on: pull_request
            defaults:
              run:
                shell: bash
            jobs:
              windows:
                runs-on: windows-latest
                steps:
                  - run: python3 lint/test_a.py
            """)
        stderr = self.exits_1(with_checks({a: "old\n"}, text), {a: "new\n"})
        self.assertIn(f"line {self.line_of(text, 'defaults:')}", stderr,
                      f"the exit does not name the workflow-level defaults line: {stderr}")

    @staticmethod
    def job_default_workflow(default_lines):
        """A checks.yml whose windows job sets `defaults:` to `default_lines` (each under run:), then runs test_a."""
        body = "".join("        " + line + "\n" for line in default_lines)
        return ("name: fixture checks\non: pull_request\njobs:\n  windows:\n    runs-on: windows-latest\n    defaults:\n      run:\n"
                + body + "    steps:\n      - run: python3 lint/test_a.py\n")

    # Item 3: a job default that is only the hang-shell wrapper, with no shell name, is read, and the job's test is still selected.
    def test_a_job_default_that_is_only_the_hang_shell_wrapper_is_read(self):
        a = "lint/test_a.py"
        text = self.job_default_workflow(["shell: python3 -I -c \"import runpy; runpy.run_path('bin/hang-shell', run_name='__main__')\" {0}"])
        windows, _, _, _ = self.placed(with_checks({a: "old\n"}, text), {a: "new\n"})
        self.assertIn(a, windows, f"the wrapper-only job default was refused, or the job's test was dropped: windows={windows}")

    # Item 3: a backslash at a line's end joins that line to the next, so the command is the joined line's first word.
    def test_a_line_join_with_a_backslash_resolves_the_command(self):
        a = "lint/test_a.mjs"
        text = dedent("""\
            name: fixture checks
            on: pull_request
            jobs:
              windows:
                runs-on: windows-latest
                steps:
                  - run: |
                      node --test \\
                        lint/test_a.mjs
            """)
        outputs, _ = self.run_outputs(with_checks({a: "old\n"}, text), {a: "new\n"})
        windows, _ = self.os_lists(outputs)
        self.assertEqual(windows, [a], "a backslash-joined run line did not list its test on Windows")
        self.assertEqual(self.commands_of(outputs, "commands_windows"), {a: "node --test"},
                         "a backslash-joined run line did not resolve its command to node --test")

    # Item 4: a chain before the test path is not a command word. The run line exits 1, naming its line.
    def run_line_exits_1(self, run, a="lint/test_a.py"):
        """A checks.yml whose one windows run line is `run`, with test `a` changed. Exit 1, no output, the line named."""
        text = ("name: fixture checks\non: pull_request\njobs:\n  windows:\n    runs-on: windows-latest\n"
                f"    steps:\n      - run: {run}\n")
        stderr = self.exits_1(with_checks({a: "old\n"}, text), {a: "new\n"})
        self.assertIn(f"line {self.line_of(text, run)}", stderr, f"the exit does not name the run line: {stderr}")

    def test_a_chain_and_before_the_test_path_exits_1_naming_its_line(self):
        self.run_line_exits_1("python3 lint/gen.py && python3 lint/test_a.py")

    def test_a_chain_semicolon_before_the_test_path_exits_1_naming_its_line(self):
        self.run_line_exits_1("python3 lint/gen.py; python3 lint/test_a.py")

    def test_a_chain_pipe_before_the_test_path_exits_1_naming_its_line(self):
        self.run_line_exits_1("python3 lint/gen.py | python3 lint/test_a.py")

    # Item 4 control: a chain after the test path leaves the command word as the path's own command.
    def test_a_chain_after_the_test_path_still_resolves_the_command(self):
        a = "lint/test_a.py"
        text = dedent("""\
            name: fixture checks
            on: pull_request
            jobs:
              windows:
                runs-on: windows-latest
                steps:
                  - run: python3 lint/test_a.py && echo ok
            """)
        outputs, _ = self.run_outputs(with_checks({a: "old\n"}, text), {a: "new\n"})
        self.assertEqual(self.commands_of(outputs, "commands_windows"), {a: "python3"},
                         "a chain after the test path changed its command")

    # Item 4 control: a pipe inside quotes is part of an argument, not a chain. A naive split on | would break it.
    def test_a_quoted_pipe_before_the_test_path_is_not_a_chain(self):
        a = "lint/test_a.mjs"
        text = dedent("""\
            name: fixture checks
            on: pull_request
            jobs:
              windows:
                runs-on: windows-latest
                steps:
                  - run: node --test --test-name-pattern="a|b" lint/test_a.mjs
            """)
        outputs, _ = self.run_outputs(with_checks({a: "old\n"}, text), {a: "new\n"})
        self.assertEqual(self.commands_of(outputs, "commands_windows"), {a: "node --test"},
                         "a pipe inside quotes was read as a chain, which changed the command")

    # Item 5: a powershell step's backtick at a line's end continues the line, as a backslash does in bash.
    def test_a_powershell_backtick_continuation_resolves_the_command(self):
        a = "lint/test_x.py"
        text = dedent("""\
            name: fixture checks
            on: pull_request
            jobs:
              windows:
                runs-on: windows-latest
                steps:
                  - shell: powershell
                    run: |
                      python `
                        lint\\test_x.py
            """)
        repo, sha, out = self.fixture(with_checks({a: "old\n"}, text), {a: "new\n"})
        r, outputs = self.select(repo, sha, out)
        self.assertEqual(r.returncode, 0,
                         f"a powershell backtick at a line's end was not joined to the next line: {r.stderr}")
        windows, _ = self.os_lists(outputs)
        self.assertEqual(windows, [a], "a backtick-continued powershell run line did not list its test on Windows")
        self.assertEqual(self.commands_of(outputs, "commands_windows"), {a: "python"},
                         "a backtick-continued powershell run line did not resolve its command to python")

    # An interpreter named by its absolute path reads as that interpreter: the basename is the command word.
    def run_line_in_both_jobs(self, a, run):
        """A checks.yml whose windows and macos jobs each run `run`, with test `a` changed. -> outputs, exit 0 checked."""
        text = ("name: fixture checks\non: pull_request\njobs:\n"
                "  windows:\n    runs-on: windows-latest\n    steps:\n"
                f"      - run: {run}\n"
                "  macos:\n    runs-on: macos-latest\n    steps:\n"
                f"      - run: {run}\n")
        outputs, _ = self.run_outputs(with_checks({a: "old\n"}, text), {a: "new\n"})
        return outputs

    def test_a_bin_bash_run_line_reads_as_bash_on_the_windows_and_macos_jobs(self):
        a = "lint/test_x.sh"
        outputs = self.run_line_in_both_jobs(a, "/bin/bash lint/test_x.sh")
        windows, macos = self.os_lists(outputs)
        self.assertEqual(windows, [a], "files_windows does not list the test the Windows job runs by /bin/bash")
        self.assertEqual(macos, [a], "files_macos does not list the test the macOS job runs by /bin/bash")
        self.assertEqual(self.commands_of(outputs, "commands_windows"), {a: "bash"},
                         "commands_windows does not read /bin/bash as bash")
        self.assertEqual(self.commands_of(outputs, "commands_macos"), {a: "bash"},
                         "commands_macos does not read /bin/bash as bash")

    def test_a_usr_bin_python3_run_line_reads_as_python3_on_the_windows_and_macos_jobs(self):
        a = "lint/test_x.py"
        outputs = self.run_line_in_both_jobs(a, "/usr/bin/python3 lint/test_x.py")
        windows, macos = self.os_lists(outputs)
        self.assertEqual(windows, [a], "files_windows does not list the test the Windows job runs by /usr/bin/python3")
        self.assertEqual(macos, [a], "files_macos does not list the test the macOS job runs by /usr/bin/python3")
        self.assertEqual(self.commands_of(outputs, "commands_windows"), {a: "python3"},
                         "commands_windows does not read /usr/bin/python3 as python3")
        self.assertEqual(self.commands_of(outputs, "commands_macos"), {a: "python3"},
                         "commands_macos does not read /usr/bin/python3 as python3")

    def test_a_run_line_through_bin_verdict_is_read_as_the_command_it_wraps(self):
        # The legs run every file through bin/verdict themselves, so the wrapper is read past and the interpreter after it is the command.
        a = "lint/test_a.py"
        text = ("name: fixture checks\non: pull_request\njobs:\n  linux:\n    runs-on: ubuntu-latest\n"
                f"    steps:\n      - run: bin/verdict python3 {a}\n")
        outputs, _ = self.run_outputs(with_checks({a: "old\n"}, text), {a: "new\n"})
        entries = [e for e in json.loads(outputs["matrix"])["include"] if e.get("os") == "ubuntu-latest"]
        self.assertEqual([json.loads(e["commands"]) for e in entries], [{a: "python3"}],
                         "the Linux leg does not run the file a bin/verdict step runs, with the interpreter after the wrapper")

    def test_a_bin_verdict_line_with_no_interpreter_exits_1_naming_its_line(self):
        self.run_line_exits_1("bin/verdict lint/test_a.py")

    # Controls: a path that names no interpreter, or a basename that only starts with one, still exits 1 naming its line.
    def test_an_absolute_path_that_is_not_an_interpreter_exits_1_naming_its_line(self):
        self.run_line_exits_1("/tmp/evil lint/test_x.sh", a="lint/test_x.sh")

    def test_an_absolute_bashx_basename_exits_1_naming_its_line(self):
        self.run_line_exits_1("/bin/bashx lint/test_x.sh", a="lint/test_x.sh")

    def test_an_absolute_path_outside_the_interpreter_dirs_exits_1(self):
        self.run_line_exits_1("/tmp/bash lint/test_x.sh", a="lint/test_x.sh")

    # The real checks.yml at HEAD, the full-size state. Its shell-macos job runs the duo-fold harness by /bin/bash, so
    # touching that test must read the line, not fail on it.
    def test_the_real_checks_yml_at_head_reads_the_shell_macos_bin_bash_line(self):
        a = "lint/test_duo_fold.sh"
        with open(os.path.join(HERE, "..", ".github", "workflows", "checks.yml"), encoding="utf-8") as f:
            real_lines = [line.strip() for line in f.read().splitlines()]
        self.assertIn("run: /bin/bash lint/test_duo_fold.sh", real_lines,
                      "the real checks.yml runs no test by /bin/bash, so this case probes nothing")
        outputs, _ = self.run_outputs({a: "old\n"}, {a: "new\n"})
        windows, macos = self.os_lists(outputs)
        self.assertEqual(windows, [], "files_windows lists the duo-fold test, which no Windows job runs")
        self.assertEqual(macos, [a], "files_macos does not list the duo-fold test the shell-macos job runs")
        self.assertEqual(self.commands_of(outputs, "commands_macos"), {a: "bash"},
                         "commands_macos does not read the shell-macos job's /bin/bash line as bash")

    # A test that imports a changed hook module is selected with it. A test is named by its module (test_<module>.py), so a
    # change to ci_wake.py alone misses a test that imports ci_wake, such as hooks/test_stall_watch_stop.py. The import
    # below is the form that file uses: beside the module, with a comment after it.
    IMPORT_CI_WAKE = "import ci_wake  # noqa: E402  the one home of the no-workflows read, beside this file\n"

    def test_a_change_to_a_hook_module_names_the_test_that_imports_it(self):
        own, importer, module = "hooks/test_ci_wake.py", "hooks/test_stall_watch_stop.py", "hooks/ci_wake.py"
        base = with_ci({module: "old\n", own: "old\n", importer: self.IMPORT_CI_WAKE + "\n\ndef test_stop():\n    assert True\n"},
                       [own, importer])
        self.assert_reached_not_listed(base, {module: "new\n"}, own)
        self.assert_reached_not_listed(base, {module: "new\n"}, importer)

    def test_a_test_that_names_the_module_in_a_from_import_is_named(self):
        module, importer = "hooks/ci_wake.py", "hooks/test_wake_gh.py"
        base = with_ci({module: "old\n", importer: "from ci_wake import gh\n\n\ndef test_gh():\n    assert gh\n"}, [importer])
        self.assert_reached_not_listed(base, {module: "new\n"}, importer)

    def test_a_test_outside_hooks_that_imports_the_module_inside_a_function_is_named(self):
        """An indented import counts. lint/test_hook_platform_exit.py imports ci_wake inside its test functions."""
        module, importer = "hooks/ci_wake.py", "lint/test_wake_lazy.py"
        base = with_ci({module: "old\n", importer: "def test_lazy():\n    import ci_wake\n    assert ci_wake\n"}, [importer])
        self.assert_reached_not_listed(base, {module: "new\n"}, importer)

    def test_an_import_after_a_lone_quote_and_a_quoted_hash_is_named(self):
        """A lone quote in a comment, a `#` inside a string and a triple quote inside a string open nothing that hides the
        import after them."""
        module, importer = "hooks/ci_wake.py", "hooks/test_quotes.py"
        text = ("# don't stop at this quote\n"
                'MARK = "# not a comment"\n'
                "TRIPLE = '\"\"\"'\n"
                "import ci_wake\n\n\ndef test_quotes():\n    assert ci_wake\n")
        base = with_ci({module: "old\n", importer: text}, [importer])
        self.assert_reached_not_listed(base, {module: "new\n"}, importer)

    def test_an_import_named_only_in_a_comment_or_a_string_is_not_listed(self):
        """The control for the scanner: the module name appears in a docstring, a comment and a string, and no import."""
        module, importer = "hooks/ci_wake.py", "hooks/test_mentions.py"
        text = ('"""Covers ci_wake.\n\nimport ci_wake  is text here, not an import.\n"""\n'
                "# import ci_wake\n"
                'NOTE = """\nfrom ci_wake import gh\n"""\n\n\ndef test_mentions():\n    assert True\n')
        base = with_ci({module: "old\n", importer: text}, [importer])
        files, _ = self.listed(base, {module: "new\n"})
        self.assertNotIn(importer, files, f"{importer} names {module} only in a comment or a string, and is listed")

    def test_a_module_whose_name_starts_with_the_changed_name_is_not_an_importer(self):
        """The control for the name match: ci_wake_extra and ci_wake_v2 are other modules."""
        module, importer = "hooks/ci_wake.py", "hooks/test_wake_extra.py"
        text = "import ci_wake_extra\nfrom ci_wake_v2 import gh\n\n\ndef test_extra():\n    assert True\n"
        base = with_ci({module: "old\n", importer: text}, [importer])
        files, _ = self.listed(base, {module: "new\n"})
        self.assertNotIn(importer, files, f"{importer} imports other modules, not {module}, and is listed")

    def test_a_product_module_that_imports_the_changed_module_is_not_listed(self):
        """The control for the test-only list: hooks/guard_user.py imports ci_wake in a function, and it is no test."""
        module, product = "hooks/ci_wake.py", "hooks/guard_user.py"
        base = with_ci({module: "old\n", product: "def check():\n    import ci_wake\n    return ci_wake\n"})
        files, _ = self.listed(base, {module: "new\n"})
        self.assertNotIn(product, files, f"{product} imports {module} and is listed, though it is no test")
        self.assertEqual(files, [], f"a change to {module} with no importing test listed {files}")

    def test_a_hook_module_no_test_imports_lists_no_extra_test(self):
        """The control for a test beside lonely.py that imports another module: hooks/test_other.py is that test."""
        module, other = "hooks/lonely.py", "hooks/test_other.py"
        helper_test = "import helper\n\n\ndef test_other():\n    assert helper\n"
        base = with_ci({module: "old\n", other: helper_test, "hooks/helper.py": "old\n"}, [other])
        files, _ = self.listed(base, {module: "new\n"})
        self.assertEqual(files, [], f"a change to {module}, which no test imports, listed {files}")

    def test_every_test_that_imports_a_changed_hook_module_is_named_and_no_other(self):
        """The full state: three importers in two folders, one of them a from-import, and a bystander test with no import. Each importer
        is reached, not edited, so no leg lists it; the log names each importer and not the bystander."""
        module = "hooks/ci_wake.py"
        importers = ["hooks/test_stall_watch_stop.py", "hooks/test_wake_gh.py", "lint/test_wake_lazy.py"]
        bystander = "hooks/test_bystander.py"
        base = with_ci({
            module: "old\n",
            importers[0]: self.IMPORT_CI_WAKE + "\n\ndef test_stop():\n    assert True\n",
            importers[1]: "from ci_wake import gh\n\n\ndef test_gh():\n    assert gh\n",
            importers[2]: "def test_lazy():\n    import ci_wake\n    assert ci_wake\n",
            bystander: "def test_bystander():\n    assert True\n",
        }, importers + [bystander])
        windows, _, linux, stdout = self.placed(base, {module: "new\n"})
        for importer in importers:
            self.assertTrue(candidate_named(stdout, importer), f"{importer} imports {module} and the log does not name it: {stdout!r}")
        self.assertFalse(candidate_named(stdout, bystander), f"{bystander} imports no changed module and the log names it")
        self.assertEqual(windows + linux, [], f"the reached importers are listed on a leg, though no pull request edits them: {windows + linux}")

    def test_a_test_that_does_not_parse_is_named_for_a_hook_change(self):
        """unknown is not skip: a tracked test the selector cannot parse may import the hook, so it is listed."""
        module, broken = "hooks/ci_wake.py", "hooks/test_broken_syntax.py"
        text = "import ci_wake\n\n\ndef test_broken(:\n    assert ci_wake\n"
        with self.assertRaises(SyntaxError):  # the fixture must not parse, or this case probes no unparsed test
            compile(text, broken, "exec")
        base = with_ci({module: "old\n", broken: text}, [broken])
        self.assert_reached_not_listed(base, {module: "new\n"}, broken)

    def test_a_test_that_loads_the_module_by_a_path_literal_is_named(self):
        """spec_from_file_location names a hook by its file path, and the test loads that hook: it is listed."""
        module, loader = "hooks/ci_wake.py", "lint/test_load_by_path.py"
        text = ("import importlib.util\n\n"
                'SPEC = importlib.util.spec_from_file_location("wake_loaded", "../hooks/ci_wake.py")\n\n\n'
                "def test_loaded():\n    assert SPEC\n")
        base = with_ci({module: "old\n", loader: text}, [loader])
        self.assert_reached_not_listed(base, {module: "new\n"}, loader)

    def test_a_test_that_loads_the_module_through_a_joined_path_constant_is_named(self):
        """The spelling lint/test_now_central.py uses: a module constant joins the hook's path, and the loader passes it on."""
        module, loader = "hooks/ci_wake.py", "lint/test_load_by_join.py"
        text = ("import importlib.util\nimport os\n\n"
                "ROOT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')\n"
                'HOOK = os.path.join(ROOT_DIR, "hooks", "ci_wake.py")\n'
                'SPEC = importlib.util.spec_from_file_location("wake_loaded", HOOK)\n\n\n'
                "def test_loaded():\n    assert SPEC\n")
        base = with_ci({module: "old\n", loader: text}, [loader])
        self.assert_reached_not_listed(base, {module: "new\n"}, loader)

    def test_a_test_that_imports_the_module_by_name_with_import_module_is_named(self):
        """importlib.import_module names the module as a string, and the test imports it: it is listed."""
        module, importer = "hooks/ci_wake.py", "hooks/test_dynamic_wake.py"
        text = ("import importlib\n\n\n"
                "def test_dynamic():\n"
                '    wake = importlib.import_module("ci_wake")\n'
                "    assert wake\n")
        base = with_ci({module: "old\n", importer: text}, [importer])
        self.assert_reached_not_listed(base, {module: "new\n"}, importer)

    def test_a_hook_path_named_only_in_a_comment_or_a_docstring_is_not_listed(self):
        """The control for the loader forms: the hook's path sits in a docstring and in a comment, and no test loads it."""
        module, importer = "hooks/ci_wake.py", "lint/test_mentions_path.py"
        text = ('"""Covers the wake in ../hooks/ci_wake.py. Nothing here loads that file."""\n'
                "# the wake lives at ../hooks/ci_wake.py, see the docstring\n\n\n"
                "def test_mentions():\n    assert True\n")
        base = with_ci({module: "old\n", importer: text}, [importer])
        files, stdout = self.listed(base, {module: "new\n"})
        self.assertIn(f"touched {module}", stdout, f"the selector did not read the change to {module}, so this case probes nothing")
        self.assertNotIn(importer, files, f"{importer} names {module} only in a docstring and a comment, and is listed")

    # A test names the hook it loads by file path, through a loader call. Each case below is one loader form: an `or`
    # default and an if-else default for a module constant (the selector reads a constant only when it is a string or a
    # join), a path passed by keyword, a `/` join, and `__import__` by name. The control names another module through an `or`.
    def test_a_test_that_loads_the_module_through_an_or_default_is_named(self):
        """A module constant that is `X or os.path.join(HERE, "y.py")`, passed to the loader."""
        module, importer = "hooks/ci_wake.py", "hooks/test_wake_or.py"
        text = ("import importlib.util\nimport os\n\n"
                'HERE = os.path.dirname(os.path.abspath(__file__))\n'
                'MODULE = os.environ.get("CI_WAKE_MODULE") or os.path.join(HERE, "ci_wake.py")\n'
                'SPEC = importlib.util.spec_from_file_location("wake_or", MODULE)\n\n\n'
                "def test_or_default():\n    assert SPEC\n")
        base = with_ci({module: "old\n", importer: text}, [importer])
        self.assert_reached_not_listed(base, {module: "new\n"}, importer)

    def test_a_test_that_loads_the_module_through_an_if_else_is_named(self):
        """The if-else form of the same loader line: the path sits in the else arm, the default."""
        module, importer = "hooks/ci_wake.py", "hooks/test_wake_ifelse.py"
        text = ("import importlib.util\nimport os\n\n"
                'HERE = os.path.dirname(os.path.abspath(__file__))\n'
                'MODULE = (os.environ["CI_WAKE_MODULE"] if "CI_WAKE_MODULE" in os.environ\n'
                '          else os.path.join(HERE, "ci_wake.py"))\n'
                'SPEC = importlib.util.spec_from_file_location("wake_ifelse", MODULE)\n\n\n'
                "def test_if_else():\n    assert SPEC\n")
        base = with_ci({module: "old\n", importer: text}, [importer])
        self.assert_reached_not_listed(base, {module: "new\n"}, importer)

    def test_an_or_default_that_names_another_module_is_not_listed(self):
        """The control for the `or` form: its constant loads hooks/other.py, which is no changed module, so the test is not listed."""
        module, importer, other = "hooks/ci_wake.py", "hooks/test_wake_other_or.py", "hooks/other.py"
        text = ("import importlib.util\nimport os\n\n"
                'HERE = os.path.dirname(os.path.abspath(__file__))\n'
                'MODULE = os.environ.get("OTHER_MODULE") or os.path.join(HERE, "other.py")\n'
                'SPEC = importlib.util.spec_from_file_location("other_or", MODULE)\n\n\n'
                "def test_other_or():\n    assert SPEC\n")
        base = with_ci({module: "old\n", other: "old\n", importer: text}, [importer])
        files, stdout = self.listed(base, {module: "new\n"})
        self.assertIn(f"touched {module}", stdout, f"the selector did not read the change to {module}, so this case probes nothing")
        self.assertNotIn(importer, files, f"{importer} loads {other}, not {module}, through an `or` default, and is listed")

    def test_a_test_that_passes_the_path_to_the_loader_by_keyword_is_named(self):
        """spec_from_file_location takes the path as `location=`, and the selector reads that keyword."""
        module, importer = "hooks/ci_wake.py", "lint/test_wake_keyword.py"
        text = ("import importlib.util\n\n"
                'SPEC = importlib.util.spec_from_file_location("wake_kw", location="../hooks/ci_wake.py")\n\n\n'
                "def test_keyword():\n    assert SPEC\n")
        base = with_ci({module: "old\n", importer: text}, [importer])
        self.assert_reached_not_listed(base, {module: "new\n"}, importer)

    def test_a_test_that_joins_the_path_with_a_slash_is_named(self):
        """`Path(HERE) / "ci_wake.py"` ends in the hook's file name, and the selector reads a `/` join."""
        module, importer = "hooks/ci_wake.py", "hooks/test_wake_slash.py"
        text = ("import importlib.util\nimport os\nfrom pathlib import Path\n\n"
                'HERE = os.path.dirname(os.path.abspath(__file__))\n'
                'SPEC = importlib.util.spec_from_file_location("wake_slash", Path(HERE) / "ci_wake.py")\n\n\n'
                "def test_slash():\n    assert SPEC\n")
        base = with_ci({module: "old\n", importer: text}, [importer])
        self.assert_reached_not_listed(base, {module: "new\n"}, importer)

    def test_a_test_that_imports_the_module_with_dunder_import_is_named(self):
        """`__import__("ci_wake")` imports the module by name, as import_module does."""
        module, importer = "hooks/ci_wake.py", "hooks/test_wake_dunder.py"
        text = 'def test_dunder():\n    wake = __import__("ci_wake")\n    assert wake\n'
        base = with_ci({module: "old\n", importer: text}, [importer])
        self.assert_reached_not_listed(base, {module: "new\n"}, importer)

    def test_the_real_stall_watch_test_is_a_candidate_of_its_module(self):
        """The real tree: hooks/test_stall_watch_stop.py loads hooks/stall_watch.py through an `or` default, so a change to
        stall_watch.py selects it. Read through the selector's candidates(), over the repo's tracked files."""
        repo = os.path.abspath(os.path.join(HERE, ".."))
        module, importer = "hooks/stall_watch.py", "hooks/test_stall_watch_stop.py"
        for rel in (module, importer):
            self.assertTrue(os.path.isfile(os.path.join(repo, *rel.split("/"))), f"the real tree has no {rel}, so this case probes nothing")
        listing = subprocess.run(["git", "ls-files"], cwd=repo, capture_output=True, text=True)
        self.assertEqual(listing.returncode, 0, f"git ls-files failed in the real tree: {listing.stderr}")
        found = self.selector_module().candidates(module, set(listing.stdout.splitlines()), repo)
        self.assertIn(importer, found, f"candidates({module!r}) does not include {importer}, which loads it through an `or` default")


class GuardGlobSelection(SelectorBase):
    """A change to a guard module selects the suite that imports a module whose glob names it. lint/rule_audit.py globs
    hooks/guard*.py (guard_paths), and lint/test_rule_audit.py imports rule_audit. Each case writes a tiny tree and reads the
    selection through the CLI, as the lane's derivation does. The controls hold a glob of other files, a docstring that names
    the glob, a change to another hook, and a test that imports a changed module by name."""

    MODULE = "hooks/guard_core.py"
    GLOBBER = "lint/rule_audit.py"
    SUITE = "lint/test_rule_audit.py"
    GLOB_MODULE = ("import glob\nimport os\n\n\ndef guard_paths(root):\n"
                   '    return sorted(glob.glob(os.path.join(root, "hooks", "guard*.py")))\n')
    GLOB_SUITE = "import rule_audit\n\n\ndef test_guard_paths():\n    assert rule_audit.guard_paths('.') == []\n"

    def test_a_guard_module_change_names_the_suite_whose_import_globs_it(self):
        """The defect: no selector follows a suite's import to a module whose glob reads the changed guard file."""
        self.assertNotIn("guard_core", self.GLOB_SUITE, "the fixture: the suite names guard_core, so an import reaches it, not the glob")
        self.assertIn("guard*.py", self.selector_module().load_profile(self.GLOB_MODULE)[2],
                      "the fixture: the globbing module does not read guard*.py, so this case probes nothing")
        base = with_ci({self.MODULE: "old\n", self.GLOBBER: self.GLOB_MODULE, self.SUITE: self.GLOB_SUITE}, [self.SUITE])
        self.assert_reached_not_listed(base, {self.MODULE: "new\n"}, self.SUITE)

    def test_a_report_guard_change_still_names_the_suite_that_imports_it(self):
        """The control for the import route. The suite is a stand-in named like lint/test_clause.py, which imports report_guard."""
        module, suite = "lint/report_guard.py", "lint/test_clause.py"
        base = with_ci({module: "old\n", suite: "import report_guard  # noqa: E402\n\n\ndef test_clause():\n    assert report_guard\n"},
                       [suite])
        self.assert_reached_not_listed(base, {module: "new\n"}, suite)

    def test_a_glob_of_other_files_does_not_list_the_suite_for_a_guard_change(self):
        """The control for the pattern: the imported module globs hooks/zzz*.py, which no hooks/guard*.py name matches."""
        other, suite = "lint/other_glob.py", "lint/test_other_glob.py"
        other_text = self.GLOB_MODULE.replace("guard*.py", "zzz*.py")
        self.assertIn("zzz*.py", self.selector_module().load_profile(other_text)[2],
                      "the fixture: the other module does not read zzz*.py, so this case probes nothing")
        suite_text = "import other_glob  # noqa: E402\n\n\ndef test_other():\n    assert other_glob\n"
        base = with_ci({self.MODULE: "old\n", other: other_text, suite: suite_text}, [suite])
        files, stdout = self.listed(base, {self.MODULE: "new\n"})
        self.assertIn(f"touched {self.MODULE}", stdout, f"the selector did not read the change to {self.MODULE}, so this case probes nothing")
        self.assertNotIn(suite, files, f"{suite} imports a module that globs zzz*.py, and is listed for a change to {self.MODULE}")

    def test_a_guard_glob_named_only_in_a_docstring_does_not_list_the_suite(self):
        """The control for a text match: the suite names hooks/guard*.py in its docstring and reads no glob."""
        suite = "lint/test_glob_in_docstring.py"
        text = '"""Covers hooks/guard*.py, the glob that lint/rule_audit.py reads."""\n\n\ndef test_docstring():\n    assert True\n'
        self.assertNotIn("guard*.py", self.selector_module().load_profile(text)[2],
                         "the fixture: the glob is read, not only named in the docstring, so this case probes nothing")
        base = with_ci({self.MODULE: "old\n", self.GLOBBER: self.GLOB_MODULE, suite: text}, [suite])
        files, stdout = self.listed(base, {self.MODULE: "new\n"})
        self.assertIn(f"touched {self.MODULE}", stdout, f"the selector did not read the change to {self.MODULE}, so this case probes nothing")
        self.assertNotIn(suite, files, f"{suite} names hooks/guard*.py only in a docstring, and is listed for a change to {self.MODULE}")

    def test_a_change_to_another_hook_does_not_list_the_glob_suite(self):
        """The control for the subject: a change to hooks/ci_wake.py matches no hooks/guard*.py name."""
        module = "hooks/ci_wake.py"
        base = with_ci({module: "old\n", self.GLOBBER: self.GLOB_MODULE, self.SUITE: self.GLOB_SUITE}, [self.SUITE])
        files, stdout = self.listed(base, {module: "new\n"})
        self.assertIn(f"touched {module}", stdout, f"the selector did not read the change to {module}, so this case probes nothing")
        self.assertNotIn(self.SUITE, files, f"{self.SUITE} is listed for a change to {module}, which no hooks/guard*.py glob names")


class CiWorkflowSelection(SelectorBase):
    """A change to .github/workflows/checks.yml selects each suite that reads that file from its own reads. A suite reads it by a
    path expression (os.path.join), by a helper that takes the path as a parameter, by a name it imports from another suite, or
    by a module attribute. candidates() has no branch for a .yml path, so each read form fails on the selection. Each case
    writes a tiny tree whose head workflow names the suites' jobs. The control is a suite that never reads the file."""

    WORKFLOW = ".github/workflows/checks.yml"
    PRELUDE = 'import os\n\nREPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))\n'
    HELPER_SUITE = "lint/test_checks_step_scope.py"
    HELPER_TEXT = PRELUDE + ('WORKFLOW = ".github/workflows/checks.yml"\n\n\ndef read_repo(rel):\n'
                             '    with open(os.path.join(REPO, rel), encoding="utf-8") as f:\n        return f.read()\n\n\n'
                             'def test_steps():\n    assert "jobs:" in read_repo(WORKFLOW)\n')
    OPEN_SUITE = "lint/test_checks_reader.py"
    OPEN_TEXT = PRELUDE + ('\n\ndef test_steps():\n'
                           '    with open(os.path.join(REPO, ".github", "workflows", "checks.yml"), encoding="utf-8") as f:\n'
                           '        assert f.read()\n')
    DEFINER = "lint/test_defining_paths.py"
    DEFINER_TEXT = PRELUDE + ('CHECKS = os.path.join(REPO, ".github", "workflows", "checks.yml")\n\n\ndef test_checks_file():\n'
                              '    with open(CHECKS, encoding="utf-8") as f:\n        assert f.read()\n')
    IMPORT_SUITE = "lint/test_importing_paths.py"
    IMPORT_TEXT = ('from test_defining_paths import CHECKS  # noqa: E402\n\n\ndef test_steps():\n'
                   '    with open(CHECKS, encoding="utf-8") as f:\n        assert f.read()\n')
    ATTRIBUTE_SUITE = "lint/test_attribute_paths.py"
    ATTRIBUTE_TEXT = ('import test_defining_paths as paths  # noqa: E402\n\n\ndef test_steps():\n'
                      '    with open(paths.CHECKS, encoding="utf-8") as f:\n        assert f.read()\n')
    UNRELATED = "lint/test_unrelated.py"
    UNRELATED_TEXT = "def test_nothing():\n    assert True\n"

    def selection(self, suites):
        """The files a change to the workflow selects over a tree holding `suites` (path -> text), whose head workflow's windows
        job runs each of them. The change is a comment line, so the head differs from the base only by that line."""
        base = with_ci(dict(suites), list(suites))
        files, stdout = self.listed(base, {CI_PATH: ci_for(list(suites)) + "# changed\n"})
        self.assertIn(f"touched {CI_PATH}", stdout, f"the selector did not read the change to {CI_PATH}, so this case probes nothing")
        return files

    def assert_selection_reached(self, suites, suite):
        """A change to the workflow reaches `suite` over a tree holding `suites`: the log names it and no leg lists it. The change
        and the tree are those of `selection`."""
        base = with_ci(dict(suites), list(suites))
        self.assert_reached_not_listed(base, {CI_PATH: ci_for(list(suites)) + "# changed\n"}, suite)

    def test_a_checks_yml_change_names_the_suite_that_reads_it_through_a_helper(self):
        """The defect: the path reaches open() through a helper's parameter, which no selector follows. The suite is reached, not
        edited, so the log names it and no leg lists it."""
        self.assertIn("read_repo(WORKFLOW)", self.HELPER_TEXT, "the fixture: the suite reads the workflow through a helper")
        self.assert_selection_reached({self.HELPER_SUITE: self.HELPER_TEXT}, self.HELPER_SUITE)

    def test_a_checks_yml_change_names_the_suite_that_opens_it_by_a_path_join(self):
        """The common form: os.path.join of the workflow's path, in the suite's own text."""
        self.assert_selection_reached({self.OPEN_SUITE: self.OPEN_TEXT}, self.OPEN_SUITE)

    def test_a_checks_yml_change_names_the_suite_that_imports_the_path_from_a_test(self):
        """The defect: the name is bound by an import, not an assignment, so no selector follows it to the file."""
        self.assertIn("checks.yml", self.selector_module().load_profile(self.DEFINER_TEXT)[2],
                      "the fixture: the defining suite does not read checks.yml, so this case probes nothing")
        self.assert_selection_reached({self.DEFINER: self.DEFINER_TEXT, self.IMPORT_SUITE: self.IMPORT_TEXT}, self.IMPORT_SUITE)

    def test_a_checks_yml_change_names_the_suite_that_reads_the_path_through_a_module_attribute(self):
        """The defect: the path is an attribute of an imported module, which no selector follows."""
        self.assertIn("checks.yml", self.selector_module().load_profile(self.DEFINER_TEXT)[2],
                      "the fixture: the defining suite does not read checks.yml, so this case probes nothing")
        self.assert_selection_reached({self.DEFINER: self.DEFINER_TEXT, self.ATTRIBUTE_SUITE: self.ATTRIBUTE_TEXT}, self.ATTRIBUTE_SUITE)

    def test_a_checks_yml_change_does_not_list_a_suite_that_never_reads_it(self):
        """The control: a suite with no read of the workflow is not listed."""
        files = self.selection({self.UNRELATED: self.UNRELATED_TEXT})
        self.assertNotIn(self.UNRELATED, files, f"{self.UNRELATED} never reads {self.WORKFLOW}, and is listed for a change to it")


class AddedFileSelection(SelectorBase):
    """A diff that ADDS a file selects each suite that reads .github/scripts/ci-scope.sh, the scope lists that name every file:
    a new file changes what those suites see. lint/test_ci_scope.py reads the script by path, and lint/test_guard_inputs.py
    runs it through test_ci_scope.run, a call into the module it imports. The stand-ins hold those reads. The control: an edit
    to a file already there adds no file, and lists neither suite. Each case writes a tiny tree and reads the selection through
    the CLI, as the lane's derivation does."""

    CI_SCOPE = "lint/test_ci_scope.py"
    GUARD_INPUTS = "lint/test_guard_inputs.py"
    OLD = "lint/existing.py"
    NEW = "lint/search_claims.py"
    CI_SCOPE_TEXT = ("import os\nimport subprocess\n\nHERE = os.path.dirname(os.path.abspath(__file__))\n"
                     'SCRIPT = os.path.join(HERE, "..", ".github", "scripts", "ci-scope.sh")\n\n\n'
                     'def run(paths):\n    return subprocess.run(["bash", os.path.abspath(SCRIPT), *paths], capture_output=True, text=True)\n\n\n'
                     "def test_scope_lists():\n    assert run([]) is not None\n")
    GUARD_INPUTS_TEXT = ("import test_ci_scope  # noqa: E402\n\n\ndef test_guard_inputs():\n"
                         "    assert test_ci_scope.run([]) is not None\n")

    def base(self):
        """The base tree: the two stand-in suites, both named in the windows job, and a file the diff does not touch."""
        return with_ci({self.CI_SCOPE: self.CI_SCOPE_TEXT, self.GUARD_INPUTS: self.GUARD_INPUTS_TEXT, self.OLD: "V = 1\n"},
                       [self.CI_SCOPE, self.GUARD_INPUTS])

    def test_a_file_the_diff_adds_names_the_suites_that_read_the_scope_script(self):
        """The defect: no selector names a suite for a file the diff adds, though the scope lists those suites read name every file.
        Both suites are reached, not edited, so the log names each and no leg lists either."""
        base = self.base()
        self.assertNotIn(self.NEW, base, "the fixture: the added file is already in the base, so the diff adds nothing")
        self.assert_reached_not_listed(base, {self.NEW: "V = 1\n"}, self.CI_SCOPE)
        self.assert_reached_not_listed(base, {self.NEW: "V = 1\n"}, self.GUARD_INPUTS)

    def test_an_edit_or_an_added_docs_md_selects_neither_suite(self):
        """An edit adds no file, and an added .md under docs/ picks no scope reader (queue_pick in hooks/mutate_guard.py)."""
        for arm, path, text in (("edit", self.OLD, "V = 2\n"), ("added docs md", "docs/notes/thing.md", "- thing: text\n")):
            with self.subTest(arm=arm):
                _, stdout = self.listed(self.base(), {path: text})
                self.assertIn(f"touched {path}", stdout, f"the selector did not read the change to {path}, so this case probes nothing")
                for suite in (self.CI_SCOPE, self.GUARD_INPUTS):
                    self.assertFalse(candidate_named(stdout, suite), f"the {arm} of {path} selects {suite}: {stdout}")


# Heavy suites: the touched job fails a heavy Python suite that calls a POSIX-only API outside a guard. A heavy suite is
# skipped on a lane push, so a POSIX-only call in it reaches Windows CI unseen. The fixture templates are copied
# from archive/posix-tests-skip-windows lint/test_check_posix_tests.py. That archive's repo-wide lint is dropped: the
# step lives in the selector, which reads the file it already selects.
POSIX_PATH = "merge/test_merge.py"  # HEAVY, and the suite the incident hit
HEAD = "import os\nimport signal\nimport sys\nimport unittest\n\n\n"
CLASS = "class WorkFolderOnSignal(unittest.TestCase):\n"
DEF = "    def test_sighup_removes_the_work_folder(self):\n"
CALL = "self.assert_signal_removes_work_folder(signal.SIGHUP)"
BODY = "        " + CALL + "\n"  # a call in a method body
GUARD_NT = '@unittest.skipIf(os.name == "nt", "POSIX signals")\n'


def named_line(path, line):
    """A pattern that matches `path` followed by `line` in one message, as `path:line` or `path line N`, and not a longer number."""
    return re.compile(rf"{re.escape(path)}\D{{0,12}}{line}(?!\d)")


def line_of(src, needle):
    """The 1-based line of the one line of `src` that holds `needle`. Two such lines are a fixture bug."""
    hits = [n for n, text in enumerate(src.split("\n"), 1) if needle in text]
    if len(hits) != 1:
        raise AssertionError(f"fixture bug: {needle!r} is on {len(hits)} lines")
    return hits[0]


class PosixOnlyInHeavySuites(SelectorBase):
    """The touched job fails a heavy suite that calls a POSIX-only API outside a guard that reads os.name or sys.platform.
    A red case expects exit 1, no output, and stderr that names the file, the call's line and the name. A green control
    expects exit 0 and the suite's HEAVY skip, so the suite reached the scan and passed it. Only a call the change adds
    fails the job: a call already on the base is an existing offence, and it passes the job (the diff-only rule)."""

    def fails_at(self, path, src, needle, name, not_named=None, base=None):
        """Scope first: `path` is HEAVY. Then the touched job exits 1 and writes no output, and stderr names `path` at the line of
        `needle` and names `name`. With `not_named`, stderr does not name the line of that other needle. `base` is the file
        before the change (a comment when None), so a case can put a call on the base."""
        self.assertTrue(covers(self.constant("HEAVY"), path), f"the selector's HEAVY constant does not name {path}, so this case probes nothing")
        repo, sha, out = self.fixture({path: "# base\n" if base is None else base}, {path: src})
        r, outputs = self.select(repo, sha, out)
        self.assertEqual(r.returncode, 1, f"the touched job exited {r.returncode}, not 1, on {name} with no guard in {path}:\n{r.stdout}{r.stderr}")
        self.assertEqual(outputs, {}, f"the touched job wrote output on its exit 1: {outputs}")
        line = line_of(src, needle)
        self.assertRegex(r.stderr, named_line(path, line), f"stderr does not name {path} line {line}: {r.stderr!r}")
        self.assertIn(name, r.stderr, f"stderr does not name {name}: {r.stderr!r}")
        if not_named:
            other = line_of(src, not_named)
            self.assertNotRegex(r.stderr, named_line(path, other), f"stderr names line {other}, which is not an offence: {r.stderr!r}")

    def passes(self, path, src, base=None):
        """Scope first: the touched suite is read and reaches its HEAVY skip. Then the touched job exits 0. `base` as in fails_at."""
        repo, sha, out = self.fixture({path: "# base\n" if base is None else base}, {path: src})
        r, outputs = self.select(repo, sha, out)
        self.assertIn(f"touched {path}", r.stdout, f"the selector did not read the touched suite {path}, so this case probes nothing")
        self.assertTrue(skipped_on(r.stdout, path, HEAVY_KEY), f"{path} did not reach its HEAVY skip, so this case probes nothing")
        self.assertEqual(r.returncode, 0, f"the touched job exited {r.returncode}, not 0, on {path}, which holds no unguarded POSIX-only call the change adds:\n{r.stdout}{r.stderr}")

    def test_an_unguarded_sighup_in_a_touched_heavy_suite_fails_the_job(self):
        self.fails_at(POSIX_PATH, HEAD + CLASS + DEF + BODY, CALL, "signal.SIGHUP")

    def test_each_other_posix_only_name_unguarded_fails_the_job(self):
        calls = (("os.killpg", "os.killpg(0, signal.SIGTERM)"), ("os.getpgid", "os.getpgid(0)"),
                 ("os.setsid", "os.setsid()"), ("signal.SIGKILL", "os.kill(0, signal.SIGKILL)"),
                 ("signal.SIGQUIT", "os.kill(0, signal.SIGQUIT)"), ("signal.SIGUSR1", "os.kill(0, signal.SIGUSR1)"),
                 ("signal.SIGUSR2", "os.kill(0, signal.SIGUSR2)"))
        for name, call in calls:
            with self.subTest(name=name):
                self.fails_at(POSIX_PATH, HEAD + CLASS + DEF + "        " + call + "\n", call, name)

    def test_a_skipif_that_reads_no_os_name_does_not_excuse_the_call(self):
        src = HEAD + '@unittest.skipIf(os.environ.get("CI"), "a skip")\n' + CLASS + DEF + BODY
        self.fails_at(POSIX_PATH, src, CALL, "signal.SIGHUP")

    def test_an_if_that_reads_no_os_name_does_not_excuse_the_call(self):
        src = HEAD + CLASS + DEF + '        if os.environ.get("CI"):\n            ' + CALL + "\n"
        self.fails_at(POSIX_PATH, src, CALL, "signal.SIGHUP")

    def test_a_guard_on_one_class_does_not_cover_a_call_in_another_class(self):
        src = (HEAD + GUARD_NT + CLASS + DEF + BODY
               + "\n\nclass Unguarded(unittest.TestCase):\n"
               + "    def test_quit(self):\n"
               + "        self.assert_signal_removes_work_folder(signal.SIGQUIT)\n")
        self.fails_at(POSIX_PATH, src, "signal.SIGQUIT)", "signal.SIGQUIT", not_named=CALL)

    def test_a_call_after_an_os_name_if_block_fails(self):
        src = HEAD + CLASS + DEF + '        if os.name != "nt":\n            pass\n' + BODY
        self.fails_at(POSIX_PATH, src, CALL, "signal.SIGHUP")

    def test_a_call_after_a_multi_line_string_fails_on_its_own_line(self):
        src = (HEAD + CLASS + DEF + '        text = """\nos.killpg(os.getpgid(0), signal.SIGTERM)\nsignal.SIGHUP\n"""\n'
               + '        self.assertIn("killpg", text)\n' + BODY)
        self.fails_at(POSIX_PATH, src, CALL, "signal.SIGHUP", not_named="os.killpg(os.getpgid(0)")

    def test_a_lone_quote_in_text_does_not_hide_the_call(self):
        src = HEAD + CLASS + DEF + '        """Don\'t run this on Windows."""\n' + "        # it's the POSIX stop path\n" + BODY
        self.fails_at(POSIX_PATH, src, CALL, "signal.SIGHUP")

    def test_an_unguarded_call_at_the_end_of_a_full_size_suite_fails(self):
        filler = "".join(f"VALUE_{n} = {n}\n" for n in range(27000))  # merge/test_merge.py is 27806 lines
        self.fails_at(POSIX_PATH, HEAD + filler + CLASS + DEF + BODY, CALL, "signal.SIGHUP")

    def test_a_skipif_os_name_nt_class_passes(self):
        self.passes(POSIX_PATH, HEAD + GUARD_NT + CLASS + DEF + BODY)

    def test_a_skipunless_sys_platform_def_passes(self):
        src = HEAD + CLASS + '    @unittest.skipUnless(sys.platform != "win32", "POSIX signals")\n' + DEF + BODY
        self.passes(POSIX_PATH, src)

    def test_an_if_os_name_not_nt_block_passes(self):
        self.passes(POSIX_PATH, HEAD + CLASS + DEF + '        if os.name != "nt":\n            ' + CALL + "\n")

    def test_an_if_sys_platform_block_passes(self):
        self.passes(POSIX_PATH, HEAD + CLASS + DEF + '        if sys.platform != "win32":\n            ' + CALL + "\n")

    def test_a_call_only_in_a_string_or_comment_passes(self):
        src = (HEAD + CLASS + "    def test_names(self):\n"
               + '        note = "os.killpg(os.getpgid(0), signal.SIGTERM)"  # signal.SIGHUP is text here\n'
               + '        self.assertIn("killpg", note)\n')
        self.passes(POSIX_PATH, src)

    def test_a_call_in_a_multi_line_string_passes(self):
        src = (HEAD + CLASS + "    def test_doc(self):\n"
               + '        text = """\nos.killpg(os.getpgid(0), signal.SIGTERM)\nsignal.SIGHUP\n"""\n'
               + '        self.assertIn("killpg", text)\n')
        self.passes(POSIX_PATH, src)

    def test_a_touched_non_heavy_suite_is_not_scanned_by_this_step(self):
        path = "lint/test_posix_light.py"  # not HEAVY: this step reads the heavy suites only
        self.assertFalse(covers(self.constant("HEAVY"), path), f"{path} is HEAVY, so this case probes nothing")
        repo, sha, out = self.fixture(with_ci({path: "# base\n"}, [path]), {path: HEAD + CLASS + DEF + BODY})
        r, outputs = self.select(repo, sha, out)
        self.assertIn(f"touched {path}", r.stdout, f"the selector did not read the touched suite {path}, so this case probes nothing")
        windows, _ = self.os_lists(outputs)
        self.assertIn(path, windows, f"{path} is not in files_windows, so the Windows job would not run it")
        self.assertEqual(r.returncode, 0, f"the touched job exited {r.returncode} on a non-heavy suite with an unguarded call:\n{r.stdout}{r.stderr}")

    def test_an_empty_heavy_suite_passes(self):
        self.passes(POSIX_PATH, "")

    def test_a_skipif_os_name_posix_class_does_not_excuse_the_call(self):
        src = HEAD + '@unittest.skipIf(os.name == "posix", "POSIX signals")\n' + CLASS + DEF + BODY
        self.fails_at(POSIX_PATH, src, CALL, "signal.SIGHUP")

    def test_a_skipunless_os_name_nt_class_does_not_excuse_the_call(self):
        src = HEAD + '@unittest.skipUnless(os.name == "nt", "POSIX signals")\n' + CLASS + DEF + BODY
        self.fails_at(POSIX_PATH, src, CALL, "signal.SIGHUP")

    def test_a_skipif_sys_platform_not_win32_class_does_not_excuse_the_call(self):
        src = HEAD + '@unittest.skipIf(sys.platform != "win32", "POSIX signals")\n' + CLASS + DEF + BODY
        self.fails_at(POSIX_PATH, src, CALL, "signal.SIGHUP")

    # A skip decorator covers the body only. A class body and a def's default arguments run when the module loads, on Windows too.
    def test_a_posix_name_in_a_class_body_attribute_under_a_skipif_class_fails(self):
        src = HEAD + GUARD_NT + CLASS + "    SIGNALS = (signal.SIGHUP, signal.SIGQUIT)\n" + DEF + BODY
        self.fails_at(POSIX_PATH, src, "SIGNALS = (signal.SIGHUP, signal.SIGQUIT)", "signal.SIGHUP", not_named=CALL)

    def test_a_posix_name_in_a_method_default_under_a_skipif_class_fails(self):
        src = HEAD + GUARD_NT + CLASS + "    def helper(self, sig=signal.SIGHUP):\n        return sig\n" + DEF + BODY
        self.fails_at(POSIX_PATH, src, "def helper(self, sig=signal.SIGHUP):", "signal.SIGHUP", not_named=CALL)

    def test_a_posix_name_in_a_default_of_a_skipif_module_def_fails(self):
        src = HEAD + '@unittest.skipIf(os.name == "nt", "POSIX signals")\ndef stop_group(sig=signal.SIGHUP):\n    os.killpg(0, sig)\n'
        self.fails_at(POSIX_PATH, src, "def stop_group(sig=signal.SIGHUP):", "signal.SIGHUP", not_named="os.killpg(0, sig)")

    def test_a_class_body_attribute_under_an_os_name_if_passes(self):
        src = HEAD + GUARD_NT + CLASS + '    if os.name != "nt":\n        SIGNALS = (signal.SIGHUP, signal.SIGQUIT)\n' + DEF + BODY
        self.passes(POSIX_PATH, src)

    def test_a_posix_call_in_a_function_body_under_a_skipif_def_passes(self):
        self.passes(POSIX_PATH, HEAD + '@unittest.skipIf(os.name == "nt", "POSIX signals")\ndef stop_group():\n    os.killpg(0, signal.SIGTERM)\n')

    def test_an_if_os_name_nt_body_does_not_guard_the_call(self):
        src = HEAD + CLASS + DEF + '        if os.name == "nt":\n            ' + CALL + "\n"
        self.fails_at(POSIX_PATH, src, CALL, "signal.SIGHUP")

    def test_the_else_arm_of_an_if_os_name_posix_does_not_guard_the_call(self):
        src = HEAD + CLASS + DEF + '        if os.name == "posix":\n            pass\n        else:\n            ' + CALL + "\n"
        self.fails_at(POSIX_PATH, src, CALL, "signal.SIGHUP")

    def test_the_body_of_an_if_os_name_posix_guards_the_call(self):
        self.passes(POSIX_PATH, HEAD + CLASS + DEF + '        if os.name == "posix":\n            ' + CALL + "\n")

    def test_an_existing_unguarded_sighup_on_the_base_does_not_fail_an_unrelated_change(self):
        base = HEAD + CLASS + DEF + BODY
        src = HEAD + "UNRELATED = 1\n\n\n" + CLASS + DEF + BODY  # the added lines shift the call's line number
        self.passes(POSIX_PATH, src, base=base)

    def test_a_new_unguarded_sighup_fails_when_the_base_already_had_one(self):
        base = HEAD + CLASS + DEF + BODY
        src = base + "\n    def test_sighup_again(self):\n        os.kill(0, signal.SIGHUP)\n"
        self.fails_at(POSIX_PATH, src, "os.kill(0, signal.SIGHUP)", "signal.SIGHUP", base=base)

    def test_a_new_sighup_in_a_skipif_nt_class_passes_when_the_base_had_one(self):
        base = HEAD + GUARD_NT + CLASS + DEF + BODY
        src = base + "\n    def test_sighup_again(self):\n        os.kill(0, signal.SIGHUP)\n"
        self.passes(POSIX_PATH, src, base=base)

    def test_a_from_signal_import_of_sighup_used_unguarded_fails_on_the_import(self):
        # On Windows the import itself raises ImportError when the suite loads, so the import line is the one pinned.
        src = "import os\nimport unittest\nfrom signal import SIGHUP\n\n\n" + CLASS + DEF + "        self.assert_signal_removes_work_folder(SIGHUP)\n"
        self.fails_at(POSIX_PATH, src, "from signal import SIGHUP", "SIGHUP")

    def test_a_skiptest_on_nt_before_the_call_passes(self):
        src = (HEAD + CLASS + "    def test_stop_group(self):\n"
               + '        if os.name == "nt":\n            self.skipTest("posix only")\n'
               + "        os.killpg(0, signal.SIGTERM)\n")
        self.passes(POSIX_PATH, src)

    def test_a_skiptest_on_posix_before_the_call_fails(self):
        src = (HEAD + CLASS + "    def test_stop_group(self):\n"
               + '        if os.name == "posix":\n            self.skipTest("nt only")\n'
               + "        os.killpg(0, signal.SIGTERM)\n")
        self.fails_at(POSIX_PATH, src, "os.killpg(0, signal.SIGTERM)", "os.killpg")

    def test_an_early_return_on_nt_before_the_call_in_a_function_passes(self):
        src = HEAD + "def stop_group():\n" + '    if os.name == "nt":\n        return\n' + "    os.killpg(0, signal.SIGTERM)\n"
        self.passes(POSIX_PATH, src)

    def test_an_early_return_on_posix_before_the_call_in_a_function_fails(self):
        src = HEAD + "def stop_group():\n" + '    if os.name == "posix":\n        return\n' + "    os.killpg(0, signal.SIGTERM)\n"
        self.fails_at(POSIX_PATH, src, "os.killpg(0, signal.SIGTERM)", "os.killpg")

    def test_a_flag_from_os_name_not_nt_tested_in_the_same_function_passes(self):
        src = (HEAD + CLASS + "    def test_stop_group(self):\n" + '        posix = os.name != "nt"\n'
               + "        if posix:\n            os.killpg(0, signal.SIGTERM)\n")
        self.passes(POSIX_PATH, src)

    def test_a_flag_from_os_name_eq_nt_tested_in_the_same_function_fails(self):
        src = (HEAD + CLASS + "    def test_stop_group(self):\n" + '        posix = os.name == "nt"\n'
               + "        if posix:\n            os.killpg(0, signal.SIGTERM)\n")
        self.fails_at(POSIX_PATH, src, "os.killpg(0, signal.SIGTERM)", "os.killpg")

    def test_a_module_flag_from_os_name_not_nt_tested_in_a_method_passes(self):
        src = (HEAD + 'posix = os.name != "nt"\n\n\n' + CLASS + "    def test_stop_group(self):\n"
               + "        if posix:\n            os.killpg(0, signal.SIGTERM)\n")
        self.passes(POSIX_PATH, src)

    def test_a_module_raise_on_nt_before_a_module_level_call_passes(self):
        src = HEAD + 'if os.name == "nt":\n    raise unittest.SkipTest("posix only")\n\n\n' + "GROUP = os.getpgid(0)\n"
        self.passes(POSIX_PATH, src)

    def test_a_module_raise_on_posix_before_a_module_level_call_fails(self):
        src = HEAD + 'if os.name == "posix":\n    raise unittest.SkipTest("nt only")\n\n\n' + "GROUP = os.getpgid(0)\n"
        self.fails_at(POSIX_PATH, src, "GROUP = os.getpgid(0)", "os.getpgid")

    def test_a_module_raise_on_nt_before_a_class_level_call_passes(self):
        src = (HEAD + 'if os.name == "nt":\n    raise unittest.SkipTest("posix only")\n\n\n'
               + "class WorkGroup(unittest.TestCase):\n    GROUP = os.getpgid(0)\n")
        self.passes(POSIX_PATH, src)

    def test_a_not_os_name_eq_nt_guard_passes(self):
        src = (HEAD + CLASS + "    def test_stop_group(self):\n" + '        if not os.name == "nt":\n'
               + "            os.killpg(0, signal.SIGTERM)\n")
        self.passes(POSIX_PATH, src)

    def test_an_and_of_os_name_and_sys_platform_guard_passes(self):
        src = (HEAD + CLASS + "    def test_stop_group(self):\n" + '        if os.name != "nt" and sys.platform != "win32":\n'
               + "            os.killpg(0, signal.SIGTERM)\n")
        self.passes(POSIX_PATH, src)

    def test_a_sys_platform_startswith_guard_passes(self):
        src = (HEAD + CLASS + "    def test_stop_group(self):\n" + '        if sys.platform.startswith("linux"):\n'
               + "            os.killpg(0, signal.SIGTERM)\n")
        self.passes(POSIX_PATH, src)

    def test_an_elif_os_name_guard_passes(self):
        src = (HEAD + CLASS + "    def test_stop_group(self):\n" + '        if os.name == "nt":\n            pass\n'
               + '        elif os.name != "nt":\n            os.killpg(0, signal.SIGTERM)\n')
        self.passes(POSIX_PATH, src)

    def test_the_else_arm_of_an_os_name_eq_nt_guard_passes(self):
        src = (HEAD + CLASS + "    def test_stop_group(self):\n" + '        if os.name == "nt":\n            pass\n'
               + "        else:\n            os.killpg(0, signal.SIGTERM)\n")
        self.passes(POSIX_PATH, src)

    def test_a_hash_in_a_string_before_a_guarded_call_passes(self):
        src = (HEAD + CLASS + "    def test_stop_group(self):\n" + '        note = "# runs on POSIX only"\n'
               + '        if os.name != "nt":\n            os.killpg(0, signal.SIGTERM)\n')
        self.passes(POSIX_PATH, src)

    def test_a_hash_in_a_string_before_an_unguarded_call_fails(self):
        src = (HEAD + CLASS + "    def test_stop_group(self):\n" + '        note = "# runs on POSIX only"\n'
               + "        os.killpg(0, signal.SIGTERM)\n")
        self.fails_at(POSIX_PATH, src, "os.killpg(0, signal.SIGTERM)", "os.killpg")


# The Linux leg's class units of merge/test_merge.py. A HEAVY suite is never listed whole on Linux: the leg lists one unit,
# `merge/test_merge.py::<Class>`, for each reached class. A class is reached when the diff changes a line inside it, when it
# inherits from a reached class (directly or through a chain), or when it names a changed module-level helper or constant.
# A helper's reach runs to the classes that name it and to their subclasses. The Windows and macOS legs keep the HEAVY skip.
MERGE = "merge/test_merge.py"
UNIT = MERGE + "::"
MERGE_CLASS_BASE = "\n".join([
    "import unittest",
    "",
    "",
    "FAKE_RECORDS = '''class Fake(object):",
    "def put_lf(path, text):",
    "'''",
    "",
    "",
    "def put_lf(path, text):",
    "    return text",
    "",
    "",
    "class RecordsEnv(unittest.TestCase):",
    "    def test_env(self):",
    "        put_lf('a', FAKE_RECORDS)",
    "",
    "    def tearDown(self):",
    "        self.assertTrue(True)",
    "",
    "",
    "class RecordsRebuild(RecordsEnv):",
    "    def test_rebuild(self):",
    "        self.assertTrue(True)",
    "",
    "",
    "class RecordsGrand(RecordsRebuild):",
    "    def test_grand(self):",
    "        self.assertTrue(True)",
    "",
    "",
    "class Unrelated(unittest.TestCase):",
    '    """Names put_lf in this docstring only, which is no use of it."""',
    "",
    "    def test_unrelated(self):",
    "        self.assertTrue(True)",
    "",
    "",
    "class Quoted(unittest.TestCase):",
    "    def test_quoted(self):",
    "        text = '#'; put_lf('c', text)  # don't stop the scan here",
    "",
])
# The fixture runs the file on all three OS jobs, so a leg that lists it shows here.
MERGE_CHECKS = ("name: fixture checks\non: pull_request\njobs:\n"
                "  windows:\n    runs-on: windows-latest\n    steps:\n      - run: python3 merge/test_merge.py\n"
                "  linux:\n    runs-on: ubuntu-latest\n    steps:\n      - run: python3 merge/test_merge.py\n"
                "  macos:\n    runs-on: macos-latest\n    steps:\n      - run: python3 merge/test_merge.py\n")
REPO_ROOT = os.path.abspath(os.path.join(HERE, ".."))
# A real-history diff of merge/test_merge.py between two commits that are both ancestors of main.
PR_4285_BASE = "e2be7471d1"
PR_4285_HEAD = "b800dc15d"


def edit_line(text, marker, suffix=" # edited"):
    """`text` with the one line that holds `marker` changed: `suffix` is added at its end."""
    lines = text.split("\n")
    hits = [i for i, line in enumerate(lines) if marker in line]
    if len(hits) != 1:
        raise ValueError(f"marker {marker!r} is on {len(hits)} lines of the fixture, not one")
    lines[hits[0]] += suffix
    return "\n".join(lines)


def delete_blank_after(text, marker):
    """`text` with the one blank line that follows the line holding `marker` removed: a hunk that only deletes lines."""
    lines = text.split("\n")
    hits = [i for i, line in enumerate(lines) if marker in line]
    if len(hits) != 1 or lines[hits[0] + 1] != "":
        raise ValueError(f"marker {marker!r} is not on one line followed by a blank line")
    del lines[hits[0] + 1]
    return "\n".join(lines)


def delete_def_and_body(text, def_line, count=2):
    """`text` with the one line `def_line` and the `count` - 1 lines after it removed: a method at the end of a class, its blank
    lines kept (the default), or a whole class when `count` is the class's line count."""
    lines = text.split("\n")
    hits = [i for i, line in enumerate(lines) if line == def_line]
    if len(hits) != 1:
        raise ValueError(f"line {def_line!r} is on {len(hits)} lines of the fixture, not one")
    del lines[hits[0]:hits[0] + count]
    return "\n".join(lines)


class MergeClassUnits(SelectorBase):
    """The Linux leg's class units for a change to merge/test_merge.py. Each case edits one line of MERGE_CLASS_BASE."""

    def linux_units(self, outputs):
        """The files the ubuntu-latest matrix entries list, across the shards, sorted."""
        self.assertIn("matrix", outputs, f"no matrix= line in GITHUB_OUTPUT: {outputs}")
        return sorted(f for e in self.include_entries(outputs["matrix"]) if e["os"] == "ubuntu-latest" for f in e["files"])

    def run_edit(self, marker):
        """Run the selector on MERGE_CLASS_BASE with the line that holds `marker` edited. -> (outputs, stdout)."""
        base = with_checks({MERGE: MERGE_CLASS_BASE}, MERGE_CHECKS)
        return self.run_outputs(base, {MERGE: edit_line(MERGE_CLASS_BASE, marker)})

    def assert_linux_units(self, marker, classes):
        """A change at `marker` lists exactly the units of `classes` on Linux, and no other unit or whole file."""
        outputs, _ = self.run_edit(marker)
        want = sorted(UNIT + name for name in classes)
        self.assertEqual(self.linux_units(outputs), want,
                         f"a change at {marker!r} lists the wrong Linux units: {outputs.get('matrix')}")

    def test_a_change_inside_a_class_lists_that_class_and_its_subclass_on_linux(self):
        self.assert_linux_units("def test_rebuild", ["RecordsRebuild", "RecordsGrand"])

    def test_a_change_inside_a_leaf_class_lists_only_that_class_on_linux(self):
        self.assert_linux_units("def test_unrelated", ["Unrelated"])

    def test_a_change_to_a_base_class_lists_the_base_its_subclass_and_the_grandchild_on_linux(self):
        self.assert_linux_units("def test_env", ["RecordsEnv", "RecordsRebuild", "RecordsGrand"])

    def test_a_change_to_a_helper_lists_each_class_that_names_it_and_their_subclasses_on_linux(self):
        # Unrelated names put_lf only in a docstring, and Fake is text inside FAKE_RECORDS: neither is listed.
        # Quoted names put_lf after a '#' inside a string, and its comment holds a lone quote: it is listed.
        self.assert_linux_units("return text", ["RecordsEnv", "RecordsRebuild", "RecordsGrand", "Quoted"])

    def test_a_change_to_a_constant_lists_the_classes_that_name_it_and_no_class_in_its_text(self):
        # The class line inside FAKE_RECORDS is text, not a class: no unit merge/test_merge.py::Fake.
        self.assert_linux_units("FAKE_RECORDS = '''", ["RecordsEnv", "RecordsRebuild", "RecordsGrand"])

    def test_a_change_outside_any_class_and_helper_lists_no_class_unit(self):  # control: green on the old code
        self.assert_linux_units("import unittest", [])

    def test_an_empty_diff_lists_no_class_unit(self):  # control: green on the old code
        outputs, _ = self.run_outputs(with_checks({MERGE: MERGE_CLASS_BASE}, MERGE_CHECKS))
        self.assertEqual(self.linux_units(outputs), [], f"an empty diff lists Linux units: {outputs.get('matrix')}")

    def test_the_log_names_each_linux_unit_it_runs(self):
        _, stdout = self.run_edit("def test_rebuild")
        for name in ("RecordsRebuild", "RecordsGrand"):
            self.assertIn(f"run {UNIT}{name} on linux", stdout, f"the log does not name the Linux unit {UNIT}{name}: {stdout}")

    def test_the_whole_file_is_never_a_linux_or_windows_unit_and_macos_keeps_the_heavy_skip(self):
        """Windows gets the reached classes, as Linux does. The whole file is still no unit, and macOS keeps the HEAVY skip."""
        outputs, stdout = self.run_edit("def test_rebuild")
        self.assertNotIn(MERGE, self.linux_units(outputs), "the whole merge/test_merge.py is listed as one Linux unit")
        windows, macos = self.os_lists(outputs)
        self.assertNotIn(MERGE, windows, f"the Windows leg lists the whole merge/test_merge.py as one unit: {outputs}")
        self.assertEqual(macos, [], f"the macOS leg lists merge/test_merge.py, which is HEAVY: {outputs}")
        self.assertTrue(named(stdout, MERGE, HEAVY_KEY), "the log does not name merge/test_merge.py with its HEAVY reason")

    def test_a_change_inside_a_class_lists_that_class_on_windows(self):
        """The Windows leg runs the reached class units as the Linux leg does, so a class's own test runs on both systems."""
        outputs, _ = self.run_edit("def test_rebuild")
        windows, _ = self.os_lists(outputs)
        self.assertEqual(windows, sorted(UNIT + name for name in ("RecordsRebuild", "RecordsGrand")),
                         f"a change inside RecordsRebuild lists the wrong Windows units: {windows}")

    def test_a_linux_merge_step_with_a_shard_env_still_lists_the_class_units(self):
        """The merge-class pick holds when the Linux merge step carries a shard env, as lane C's `MERGE_SHARD=1/2 python3
        merge/test_merge.py` does. The classes the edit reaches still run on Linux. The env prefix is no reason to drop them."""
        linux_step = "runs-on: ubuntu-latest\n    steps:\n      - run: python3 merge/test_merge.py"
        self.assertIn(linux_step, MERGE_CHECKS, "the fixture: the Linux merge step is not the plain line this case rewrites")
        checks = MERGE_CHECKS.replace(linux_step, "runs-on: ubuntu-latest\n    steps:\n      - run: MERGE_SHARD=1/2 python3 merge/test_merge.py")
        base = with_checks({MERGE: MERGE_CLASS_BASE}, checks)
        outputs, _ = self.run_outputs(base, {MERGE: edit_line(MERGE_CLASS_BASE, "def test_rebuild")})
        self.assertEqual(self.linux_units(outputs), sorted(UNIT + name for name in ("RecordsRebuild", "RecordsGrand")),
                         f"a Linux merge step with a shard env drops the class units the edit reaches: {outputs.get('matrix')}")

    def test_a_hunk_that_only_deletes_lines_inside_a_class_lists_that_class_on_linux(self):
        # The hunk adds no line, so only the deleted line's place in the new file says which class it sat in.
        base = with_checks({MERGE: MERGE_CLASS_BASE}, MERGE_CHECKS)
        outputs, _ = self.run_outputs(base, {MERGE: delete_blank_after(MERGE_CLASS_BASE, 'no use of it."""')})
        self.assertEqual(self.linux_units(outputs), [UNIT + "Unrelated"],
                         f"a hunk that only deletes lines inside Unrelated lists no unit for it: {outputs.get('matrix')}")

    def test_a_hunk_that_deletes_a_base_class_last_method_lists_the_base_and_its_subclasses_on_linux(self):
        # Git puts the hunk at the blank line before the deleted method. With the method gone, that blank lies after
        # RecordsEnv's last statement, outside its span, so the class and its subclasses are listed only if the blank counts.
        base = with_checks({MERGE: MERGE_CLASS_BASE}, MERGE_CHECKS)
        outputs, _ = self.run_outputs(base, {MERGE: delete_def_and_body(MERGE_CLASS_BASE, "    def tearDown(self):")})
        units = self.linux_units(outputs)
        want = sorted(UNIT + name for name in ("RecordsEnv", "RecordsRebuild", "RecordsGrand"))
        self.assertEqual(units, want,
                         f"deleting RecordsEnv's last method lists {units}, not the base and its subclasses {want}: {outputs.get('matrix')}")

    def test_a_class_that_loses_its_only_test_method_has_no_unit_on_linux(self):
        # RecordsEnv keeps tearDown and loses test_env, its only test: a unit for it would run no test and exit 5.
        # Its subclasses still hold tests, so they stay listed.
        base = with_checks({MERGE: MERGE_CLASS_BASE}, MERGE_CHECKS)
        outputs, _ = self.run_outputs(base, {MERGE: delete_def_and_body(MERGE_CLASS_BASE, "    def test_env(self):")})
        units = self.linux_units(outputs)
        self.assertNotIn(UNIT + "RecordsEnv", units,
                         f"RecordsEnv has no test left, yet its unit is listed on Linux (a unit with zero tests exits 5): {units}")
        want = sorted(UNIT + name for name in ("RecordsRebuild", "RecordsGrand"))
        self.assertEqual(units, want, f"the subclasses that still hold tests are not the listed Linux units: {units}")

    def test_a_class_deleted_whole_has_no_unit_on_linux(self):
        # Unrelated is deleted and no class of that name remains, so no unit may name it: its unit would run no class.
        # The seven lines are its class line, docstring, blank, test, body and the two blanks after it.
        base = with_checks({MERGE: MERGE_CLASS_BASE}, MERGE_CHECKS)
        outputs, _ = self.run_outputs(base, {MERGE: delete_def_and_body(MERGE_CLASS_BASE, "class Unrelated(unittest.TestCase):", count=7)})
        units = self.linux_units(outputs)
        self.assertNotIn(UNIT + "Unrelated", units,
                         f"the deleted class Unrelated still has a Linux unit, though no class of that name remains: {units}")

    def git_blob(self, sha, root=REPO_ROOT):
        """merge/test_merge.py as it is at `sha`, read from the checkout `root`. A missing commit skips the case by name, and a
        commit that is there with a file git cannot read fails it."""
        r = subprocess.run(["git", "-C", root, "show", f"{sha}:{MERGE}"], capture_output=True)
        if r.returncode:
            _test_blobless.skip_or_fail(self, root, sha, MERGE, r.stderr.decode("utf-8", "replace").strip())
        return r.stdout.decode("utf-8", "replace")

    def test_an_old_file_skips_only_when_its_commit_is_missing(self):
        temp = _test_temp.run_folder()
        self.addCleanup(_test_temp.rmtree_quiet, temp)
        origin, clone = os.path.join(temp, "origin"), os.path.join(temp, "clone")
        os.makedirs(os.path.join(origin, os.path.dirname(MERGE)))
        identity = ["-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run(["git", "init", "-q", origin], check=True, capture_output=True)
        for text in ("old = 1\n", "new = 2\n"):
            with open(os.path.join(origin, MERGE), "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
            for args in (["add", "-A"], ["commit", "-qm", "c"]):
                subprocess.run(["git", "-C", origin, *identity, *args], check=True, capture_output=True)
        old = subprocess.run(["git", "-C", origin, "rev-parse", "HEAD~1"], check=True, capture_output=True, text=True).stdout.strip()
        _test_blobless.blobless_clone(origin, clone)
        _test_blobless.cut_origin(clone)
        with self.assertRaises(unittest.SkipTest):
            self.git_blob("1" * 40, root=clone)
        try:
            self.git_blob(old, root=clone)
        except unittest.SkipTest as skipped:
            self.fail("the commit is in the clone and only its file cannot be fetched, yet the case skipped: %s" % skipped)
        except AssertionError as failed:
            self.assertIn("though the commit is here", str(failed))
        else:
            self.fail("the old file read with no origin, so the clone held it and this case proved nothing")

    def test_pr_4285_on_its_real_history_lists_recordsrebuild_on_linux(self):
        base = with_checks({MERGE: self.git_blob(PR_4285_BASE)}, MERGE_CHECKS)
        outputs, _ = self.run_outputs(base, {MERGE: self.git_blob(PR_4285_HEAD)})
        units = self.linux_units(outputs)
        self.assertIn(UNIT + "RecordsRebuild", units,
                      f"PR 4285's test_merge.py diff lists no RecordsRebuild unit on Linux: {units}")
        self.assertNotIn(MERGE, units, "PR 4285's test_merge.py diff lists the whole file as one Linux unit")


class ReachedOnLinux(SelectorBase):
    """A draft's Linux leg runs each selected test, edited or reached, unless a lint job of checks.yml runs it. Windows runs a
    test only when the pull request edits it."""

    SOURCE, TEST = "hooks/shared_reader.py", "hooks/test_shared_reader.py"

    def test_a_reached_test_only_the_linux_job_runs_gets_a_linux_entry_and_no_windows_one(self):
        checks = ("name: fixture checks\non: pull_request\njobs:\n"
                  f"  windows:\n    runs-on: windows-latest\n    steps:\n      - run: python3 {self.TEST}\n"
                  f"  linux:\n    runs-on: ubuntu-latest\n    steps:\n      - run: python3 {self.TEST}\n")
        base = with_checks({self.SOURCE: "old\n", self.TEST: "old\n"}, checks)
        windows, _, linux, stdout = self.placed(base, {self.SOURCE: "new\n"})
        self.assertTrue(candidate_named(stdout, self.TEST), f"the log names {self.TEST} as no candidate of the change: {stdout}")
        self.assertEqual(linux, [self.TEST], f"the reached test has no Linux entry: {stdout}")
        self.assertEqual(windows, [], f"a reached test is on the Windows list, though no pull request edits it: {windows}")

    def test_a_test_a_lint_job_runs_gets_no_linux_entry_and_keeps_its_windows_one(self):
        job = "checks-3"
        self.assertIn(job, lint_family(MERGE_CONFIG), f"{job} is no lint job of the stamp, so this case probes nothing")
        checks = ("name: fixture checks\non: pull_request\njobs:\n"
                  f"  windows:\n    runs-on: windows-latest\n    steps:\n      - run: python3 {self.TEST}\n"
                  f"  {job}:\n    runs-on: ubuntu-latest\n    steps:\n      - run: python3 {self.TEST}\n")
        base = with_checks({self.SOURCE: "old\n", self.TEST: "old\n"}, checks)
        for arm, change, on_windows in (("edited", self.TEST, [self.TEST]), ("reached", self.SOURCE, [])):
            with self.subTest(arm=arm):
                windows, _, linux, stdout = self.placed(base, {change: "new\n"})
                self.assertTrue(candidate_named(stdout, self.TEST), f"the log names {self.TEST} as no candidate of the change: {stdout}")
                self.assertEqual(linux, [], f"the lint job already runs the {arm} test, and the Linux leg runs it again: {stdout}")
                self.assertEqual(windows, on_windows, f"the Windows list of the {arm} arm is wrong: {stdout}")

    def test_a_reached_plain_heavy_suite_runs_on_linux_only(self):
        suites = self.constant("PLAIN_HEAVY")
        self.assertTrue(suites, "PLAIN_HEAVY is empty, so this case probes nothing")
        for suite in suites:
            with self.subTest(suite=suite):
                folder, name = suite.split("/")
                source = f"{folder}/{name[len('test_'):]}"
                checks = "name: fixture checks\non: pull_request\njobs:\n" + "".join(
                    f"  {word}:\n    runs-on: {os_}-latest\n    steps:\n      - run: python3 {suite}\n"
                    for word, os_ in (("windows", "windows"), ("linux", "ubuntu"), ("macos", "macos")))
                base = with_checks({source: "old\n", suite: "old\n"}, checks)
                windows, macos, linux, stdout = self.placed(base, {source: "new\n"})
                self.assertTrue(candidate_named(stdout, suite), f"the log names {suite} as no candidate of the change: {stdout}")
                self.assertEqual(linux, [suite], f"the reached heavy suite has no Linux entry: {stdout}")
                self.assertEqual(windows + macos, [], f"a reached heavy suite is on the Windows or macOS list: {windows + macos}")

    def test_a_docs_only_diff_skips_a_lint_job_test_on_linux_only_when_its_step_starts(self):
        doc = "docs/decisions/thing.md"
        reader = ('import os\n\nDOC = os.path.join(os.path.dirname(__file__), "..", "docs", "decisions", "thing.md")\n\n\n'
                  'def test_doc():\n    assert open(DOC).read()\n')
        starts, idle = "lint/test_doc_gated.py", "lint/test_code_gated.py"
        steps = "".join(f"      - if: ${{{{ needs.scope.outputs.{flag_} == 'true' }}}}\n        run: python3 {test}\n"
                        for flag_, test in (("doc_decisions", starts), ("code", idle)))
        checks = "name: fixture checks\non: pull_request\njobs:\n  checks:\n    runs-on: ubuntu-latest\n    steps:\n" + steps
        base = with_checks({doc: "old\n", starts: reader, idle: reader}, checks)
        _, _, linux, stdout = self.placed(base, {doc: "new\n"})
        for test in (starts, idle):
            self.assertTrue(candidate_named(stdout, test), f"the log names {test} as no candidate of the change: {stdout}")
        self.assertIn(idle, linux, f"the lint step of {idle} does not start on a docs-only diff, and no Linux entry runs it: {stdout}")
        self.assertNotIn(starts, linux, f"the lint step of {starts} starts on this diff, and the Linux leg runs it again: {stdout}")

    def test_every_lint_job_test_of_the_real_checks_yml_starts_on_a_draft_with_code_alone(self):
        """The Linux leg leaves a lint-job test to its lint job, so each step of it must start on a code diff that sets no
        narrower flag."""
        with open(os.path.join(REPO_ROOT, CI_PATH), encoding="utf-8") as f:
            text = f.read()
        rows = [SuiteStep(0, job_if(text, job), step_key(step, "if"), set(suite_paths(step)), False)
                for job in lint_family(MERGE_CONFIG) for step in step_blocks(job_block(text, job)) if suite_paths(step)]
        self.assertTrue(any("lint/test_ci_scope.py" in row.suites for row in rows), "no lint-job step read, so this case probes nothing")
        missed = sorted({suite for row in rows for suite in row.suites if not step_starts(
            row, picked_outs({suite}, {"code": "true", "lint_red_run": "true"}, "pull_request"), "pull_request")})
        self.assertEqual(missed, [], "a lint step of each of these needs a flag beyond code and lint_red_run, so a draft can leave "
                                     f"the test with no run: {missed}")


class SectionFilterSelection(SelectorBase):
    """A pull request that edits a tests/guard/ section file runs that file alone on Linux and on Windows, with GUARD_SECTIONS
    set to the file's path: hooks/test_guard.py runs only the checks that file registers. FAMILY lines in a section do not
    change the entry. The suite is hooks/test_guard.py."""

    SUITE = "hooks/test_guard.py"

    def section_entries(self, outputs, os_name):
        """The GUARD_SECTIONS value of each matrix entry of `os_name` that runs the guard suite, in matrix order."""
        self.assertIn("matrix", outputs, f"no matrix= line in GITHUB_OUTPUT: {outputs}")
        found = []
        for entry in self.json_value(outputs["matrix"], "matrix")["include"]:
            if entry.get("os") == os_name and self.SUITE in self.json_list(entry.get("files", "[]"), "files"):
                found.append(self.json_value(entry.get("env", "{}"), "env").get("GUARD_SECTIONS"))
        return found

    def test_an_edited_section_file_runs_only_itself_on_linux_and_windows(self):
        """Three shapes of section file: one FAMILY line, two FAMILY lines and none. Each runs its own file alone on each leg."""
        cases = (("tests/guard/s43885-agent-full-lint.py", '# section 43885\nFAMILY = "agent-full-lint"\nx = 1\n'),
                 ("tests/guard/s00443-two-families.py",
                  '# section 443\nFAMILY = "agent-full-lint"\nx = 1\nFAMILY = "sections"\ny = 1\n'),
                 ("tests/guard/s00442-misc.py", "# section 442\nx = 1\n"))
        for section, text in cases:
            with self.subTest(section=section):
                base = text.replace("x = 1\n", "x = 0\n", 1)
                outputs, _ = self.run_outputs({section: base, self.SUITE: GUARD_SUITE_TEXT}, {section: text})
                for os_name in ("windows-latest", "ubuntu-latest"):
                    self.assertEqual(self.section_entries(outputs, os_name), [section],
                                     f"the {os_name} leg does not run {section} alone with GUARD_SECTIONS: {outputs.get('matrix')}")


class SectionFilter(unittest.TestCase):
    """hooks/test_guard.py with GUARD_SECTIONS=<tests/guard files>: the checks the named files registered, and no other.
    GUARD_SECTIONS_LIST=1 prints the filter's view ("selected: <check>\\t<owning files>\\t<run or skip>") and runs no check,
    so these cases read every file's view in one child run instead of running each file's checks."""

    SUITE = os.path.join(REPO_ROOT, "hooks", "test_guard.py")
    GUARD_DIR = os.path.join(REPO_ROOT, "tests", "guard")
    @staticmethod
    def literal_names(text):
        """The check names a section file spells in its code: add("name", ...), LOG_CHECKS_EXTRA.append(("name", ...)),
        LOG_FAMILY["name"] = ..., LOG_FAMILY.setdefault("name", ...) and LOG_CHECKS = LOG_CHECKS + (("name", ...),). A name held
        in a module-level string constant is read through it. Read from the parse tree, so a string that holds code (a mutant's
        text) is no registration. A name with a % or a computed name is not one either, and a registration under an `if` is left
        out: a branch this host may not take registers nothing here (s16334's skip_case, s25798's Chromium check)."""
        def plain(node):
            return isinstance(node, ast.Constant) and isinstance(node.value, str) and "%" not in node.value

        def unconditional(node, under_if=False):
            under_if = under_if or isinstance(node, ast.If)
            if not under_if:
                yield node
            for child in ast.iter_child_nodes(node):
                yield from unconditional(child, under_if)
        tree = ast.parse(text)
        constants = {}  # module-level NAME = "text": a label held in a name is read through it
        for stmt in tree.body:
            if isinstance(stmt, ast.Assign) and plain(stmt.value):
                constants.update({t.id: stmt.value.value for t in stmt.targets if isinstance(t, ast.Name)})
        names = []

        def take(node):
            value = constants.get(node.id) if isinstance(node, ast.Name) else node.value if plain(node) else None
            if value:
                names.append(value)

        for node in unconditional(tree):
            if isinstance(node, ast.Call) and node.args:
                func, first = node.func, node.args[0]
                if isinstance(func, ast.Name) and func.id == "add":
                    take(first)
                elif (isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name)
                      and (func.value.id, func.attr) in (("LOG_FAMILY", "setdefault"), ("LOG_CHECKS_EXTRA", "append"))):
                    if func.value.id == "LOG_CHECKS_EXTRA":
                        first = first.elts[0] if isinstance(first, ast.Tuple) and first.elts else None
                    take(first)
            elif (isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Store) and isinstance(node.value, ast.Name)
                  and node.value.id == "LOG_FAMILY"):
                take(node.slice)
            elif (isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "LOG_CHECKS" for t in node.targets)
                  and isinstance(node.value, ast.BinOp) and isinstance(node.value.right, ast.Tuple)):
                for pair in node.value.right.elts:  # LOG_CHECKS = LOG_CHECKS + ((label, check), ...)
                    if isinstance(pair, ast.Tuple) and pair.elts:
                        take(pair.elts[0])
        return names

    # Section files pinned for F5: each owns a check the run selects. The nine the reviewer named, and the twelve the earlier
    # family listing named.
    PINNED = ("s02747-shared-tree.py", "s04342-two-worktrees-one-branch.py", "s05163-kill.py", "s12965-hook-bypass.py",
              "s21304-diff.py", "s26433-press-link.py", "s27664-owner-judge.py", "s35192-mask-script.py",
              "s35555-mask-script.py", "s36081-fail-closed.py", "s39498-fixtureless-fresh.py", "s43727-ready-hook-budget.py",
              # the nine the reviewer named for F5 (coordinator, this round)
              "s23302-builder-test-merge-r3.py", "s23304-builder-test-merge-r4.py", "s23305-builder-test-merge-union.py",
              "s26657-command-in-item.py", "s26800-gh-login-switch.py", "s33355-misc.py", "s42915-lane-start-held-step.py",
              "s43420-red-run-commit-chain.py", "s43841-red-run-pushed.py")

    @classmethod
    def setUpClass(cls):
        cls.run_dir = _test_temp.run_folder()

    @classmethod
    def tearDownClass(cls):
        tracked_tree.rm_tree(cls.run_dir)

    @staticmethod
    def child_env(**extra):
        """The caller's environment without the guard's own variables, then `extra`."""
        env = {key: value for key, value in os.environ.items() if not key.startswith("GUARD_") and key != "MUTATE_ONLY"}
        env.update(extra)
        return env

    def list_run(self, names, **extra):
        """hooks/test_guard.py over `names` in listing mode."""
        env = self.child_env(GUARD_SECTIONS=",".join(names), GUARD_SECTIONS_LIST="1", **extra)
        return subprocess.run([sys.executable, self.SUITE], cwd=REPO_ROOT, env=env, capture_output=True, text=True, timeout=600)

    @staticmethod
    def owned_by_check(stdout):
        """check label -> set of owning file names, from the listing's `selected:` lines (label, owners, run or skip)."""
        owned = {}
        for line in stdout.splitlines():
            if line.startswith("selected: "):
                label, files, _kind = line[len("selected: "):].rsplit("\t", 2)
                owned[label] = set(files.split(",")) if files else set()
        return owned

    def section_folder(self, body):
        """A temp section folder holding one file, s00001-fixture.py: the header, the names the runner reads after the sections
        load (ROOT, which s00442 sets; LOG_CHECKS and LOG_CHECKS_EXTRA, which s33355 and s21304 set), then `body`. Returns the
        file's path."""
        folder = self.section_files({"s00001-fixture.py": self.SECTION_HEADER + body})
        return os.path.join(folder, "s00001-fixture.py")

    # ROOT and slash are the two names add() reads, as s00442 sets them; LOG_CHECKS and LOG_CHECKS_EXTRA are as s33355 and s21304 set them.
    SECTION_HEADER = ("# section 1\nROOT = tempfile.mkdtemp()\ndef slash(path):\n    return path.replace(chr(92), \"/\")\n"
                      "LOG_CHECKS = ()\nLOG_CHECKS_EXTRA = _TaggedLogs([])\n")

    def section_files(self, files):
        """A temp section folder holding each file, name -> text. Returns the folder."""
        folder = tempfile.mkdtemp(dir=self.run_dir)
        for name, text in files.items():
            with open(os.path.join(folder, name), "w", encoding="utf-8") as handle:
                handle.write(text)
        return folder

    def test_every_section_file_runs_each_check_its_source_names_as_a_literal(self):
        files = sorted(name for name in os.listdir(self.GUARD_DIR) if name.endswith(".py"))
        run = self.list_run(["tests/guard/" + name for name in files])
        self.assertEqual(run.returncode, 0, f"the listing of every section file exits {run.returncode}: {run.stdout}{run.stderr}")
        owned = self.owned_by_check(run.stdout)
        misses, named = [], 0
        for name in files:
            with open(os.path.join(self.GUARD_DIR, name), encoding="utf-8") as handle:
                literal = self.literal_names(handle.read())
            for label in literal:
                named += 1
                if name not in owned.get(label, set()) and name not in owned.get("log: " + label, set()):
                    misses.append(f"{name}: {label}")
        self.assertGreater(named, 500, "the sources name too few checks as literals, so this case probes nothing")
        self.assertEqual(misses, [], "the filter does not run these checks for the file that names them")

    def test_each_pinned_section_file_owns_at_least_one_check_the_run_selects(self):
        run = self.list_run(["tests/guard/" + name for name in self.PINNED])
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        owners = set().union(*self.owned_by_check(run.stdout).values())
        self.assertEqual(sorted(set(self.PINNED) - owners), [], "a pinned section file owns no check the run selects")

    def test_a_section_file_with_no_check_says_so_and_exits_zero(self):
        run = self.list_run(["tests/guard/s00442-misc.py"])
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("s00442-misc.py: registers no check, so it runs none", run.stdout.splitlines())

    def test_an_unreadable_or_unknown_section_file_exits_nonzero(self):
        for path in ("tests/guard/s99999-missing.py", "hooks/guard_core.py"):
            with self.subTest(path=path):
                run = self.list_run([path])
                self.assertNotEqual(run.returncode, 0, f"{path} exits 0 as a section file: {run.stdout}")

    def test_a_section_file_whose_text_names_a_registration_nothing_credits_is_refused(self):
        """A file with no credited check whose text names `sh(` is refused, not passed: the record missed a registration."""
        path = self.section_folder("NOTE = 'sh(this is only text'\n")
        run = self.list_run([path], GUARD_SECTION_DIR=os.path.dirname(path))
        self.assertNotEqual(run.returncode, 0, f"the filter passes a file whose text names a registration: {run.stdout}")
        self.assertIn("names a registration that no check is credited to", run.stdout, run.stdout + run.stderr)

    def test_a_section_file_whose_checks_all_skip_on_this_system_passes_with_os_forced_to_nt(self):
        """A section whose one check is a skip under os.name == 'nt', as the real sections write it. With os forced to nt, the
        filter names the skip and exits 0, and runs no check. The child's temp root holds a run folder two hours old, named for
        this live process, so its run-folder sweep asks the pid check whether that run is alive. The check reads the real
        platform, not the forced name, so it answers from posix and the child exits 0. The section folder is a temp folder,
        so no real section loads."""
        path = self.section_folder("if os.name == 'nt':\n    skip_case('fixture: a check that needs ps', 'Windows has no ps')\n"
                                   "else:\n    add('fixture: a check that runs on posix', 'allow')\n")
        code = ("import ast, atexit, contextlib, hashlib, io, json, math, os, pathlib, re, runpy, shutil, signal, stat, "
                "subprocess, sys, tempfile, threading, time, uuid\nos.name = 'nt'\n"
                "sys.argv = ['hooks/test_guard.py']\nrunpy.run_path('hooks/test_guard.py', run_name='__main__')\n")
        temp_root = tempfile.mkdtemp(dir=self.run_dir)  # tempfile reads TMPDIR first on every OS; TMP and TEMP cover Windows
        stale = os.path.join(temp_root, os.path.basename(_test_temp.TEMP_ROOT), "%d-%s" % (os.getpid(), uuid.uuid4().hex))
        os.makedirs(stale)
        two_hours_ago = time.time() - 2 * 60 * 60  # over the sweep's one hour, so it asks the pid check; under its one day
        os.utime(stale, (two_hours_ago, two_hours_ago))
        self.assertTrue(os.path.isdir(stale), "the stale run folder is planted in the child's temp root")
        env = self.child_env(GUARD_SECTION_DIR=os.path.dirname(path), GUARD_SECTIONS=path,
                             TMPDIR=temp_root, TMP=temp_root, TEMP=temp_root)
        run = subprocess.run([sys.executable, "-c", code], cwd=REPO_ROOT, env=env, capture_output=True, text=True, timeout=600)
        self.assertEqual(run.returncode, 0, f"the all-skip section exits {run.returncode} with os forced to nt: {run.stdout}{run.stderr}")
        self.assertIn("SKIP  fixture: a check that needs ps", run.stdout, run.stdout + run.stderr)
        self.assertIn("skips on this system", run.stdout)

    def test_a_check_added_by_concatenation_to_LOG_CHECKS_is_credited_to_its_section(self):
        """A section that extends LOG_CHECKS in place (LOG_CHECKS = LOG_CHECKS + ((label, check),)) registers its check at that
        line. The check is credited to that section, so a run naming the section selects it."""
        path = self.section_folder('LOG_CHECKS = LOG_CHECKS + (("fixture: a check added by concatenation", lambda: None),)\n'
                                   'dict.__setitem__(LOG_FAMILY, "fixture: a check added by concatenation", "shared-tree")  '
                                   '# a family with no registration, so only the concatenation credits the check\n')
        run = self.list_run([path], GUARD_SECTION_DIR=os.path.dirname(path))
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(self.owned_by_check(run.stdout).get("log: fixture: a check added by concatenation"), {"s00001-fixture.py"},
                         f"the in-place LOG_CHECKS check is not credited to its section: {run.stdout}")

    def test_a_check_a_helper_registers_is_credited_to_the_caller_as_well(self):
        """A check that another section file's helper registers is credited to the helper's file and to the file that calls the
        helper: each section file on the stack registered it. A run that names only the caller selects it."""
        folder = self.section_files({
            "s00001-helper.py": self.SECTION_HEADER + 'FAMILY = "shared-tree"\n'
                                'def register_helper():\n    add("fixture: a check a helper registers", "allow")\n',
            "s00002-caller.py": "# section 2\nregister_helper()\n"})
        run = self.list_run([os.path.join(folder, "s00002-caller.py")], GUARD_SECTION_DIR=folder)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(self.owned_by_check(run.stdout).get("fixture: a check a helper registers"),
                         {"s00001-helper.py", "s00002-caller.py"},
                         f"the helper's check is not credited to the caller as well: {run.stdout}")

    def test_a_log_family_set_with_setdefault_in_a_second_file_is_credited_to_that_file(self):
        """A log check that one file appends to LOG_CHECKS and a second file gives its family with LOG_FAMILY.setdefault is
        registered by both files, so both own it."""
        folder = self.section_files({
            "s00001-label.py": self.SECTION_HEADER + 'FAMILY = "shared-tree"\n'
                               'LOG_CHECKS = LOG_CHECKS + (("fixture: a label two files name", lambda: None),)\n',
            "s00002-family.py": '# section 2\nLOG_FAMILY.setdefault("fixture: a label two files name", "shared-tree")\n'})
        run = self.list_run([os.path.join(folder, "s00001-label.py"), os.path.join(folder, "s00002-family.py")],
                            GUARD_SECTION_DIR=folder)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(self.owned_by_check(run.stdout).get("log: fixture: a label two files name"),
                         {"s00001-label.py", "s00002-family.py"},
                         f"the setdefault registration is not credited to its file: {run.stdout}")


class PlainHeavyEntry:
    """A mixin: an edited suite of PLAIN_HEAVY runs whole on Linux and on Windows, as a plain entry, and macOS keeps its HEAVY skip. The
    lane's read skips it as HEAVY: merge/merge_lane_lint.py run_touched_tests gates each touched test on reason(test, HEAVY). A subclass
    names its TEST, and the cases read the selector's own lists for it."""

    def test_an_edited_plain_heavy_suite_runs_as_a_plain_entry_on_linux_and_windows(self):
        outputs, stdout = self.run_outputs({self.TEST: "old\n"}, {self.TEST: "new\n"})
        windows, macos = self.os_lists(outputs)
        self.assertIn(self.TEST, windows, f"an edited {self.TEST} is not on the Windows list: {stdout}")
        self.assertNotIn(self.TEST, macos, f"an edited {self.TEST} is on the macOS list, which keeps its HEAVY skip")
        entries = [e for e in self.json_value(outputs["matrix"], "matrix")["include"]
                   if e.get("os") == "ubuntu-latest" and self.TEST in self.json_list(e.get("files", "[]"), "files")]
        self.assertEqual(len(entries), 1, f"an edited {self.TEST} has {len(entries)} Linux entries, not one: {outputs.get('matrix')}")
        self.assertEqual(self.json_value(entries[0].get("env", "{}"), "env"), {},
                         f"the Linux entry for {self.TEST} carries an env, so it is not a plain entry: {entries[0]}")

    def test_the_lane_read_skips_an_edited_plain_heavy_suite_as_heavy(self):
        mod = self.selector_module()
        why = mod.reason(self.TEST, mod.HEAVY)  # the lane's gate, as run_touched_tests reads it
        self.assertTrue(why and HEAVY_KEY.search(why), f"the lane read does not skip {self.TEST} as heavy: its reason is {why!r}")


class JanitorSweepSelection(PlainHeavyEntry, SelectorBase):
    """janitor/test_sweep.py is HEAVY and PLAIN_HEAVY, so the lane skips it and a Windows and Linux run lists it whole."""

    TEST = "janitor/test_sweep.py"


class ShardedFamilySelection(PlainHeavyEntry, SelectorBase):
    """merge/test_merge_prose_judge.py is a MERGE_SHARD suite of checks.yml, so it is HEAVY and PLAIN_HEAVY (MergeShardSuitePins reads that)."""

    TEST = "merge/test_merge_prose_judge.py"


class AuditFamilySelection(PlainHeavyEntry, SelectorBase):
    """merge/test_merge_audit_prs.py is HEAVY and PLAIN_HEAVY: the batch runs it whole and unsharded, so the lane skips it, and a Windows and
    Linux run lists it whole."""

    TEST = "merge/test_merge_audit_prs.py"


class MainRunFamilySelection(PlainHeavyEntry, SelectorBase):
    """merge/test_merge_main_run.py is a MERGE_SHARD suite of checks.yml, so it is HEAVY and PLAIN_HEAVY (MergeShardSuitePins reads that)."""

    TEST = "merge/test_merge_main_run.py"


class QueueFamilySelection(PlainHeavyEntry, SelectorBase):
    """merge/test_merge_queue.py runs whole and unsharded in the batch, so the selector lists it as HEAVY and PLAIN_HEAVY: a Windows and
    Linux run lists it whole."""

    TEST = "merge/test_merge_queue.py"


class ReadyPassFamilySelection(PlainHeavyEntry, SelectorBase):
    """merge/test_merge_ready_pass.py runs whole and unsharded, so the selector lists it as HEAVY and PLAIN_HEAVY, as the queue cases."""

    TEST = "merge/test_merge_ready_pass.py"


class RecordsFamilySelection(PlainHeavyEntry, SelectorBase):
    """merge/test_merge_records.py runs whole and unsharded, so the selector lists it as HEAVY and PLAIN_HEAVY, as the queue cases."""

    TEST = "merge/test_merge_records.py"


class HeadRunsSelection(PlainHeavyEntry, SelectorBase):
    """merge/test_merge_head_runs.py runs whole and unsharded, so the selector lists it as HEAVY and PLAIN_HEAVY, as the queue cases."""

    TEST = "merge/test_merge_head_runs.py"


class MergeShardSuitePins(SelectorBase):
    """A suite that a checks.yml step runs with MERGE_SHARD is HEAVY, and is CLASS_UNIT_SUITE or PLAIN_HEAVY. The steps are read from
    checks.yml by lint/workflow_steps.py and the lists from the selector, so a sharded family file added later with no entry goes red here."""

    SUITE = re.compile(r"[\w./-]+\.(?:py|sh|ps1|mjs|js)\b")

    def sharded_suites(self):
        """The suites a checks.yml step runs with MERGE_SHARD, sorted. Only a step's own env key counts, so a comment that names the word is no step.
        The case fails by name when the scan finds none, so it never passes empty."""
        with open(os.path.join(REPO_ROOT, *CI_PATH.split("/")), encoding="utf-8") as f:
            text = f.read()
        top = re.search(r"^jobs:", text, re.M)
        suites = set()
        for job in job_re(r"[\w-]+").finditer(text, top.end() if top else 0):
            for step in step_blocks(job.group(1)):
                if "MERGE_SHARD" in step_env(step):
                    suites.update(self.SUITE.findall(run_body(step) or ""))
        self.assertTrue(suites, f"no step of {CI_PATH} runs a suite with MERGE_SHARD, so the pins below probe nothing")
        return sorted(suites)

    def test_every_sharded_suite_is_heavy(self):
        heavy = list(self.selector_module().HEAVY)
        missing = [s for s in self.sharded_suites() if not covers(heavy, s)]
        self.assertEqual(missing, [], f"{CI_PATH} runs these suites with MERGE_SHARD, and the selector's HEAVY does not name them: {missing}")

    def test_every_sharded_suite_is_class_units_or_plain_heavy(self):
        mod = self.selector_module()
        whole = list(mod.PLAIN_HEAVY)
        missing = [s for s in self.sharded_suites() if s != mod.CLASS_UNIT_SUITE and not covers(whole, s)]
        self.assertEqual(missing, [], f"these MERGE_SHARD suites are neither CLASS_UNIT_SUITE nor in PLAIN_HEAVY: {missing}")


class MutateEntrySelection(SelectorBase):
    """A pull request that edits hooks/mutate_guard.py, or a file directly under hooks/mutants/, adds one Linux entry that runs
    hooks/mutate_guard.py whole, with MUTATE_SINCE set to the merge base of the base and the head, so the draft run runs the
    mutants the pull request adds or alters (owner, 15:20 CST Dec 13, 2026, and 20:17 CST: "can't it base atop of it?"). The entry
    names no shard and sets no other env. Any other diff adds no such entry. The base is the merge base, not the base branch's tip,
    because the base branch moves on after the pull request branches."""

    MUTATE = "hooks/mutate_guard.py"
    MUTANT = "hooks/mutants/example_rows.py"

    def mutate_entries(self, outputs):
        """The matrix entries that run hooks/mutate_guard.py, in matrix order."""
        self.assertIn("matrix", outputs, f"no matrix= line in GITHUB_OUTPUT: {outputs}")
        return [entry for entry in self.json_value(outputs["matrix"], "matrix")["include"]
                if self.MUTATE in self.json_list(entry.get("files", "[]"), "files")]

    def assert_one_mutate_entry(self, outputs, merge_base):
        """Exactly one matrix entry runs hooks/mutate_guard.py: a Linux entry whose only file is that one, run as python3, with
        env MUTATE_SINCE set to `merge_base` and nothing else (so no MUTATE_SHARD)."""
        entries = self.mutate_entries(outputs)
        self.assertEqual(len(entries), 1, f"{len(entries)} matrix entries run {self.MUTATE}, not one: {outputs.get('matrix')}")
        entry = entries[0]
        self.assertEqual(entry.get("os"), "ubuntu-latest", f"the entry that runs {self.MUTATE} is not on the Linux runner: {entry}")
        self.assertTrue(str(entry.get("name", "")).startswith("ubuntu-latest"),
                        f"the entry that runs {self.MUTATE} has a name that does not start with its runner, which the merge tool reads: {entry}")
        self.assertEqual(self.json_list(entry["files"], "files"), [self.MUTATE],
                         f"the entry that runs {self.MUTATE} lists other files as well: {entry}")
        self.assertEqual(self.json_value(entry.get("commands", "{}"), "commands"), {self.MUTATE: "python3"},
                         f"the entry that runs {self.MUTATE} does not run it as python3: {entry}")
        self.assertEqual(self.json_value(entry.get("env", "{}"), "env"), {"MUTATE_SINCE": merge_base},
                         f"the entry that runs {self.MUTATE} does not set env MUTATE_SINCE to the merge base alone (no MUTATE_SHARD): {entry}")

    def advance_base(self, repo, base_sha):
        """Moves the base branch past `base_sha` with one commit the pull request does not have. The checkout returns to the pull
        request's head, detached. -> the new base tip."""
        head = git(repo, "rev-parse", "HEAD")
        git(repo, "checkout", "-q", "-b", "base-moves-on", base_sha)
        write(repo, "lint/unrelated.py", "x = 1\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "base moves on")
        tip = git(repo, "rev-parse", "HEAD")
        git(repo, "checkout", "-q", "--detach", head)
        return tip

    def test_a_change_to_the_mutate_guard_adds_one_linux_entry_at_the_merge_base(self):
        repo, base_sha, out = self.fixture({self.MUTATE: "old\n"}, {self.MUTATE: "new\n"})
        r, outputs = self.select(repo, base_sha, out)
        self.assertEqual(r.returncode, 0, f"the selector exited {r.returncode} on a readable diff:\n{r.stdout}{r.stderr}")
        self.assert_one_mutate_entry(outputs, base_sha)

    def test_a_change_to_a_file_under_hooks_mutants_adds_the_same_entry(self):
        repo, base_sha, out = self.fixture({self.MUTANT: "ROWS = []\n"}, {self.MUTANT: "ROWS = [1]\n"})
        r, outputs = self.select(repo, base_sha, out)
        self.assertEqual(r.returncode, 0, f"the selector exited {r.returncode} on a readable diff:\n{r.stdout}{r.stderr}")
        self.assert_one_mutate_entry(outputs, base_sha)

    def test_the_mutate_since_sha_is_the_merge_base_not_the_base_tip(self):
        repo, merge_base, out = self.fixture({self.MUTATE: "old\n"}, {self.MUTATE: "new\n"})
        head = git(repo, "rev-parse", "HEAD")
        tip = self.advance_base(repo, merge_base)
        self.assertEqual(git(repo, "merge-base", tip, head), merge_base,
                         "the fixture: the merge base of the moved base and the head is not the branch point, so this case probes nothing")
        r, outputs = self.select(repo, tip, out)
        self.assertEqual(r.returncode, 0, f"the selector exited {r.returncode} on a readable diff:\n{r.stdout}{r.stderr}")
        self.assert_one_mutate_entry(outputs, merge_base)

    def test_a_diff_that_touches_no_mutant_adds_no_mutate_entry(self):
        other = "lint/test_other_thing.py"
        repo, base_sha, out = self.fixture({other: "old\n"}, {other: "new\n"})
        r, outputs = self.select(repo, base_sha, out)
        self.assertEqual(r.returncode, 0, f"the selector exited {r.returncode} on a readable diff:\n{r.stdout}{r.stderr}")
        self.assertEqual(self.mutate_entries(outputs), [], f"a diff that touches no mutant lists an entry that runs {self.MUTATE}: {outputs}")
        self.assertNotIn("MUTATE_SINCE", outputs.get("matrix", ""), f"a diff that touches no mutant sets MUTATE_SINCE: {outputs}")

    def test_an_unreadable_base_stops_the_selector_and_writes_no_list_for_a_mutant_change(self):
        repo, base_sha, out = self.fixture({self.MUTATE: "old\n"}, {self.MUTATE: "new\n"})
        missing = "1" * 40  # a full sha that names no commit in this checkout
        self.assertEqual(git(repo, "cat-file", "-t", base_sha), "commit", "the fixture: the real base is not a commit")
        r, outputs = self.select(repo, missing, out)
        self.assertEqual(r.returncode, 1, f"the selector exited {r.returncode}, not 1, on a base it cannot read:\n{r.stdout}{r.stderr}")
        self.assertEqual(outputs, {}, f"the selector wrote a list on a base it cannot read, not a stop: {outputs}")


# The five paths the selector never skips for: a change to any of them keeps the whole-diff pick (decision ci-unknown-is-red).
GUARD_PATHS = (".github/scripts/touched-tests.py", ".github/workflows/lane-touched-tests.yml", ".github/scripts/green-head.sh",
               "hooks/mutate_guard.py", CI_PATH)
# A test that reads README.md, so the selector maps a README change to it.
README_READER = 'import os\n\nREADME = os.path.join(os.path.dirname(__file__), "..", "README.md")\n\n\ndef test_readme():\n    assert open(README).read()\n'


class GreenHeadDelta(SelectorBase):
    """The skip of a head whose change since the newest earlier green head reaches no test (decision draft-until-reviewed).
    Each case builds base, then the steps (the green commit, and any commit after it), then the head, so GREEN_HEAD and PR_HEAD
    name real commits. A refused case first runs the doc-only skip control. A red there means the skip is missing, and an empty
    pick in the refused case's own fixture then cannot come from a fixture that selects nothing."""

    # The green commit changes test_a.py, which FIXTURE_CI runs on Windows, so the whole-diff pick selects it.
    BASE = {"lint/test_a.py": "old\n", "docs/decisions/x.md": "old\n"}
    GREEN = {"lint/test_a.py": "new\n"}
    DOC = {"docs/decisions/x.md": "new\n"}

    def chain(self, base, steps, change=None, delete=(), ci_paths=None):
        """Build base, the `steps` commits, then the head (`change`, `delete`). `ci_paths` names the tests checks.yml runs on Windows
        (default: FIXTURE_CI's). -> (repo, base sha, GITHUB_OUTPUT path, commits), where commits lists each commit after base in
        order: the steps, then the head."""
        repo, sha, out = self.fixture(with_ci(base, ci_paths), change, delete, steps)
        return repo, sha, out, git(repo, "rev-list", "--reverse", f"{sha}..HEAD").split()

    def run_selector(self, repo, sha, out, green=None, pr_head=None):
        """Run the selector with GREEN_HEAD and PR_HEAD as given (None leaves each unset), into an output file of its own.
        -> (outputs, stdout). The scope check comes first: the run exited 0."""
        fd, own = tempfile.mkstemp(dir=os.path.dirname(out), suffix=".txt")
        os.close(fd)
        r, outputs = self.select(repo, sha, own, green_head=green, pr_head=pr_head)
        self.assertEqual(r.returncode, 0, f"the selector exited {r.returncode} on a readable diff:\n{r.stdout}{r.stderr}")
        return outputs, r.stdout

    def assert_skip_outputs(self, outputs, stdout, green, path):
        """A skip writes any=false, an empty file list and matrix {"include": []}, and its log names GREEN_HEAD and the delta path."""
        self.assertEqual(outputs.get("any"), "false", f"the change since the green head did not skip: {outputs}")
        for key in ("files", "matrix"):
            self.assertIn(key, outputs, f"the skip wrote no {key}= line: {outputs}")
        self.assertEqual(self.json_list(outputs["files"], "files"), [], "the skip lists a file")
        self.assertEqual(self.json_value(outputs["matrix"], "matrix"), {"include": []}, "the skip did not write an empty matrix")
        self.assertIn(green, stdout, "the log does not name GREEN_HEAD")
        self.assertIn(path, stdout, "the log does not name the delta path")

    def assert_doc_only_skips(self):
        """The skip control: a doc-only change since the green commit skips. A refused case runs this first."""
        repo, sha, out, commits = self.chain(self.BASE, [self.GREEN], self.DOC)
        outputs, stdout = self.run_selector(repo, sha, out, green=commits[0])
        self.assert_skip_outputs(outputs, stdout, commits[0], "docs/decisions/x.md")

    def assert_keeps_full_pick(self, repo, sha, out, green, pr_head=None):
        """A refusal keeps the whole-diff pick: the same fixture with GREEN_HEAD unset. That pick must select a test, or a skip
        would show nothing. The refused run must write the same files, any and matrix."""
        full, _ = self.run_selector(repo, sha, out, green=None)
        self.assertEqual(full.get("any"), "true", f"the whole-diff pick selects no test, so a skip would not show: {full}")
        refused, _ = self.run_selector(repo, sha, out, green=green, pr_head=pr_head)
        for key in ("files", "any", "matrix"):
            self.assertIn(key, refused, f"the refused run wrote no {key}= line: {refused}")
            self.assertEqual(self.json_value(refused[key], key), self.json_value(full[key], key),
                             f"the refused run's {key} is not the whole-diff pick: {refused}")

    def test_a_doc_only_delta_since_the_green_head_skips_with_an_empty_matrix(self):
        self.assert_doc_only_skips()

    def test_an_added_md_in_the_delta_keeps_the_full_pick(self):
        self.assert_doc_only_skips()
        repo, sha, out, commits = self.chain(self.BASE, [self.GREEN], {**self.DOC, "docs/decisions/new.md": "new\n"})
        self.assert_keeps_full_pick(repo, sha, out, commits[0])

    def test_a_guard_path_in_the_delta_keeps_the_full_pick(self):
        self.assert_doc_only_skips()
        for path in GUARD_PATHS:
            with self.subTest(path=path):
                change = {**self.DOC, path: "new\n"}
                if path == CI_PATH:
                    change[path] = FIXTURE_CI + "# edited\n"  # still runs test_a on Windows, so the whole-diff pick selects it
                repo, sha, out, commits = self.chain({**self.BASE, path: "old\n"}, [self.GREEN], change)
                self.assert_keeps_full_pick(repo, sha, out, commits[0])

    def test_a_readme_change_in_the_delta_keeps_the_full_pick(self):
        self.assert_doc_only_skips()
        # The README is read by a test, so a README change reaches that test. Under the draft rule a reached test is listed on no
        # Windows or Linux leg, so the whole-diff pick needs an edited test of its own: lint/test_a.py, edited by the green commit.
        base = {**self.BASE, "README.md": "old\n", "lint/test_readme.py": README_READER}
        repo, sha, out, commits = self.chain(base, [self.GREEN], {"README.md": "newer\n"},
                                             ci_paths=["lint/test_a.py", "lint/test_readme.py"])
        self.assert_keeps_full_pick(repo, sha, out, commits[0])

    def test_a_script_that_maps_to_no_test_in_the_delta_keeps_the_full_pick(self):
        self.assert_doc_only_skips()
        # No test maps to bin/tool by name, so only the .md filter refuses it: a test the PR touched may still run it.
        repo, sha, out, commits = self.chain({**self.BASE, "bin/tool": "old\n"}, [self.GREEN], {**self.DOC, "bin/tool": "new\n"})
        self.assert_keeps_full_pick(repo, sha, out, commits[0])

    def test_a_deleted_test_in_the_delta_keeps_the_full_pick(self):
        self.assert_doc_only_skips()
        repo, sha, out, commits = self.chain({**self.BASE, "lint/test_gone.py": "old\n"}, [self.GREEN], self.DOC,
                                             delete=["lint/test_gone.py"])
        self.assert_keeps_full_pick(repo, sha, out, commits[0])

    def test_a_green_head_that_is_not_an_ancestor_keeps_the_full_pick(self):
        self.assert_doc_only_skips()
        repo, sha, out, commits = self.chain(self.BASE, [self.GREEN], self.DOC)
        # A sibling of base that holds the head's tree: the delta from it is empty, so only the ancestor check refuses it.
        side = git(repo, "commit-tree", git(repo, "rev-parse", "HEAD^{tree}"), "-p", sha, "-m", "side")
        self.assert_keeps_full_pick(repo, sha, out, side)

    def test_an_empty_green_head_keeps_the_full_pick(self):
        self.assert_doc_only_skips()
        repo, sha, out, commits = self.chain(self.BASE, [self.GREEN], self.DOC)
        self.assert_keeps_full_pick(repo, sha, out, "")

    def test_a_green_head_that_is_not_hex_keeps_the_full_pick(self):
        self.assert_doc_only_skips()
        repo, sha, out, commits = self.chain(self.BASE, [self.GREEN], self.DOC)
        # HEAD~1 is a commit git resolves, so the delta from it is the doc-only one: only the hex check refuses it.
        self.assert_keeps_full_pick(repo, sha, out, "HEAD~1")

    def test_a_full_hex_green_head_that_names_no_commit_keeps_the_full_pick(self):
        self.assert_doc_only_skips()
        repo, sha, out, commits = self.chain(self.BASE, [self.GREEN], self.DOC)
        self.assert_keeps_full_pick(repo, sha, out, "ab" * 20)

    def test_a_pr_head_that_is_an_ancestor_of_head_is_the_end_of_the_delta(self):
        self.assert_doc_only_skips()
        base = {"lint/test_a.py": "old\n", "docs/decisions/x.md": "old\n", "lint/test_b.py": "old\n"}
        # The head is past the PR head, as a merge of main is: the main change (test_b.py) is after the PR's own commits.
        repo, sha, out, commits = self.chain(base, [self.GREEN, self.DOC], {"lint/test_b.py": "new\n"})
        outputs, stdout = self.run_selector(repo, sha, out, green=commits[0], pr_head=commits[1])
        self.assert_skip_outputs(outputs, stdout, commits[0], "docs/decisions/x.md")

    def test_a_pr_head_that_is_not_hex_is_ignored_and_the_end_stays_head(self):
        self.assert_doc_only_skips()
        repo, sha, out, commits = self.chain(self.BASE, [self.GREEN], self.DOC)
        outputs, stdout = self.run_selector(repo, sha, out, green=commits[0], pr_head="not-a-sha")
        self.assert_skip_outputs(outputs, stdout, commits[0], "docs/decisions/x.md")


def modules_named(command):
    """The words after `--modules` in a suite's command line, or None when the line has no such word or is no text."""
    if not isinstance(command, str) or "--modules" not in command.split():
        return None
    words = command.split()
    return words[words.index("--modules") + 1:]


class ReachedSuiteList(SelectorBase):
    """The selector's REACHED_SUITES: a tuple of (suite, product paths) pairs, one per suite that builds its cases from product code,
    with the product paths it is built from (each a path or a glob). A touched or deleted product path gives that suite a Linux entry.
    The never-raise suite's Linux command carries `--modules` with the changed modules, so the draft run passes them to it. Each case
    reads the list from the selector, so a changed entry needs no edit here. Each case extends Selector's never-raise case."""

    SUITE = "hooks/test_checks_never_raise.py"

    def linux_commands(self, outputs, suite):
        """The command that each ubuntu-latest matrix entry holds for each item of `suite` (the path, or a part `path::...`).
        Fails by name when no entry lists it."""
        self.assertIn("matrix", outputs, f"no matrix= line in GITHUB_OUTPUT: {outputs}")
        commands = []
        for entry in self.json_value(outputs["matrix"], "matrix")["include"]:
            if entry.get("os") == "ubuntu-latest":
                held = self.json_value(entry.get("commands", "{}"), "commands")
                commands += [held.get(item) for item in self.json_list(entry.get("files", "[]"), "files") if item.split("::")[0] == suite]
        self.assertTrue(commands, f"no Linux matrix entry lists {suite}: {outputs.get('matrix')}")
        return commands

    def assert_modules(self, outputs, suite, changed):
        """Each Linux command of `suite` names exactly the `changed` modules after its `--modules` word."""
        for command in self.linux_commands(outputs, suite):
            named = modules_named(command)
            self.assertIsNotNone(named, f"the Linux command of {suite} has no --modules argument: {command!r}")
            self.assertEqual(sorted(named), sorted(changed),
                             f"the --modules argument of {suite} is not the changed modules {sorted(changed)}: {command!r}")

    def assert_run_lines_name_modules(self, outputs, suite, changed):
        """Run the Linux run step on each entry that holds an item of `suite`: each line that runs the suite names the `changed`
        modules after `--modules`, since a command in the map narrows nothing when the step drops its words."""
        step = lane.named_run_step(lane.read_lane(), LEG_STEPS["ubuntu-latest"][0])
        self.assertIsNotNone(step, "the run job has no Linux run step")
        lines, items = [], 0
        for entry in self.json_value(outputs["matrix"], "matrix")["include"]:
            held = [i for i in self.json_list(entry.get("files", "[]"), "files") if i.split("::")[0] == suite]
            if entry.get("os") != "ubuntu-latest" or not held:
                continue
            items += len(held)
            values = {k: lane.resolve(v, {}, entry, outputs) for k, v in lane.step_env(step).items()}
            values["VERDICT_LOG"] = os.path.join(tempfile.mkdtemp(dir=self.run_dir), "verdict.log")
            proc, ran, _ = lane.run_step(step, values, "Linux")
            self.assertEqual(proc.returncode, 0, f"the Linux run step is red on {entry['files']}:\n{proc.stdout}{proc.stderr}")
            lines += [line for line in ran if suite in line.split()]
        self.assertEqual(len(lines), items, f"the Linux run step does not run each item of {suite} once: {lines}")
        for line in lines:
            self.assertEqual(sorted(modules_named(line) or []), sorted(changed),
                             f"the Linux run step runs {suite} without the changed modules after --modules: {line!r}")

    def test_a_changed_guard_module_names_each_changed_module_in_the_suite_command(self):
        """A touched or deleted guard module gives the never-raise suite a Linux entry whose command carries `--modules` with exactly the
        changed modules, and the Linux run step passes them on to each part. The suite is reached, not edited, so it runs on Linux only."""
        changed = ["hooks/guard_core.py", "hooks/guard_stream.py"]
        base = with_checks({**{module: "old\n" for module in changed}, self.SUITE: GUARD_SUITE_TEXT}, linux_checks([self.SUITE]))
        with self.subTest(arm="touched"):
            outputs, stdout = self.run_outputs(base, {module: "new\n" for module in changed})
            for module in changed:
                self.assertIn(f"touched {module}", stdout, f"the selector did not read the change to {module}, so this case probes nothing")
            self.assert_modules(outputs, self.SUITE, changed)
            self.assert_run_lines_name_modules(outputs, self.SUITE, changed)
        with self.subTest(arm="deleted"):
            outputs, stdout = self.run_outputs(base, delete=["hooks/guard_stream.py"])
            self.assertIn("deleted hooks/guard_stream.py", stdout, "the selector did not read the delete of hooks/guard_stream.py")
            self.assert_modules(outputs, self.SUITE, ["hooks/guard_stream.py"])

    def test_each_listed_suite_gets_a_linux_entry_for_a_touched_product_path_it_is_built_from(self):
        """The list drives the Linux entries. For each suite it names, a touched product path (a glob read as one file name) gives that
        suite a Linux entry. The never-raise entry also carries `--modules` with that path."""
        entries = self.constant("REACHED_SUITES")
        self.assertIn(self.SUITE, [suite for suite, _ in entries], f"the reached-suite list names no entry for {self.SUITE}: {entries}")
        for suite, paths in entries:
            for pattern in paths:
                folder, name = os.path.split(pattern)
                with self.subTest(suite=suite, pattern=pattern, arm="real match"):
                    self.assertTrue(os.path.isdir(os.path.join(REPO_ROOT, folder or ".")),
                                    f"the reached-suite path {pattern} of {suite} names no folder of the repo")
                    names = os.listdir(os.path.join(REPO_ROOT, folder or "."))
                    self.assertTrue(any(fnmatch.fnmatchcase(entry, name) for entry in names),
                                    f"the reached-suite path {pattern} of {suite} matches no file of the repo")
                path = pattern.replace("*", "fixture")
                with self.subTest(suite=suite, path=path):
                    base = with_checks({suite: GUARD_SUITE_TEXT, path: "old\n"}, linux_checks([suite]))
                    outputs, stdout = self.run_outputs(base, {path: "new\n"})
                    self.assertIn(f"touched {path}", stdout, f"the selector did not read the change to {path}, so this case probes nothing")
                    if suite == self.SUITE:
                        self.assert_modules(outputs, suite, [path])
                    else:
                        self.linux_commands(outputs, suite)

    def test_an_edited_suite_file_keeps_the_command_its_checks_yml_job_runs(self):  # control: green on the old code
        """An edit to the suite file alone keeps today's edited-test behaviour: the suite is listed on Linux with the interpreter its
        checks.yml job runs, and that command has no `--modules` word, since no guard module changed."""
        base = with_checks({self.SUITE: GUARD_SUITE_TEXT}, linux_checks([self.SUITE]))
        outputs, stdout = self.run_outputs(base, {self.SUITE: "new\n"})
        self.assertIn(f"touched {self.SUITE}", stdout, f"the selector did not read the change to {self.SUITE}, so this case probes nothing")
        self.assertEqual(set(self.linux_commands(outputs, self.SUITE)), {"python3"},
                         f"an edited {self.SUITE} does not keep the interpreter of its checks.yml job: {outputs.get('matrix')}")

    def suite_fuzzed_modules(self):
        """The hook modules the never-raise suite fuzzes directly, read from the suite's own dispatch(). The suite loads in a child
        process, so this process keeps no hook module of its own, and the list is never retyped here."""
        code = dedent("""
            import importlib.util, json, sys
            spec = importlib.util.spec_from_file_location("never_raise_suite", sys.argv[1])
            suite = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(suite)
            print(json.dumps(sorted({key[0] for key in suite.dispatch()[0]})))
        """)
        proc = subprocess.run([sys.executable, "-c", code, os.path.join(REPO_ROOT, self.SUITE)],
                              capture_output=True, text=True, cwd=REPO_ROOT)
        self.assertEqual(proc.returncode, 0, f"the never-raise suite does not load for its dispatch: {proc.stderr.strip()[-400:]}")
        return json.loads(proc.stdout.strip().splitlines()[-1])

    def test_every_hook_module_the_never_raise_suite_fuzzes_matches_a_reached_path(self):
        """A hook module that the never-raise suite fuzzes must match a path of its REACHED_SUITES entry, so a change to it runs the
        fuzz on the draft run. The modules come from the suite's own dispatch, so a new module that the entry misses goes red."""
        modules = self.suite_fuzzed_modules()
        self.assertIn("guard_core", modules, "the suite's dispatch names no guard_core module, so this case probes nothing")
        patterns = dict(self.constant("REACHED_SUITES")).get(self.SUITE, ())
        self.assertTrue(patterns, f"the reached-suite list names no paths for {self.SUITE}")
        missing = sorted(m for m in modules if not any(fnmatch.fnmatchcase(f"hooks/{m}.py", p) for p in patterns))
        self.assertEqual(missing, [], f"the reached-suite entry for {self.SUITE} names no path for these fuzzed hook modules: {missing}")

    def test_a_pull_request_that_edits_the_suite_runs_it_whole_on_linux(self):
        """An edit to the never-raise suite runs it whole even when a guard module changes too: its Linux command has no `--modules`
        word, since the suite's own edit is the change under test."""
        guard = "hooks/guard_core.py"
        base = with_checks({guard: "old\n", self.SUITE: GUARD_SUITE_TEXT}, linux_checks([self.SUITE]))
        outputs, stdout = self.run_outputs(base, {guard: "new\n", self.SUITE: "new\n"})
        for path in (guard, self.SUITE):
            self.assertIn(f"touched {path}", stdout, f"the selector did not read the change to {path}, so this case probes nothing")
        self.assertEqual(set(self.linux_commands(outputs, self.SUITE)), {"python3"},
                         f"an edit to {self.SUITE} with a guard module changed does not run the suite whole on Linux: {outputs.get('matrix')}")


class MergedCheckoutBase(SelectorBase):
    """The diff base of a checkout that merges the pull request with the current main. The job's HEAD is that merge: HEAD^1 is the
    main tip it merged onto, HEAD^2 the pull request's head. BASE_SHA is the commit the pull request opened on, and main has moved
    past it. A file or a line only main changed after BASE_SHA is no edit of the pull request, so each case builds the merge with
    `main_moves` and expects the selector to diff from the first parent. Each case is red on a diff from BASE_SHA."""

    PR_TEST = "lint/test_pr.py"
    MAIN_TEST = "lint/test_main.py"

    def merged_files(self, base, change, main_moves):
        """-> (sorted files, stdout) for the merge of the pull request's `change` with main's `main_moves`. The run exits 0 and
        writes a files= line."""
        repo, sha, out = self.fixture(base, change, main_moves=main_moves)
        r, outputs = self.select(repo, sha, out)
        self.assertEqual(r.returncode, 0, f"the selector exited {r.returncode} on a readable merge:\n{r.stdout}{r.stderr}")
        self.assertIn("files", outputs, f"no files= line in GITHUB_OUTPUT: {outputs}")
        return sorted(self.json_list(outputs["files"], "files")), r.stdout

    def test_a_file_only_main_changed_after_the_base_is_not_listed(self):
        """The control: the pull request's own edit is listed. The case: a test only main changed after the base is not listed,
        so the selector does not diff from BASE_SHA."""
        base = with_ci({self.PR_TEST: "old\n", self.MAIN_TEST: "old\n"}, [self.PR_TEST, self.MAIN_TEST])
        files, _ = self.merged_files(base, {self.PR_TEST: "new\n"}, {self.MAIN_TEST: "new\n"})
        self.assertIn(self.PR_TEST, files, "the pull request's own edit is not listed")
        self.assertNotIn(self.MAIN_TEST, files,
                         "a test only main changed after the base is listed as the pull request's edit")

    def test_a_posix_only_call_main_added_is_not_an_offence_of_the_pull_request(self):
        """The control: the heavy suite the pull request edits is scanned, and its harmless edit passes. The case: a POSIX-only
        call main added to that suite, on a line the pull request does not touch, does not fail the job. The job scans the lines
        the pull request adds, from the first parent, so main's call is not one of them."""
        self.assertTrue(covers(self.constant("HEAVY"), POSIX_PATH), "the selector's HEAVY constant does not name the suite")
        text_base = HEAD + CLASS + DEF + "        pass\n"
        text_pr = text_base.replace("import os\n", "import os  # the pull request's edit\n", 1)
        text_main = text_base.replace("        pass\n", BODY, 1)
        repo, sha, out = self.fixture({POSIX_PATH: text_base}, {POSIX_PATH: text_pr}, main_moves={POSIX_PATH: text_main})
        r, outputs = self.select(repo, sha, out)
        self.assertIn(f"touched {POSIX_PATH}", r.stdout, f"the selector did not read the edited suite {POSIX_PATH}, so this case probes nothing")
        self.assertEqual(r.returncode, 0, f"the touched job exited {r.returncode}, not 0, on a call only main added:\n{r.stderr}")


class WindowsShardSplit(SelectorBase):
    """The Windows leg of the draft run, split into shards (owner, 07:56 CST Dec 14 2026: "yeah split them"). Each item of the Windows
    pick runs in exactly one shard, balanced by seconds from the seconds table. A class unit whose `windows_units` row has `parts` runs
    as `unit::i/parts` items. Each case gives the module a fixture table through `split`, never the real one."""

    TABLE = {
        "windows_unlisted_s": 60,
        "files": {},
        "windows_units": {"merge/test_merge.py::RedMainBrake": {"s": 1620, "parts": 2},
                          "merge/test_merge.py::GhHalf": {"s": 900, "parts": 3}},
    }
    FILES = ["lint/test_w%02d.py" % i for i in range(9)]
    UNITS = ["merge/test_merge.py::RedMainBrake", "merge/test_merge.py::GhHalf"]
    HALVES = ["merge/test_merge.py::RedMainBrake::1/2", "merge/test_merge.py::RedMainBrake::2/2",
              "merge/test_merge.py::GhHalf::1/3", "merge/test_merge.py::GhHalf::2/3", "merge/test_merge.py::GhHalf::3/3"]

    def split(self, picks, table_text=None):
        """-> (items, entries): windows_items and windows_entries of the module for `picks`, read from the fixture table."""
        module = self.use_table(table_text)
        items = module.windows_items(picks)
        return items, module.windows_entries(items)

    def test_every_windows_item_runs_in_exactly_one_shard(self):
        """Fourteen items (nine files and the five halves of two split classes) over the shards: each item is in exactly one shard, and
        every shard is used. More items than shards still lands each item in some shard."""
        items, entries = self.split(self.FILES + self.UNITS)
        held = [f for e in entries for f in json.loads(e["files"])]
        self.assertEqual(sorted(held), sorted(items), f"the shards do not hold each item exactly once: {held}")
        self.assertEqual(len(entries), self.selector_module().WINDOWS_SHARDS, "fourteen items do not fill every Windows shard")

    def test_a_split_class_gives_one_item_per_half_keyed_unit_i_n(self):
        items, _ = self.split(self.UNITS)
        self.assertEqual(sorted(items), sorted(self.HALVES), f"the split classes are not the halves their rows give, keyed unit::i/n: {sorted(items)}")

    def test_a_class_the_table_does_not_split_stays_one_whole_item(self):
        unit = "merge/test_merge.py::Plain"  # no row in the table: one item, the class itself, with no ::i/n
        items, _ = self.split([unit])
        self.assertEqual(sorted(items), [unit], f"a class with no parts row is not one whole item: {sorted(items)}")

    def test_the_longest_item_takes_a_shard_alone_and_the_rest_fill_the_lightest(self):
        """Balance by seconds: the longest item goes first into the lightest shard. The fixture has one more item than shards, and each of
        its three lookups sets a weight: a class unit's `windows_units` row (1620 s), a file's `files` row (1000 s) and an unlisted entry
        (`windows_unlisted_s`, 1200 s). Each lookup moves a shard boundary, so a mutant of any one fails here."""
        n = self.selector_module().WINDOWS_SHARDS
        heavy, big = self.UNITS[0], "lint/test_big.py"
        # The lights sort after the heavy unit, so a heavy unit that lost its weight would be placed last and share a shard.
        lights = ["merge/test_merge.py::Zl%02d" % i for i in range(n - 1)]
        table = {"windows_unlisted_s": 1200, "files": {big: {"s": 1000}}, "windows_units": {heavy: {"s": 1620, "parts": 1}}}
        _, entries = self.split([heavy, big] + lights, json.dumps(table))
        shards = sorted(sorted(json.loads(e["files"])) for e in entries)
        expected = sorted([[heavy], sorted([big, lights[0]])] + [[light] for light in lights[1:]])
        self.assertEqual(shards, expected, f"the shards are not the balance by seconds (longest first, into the lightest): {shards}")

    def test_an_unreadable_seconds_table_exits_1_for_a_windows_pick(self):
        for label, text in (("not JSON", "{ not json"), ("a JSON list, not an object", "[]"), ("no windows_unlisted_s key", '{"files": {}, "windows_units": {}}')):
            with self.subTest(table=label):
                err = io.StringIO()
                with contextlib.redirect_stderr(err), self.assertRaises(SystemExit) as cm:
                    self.split(self.FILES[:1], text)
                self.assertEqual(cm.exception.code, 1, f"an unreadable seconds table ({label}) did not exit 1 for a Windows pick")
                self.assertIn("cannot read", err.getvalue(), f"the exit does not name the unreadable table ({label}): {err.getvalue()!r}")

    def test_a_picked_entry_with_a_bad_row_exits_1(self):
        cases = (
            ("a zero seconds row", ["lint/test_w00.py"], {"files": {"lint/test_w00.py": {"s": 0}}}),
            ("a boolean seconds row", ["lint/test_w00.py"], {"files": {"lint/test_w00.py": {"s": True}}}),
            ("parts on a file", ["lint/test_w00.py"], {"files": {"lint/test_w00.py": {"s": 60, "parts": 2}}}),
            ("zero parts on a class unit", [self.UNITS[0]], {"windows_units": {self.UNITS[0]: {"s": 60, "parts": 0}}}),
        )
        for label, picks, rows in cases:
            with self.subTest(row=label):
                table = {"windows_unlisted_s": 60, "files": {}, "windows_units": {}}
                table.update(rows)
                err = io.StringIO()
                with contextlib.redirect_stderr(err), self.assertRaises(SystemExit) as cm:
                    self.split(picks, json.dumps(table))
                self.assertEqual(cm.exception.code, 1, f"the bad row ({label}) did not exit 1 for its Windows pick")
                self.assertIn("the Windows split is unknown", err.getvalue(), f"the exit does not name the bad row ({label}): {err.getvalue()!r}")

    def test_an_empty_windows_pick_does_not_read_the_table(self):  # the empty state: a broken table fails no run with nothing to run
        err = io.StringIO()
        try:
            with contextlib.redirect_stderr(err):
                items, entries = self.split([], "{ not json")
        except SystemExit as e:
            self.fail(f"an empty Windows pick exited {e.code} on a broken seconds table, so a run with nothing to run goes red: {err.getvalue()!r}")
        self.assertEqual((items, entries), ({}, []), "an empty Windows pick did not give an empty pick")

    def test_write_outputs_gives_each_half_its_units_command(self):
        """The Windows command map keys each half `unit::i/n` with the command its unit's run line names, so the run step finds the command
        of the item it runs (lane-touched-tests.yml reads commands_windows per item)."""
        module = self.use_table()
        unit = self.UNITS[0]
        halves = [f"{unit}::1/2", f"{unit}::2/2"]
        printed = io.StringIO()
        with mock.patch.dict(os.environ), contextlib.redirect_stdout(printed):
            os.environ.pop("GITHUB_OUTPUT", None)  # unset, so write_outputs prints its lines
            module.write_outputs([unit], [], {"windows": {unit: "python3"}, "macos": {}})
        outputs = dict(line.split("=", 1) for line in printed.getvalue().splitlines() if "=" in line)
        self.windows_shards(outputs, halves)
        commands = self.commands_of(outputs, "commands_windows")
        self.assertEqual({item: commands.get(item) for item in halves}, {item: "python3" for item in halves},
                         f"commands_windows does not name each half's command from its unit's run line: {commands}")


class MacShardSplit(SelectorBase):
    """The hosted macOS leg of the draft run, split in two (owner, 14:55 CST Dec 21 2026: "explore more sharding opportunities for windows,
    mac, linux"), balanced by the seconds table's `files` rows as the Windows leg is. Each case drives write_outputs with a fixture table."""

    def mac_leg(self, picks, seconds):
        """-> (macOS matrix entries, each entry's files, commands_macos) that write_outputs gives the macOS pick `picks`, read with a
        fixture table whose `files` rows are `seconds` ({path: s, or the whole row}); a path with no row is unlisted."""
        rows = {p: s if isinstance(s, dict) else {"s": s} for p, s in seconds.items()}
        table = {"windows_unlisted_s": 60, "files": rows, "windows_units": {}}
        module = self.use_table(json.dumps(table))
        printed = io.StringIO()
        with mock.patch.dict(os.environ), contextlib.redirect_stdout(printed):
            os.environ.pop("GITHUB_OUTPUT", None)  # unset, so write_outputs prints its lines
            module.write_outputs([], list(picks), {"windows": {}, "macos": {p: "python3" for p in picks}})
        outputs = dict(line.split("=", 1) for line in printed.getvalue().splitlines() if "=" in line)
        entries = [e for e in self.json_value(outputs["matrix"], "matrix")["include"] if e.get("os") == "macos-latest"]
        shards = [sorted(self.json_list(e.get("files", "[]"), "files")) for e in entries]
        return entries, shards, self.commands_of(outputs, "commands_macos")

    def test_a_long_macos_pick_splits_into_two_shards_balanced_by_seconds(self):
        """Longest first into the lighter shard: 1000 and 400 s on one, 600, 500 and the unlisted file on the other. Each file is on
        exactly one shard, and each shard's job name carries the macos token the merge tool reads."""
        files = ["lint/test_w%02d.py" % i for i in range(5)]
        entries, shards, commands = self.mac_leg(files, dict(zip(files, (1000, 600, 500, 400))))
        self.assertEqual(len(entries), 2, f"a long macOS pick is not two jobs: {entries}")
        self.assertEqual([e.get("name") for e in entries], ["macos-latest, shard 1 of 2", "macos-latest, shard 2 of 2"],
                         f"the macOS jobs are not named as shards of two: {entries}")
        self.assertEqual(sorted(sum(shards, [])), files, f"the macOS shards do not hold each file exactly once: {shards}")
        self.assertEqual(sorted(shards), [[files[0], files[3]], [files[1], files[2], files[4]]],
                         f"the macOS shards are not the balance by seconds: {shards}")
        self.assertEqual(commands, {p: "python3" for p in files}, "commands_macos does not name each file's command")

    def test_a_rows_macos_seconds_balance_the_macos_shards(self):
        """A row's `macos_s` is its macOS time; a row with none counts its `s`. By `s` alone the first file takes a shard by itself,
        by the macOS times the third one does."""
        files = ["lint/test_w%02d.py" % i for i in range(4)]
        rows = dict(zip(files, ({"s": 100}, {"s": 90}, {"s": 10, "macos_s": 700}, {"s": 5, "macos_s": 500})))
        _, shards, _ = self.mac_leg(files, rows)
        self.assertEqual(sorted(shards), [[files[0], files[1], files[3]], [files[2]]],
                         f"the macOS shards are not the balance by the rows' macos_s: {shards}")

    def test_every_macos_pick_of_two_or_more_files_splits_and_one_file_stays_one_job(self):
        """As the Windows leg does: no cut-off on the seconds a split saves. One file cannot be divided."""
        short = ["lint/test_w%02d.py" % i for i in range(3)]
        for label, seconds, want in (
                ("three files of a few seconds", dict(zip(short, (5, 4, 3))), [[short[0]], [short[1], short[2]]]),
                ("one long file", {short[0]: 1000}, [[short[0]]]),
                ("one long file and one of a few seconds", {short[0]: 1000, short[1]: 5}, [[short[0]], [short[1]]])):
            with self.subTest(pick=label):
                entries, shards, _ = self.mac_leg(list(seconds), seconds)
                self.assertEqual([e.get("name") for e in entries],
                                 ["macos-latest, shard %d of %d" % (n, len(want)) for n in range(1, len(want) + 1)],
                                 f"{label}: the macOS jobs are not named as {len(want)} shard(s): {entries}")
                self.assertEqual(sorted(shards), want, f"{label}: the macOS shards are not the balance by seconds: {shards}")


SHARD_CLASSES = {"Halves": ["test_a", "test_b", "test_c", "test_d", "test_e"], "Solo": ["test_only"]}


def shard_fixture_text(with_main=True):
    """A test file with a five-test class Halves and a one-test class Solo. Each test appends its own name to $SHARD_RECORD, so the record
    names the tests a run ran. `with_main=False` writes the file with no unittest.main."""
    lines = ["import os", "import unittest", "", "", "def note(name):",
             "    with open(os.environ['SHARD_RECORD'], 'a', encoding='utf-8') as f:", "        f.write(name + '\\n')", ""]
    for cls, tests in SHARD_CLASSES.items():
        lines += ["", f"class {cls}(unittest.TestCase):"]
        for test in tests:
            lines += [f"    def {test}(self):", f"        note('{cls}.{test}')"]
    lines += ["", ""]
    if with_main:
        lines += ['if __name__ == "__main__":', "    unittest.main()", ""]
    return "\n".join(lines)


CLASS_SHARD = os.path.join(HERE, "..", ".github", "scripts", "class-shard.py")  # the Windows step's runner for one shard of a class unit
SHARDS_PY = os.path.join(HERE, "..", "testing", "shards.py")  # the one shard helper, which class-shard.py and MERGE_SHARD both use


class ClassShardRunner(SelectorBase):
    """class-shard.py (the Windows step's runner for a `path::Class::i/n` unit) runs one half of a class through the one shard helper, the
    same select_shard that testing/shards.py gives MERGE_SHARD. Each case runs the real script on a fixture test file in its own run folder."""

    def write_fixture(self, with_main=True):
        path = os.path.join(tempfile.mkdtemp(dir=self.run_dir), "test_shard_fixture.py")
        with open(path, "w", encoding="utf-8") as f:
            f.write(shard_fixture_text(with_main))
        return path

    def run_class_shard(self, fixture, cls, shard):
        """-> (the process, the names of the tests it ran). The run's folder is new, so its record holds this run only."""
        folder = tempfile.mkdtemp(dir=self.run_dir)
        env = dict(os.environ, SHARD_RECORD=os.path.join(folder, "record.txt"))
        r = subprocess.run([sys.executable, CLASS_SHARD, fixture, cls, shard], cwd=folder, env=env, capture_output=True, text=True,
                           timeout=120)
        record = env["SHARD_RECORD"]
        names = []
        if os.path.isfile(record):
            with open(record, encoding="utf-8") as f:
                names = f.read().splitlines()
        return r, names

    def helper_names(self, fixture, cls, shard):
        """The names the shared select_shard (testing/shards.py) keeps of the class, for `shard`, in the order a run would run them."""
        spec = importlib.util.spec_from_file_location("shards_helper", SHARDS_PY)
        shards = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(shards)
        spec = importlib.util.spec_from_file_location("shard_fixture", fixture)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        suite = unittest.TestLoader().loadTestsFromTestCase(getattr(module, cls))
        return [f"{t.__class__.__name__}.{t._testMethodName}" for t in shards.iter_tests(shards.select_shard(suite, shard, "MERGE_SHARD"))]

    def test_the_two_halves_of_a_class_run_each_test_once_between_them(self):
        fixture = self.write_fixture()
        first_run, first = self.run_class_shard(fixture, "Halves", "1/2")
        second_run, second = self.run_class_shard(fixture, "Halves", "2/2")
        self.assertEqual((first_run.returncode, second_run.returncode), (0, 0), f"a half exited non-zero:\n{first_run.stderr}{second_run.stderr}")
        self.assertFalse(set(first) & set(second), f"the halves both run a test: {first} and {second}")
        self.assertEqual(sorted(first + second), sorted("Halves." + t for t in SHARD_CLASSES["Halves"]),
                         "the two halves do not run every test of the class between them")

    def test_each_half_is_the_half_the_shared_shard_helper_keeps(self):
        fixture = self.write_fixture()
        for shard in ("1/2", "2/2"):
            with self.subTest(shard=shard):
                run, got = self.run_class_shard(fixture, "Halves", shard)
                self.assertEqual(run.returncode, 0, f"class-shard exited {run.returncode} on {shard}:\n{run.stderr}")
                want = self.helper_names(fixture, "Halves", shard)
                self.assertEqual(got, want, f"class-shard ran {got} for {shard}; the shard helper that MERGE_SHARD uses keeps {want}")

    def test_a_bad_shard_value_runs_nothing_and_says_so(self):
        fixture = self.write_fixture()
        for bad in ("3/2", "0/2", "x", "1/0", ""):
            with self.subTest(shard=bad):
                run, ran = self.run_class_shard(fixture, "Halves", bad)
                self.assertNotEqual(run.returncode, 0, f"class-shard exited 0 on the shard {bad!r}")
                self.assertIn("Nothing ran", run.stderr, f"class-shard did not refuse the shard {bad!r} with its message: {run.stderr!r}")
                self.assertEqual(ran, [], f"class-shard ran tests on the bad shard {bad!r}: {ran}")

    def test_a_shard_that_holds_no_test_runs_nothing(self):
        run, ran = self.run_class_shard(self.write_fixture(), "Solo", "2/2")
        self.assertNotEqual(run.returncode, 0, "class-shard exited 0 on a shard of a one-test class that holds no test")
        self.assertIn("holds no test", run.stderr, f"class-shard did not name the empty shard: {run.stderr!r}")
        self.assertEqual(ran, [], f"class-shard ran a test in the empty shard: {ran}")

    def test_a_file_with_no_unittest_main_exits_nonzero(self):
        run, _ = self.run_class_shard(self.write_fixture(with_main=False), "Halves", "1/2")
        self.assertNotEqual(run.returncode, 0, "class-shard exited 0 on a file that runs no unittest.main, so no test ran")
        self.assertIn("ran no unittest.main", run.stderr, f"class-shard did not name the file with no unittest.main: {run.stderr!r}")


MAIN_RUN = "merge/test_merge_main_run.py"  # sharded by MERGE_SHARD, about 32 min whole on Windows
PROBES_SUITE = "lint/test_compliance_probes.py"  # sharded by COMPLIANCE_SHARD, about 39 min whole on Linux
REPORT_SUITE = "lint/test_report_guard.py"  # sharded by REPORT_GUARD_SHARD, the longest file of the macOS leg
NEVER_RAISE_SUITE = "hooks/test_checks_never_raise.py"  # sharded by NEVER_RAISE_SHARD, which cuts its inputs, not unittest cases
ROOT = os.path.dirname(HERE)
LEG_STEPS = {"windows-latest": (lane.WINDOWS_STEP, "Windows"), "ubuntu-latest": ("Run the touched Linux tests", "Linux")}
ALL_STEPS = {**LEG_STEPS, "macos-latest": (lane.MACOS_STEP, "macOS")}
SPLIT_CHECKS = ("name: fixture checks\non: pull_request\njobs:\n"
                "  windows:\n    runs-on: windows-latest\n    steps:\n"
                f"      - env:\n          MERGE_SHARD: 1/10\n        run: python {MAIN_RUN}\n"
                "  linux:\n    runs-on: ubuntu-latest\n    steps:\n"
                f"      - env:\n          MERGE_SHARD: 1/2\n        run: python3 {MAIN_RUN}\n"
                f"      - env:\n          COMPLIANCE_SHARD: 1/4\n        run: python3 {PROBES_SUITE}\n")
SMALL_SPLIT = ["lint/test_small_%s.py" % c for c in "abcd"]
# Put on PYTHONPATH as sitecustomize.py: unittest.main writes the ids of the tests it would run to $SHARD_RECORD and runs none. So a
# run of a real test file, under whatever switch or runner the step gives it, records its own listing in place of running it. A suite
# with its own main() that cuts inputs (shards.cut_shard with unit="input") records the input indexes its shard keeps.
LISTER = """import os
import sys
import unittest
sys.path.append(@TESTING@)
import shards

def list_inputs(items, value, var, unit="item", count=True, cut=shards.cut_shard):
    kept = cut(items, value, var, unit=unit, count=count)
    if unit == "input" and os.environ.get("SHARD_RECORD"):
        with open(os.environ["SHARD_RECORD"], "a", encoding="utf-8") as f:
            f.writelines("input %d\\n" % i for i in kept)
        raise SystemExit(0)
    return kept

def list_tests(program):
    def walk(suite):
        for test in suite:
            yield from walk(test) if isinstance(test, unittest.TestSuite) else [test]
    with open(os.environ["SHARD_RECORD"], "a", encoding="utf-8") as f:
        f.writelines(test.id() + "\\n" for test in walk(program.test))
    raise SystemExit(0)

if os.environ.get("SHARD_RECORD"):
    unittest.TestProgram.runTests = list_tests
    shards.cut_shard = list_inputs
"""


class ShardedFileSplit(SelectorBase):
    """A draft run spreads a test file that has its own shard switch over the runners of a leg. Each case reads the planned matrix and
    then runs the workflow's own run step on each entry, with the real test file (or a fixture one), so no item syntax is pinned here:
    LISTER makes the file list the tests its entry point would run."""

    def entries(self, outputs, runner, path):
        """The matrix entries of `runner` that hold an item of the file `path` (the path, or `path::...`), each cut to those items."""
        found = []
        for entry in self.json_value(outputs["matrix"], "matrix")["include"]:
            items = [f for f in self.json_list(entry["files"], "files") if f.split("::")[0] == path]
            if entry["os"] == runner and items:
                found.append(dict(entry, files=json.dumps(items)))
        return found

    def listing(self, env, record):
        """The ids LISTER wrote to `record`, sorted."""
        self.assertTrue(os.path.isfile(record), f"no unittest.main listed a test under {env}")
        with open(record, encoding="utf-8") as f:
            return sorted(f.read().splitlines())

    def lister_env(self):
        """-> (the env that makes a python run list its tests, the record file), in a new folder of this run."""
        folder = tempfile.mkdtemp(dir=self.run_dir)
        write(folder, "sitecustomize.py", LISTER.replace("@TESTING@", repr(os.path.join(ROOT, "testing"))))
        record = os.path.join(folder, "record.txt")
        return {"PYTHONPATH": folder, "SHARD_RECORD": record, "TMPDIR": folder, "PYTHONDONTWRITEBYTECODE": "1"}, record

    def whole_listing(self, root, path):
        """The listing of the file `root/path` run with no switch and no name."""
        env, record = self.lister_env()
        clean = {k: v for k, v in os.environ.items() if not k.endswith("_SHARD") and k != "MERGE_TESTS"}
        code, out, stopped = _nowindow.run_until_hang([sys.executable, os.path.join(root, path)], cwd=root, env=dict(clean, **env),
                                                      stderr=subprocess.STDOUT)
        self.assertEqual((code, stopped), (0, False), f"{path} does not list its own tests:\n{out}")
        names = self.listing(env, record)
        self.assertGreater(len(names), 1, f"{path} lists {len(names)} test(s), so a split of it probes nothing")
        return names

    def assert_parts_hold_each_case_once(self, outputs, runner, path, files=None):
        """Run the leg's run step on each entry's items of `path`, and compare the tests listed with the file's whole listing. `files`
        ({path: text}) are fixture test files; with none, the step runs on the real tree (each top folder linked, bin apart)."""
        step_name, runner_os = ALL_STEPS[runner]
        step = lane.named_run_step(lane.read_lane(), step_name)
        self.assertIsNotNone(step, f"the run job has no step {step_name!r}")

        def tree(folder):
            for name in os.listdir(ROOT):
                if name not in ("bin", ".git"):
                    os.symlink(os.path.join(ROOT, name), os.path.join(folder, name))
            for rel, text in (files or {}).items():
                write(folder, rel, text)

        ran, entries = [], self.entries(outputs, runner, path)
        self.assertTrue(entries, f"no {runner} entry holds {path}: {outputs['matrix']}")
        for entry in entries:
            env, record = self.lister_env()
            if entry.get("env"):  # the run job's export step, which puts an entry's env into the run step's
                export = lane.named_run_step(lane.read_lane(), "Export the entry's env")
                exported = os.path.join(env["TMPDIR"], "github-env.txt")
                proc, _, _ = lane.run_step(export, dict(env, ENTRY_ENV=entry["env"], GITHUB_ENV=exported, SHARD_RECORD=""),
                                           runner_os, tree=tree)
                self.assertEqual(proc.returncode, 0, f"the export step refused {entry['env']}:\n{proc.stdout}{proc.stderr}")
            values = {k: lane.resolve(v, {}, entry, outputs) for k, v in lane.step_env(step).items()}
            values.update(env, VERDICT_LOG=os.path.join(env["TMPDIR"], "verdict.log"))
            if entry.get("env"):
                values.update(lane.read_outputs(exported))
            proc, _, _ = lane.run_step(step, values, runner_os, tree=tree)
            self.assertEqual(proc.returncode, 0, f"the {runner_os} run step is red on {entry['files']}:\n{proc.stdout}{proc.stderr}")
            names = self.listing(values, record)
            self.assertTrue(names, f"the entry {entry['name']} runs no test of {path}")
            ran += names
        if files:
            root = tempfile.mkdtemp(dir=self.run_dir)
            tree(root)
        else:
            root = ROOT
        whole = self.whole_listing(root, path)
        self.assertEqual(len(ran), len(whole), f"the parts of {path} on {runner_os} run {len(ran)} cases, and the file holds {len(whole)}")
        self.assertEqual(sorted(ran), whole, f"the parts of {path} on {runner_os} do not run each case of the file exactly once")

    def plan(self, *paths):
        """The selector's outputs for a draft that edits `paths`. SPLIT_CHECKS runs the two sharded suites. A small file has a plain
        Windows, Linux and macOS job, NEVER_RAISE_SUITE a Linux one and REPORT_SUITE a macOS one."""
        linux = (*SMALL_SPLIT, NEVER_RAISE_SUITE)
        checks = SPLIT_CHECKS + "".join(f"      - run: python3 {p}\n" for p in paths if p in linux)
        checks = checks.replace("  linux:\n", "".join(f"      - run: python {p}\n" for p in paths if p in SMALL_SPLIT) + "  linux:\n")
        checks += "  macos:\n    runs-on: macos-latest\n    steps:\n" + "".join(
            f"      - run: python3 {p}\n" for p in paths if p in (*SMALL_SPLIT, REPORT_SUITE))
        base = with_checks({p: "x = 1\n" for p in paths}, checks)
        return self.run_outputs(base, {p: "x = 2\n" for p in paths})[0]

    def assert_on_every_runner(self, outputs, runner, path, constant):
        count = getattr(self.selector_module(), constant)
        entries = self.entries(outputs, runner, path)
        self.assertEqual(len(entries), count, f"{path} runs on {len(entries)} {runner} job(s), not split over all {count}: {outputs['matrix']}")

    def test_an_edited_merge_main_run_suite_runs_over_every_windows_runner(self):
        outputs = self.plan(MAIN_RUN)
        self.assert_on_every_runner(outputs, "windows-latest", MAIN_RUN, "WINDOWS_SHARDS")
        for runner in LEG_STEPS:
            self.assert_parts_hold_each_case_once(outputs, runner, MAIN_RUN)

    def test_an_edited_compliance_probe_suite_runs_over_every_linux_runner(self):
        outputs = self.plan(PROBES_SUITE)
        self.assert_on_every_runner(outputs, "ubuntu-latest", PROBES_SUITE, "LINUX_SHARDS")
        self.assert_parts_hold_each_case_once(outputs, "ubuntu-latest", PROBES_SUITE)

    def test_an_edited_report_guard_suite_runs_over_every_macos_runner(self):
        outputs = self.plan(REPORT_SUITE)
        self.assert_on_every_runner(outputs, "macos-latest", REPORT_SUITE, "MACOS_SHARDS")
        self.assert_parts_hold_each_case_once(outputs, "macos-latest", REPORT_SUITE)

    def test_an_edited_never_raise_suite_runs_over_every_linux_runner(self):
        outputs = self.plan(NEVER_RAISE_SUITE)
        self.assert_on_every_runner(outputs, "ubuntu-latest", NEVER_RAISE_SUITE, "LINUX_SHARDS")
        self.assert_parts_hold_each_case_once(outputs, "ubuntu-latest", NEVER_RAISE_SUITE)

    def test_a_draft_of_both_long_suites_and_small_files_keeps_each_in_the_plan_once(self):
        outputs = self.plan(MAIN_RUN, PROBES_SUITE, REPORT_SUITE, NEVER_RAISE_SUITE, *SMALL_SPLIT)
        include = self.json_value(outputs["matrix"], "matrix")["include"]
        for runner, long_suite in (("windows-latest", MAIN_RUN), ("ubuntu-latest", PROBES_SUITE),
                                   ("ubuntu-latest", NEVER_RAISE_SUITE), ("macos-latest", REPORT_SUITE)):
            held = [f for e in include if e["os"] == runner for f in self.json_list(e["files"], "files")]
            small = sorted(f for f in held if f.split("::")[0] in SMALL_SPLIT)
            self.assertEqual(small, SMALL_SPLIT, f"the {runner} jobs do not hold each small file exactly once: {held}")
            self.assertGreater(len(self.entries(outputs, runner, long_suite)), 1,
                               f"{long_suite} stays on one {runner} job beside other files: {outputs['matrix']}")
            self.assert_parts_hold_each_case_once(outputs, runner, long_suite)

    def seconds_table(self):
        """-> the real seconds table."""
        with open(os.path.join(ROOT, ".github", "scripts", "suite-seconds.json"), encoding="utf-8") as f:
            return json.load(f)

    def linux_plan(self, table, path, seconds):
        """-> the files of each Linux job the script plans under `table` for `path` beside fillers sized from its `seconds`: two just
        under and two of half, so a smaller count of `path` moves it to another job. A tiny file with a switch makes the leg balance by
        seconds."""
        fillers = {"zz/a.py": {"s": seconds - 1}, "zz/b.py": {"s": seconds - 1}, "zz/c.py": {"s": seconds / 2},
                   "zz/d.py": {"s": seconds / 2}, "zz/test_switched.py": {"s": 2, "shard": "THIRD_SHARD"}}
        module = self.use_table(json.dumps(dict(table, files={**table["files"], **fillers})))
        picked = [path, *fillers]
        return [json.loads(e["files"]) for e in module.linux_entries(picked, {f: "python3" for f in picked})]

    def test_a_file_split_on_windows_has_its_linux_seconds_too(self):
        table = self.seconds_table()
        files, units = table["files"], table["windows_units"]
        switched = sorted(entry for entry, row in units.items() if "shard" in row)
        self.assertTrue(switched, "no windows_units row has a shard, so this case probes nothing")
        self.assertEqual([entry for entry in switched if entry not in files and "linux_s" not in units[entry]], [],
                         "neither a `files` row nor `linux_s`, so the Linux split counts each of these as windows_unlisted_s")
        for path in switched:
            with self.subTest(file=path):
                seconds = files[path]["s"] if path in files else units[path]["linux_s"]
                as_row = dict(table, files={**files, path: {**files.get(path, {}), "s": seconds}})
                unlisted = dict(table, files={**files, path: {"s": table["windows_unlisted_s"]}})
                want = self.linux_plan(as_row, path, seconds)
                self.assertNotEqual(self.linux_plan(unlisted, path, seconds), want,
                                    f"the plan is the same when {path} counts as unlisted, so this case probes nothing")
                self.assertEqual(self.linux_plan(table, path, seconds), want,
                                 f"the Linux plan does not count {path} by the {seconds} s the table records for it")

    def test_each_rows_shard_word_is_the_one_its_file_reads(self):
        table = self.seconds_table()
        named = [(entry, row["shard"]) for rows in (table["files"], table["windows_units"]) for entry, row in rows.items() if "shard" in row]
        self.assertTrue(named, "no row has a shard, so this case probes nothing")
        for path, var in named:
            with self.subTest(file=path, shard=var):
                with open(os.path.join(ROOT, path), encoding="utf-8") as f:
                    tree = ast.parse(f.read())
                calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
                # The variable is shard_loader's first argument, or, for a suite with its own main(), cut_shard's third; either may
                # be a module constant.
                consts = {t.id: n.value.value for n in tree.body if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant)
                          for t in n.targets if isinstance(t, ast.Name)}
                at = {"shard_loader": 0, "cut_shard": 2}
                args = [c.args[at[name]] for c in calls if (name := getattr(c.func, "attr", getattr(c.func, "id", None))) in at
                        and len(c.args) > at[name]]
                read = [a.value if isinstance(a, ast.Constant) else consts.get(getattr(a, "id", None)) for a in args]
                self.assertIn(var, read, f"{path} gives the shard helper {read}, not {var}: each part would run the whole file")

    def fixture_plan(self, path, row):
        """-> (write_outputs's outputs for the Windows, macOS and Linux pick `path` with the seconds table's `files` row `row`, {path: text})."""
        module = self.use_table(json.dumps({"windows_unlisted_s": 60, "files": {path: row}, "windows_units": {}}))
        printed = io.StringIO()
        with mock.patch.dict(os.environ), contextlib.redirect_stdout(printed):
            os.environ.pop("GITHUB_OUTPUT", None)  # unset, so write_outputs prints its lines
            module.write_outputs([path], [path], {"windows": {path: "python"}, "macos": {path: "python3"},
                                                  "linux": {path: "python3"}}, [path])
        text = shard_fixture_text().replace("unittest.main()", "unittest.main(testLoader=shard_loader('THIRD_SHARD'))").replace(
            "import unittest\n", "import sys\nimport unittest\n"
            "sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'testing'))\n"
            "from shards import shard_loader\n", 1)
        return dict(line.split("=", 1) for line in printed.getvalue().splitlines() if "=" in line), {path: text}

    def test_a_third_file_splits_from_its_table_row_alone(self):
        path = "zz/test_third.py"
        outputs, files = self.fixture_plan(path, {"s": 900, "shard": "THIRD_SHARD"})
        for runner, constant in (("windows-latest", "WINDOWS_SHARDS"), ("ubuntu-latest", "LINUX_SHARDS"),
                                 ("macos-latest", "MACOS_SHARDS")):
            with self.subTest(leg=runner):
                self.assert_on_every_runner(outputs, runner, path, constant)
                self.assert_parts_hold_each_case_once(outputs, runner, path, files)

    def test_a_long_file_with_no_switch_in_its_row_stays_whole(self):  # the control of the third-file case: the same file and seconds
        path = "zz/test_third.py"
        outputs, files = self.fixture_plan(path, {"s": 900})
        for runner in ALL_STEPS:
            with self.subTest(leg=runner):
                self.assertEqual([json.loads(e["files"]) for e in self.entries(outputs, runner, path)], [[path]],
                                 f"a file with no switch is not one whole item: {outputs['matrix']}")
                self.assert_parts_hold_each_case_once(outputs, runner, path, files)


if __name__ == "__main__":
    unittest.main()
