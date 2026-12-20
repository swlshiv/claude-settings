#!/usr/bin/env python3
"""The merge-checks row of the guard's rule table must not name another ready PR as a refusal.

Run: python3 hooks/test_guard_merge_summary.py -v

The row is read from the module docstring of hooks/guard.py, parsed with the ast, so the guard is not imported.
A row wraps onto indented lines; they are joined before the asserts. The test asserts two things:
- the row does not name another ready PR as a refusal (a merge is judged on its own head);
- the row still names the refusals on the merge's own head: a check pending or red, and a check that could not run.
"""
import ast
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
GUARD = os.path.join(HERE, "guard.py")
ROW_HEAD = "  merge-checks "  # a rule row starts at column 2 of the docstring
ROW_WRAP = " " * 10  # a wrapped line of a rule row starts at column 23; the next row starts at column 2


def merge_checks_row(path=GUARD):
    """The merge-checks row of the rule table in the guard's module docstring, its wrapped lines joined with spaces,
    or None when the row is not there. The docstring is read raw so the row keeps its indent."""
    with open(path, encoding="utf-8") as f:
        doc = ast.get_docstring(ast.parse(f.read(), filename=path), clean=False) or ""
    lines = doc.splitlines()
    for i, line in enumerate(lines):
        if line.startswith(ROW_HEAD):
            parts = [line.strip()]
            for more in lines[i + 1:]:
                if not more.startswith(ROW_WRAP) or not more.strip():
                    break
                parts.append(more.strip())
            return " ".join(parts)
    return None


class MergeChecksRowTest(unittest.TestCase):
    def test_row_names_own_head_refusals_and_not_another_ready_pr(self):
        row = merge_checks_row()
        self.assertIsNotNone(row, "the rule table of hooks/guard.py has no merge-checks row")
        self.assertNotIn("another ready PR", row, "the merge-checks row names another ready PR as a refusal")
        self.assertIn("pending or red", row, "the merge-checks row no longer names a check pending or red on the head")
        self.assertIn("could not run", row, "the merge-checks row no longer names a check that could not run")


if __name__ == "__main__":
    unittest.main(verbosity=2)
