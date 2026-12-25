#!/usr/bin/env python3
"""Cost cases for the guard's waiting-raw-commit rule (decision waiting-raw-commit, its Cost section).

    python3 hooks/test_guard_waiting_raw.py
    python3 -m pytest hooks/test_guard_waiting_raw.py -q

The rule's Cost says one `git status` runs only for a bare `git commit -a` in a checkout with a `waiting/` folder.
Each case runs the guard once, as its own process, through testing/cost_probe.run_hook, which counts every child the
guard starts. The `git status` starts are the children whose subcommand is `status`. Each case checks the guard's
verdict in the same run first (scope before subject, P7), so a count of zero or one is a count of a call the guard
judged, and a count of zero is not the case where the guard refused before it reached the read.

GUARD_UNDER_TEST is not read here: the cases run hooks/guard.py, so a mutant of the rule runs them in its own copy.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
GUARD = os.path.join(HERE, "guard.py")
sys.path.insert(0, os.path.join(HERE, "..", "lint"))
sys.path.insert(0, os.path.join(HERE, "..", "testing"))
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _test_temp  # noqa: E402  test-temp-standard: every temp path comes from this run's folder
import cost_probe  # noqa: E402  the one home of a guard run's child starts (testing/cost_probe.py)
import tracked_tree  # noqa: E402  rm_tree also clears the read-only files git writes (testing/tracked_tree.py)
import guard_waiting_raw  # noqa: E402  the rule's own module, whose STORE names the store folder (hooks/guard_waiting_raw.py)

RUN_FOLDER = _test_temp.run_folder()  # test-temp-standard: one run folder per test run, removed at teardown
RULE = "waiting-raw-commit"
# The variables a session sets for the guard's own session reads. A case strips them, so the run judges its fixture only.
SESSION_ENV = ("CLAUDE_CODE_REMOTE", "CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_REMOTE_SESSION_ID", "CLAUDE_PROJECT_DIR")
STORE_FILES = {"README.md": "a checkout that holds the waiting store\n",
               "waiting/items/item.json": '{"id": "item"}\n',
               "waiting/view.json": '{"items": []}\n'}
PLAIN_FILES = {"README.md": "a checkout with no waiting store\n"}


def tearDownModule():
    tracked_tree.rm_tree(RUN_FOLDER)


def git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


def make_checkout(root, files, change=None):
    """A git checkout at `root` with one commit of `files`. `change` is a path whose text is then edited in the tree,
    so the checkout holds a tracked change that a bare `git commit -a` would take."""
    os.makedirs(root)
    git(root, "init", "-q", "-b", "main", ".")
    for rel, text in files.items():
        path = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
    git(root, "add", "-A")
    git(root, "-c", "user.name=test", "-c", "user.email=test@example.invalid", "commit", "-q", "-m", "first")
    if change is not None:
        with open(os.path.join(root, *change.split("/")), "a", encoding="utf-8", newline="\n") as handle:
            handle.write("edited in the tree\n")
    return root


def tool_body(tool, path, cwd):
    """One write tool call on `path`, judged from `cwd`, in Claude Code's shape."""
    if tool == "Edit":
        tool_input = {"file_path": path, "old_string": "item", "new_string": "edited"}
    else:
        tool_input = {"file_path": path, "content": "x\n"}
    return {"tool_name": tool, "tool_input": tool_input, "cwd": cwd}


