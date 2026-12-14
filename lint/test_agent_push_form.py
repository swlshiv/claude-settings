#!/usr/bin/env python3
"""Fixture suite for the push wording of the four role files. Run: python3 lint/test_agent_push_form.py

An agent pushes only to the branch its brief names, as `git push origin HEAD:<branch>`. The guard rule
push-agent-branch refuses a push of the worktree's own branch (worktree-agent-<hex>), so a role file that tells
the agent to commit and push its own branch sends it into that refusal. Whitespace is collapsed, so a line break
inside a sentence still matches. Each case reads only the four role files.

The own-branch case pins, for each role file, the sentences that hold the word push, as they read now. A sentence
that is added, changed or removed fails it, and the failure says which fix applies.
"""
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROLE_FILES = ("builder", "test-author", "designer", "record-writer")
PUSH_FORM = "git push origin HEAD:<branch>"
OWN_BRANCH_WORDING = "commit your work to your own branch and push it"
PUSH_VERB = re.compile(r"\bpush(?:es|ed|ing)?\b", re.IGNORECASE)
PIN_MESSAGE = ("%s.md changed a sentence that holds push. If the sentence tells the role to push its own branch, "
               "fix the role file; if not, update PUSH_SENTENCES in this file.")
PUSH_SENTENCES = {
    "builder": [
        'Push only to the branch the brief names, as `git push origin HEAD:<branch>`, never '
        "your worktree's own branch.",
        'With no branch named, commit, push nothing, and report under Input Needed that the '
        'brief names no branch.',
        "Then push: the draft pull request's run proves the test files your change edits (of `merge/test_merge.py`, "
        "only the classes it reaches), and the spawner opens that draft at your first push.",
        "Then list the worktree path and the brief's branch you pushed to (or that nothing was "
        'pushed), the files touched with line ranges, and the checks run with their outcome.',
    ],
    "test-author": [
        "Push, and the draft pull request's run proves the test files your change edits (of `merge/test_merge.py`, "
        "only the classes it reaches); a file the draft run skips is proved by the merge queue's run alone.",
        'Push the test-only commit first, with `Red-run: ci-pending: <file>`, wait for that '
        'run to end (the next push cancels it), read it, then push an empty commit with '
        "`Red-run: ci <run id> -> <N> failed on <the test commit's sha>`.",
        "Before you push to the brief's branch, run `python3 ~/.claude/lint/check_red_run.py "
        '--base origin/main`.',
        "Before you push, also run `~/.claude/bin/cheap-lints --diff <the PR's base>`, the "
        "base the PR targets (a stacked PR's base is not main).",
        'Before you push, compare the cases your commits add with each other, `extended` ones '
        'included, by the question in decision `test-practices` P12 (remold before add): can a '
        'code change be named that fails one and passes the other?',
        'Push only to the branch the brief names, as `git push origin HEAD:<branch>`, never '
        "your worktree's own branch.",
        'With no branch named, commit, push nothing, and report under Input Needed that the '
        'brief names no branch.',
        "A test never pushes main by path or URL, such as the bare's path, and then reads that "
        "clone's `origin/main`.",
        "That push can move the clone's tracking ref.",
        'Push main by `origin` and fetch, or push a side ref and run `git update-ref` inside '
        'the bare.',
        "Then list the worktree path and the brief's branch you pushed to (or that nothing was "
        'pushed), the files touched with line ranges, and the checks run with their outcome.',
    ],
    "designer": [
        'Push only to the branch the brief names, as `git push origin HEAD:<branch>`, never '
        "your worktree's own branch.",
        'With no branch named, commit, push nothing, and report under Input Needed that the '
        'brief names no branch.',
        "Name the brief's branch you pushed to, or say nothing was pushed.",
    ],
    "record-writer": [
        "Before you push, on every task, run `~/.claude/bin/cheap-lints --diff <the PR's base>`, "
        'the base the PR targets.',
        'Push only to the branch the brief names, as `git push origin HEAD:<branch>`, never '
        "your worktree's own branch.",
        'With no branch named, commit, push nothing, and report under Input Needed that the '
        'brief names no branch.',
    ],
}


def sentences(text):
    return re.split(r"(?<=[.!?])\s+", text)


class PushForm(unittest.TestCase):
    def role_text(self, role):
        path = os.path.join(ROOT, "agents", role + ".md")
        self.assertTrue(os.path.isfile(path), "%s is missing" % path)  # scope before subject
        with open(path, encoding="utf-8") as handle:
            return " ".join(handle.read().split())

    def push_sentences(self, role):
        return [sentence for sentence in sentences(self.role_text(role)) if PUSH_VERB.search(sentence)]

    def test_each_role_pushes_with_the_brief_branch_form(self):
        for role in ROLE_FILES:
            with self.subTest(role=role):
                self.assertTrue(PUSH_FORM in self.role_text(role),
                                "%s.md lacks the form %s" % (role, PUSH_FORM))

    def test_no_role_still_pushes_its_own_branch(self):
        for role in ROLE_FILES:
            with self.subTest(role=role):
                self.assertFalse(OWN_BRANCH_WORDING in self.role_text(role).lower(),
                                 "%s.md still says to push its own branch" % role)
                self.assertEqual(self.push_sentences(role), PUSH_SENTENCES[role], PIN_MESSAGE % role)


if __name__ == "__main__":
    unittest.main()
