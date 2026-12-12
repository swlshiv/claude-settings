#!/usr/bin/env python3
"""Cases for hooks/cut_list.py: the one helper that cuts a list for printing and ends it with its total.

Run: python3 hooks/test_cut_list.py -v

Interface the helper must meet:
- render(items, limit) returns a list of lines: the first `limit` items as given, then one last line.
- Nothing cut: the last line is "total: N". Cut: the last line is "showing K of N" (K shown, N in all).
- An empty list returns one line, "none (total: 0)".
- The text never says "more": the total line is the only count.

The limit is each caller's own cap (its *_SHOWN constant). These cases use short lists, so a cut and a total both show.
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cut_list  # noqa: E402  the module under test (hooks/cut_list.py)


class RenderTests(unittest.TestCase):
    def test_empty_list_says_none(self):
        self.assertEqual(cut_list.render([], 3), ["none (total: 0)"], "an empty list does not say none, with its total")

    def test_list_under_the_limit_is_whole_and_ends_with_its_total(self):
        self.assertEqual(cut_list.render(["a", "b"], 3), ["a", "b", "total: 2"],
                         "an uncut list does not end with its total")

    def test_list_at_the_limit_is_not_cut(self):
        # The limit is inclusive: a list of exactly `limit` items shows every item.
        self.assertEqual(cut_list.render(["a", "b", "c"], 3), ["a", "b", "c", "total: 3"],
                         "a list of exactly the limit is cut")

    def test_cut_list_keeps_the_first_items_and_says_shown_of_total(self):
        # Five items over a limit of three: two cut, so the last line names both counts.
        self.assertEqual(cut_list.render(["a", "b", "c", "d", "e"], 3), ["a", "b", "c", "showing 3 of 5"],
                         "a cut list does not keep the first items, or does not end with shown of total")

    def test_zero_limit_shows_none_of_a_non_empty_list(self):
        self.assertEqual(cut_list.render(["a"], 0), ["showing 0 of 1"], "a zero limit does not say showing 0 of 1")

    def test_no_line_says_more(self):
        for lines in (cut_list.render([], 3), cut_list.render(["a"], 3), cut_list.render(list("abcde"), 3)):
            self.assertFalse(any("more" in line for line in lines), "a line says more: %r" % lines)


if __name__ == "__main__":
    unittest.main()