def shell_body(command, cwd):
    return {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": cwd}


def decision_of(stdout):
    """(decision, reason) of one guard run. Empty output is an allow. The shape is the one hooks/test_guard_protected.py
    reads; that module runs its run-folder setup at import, so this file keeps its own six lines."""
    text = stdout.strip()
    if not text:
        return "allow", ""
    block = json.loads(text)["hookSpecificOutput"]
    return block["permissionDecision"], block["permissionDecisionReason"]


def git_subcommand(argv):
    """The subcommand of a git argv: its first word past git's own options (`-C <folder>`, `-c <name=value>`, flags)."""
    index = 1
    while index < len(argv):
        word = argv[index]
        if word in ("-C", "-c"):
            index += 2
        elif word.startswith("-"):
            index += 1
        else:
            return word
    return ""


def git_status_starts(children):
    """The argv of each child start that runs `git status`. The guard's git reads all start through the same Popen."""
    return [argv for argv in children
            if cost_probe.names([argv])[0] in ("git", "git.exe") and git_subcommand(argv) == "status"]


class WaitingRawCost(unittest.TestCase):
    """Each case is one guard run in a fixture checkout of its own. The run's folder holds its config and its guard.log."""

    def setUp(self):
        self.tree = tempfile.mkdtemp(prefix="waiting_raw_cost_", dir=RUN_FOLDER)
        self.addCleanup(tracked_tree.rm_tree, self.tree)
        self.folder = os.path.join(self.tree, "run")
        os.makedirs(self.folder)

    def guard(self, body):
        """One guard run on `body`, as its own process. Returns the run's result from cost_probe.run_hook."""
        env = {"CLAUDE_GUARD_ROOT_PID": str(os.getpid()), "TMPDIR": RUN_FOLDER, "TEMP": RUN_FOLDER, "TMP": RUN_FOLDER}
        with mock.patch.dict(os.environ):
            for name in SESSION_ENV:
                os.environ.pop(name, None)
            result = cost_probe.run_hook(GUARD, json.dumps(body), self.folder, env=env)
        self.assertEqual(result["code"], 0, "the guard run exited %r: %s" % (result["code"], result["err"]))
        return result

    def judged(self, name, body, verdict, status_runs, rule_named=False):
        """Judges one run: its verdict first (scope before subject), then how many git status starts it made."""
        result = self.guard(body)
        decision, reason = decision_of(result["out"])
        self.assertEqual(decision, verdict, "%s: the guard decided %s, want %s (%s)" % (name, decision, verdict, reason))
        if rule_named:
            self.assertIn(RULE, reason, "%s: the refusal does not name the rule: %s" % (name, reason))
        starts = git_status_starts(result["children"])
        self.assertEqual(len(starts), status_runs,
                         "%s: the guard ran git status %d times, want %d: %r" % (name, len(starts), status_runs, starts))

    def store(self, name, change=None):
        return make_checkout(os.path.join(self.tree, name), STORE_FILES, change=change)

    def plain(self, name, change=None):
        return make_checkout(os.path.join(self.tree, name), PLAIN_FILES, change=change)

    # ONE git status: a bare `git commit -a` in a checkout with a waiting/ folder.
    def test_a_bare_commit_all_with_a_changed_store_runs_git_status_once_and_is_refused(self):
        """The store holds a tracked change, so the guard refuses from the checkout root and from any folder inside the
        store, since the store is the checkout's own waiting/ folder whatever folder the shell is in. The one git status
        read is the refusal's own read."""
        repo = self.store("store", change="waiting/items/item.json")
        for label, folder in (("checkout root", repo), ("waiting/", os.path.join(repo, "waiting")),
                              ("waiting/items/", os.path.join(repo, "waiting", "items"))):
            with self.subTest(cwd=label):
                self.judged("bare commit -a, changed store, from %s" % label, shell_body('git commit -a -m "tidy"', folder),
                            "deny", 1, rule_named=True)

    def test_a_bare_commit_all_with_a_clean_store_runs_git_status_once_and_is_allowed(self):
        """The store holds no change, so the guard allows; the count is one with the verdict allow as well."""
        repo = self.store("store")
        self.judged("bare commit -a, clean store", shell_body('git commit -a -m "tidy"', repo), "allow", 1)

    # ZERO git status: the other calls the guard judges in a store checkout.
    def test_a_write_under_the_store_runs_no_git_status(self):
        repo = self.store("store")
        path = os.path.join(repo, "waiting", "items", "new.json")
        self.judged("Write under the store", tool_body("Write", path, repo), "deny", 0, rule_named=True)

    def test_an_edit_of_a_store_item_runs_no_git_status(self):
        repo = self.store("store")
        path = os.path.join(repo, "waiting", "items", "item.json")
        self.judged("Edit of a store item", tool_body("Edit", path, repo), "deny", 0, rule_named=True)

    def test_a_git_add_of_a_store_path_runs_no_git_status(self):
        repo = self.store("store")
        self.judged("git add of a store path", shell_body("git add waiting/items/item.json", repo), "deny", 0,
                    rule_named=True)

    def test_a_git_commit_with_no_a_runs_no_git_status(self):
        """A commit with no -a takes the index, not the tree, so the store's tracked change is no reason to read git status."""
        repo = self.store("store", change="waiting/items/item.json")
        self.judged("git commit -m with no -a", shell_body('git commit -m "tidy"', repo), "allow", 0)

    def refusal_of_a_hand_commit(self, name, files):
        """The guard's reason for `git add` of a store path in a checkout whose origin record branch holds `files`."""
        repo = make_checkout(os.path.join(self.tree, name), files)
        git(repo, "remote", "add", "origin", "https://github.com/swlshiv/widgets.git")
        git(repo, "update-ref", "refs/remotes/origin/roadmap", "HEAD")
        decision, reason = decision_of(self.guard(shell_body("git add waiting/items/item.json", repo))["out"])
        self.assertEqual(decision, "deny", "a hand commit in the store was not refused: %s" % reason)
        self.assertIn(RULE, reason, "the refusal does not name the rule: %s" % reason)
        return reason

    def test_the_remedy_in_a_switched_repo_names_the_store_writer(self):
        reason = self.refusal_of_a_hand_commit("switched", dict(STORE_FILES, **{"waiting/meta/page.json": '{"hosted": true}\n'}))
        self.assertIn("store_write.py", reason, "the remedy does not name the store writer: %s" % reason)

    def test_the_remedy_in_an_unswitched_repo_names_the_export(self):
        reason = self.refusal_of_a_hand_commit("unswitched", STORE_FILES)
        self.assertIn("export_page.py", reason, "the remedy does not name the export: %s" % reason)

    # ZERO git status: a checkout with no waiting/ folder, so the store rule has no store to judge.
    def test_a_bare_commit_all_in_a_checkout_with_no_store_runs_no_git_status(self):
        repo = self.plain("plain", change="README.md")
        self.judged("bare commit -a, no store", shell_body('git commit -a -m "tidy"', repo), "allow", 0)

    def test_a_write_under_a_waiting_path_in_a_checkout_with_no_store_runs_no_git_status(self):
        repo = self.plain("plain")
        path = os.path.join(repo, "waiting", "items", "new.json")
        self.judged("Write under waiting/, no store", tool_body("Write", path, repo), "allow", 0)

    def test_a_git_add_of_a_waiting_path_in_a_checkout_with_no_store_runs_no_git_status(self):
        repo = self.plain("plain")
        self.judged("git add of waiting/, no store", shell_body("git add waiting/items/new.json", repo), "allow", 0)


class StoreFolderName(unittest.TestCase):
    """The rule's store folder name is the path lint/layout.json gives the waiting-data folder. A layout move that the rule
    does not follow would leave the rule judging a folder the store no longer uses, and its cases would still pass."""

    def test_the_rule_store_name_is_the_layout_waiting_data_path(self):
        with open(os.path.join(HERE, "..", "lint", "layout.json"), encoding="utf-8") as handle:
            layout_path = json.load(handle)["kinds"]["waiting-data"]["path"]
        self.assertEqual(guard_waiting_raw.STORE, layout_path,
                         "guard_waiting_raw.STORE is %r, not the lint/layout.json waiting-data path %r"
                         % (guard_waiting_raw.STORE, layout_path))


if __name__ == "__main__":
    unittest.main()
