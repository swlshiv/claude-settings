#!/usr/bin/env python3
"""Fixture suite for the push wording of the four role files. Run: python3 lint/test_agent_push_form.py

An agent pushes only to the branch its brief names, as `git push origin HEAD:<branch>`. The guard rule
push-agent-branch refuses a push of the worktree's own branch (worktree-agent-<hex>), so a role file that tells
the agent to commit and push its own branch sends it into that refusal. Whitespace is collapsed, so a line break
inside a sentence still matches. Each case reads only the four role files.
"""
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROLE_FILES = ("builder", "test-author", "designer", "record-writer")
PUSH_FORM = "git push origin HEAD:<branch>"
OWN_BRANCH_WORDING = "commit your work to your own branch and push it"
PUSH_VERB = re.compile(r"\bpush(?:es|ed|ing)?\b", re.IGNORECASE)
OWN_BRANCH_WORD = re.compile(
    r"\bown branch\b|\byour branch\b|\bits branch\b|\bcurrent branch\b|\bthe branch you (?:are|is) on\b"
    r"|\bworktree(?:'s)? branch\b|\bworktree-agent|(?-i:\bHEAD\b)(?!:)|\byour work\b",
    re.IGNORECASE)
GOVERNS_PUSH = re.compile(r"\b(?:never|not|nor|nothing|no)\b(?:\s+(?!(?:and|or|but|then)\b)\w+){0,2}\s+$",
                          re.IGNORECASE)
CLAUSE_BREAK = re.compile(r"[,;:]")
YOUR = re.compile(r"\byour\b", re.IGNORECASE)


def sentences(text):
    return re.split(r"(?<=[.!?])\s+", text)


def clause_bounds(sentence, pos):
    """The span of the clause that holds `pos`, from the last comma, semicolon or colon before it to the next."""
    starts = [found.end() for found in CLAUSE_BREAK.finditer(sentence, 0, pos)]
    ends = [found.start() for found in CLAUSE_BREAK.finditer(sentence, pos)]
    return (starts[-1] if starts else 0), (ends[0] if ends else len(sentence))


def tells_push_of_own_branch(sentence):
    """True when a sentence tells a role to push its own branch.

    A push and an own-branch word must share a clause. A push is negated only when a negator stands right
    before it, with at most two words between: `Never push`, `Do not push`, `No role pushes`, and
    `Your own branch is never pushed.` A negator after the push, such as `and do not open a PR` or
    `if it is not main`, does not negate it. A third-person `pushes` with a `your` object, such as
    `the coordinator pushes your work`, reports another party's push, so it is not an order.
    `git push origin HEAD:<branch>` is the form the brief names, so a HEAD that a colon follows does not count.
    """
    for push in PUSH_VERB.finditer(sentence):
        start, end = clause_bounds(sentence, push.start())
        if GOVERNS_PUSH.search(sentence[start:push.start()]):
            continue
        for found in OWN_BRANCH_WORD.finditer(sentence):
            if not start <= found.start() < end:
                continue
            if push.group().lower() == "pushes" and YOUR.search(sentence[start:found.end()]):
                continue
            return True
    return False


class PushForm(unittest.TestCase):
    def role_text(self, role):
        path = os.path.join(ROOT, "agents", role + ".md")
        self.assertTrue(os.path.isfile(path), "%s is missing" % path)  # scope before subject
        with open(path, encoding="utf-8") as handle:
            return " ".join(handle.read().split())

    def test_each_role_pushes_with_the_brief_branch_form(self):
        for role in ROLE_FILES:
            with self.subTest(role=role):
                self.assertTrue(PUSH_FORM in self.role_text(role),
                                "%s.md lacks the form %s" % (role, PUSH_FORM))

    def test_no_role_still_pushes_its_own_branch(self):
        for wording in ("Commit and push your own branch.", "Push your branch when done.",
                        "Push the branch you are on.", "Run git push origin HEAD.",
                        "Push your worktree's branch to origin.",
                        "Commit and push your own branch and do not merge it.",
                        "Push your branch and do not open a PR.",
                        "Commit and push your work and never force-push.",
                        "Push your branch when done with no rebase.",
                        "Push your own branch even when the brief names no branch.",
                        "Push the branch you are on if it is not main.",
                        "Push your branch so nothing is lost.",
                        "Your own branch is pushed when done.", "Each agent pushes its own branch."):
            self.assertTrue(tells_push_of_own_branch(wording), "the matcher misses: %s" % wording)
        for wording in ("Never push your own branch.", "Your own branch is never pushed.",
                        "Push only to the branch the brief names, as `git push origin HEAD:<branch>`, "
                        "never your worktree's own branch.",
                        "Do not push your own branch.", "Commit your work and do not push.",
                        "Commit your work and never push it.",
                        "Never push: commit your work and report the branch.",
                        "No role pushes; the coordinator pushes your work."):
            self.assertFalse(tells_push_of_own_branch(wording), "the matcher flags: %s" % wording)
        for role in ROLE_FILES:
            with self.subTest(role=role):
                self.assertFalse(OWN_BRANCH_WORDING in self.role_text(role).lower(),
                                 "%s.md still says to push its own branch" % role)
                for sentence in sentences(self.role_text(role)):
                    with self.subTest(sentence=sentence):
                        self.assertFalse(tells_push_of_own_branch(sentence),
                                         "%s.md tells the role to push its own branch: %s" % (role, sentence))


if __name__ == "__main__":
    unittest.main()
