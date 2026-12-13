#!/usr/bin/env python3
"""Cases for hooks/guard_merge.py red_run_reason: the refusal of a push that sends test commits with no Red-run trailer.

Run: python3 hooks/test_red_run_reason.py -v

The refusal lists the first RED_RUN_SHOWN flagged commits, then ends that list with its total, `showing K of N` when
some are left out and `total: N` when none are. It never says `and N more`.
"""
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import guard_merge  # noqa: E402  the module under test (hooks/guard_merge.py)


def hits(count):
    """`count` flagged rows, each one a commit that adds lines to its own test path: (kind, subject, path)."""
    return [("new", "add widget %d" % number, "lint/test_widget_%d.py" % number) for number in range(count)]


def refusal(count):
    """The push refusal's text for `count` flagged commits, from red_run_reason on a push with no commit of its own."""
    reason, _shown = guard_merge.red_run_reason((hits(count), "tip1234", False))
    return reason


class RedRunReasonTests(unittest.TestCase):
    def test_flagged_commits_past_the_cap_end_with_the_showing_line(self):
        cap = guard_merge.RED_RUN_SHOWN
        reason = refusal(cap + 1)
        self.assertIn("lint/test_widget_%d.py; showing %d of %d. Remedy:" % (cap - 1, cap, cap + 1), reason,
                      "the flagged list does not end with showing %d of %d: %r" % (cap, cap + 1, reason))
        self.assertNotIn("lint/test_widget_%d.py" % cap, reason, "a commit past the cap is named: %r" % reason)

    def test_flagged_commits_within_the_cap_end_with_the_total(self):
        reason = refusal(2)
        self.assertIn("lint/test_widget_1.py; total: 2. Remedy:", reason,
                      "the flagged list does not end with total: 2: %r" % reason)

    def test_no_refusal_says_and_n_more(self):
        for count in (2, guard_merge.RED_RUN_SHOWN + 1, guard_merge.RED_RUN_SHOWN + 4):
            reason = refusal(count)
            self.assertIsNone(re.search(r"\band \d+ more\b", reason), "the refusal for %d commits says and N more: %r"
                              % (count, reason))

    def test_no_flagged_commit_takes_no_total(self):
        # No flagged row: the placeholder is no list, so the refusal ends its flagged text with the placeholder and no total.
        reason = refusal(0)
        self.assertTrue(reason.startswith("Rule (Git, red-run"), "the refusal is not the red-run refusal: %r" % reason)
        self.assertIn("trailer: a pushed test commit. Remedy:", reason,
                      "the placeholder does not end the flagged text with a period: %r" % reason)
        self.assertNotIn("total:", reason, "the placeholder row takes a total: %r" % reason)


if __name__ == "__main__":
    unittest.main()
