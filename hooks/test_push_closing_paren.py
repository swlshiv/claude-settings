#!/usr/bin/env python3
"""Cases for the closing `)` of a subshell around a `git push` (guard_core.git_calls).

    python3 hooks/test_push_closing_paren.py

`( export GH_TOKEN=x; git push origin abc:feat )` ends the push with a `)` the shell reads as the
subshell's close. A reader that keeps it sees a second refspec (spaced form) or a branch named
`feat)` (glued form). The red-run push guard then cannot resolve it and judges every commit of the
checkout. Push arguments come from guard_core.git_calls, so one fix there covers
push_refspecs and push_destinations. guard_merge.git_call_of is the second reader (the red-run push guard and
hooks/ci_wake.py read it) and takes the same helper, guard_core.without_closers.
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import guard_core  # noqa: E402
import guard_merge  # noqa: E402
import guard_push_delete  # noqa: E402

CWD = os.getcwd()


def push_args(command):
    """The arguments of the one `git push` in `command`, read as the push guards read them."""
    found = [args for segment in guard_core.split_segments(command)
             for sub, args in guard_push_delete.push_calls(segment) if sub == "push"]
    assert len(found) == 1, (command, found)
    return found[0]


class ClosingParen(unittest.TestCase):
    SPACED = "( export GH_TOKEN=x; git push origin abc:feat )"
    GLUED = "( export GH_TOKEN=x; git push origin abc:feat)"
    CD_SPACED = "( cd /x && git push origin feat )"
    DOUBLE = "( ( git push origin abc:feat ) )"

    def test_spaced_closer_is_no_refspec(self):
        self.assertEqual(guard_push_delete.push_refspecs(push_args(self.SPACED)), ("origin", ["abc:feat"]))
        self.assertEqual(guard_push_delete.push_refspecs(push_args(self.CD_SPACED)), ("origin", ["feat"]))
        self.assertEqual(guard_push_delete.push_refspecs(push_args(self.DOUBLE)), ("origin", ["abc:feat"]))

    def test_glued_closer_is_no_part_of_the_ref(self):
        self.assertEqual(guard_push_delete.push_refspecs(push_args(self.GLUED)), ("origin", ["abc:feat"]))
        self.assertEqual(guard_push_delete.push_refspecs(push_args("(git push origin feat)")), ("origin", ["feat"]))

    def test_destinations_read_one_branch(self):
        for command, want in ((self.SPACED, ["feat"]), (self.GLUED, ["feat"]), (self.CD_SPACED, ["feat"])):
            got = guard_push_delete.push_destinations(push_args(command), CWD)
            self.assertEqual(got, want, command)

    def test_the_merge_guards_reader_drops_the_closer_too(self):
        """guard_merge.git_call_of feeds the red-run push guard and hooks/ci_wake.py."""
        for command, want in ((self.SPACED, ["origin", "abc:feat"]), (self.GLUED, ["origin", "abc:feat"]),
                              (self.CD_SPACED, ["origin", "feat"]), ("(git push origin feat)", ["origin", "feat"])):
            calls = [guard_merge.git_call_of(s) for s in guard_core.split_segments(command)]
            pushes = [c for c in calls if c and c[0] == "push"]
            self.assertEqual([c[1] for c in pushes], [want], command)

    def test_a_closer_of_a_command_substitution_stays(self):
        """`$(printf origin) main`: the `)` ends the `$( )` span that guard_merge._command_words joins, so it
        stays, and so does the refusal of a push to main that span hides the remote of."""
        args = push_args("git push $(printf origin) main")
        self.assertEqual(args, ["$(printf", "origin)", "main"])
        self.assertEqual(guard_core.without_closers(["$(a", "b))"]), ["$(a", "b)"])
        self.assertEqual(guard_merge._command_words(args), ["$(printf origin)", "main"])

    def test_another_verb_keeps_its_words(self):
        """Only a push is cut: `echo \\$(git reset --hard)` prints text, and `--hard)` keeps it from reading as a reset."""
        calls = [c for seg in guard_core.split_segments("echo \\$(git reset --hard)") for c in guard_core.git_calls(seg)]
        self.assertEqual(calls, [("reset", ["--hard)"])])
        self.assertEqual(guard_merge.git_call_of("(git status)"), ("status)", []))

    def test_a_balanced_paren_inside_a_word_stays(self):
        self.assertEqual(guard_push_delete.push_refspecs(push_args("git push origin 'a(b)'")), ("origin", ["a(b)"]))


if __name__ == "__main__":
    unittest.main()
