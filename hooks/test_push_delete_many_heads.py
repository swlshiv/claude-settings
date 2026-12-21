#!/usr/bin/env python3
"""Cases for the many-heads read of hooks/guard_push_delete.py `_archive_copies_missing` and the one input builder of
hooks/git_reads.py `rev_input`.

    python3 hooks/test_push_delete_many_heads.py

A push that deletes many branches asks git, in one `rev-list`, whether the default branch holds every head. Naming one id per
head as arguments passes the 32,767-character Windows command line at about 800 heads, and git never starts. Each case fakes
the git start, so no git runs and the result does not depend on the OS. Standard library only.
"""
import os
import subprocess
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import git_reads  # noqa: E402  the one input builder under test
import guard_core  # noqa: E402  the guard's git reads, which the case patches
import guard_push_delete  # noqa: E402  the read under test

LIMIT = 32767
HEADS = 900  # 900 ids of 41 characters each pass the limit when named as arguments


def done(stdout=""):
    return subprocess.CompletedProcess(["git"], 0, stdout=stdout, stderr="")


class RevInputCase(unittest.TestCase):
    def test_revs_then_excluded_as_caret_lines(self):
        self.assertEqual(git_reads.rev_input(["a", "b"], ["c"]), "a\nb\n^c\n")

    def test_no_revs_is_empty_input(self):
        self.assertEqual(git_reads.rev_input([]), "")


class ManyHeadsCase(unittest.TestCase):
    def test_a_delete_of_many_branches_names_no_head_as_an_argument(self):
        # Catches: one id per deleted branch on the `rev-list` command line, so a large delete passes the Windows limit and the
        # check reads as unproven. Red on any OS: the case reads the length of the arguments the fake was given.
        names = ["b%d" % number for number in range(HEADS)]
        heads = {"refs/remotes/origin/" + name: "%040x" % number for number, name in enumerate(names)}
        calls = []

        def fake(where, *args, stdin=None, **kwargs):
            calls.append((args, stdin))
            if args[0] == "rev-parse":
                return done(heads[args[-1].split("^")[0]] + "\n")
            return done("")  # rev-list: no head is missing from the default branch

        with mock.patch.object(guard_core, "_git", fake), \
                mock.patch.object(guard_core, "resolve_default_base", lambda where, remote: "origin/main"):
            missing = guard_push_delete._archive_copies_missing("repo", "origin", names, set(names))
        self.assertEqual(missing, set())
        listing = [(args, stdin) for args, stdin in calls if args[0] == "rev-list"]
        self.assertEqual(len(listing), 1, "the heads were not read in one rev-list: %d" % len(listing))
        args, stdin = listing[0]
        self.assertLess(len(" ".join(args)), LIMIT, "rev-list was started with %d characters of arguments" % len(" ".join(args)))
        self.assertIn("--stdin", args)
        self.assertEqual(stdin.splitlines()[:HEADS], list(heads.values()))
        self.assertEqual(stdin.splitlines()[-1], "^refs/remotes/origin/main")


if __name__ == "__main__":
    unittest.main()
