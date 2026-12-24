#!/usr/bin/env python3
"""Cases for hooks/cmdline_chunks.py: a long argument list is cut into chunks that each fit one Windows command line.

Run: python3 hooks/test_cmdline_chunks.py -v

A chunk's size is the line Python hands CreateProcess, `subprocess.list2cmdline(prefix + chunk)`, so every case measures that
string and never a count of its own. The limit is read through `cmdline_chunks.command_line_limit()`, the home of the row
`windows-cmdline-chars`. The limit-row cases run the module in a child process with `-I`, beside a copy of limits.py and a
fixture limits.json in a run folder, so the real file is never read and no sibling module leaks in. Standard library only.
"""
import json
import os
import shutil
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lint"))
import _test_temp  # noqa: E402  test-temp-standard: one run folder per test run (lint/_test_temp.py)

sys.path.insert(0, HERE)
import cmdline_chunks  # noqa: E402  the module under test

RUN_DIR = _test_temp.run_folder()
ROW = "windows-cmdline-chars"
PREFIX = ["ruff", "check", "--force-exclude"]


def line(prefix, chunk):
    return len(subprocess.list2cmdline([str(a) for a in list(prefix) + list(chunk)]))


def paths(count, template="services/billing/module_%04d/handlers/file_%04d.py"):
    return [template % (i // 10, i) for i in range(count)]


class CutCase(unittest.TestCase):
    def test_1100_paths_are_cut_into_lines_that_fit_in_order(self):
        items = paths(1100)
        limit = cmdline_chunks.command_line_limit()
        out = cmdline_chunks.chunks(PREFIX, items)
        self.assertGreater(len(out), 1, "1,100 paths took one chunk")
        self.assertEqual([p for c in out for p in c], items, "a path was dropped, repeated or reordered")
        self.assertLess(max(line(PREFIX, c) for c in out), limit)

    def test_a_chunk_is_filled_not_cut_short(self):  # control against a cut that makes one chunk per item
        items = paths(1100)
        out = cmdline_chunks.chunks(PREFIX, items)
        self.assertLessEqual(len(out), 3, "1,100 paths of about 56 characters need two chunks, not %d" % len(out))

    def test_a_short_list_is_one_chunk(self):  # control
        self.assertEqual(cmdline_chunks.chunks(PREFIX, ["a.py", "b.py"]), [["a.py", "b.py"]])

    def test_paths_with_spaces_are_counted_with_their_quotes(self):
        # list2cmdline wraps an argument that holds a space in quotes, two characters more than its text.
        items = paths(1100, "my services/billing module_%04d/handlers/file_%04d.py")
        limit = cmdline_chunks.command_line_limit()
        out = cmdline_chunks.chunks(PREFIX, items)
        self.assertLess(max(line(PREFIX, c) for c in out), limit, "a quoted path was counted at its bare length")
        self.assertEqual([p for c in out for p in c], items)

    def test_the_launcher_and_flags_are_counted(self):
        prefix = ["C:/" + "p" * 6000 + "/ruff.exe", "check"]
        items = paths(1100)
        limit = cmdline_chunks.command_line_limit()
        out = cmdline_chunks.chunks(prefix, items)
        self.assertLess(max(line(prefix, c) for c in out), limit, "the prefix was left out of the count")
        self.assertEqual([p for c in out for p in c], items)

    def test_slack_leaves_room_under_the_limit(self):
        items = paths(1100)
        limit = cmdline_chunks.command_line_limit()
        out = cmdline_chunks.chunks(PREFIX, items, slack=1000)
        self.assertLess(max(line(PREFIX, c) for c in out), limit - 1000)
        self.assertEqual([p for c in out for p in c], items)


class EdgeCase(unittest.TestCase):
    def test_no_items_give_no_chunks(self):
        self.assertEqual(cmdline_chunks.chunks(PREFIX, []), [])

    def test_an_item_too_long_for_any_line_gets_a_chunk_of_its_own(self):
        limit = cmdline_chunks.command_line_limit()
        huge = "h" * (limit + 10)
        self.assertEqual(cmdline_chunks.chunks(["x"], ["a", huge, "b"]), [["a"], [huge], ["b"]])

    def test_an_item_too_long_at_the_head_makes_no_empty_chunk(self):
        huge = "h" * (cmdline_chunks.command_line_limit() + 10)
        self.assertEqual(cmdline_chunks.chunks(["x"], [huge, "a"]), [[huge], ["a"]])

    def test_a_line_of_exactly_the_limit_minus_one_fits_and_one_more_does_not(self):
        # The limit counts the terminating NUL, so the longest line is limit - 1 characters.
        limit = cmdline_chunks.command_line_limit()
        a, fits = "a" * 10, "b" * (limit - 14)  # "x" + " " + a + " " + b is limit - 1 characters
        self.assertEqual(line(["x"], [a, fits]), limit - 1)
        self.assertEqual(cmdline_chunks.chunks(["x"], [a, fits]), [[a, fits]])
        over = fits + "b"
        self.assertEqual(line(["x"], [a, over]), limit)
        self.assertEqual(cmdline_chunks.chunks(["x"], [a, over]), [[a], [over]])


class LimitRowCase(unittest.TestCase):
    """command_line_limit reads the row; any failure to read it gives the fallback, 32,767."""

    def folder(self, name, row_value=None, with_limits_py=True, with_row=True):
        path = os.path.join(RUN_DIR, name)
        os.makedirs(path)
        shutil.copy(os.path.join(HERE, "cmdline_chunks.py"), path)
        if with_limits_py:
            shutil.copy(os.path.join(HERE, "limits.py"), path)
            with open(os.path.join(HERE, "limits.json"), encoding="utf-8") as handle:
                data = json.load(handle)
            data["rows"] = [r for r in data["rows"] if r["id"] != ROW or with_row]
            for r in data["rows"]:
                if r["id"] == ROW and row_value is not None:
                    r["value"] = row_value
            with open(os.path.join(path, "limits.json"), "w", encoding="utf-8") as handle:
                json.dump(data, handle)
        return path

    def limit_in(self, path):
        code = "import sys; sys.path.insert(0, %r); import cmdline_chunks; print(cmdline_chunks.command_line_limit())" % path
        done = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, cwd=path)
        self.assertEqual(done.returncode, 0, done.stderr)
        return int(done.stdout)

    def test_the_value_of_the_row_is_the_limit(self):
        self.assertEqual(self.limit_in(self.folder("row-5000", row_value=5000)), 5000)

    def test_a_missing_row_gives_the_fallback(self):
        self.assertEqual(self.limit_in(self.folder("no-row", with_row=False)), cmdline_chunks.FALLBACK_LIMIT)

    def test_a_missing_limits_reader_gives_the_fallback(self):
        self.assertEqual(self.limit_in(self.folder("no-reader", with_limits_py=False)), cmdline_chunks.FALLBACK_LIMIT)

    def test_a_limits_file_that_is_not_json_gives_the_fallback(self):
        path = self.folder("bad-json")
        with open(os.path.join(path, "limits.json"), "w", encoding="utf-8") as handle:
            handle.write("{not json")
        self.assertEqual(self.limit_in(path), cmdline_chunks.FALLBACK_LIMIT)

    def test_the_fallback_is_the_value_of_the_live_row(self):  # the pair is the one allowed copy: keep it equal to its home
        self.assertEqual(cmdline_chunks.FALLBACK_LIMIT, cmdline_chunks.command_line_limit())


if __name__ == "__main__":
    unittest.main()
