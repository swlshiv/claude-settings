#!/usr/bin/env python3
"""Cases for the guard's amend-pushed rule: `git commit --amend` on a merge commit or on a commit a remote already holds.

    python3 hooks/test_guard_amend.py
"""
import json
import os
import subprocess
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
GUARD = os.environ.get("GUARD_UNDER_TEST") or os.path.join(HERE, "guard.py")
sys.path.insert(0, os.path.join(HERE, "..", "lint"))
sys.path.insert(0, os.path.join(HERE, "..", "testing"))
sys.path.insert(0, HERE)
import guard_core  # noqa: E402  the tokenizer under test
import _test_git  # noqa: E402,F401  test-run signing opt-out (lint/_test_git.py)
import _test_temp  # noqa: E402  test-temp-standard: every temp path comes from this run's folder
import tracked_tree  # noqa: E402  the one tree remover (testing/tracked_tree.py)

RUN_FOLDER = _test_temp.run_folder()
RULE_TEXT = "amend rewrites"


def tearDownModule():
    tracked_tree.rm_tree(RUN_FOLDER)


def git(where, *args):
    subprocess.run(["git", "-C", where, "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True,
                   capture_output=True, timeout=60)


def commit(where, name):
    with open(os.path.join(where, name), "w", encoding="utf-8") as f:
        f.write(name)
    git(where, "add", name)
    git(where, "commit", "-m", name)


def make(state):
    """A repo in one state: `unpushed`, `pushed`, `pushed-no-upstream`, `merge` (unpushed merge) or `no-remote`."""
    top = os.path.join(RUN_FOLDER, state)
    remote, work = os.path.join(top, "remote.git"), os.path.join(top, "work")
    os.makedirs(work)
    subprocess.run(["git", "init", "--bare", "-b", "main", remote], check=True, capture_output=True, timeout=60)
    git(work, "init", "-b", "main")
    commit(work, "a")
    if state != "no-remote":
        git(work, "remote", "add", "origin", remote)
        git(work, "push", "-u", "origin", "main")
    if state in ("unpushed", "pushed-no-upstream", "merge"):
        git(work, "switch", "-c", "lane")
        commit(work, "b")
    if state == "pushed-no-upstream":
        git(work, "push", "origin", "lane")
    if state == "merge":
        git(work, "switch", "-c", "side", "main")
        commit(work, "c")
        git(work, "switch", "lane")
        git(work, "merge", "--no-ff", "-m", "m", "side")
    return work


def judge(command, cwd, tool="Bash"):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE_", "GUARD_"))}
    body = {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": {"command": command},
            "cwd": cwd, "session_id": "amend-pushed-session"}
    with _test_temp.isolated_config(RUN_FOLDER) as config:
        env["CLAUDE_CONFIG_DIR"] = config
        done = subprocess.run([sys.executable, GUARD], input=json.dumps(body), capture_output=True, text=True,
                              env=env, timeout=120)
    if done.returncode != 0:
        raise RuntimeError("the guard exited %d: %s" % (done.returncode, done.stderr[-500:]))
    if not done.stdout.strip():
        return "allow", ""
    block = json.loads(done.stdout)["hookSpecificOutput"]
    return block.get("permissionDecision", "allow"), block.get("permissionDecisionReason", "")


class AmendPushedCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repos = {s: make(s) for s in ("unpushed", "pushed", "pushed-no-upstream", "merge", "no-remote")}

    def check(self, command, state, expected, cwd=None, tool="Bash"):
        with self.subTest(command=command, state=state):
            decision, reason = judge(command.format(repo=self.repos[state]), cwd or self.repos[state], tool)
            if expected == "deny":
                self.assertEqual(decision, "deny", reason)
                self.assertIn(RULE_TEXT, reason)
            else:
                self.assertNotIn(RULE_TEXT, reason)

    def test_refuses_a_commit_the_remote_holds(self):
        for command in ("git commit --amend --no-edit", "git commit --amend -m new", "git commit -a --amen",
                        "git commit --allow-empty --amend -m x", "git add -A; git commit --amend --no-edit",
                        "git commit -m x && git commit --amend -m y"):
            self.check(command, "pushed", "deny")
        self.check("git commit --amend --no-edit", "pushed-no-upstream", "deny")
        self.check("git commit --amend --no-edit", "no-remote", "allow")

    def test_refuses_a_merge_commit_that_was_never_pushed(self):
        self.check("git commit --amend -m new", "merge", "deny")

    def test_reads_the_tree_the_command_runs_in(self):
        for command in ("cd {repo} && git commit --amend --no-edit", "git -C {repo} commit --amend --no-edit"):
            self.check(command, "pushed", "deny", cwd=RUN_FOLDER)
        self.check("git commit --amend --no-edit", "pushed", "deny", tool="PowerShell")

    def test_passes_an_unpushed_commit_and_other_commits(self):
        self.check("git commit --amend --no-edit", "unpushed", "allow")
        for command in ("git commit -m new", "git commit -m --amend", "git commit --allow-empty -m 'x --amend'",
                        "git commit --amend --dry-run", "git commit -m x -- --amend", "git log --grep=--amend"):
            self.check(command, "pushed", "allow")


class WindowsDrivePathTokens(unittest.TestCase):
    """`segment_tokens` on Windows (os.name patched, so Linux CI runs it too) reads a drive path whole and alters nothing else."""

    def tokens(self, command, name="nt"):
        with mock.patch.object(guard_core.os, "name", name):
            return list(guard_core.segment_tokens(command))

    def test_unquoted_drive_path_keeps_its_backslashes(self):
        self.assertEqual(self.tokens("cd C:\\Users\\x"), ["cd", "C:\\Users\\x"])

    def test_single_quoted_message_stays_byte_identical(self):
        self.assertEqual(self.tokens("git commit -m 'see C:\\temp'"), ["git", "commit", "-m", "see C:\\temp"])

    def test_double_quoted_message_stays_as_shlex_gives_it(self):
        self.assertEqual(self.tokens('git commit -m "see C:\\temp"'), ["git", "commit", "-m", "see C:\\temp"])

    def test_already_doubled_path_is_not_doubled_again(self):
        self.assertEqual(self.tokens("git -C C:\\\\Users\\\\x commit"), ["git", "-C", "C:\\Users\\x", "commit"])

    def test_posix_path_is_untouched(self):
        self.assertEqual(self.tokens("cd /usr/x"), ["cd", "/usr/x"])


if __name__ == "__main__":
    unittest.main()
