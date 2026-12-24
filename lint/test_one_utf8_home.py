#!/usr/bin/env python3
"""Cases for the one-home UTF-8 check, lint/check_one_utf8_home.py.

    python3 lint/test_one_utf8_home.py

Incident: bin/red-run crashed on a cp1252 pipe because each bin tool kept its own stream switch (decision
`one-utf8-stream-function`). Each case reads the check's own code, so a mutant of that file turns the matching case red.
"""
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_one_utf8_home as chk  # noqa: E402  the check under test

CALL = chk.HELPER_FN


def hits(src, kind="bin", rel="bin/tool"):
    found, why = chk.scan(rel, kind, src.encode("utf-8"))
    assert why is None, why
    return found


class Rules(unittest.TestCase):
    def test_own_reconfigure_with_encoding_fails(self):
        self.assertEqual(len(hits("import sys\nsys.stdout.reconfigure(encoding='utf-8')\nu.%s()\n" % CALL)), 1)

    def test_own_reconfigure_with_errors_fails(self):
        self.assertEqual(len(hits("import sys\nsys.stdout.reconfigure(errors='replace')\nu.%s()\n" % CALL, kind="py")), 1)

    def test_line_buffering_is_not_an_encoding_switch(self):
        self.assertEqual(hits("import sys\nsys.stdout.reconfigure(line_buffering=True)\n", kind="py"), [])

    def test_a_string_or_comment_is_not_a_call(self):
        self.assertEqual(hits("# x.reconfigure(encoding='utf-8')\ns = \"x.reconfigure(encoding='utf-8')\"\n", kind="py"), [])

    def test_bin_tool_without_the_helper_fails(self):
        self.assertEqual(len(hits("import sys\nprint('x')\n")), 1)

    def test_bin_tool_with_the_helper_passes(self):
        self.assertEqual(hits("import utf8_streams\nutf8_streams.%s(errors='replace')\n" % CALL), [])

    def test_marker_with_a_reason_excuses_rule_2_only(self):
        self.assertEqual(hits("# utf8-home: shim\nprint('x')\n"), [])
        self.assertEqual(len(hits("# utf8-home:\nprint('x')\n")), 1)
        self.assertEqual(len(hits("# utf8-home: shim\nsys.stdout.reconfigure(encoding='x')\n")), 1)

    def test_splat_reconfigure_fails_so_a_pasted_helper_fails(self):
        with open(os.path.join(chk.ROOT, chk.HELPER_FILE), encoding="utf-8") as f:
            pasted = f.read() + "\n%s()\n" % CALL
        self.assertEqual(len(hits(pasted)), 1)
        self.assertEqual(len(hits("s.reconfigure(**kw)\n", kind="py")), 1)

    def test_a_marker_inside_a_string_excuses_nothing(self):
        self.assertEqual(len(hits('"""\n# utf8-home: not a comment\n"""\nprint(1)\n')), 1)

    def test_non_bin_file_needs_no_call(self):
        self.assertEqual(hits("print('x')\n", kind="py"), [])

    FOLDERS = ("merge/tool.py", "janitor/tool.py", "skills/waiting-page/tool.py", "actions/code-check/tool.py", ".github/scripts/tool.py", "testing/tool.py")

    def test_a_merge_file_with_a_main_guard_needs_the_call(self):
        for rel in self.FOLDERS:  # the scope is every file with a guard, wherever it sits
            with self.subTest(rel=rel):
                self.assertEqual(len(hits("print(1)\nif __name__ == '__main__':\n    main()\n", kind="py", rel=rel)), 1)
                self.assertEqual(hits("import utf8_streams\nif __name__ == '__main__':\n    utf8_streams.%s()\n" % CALL, kind="py", rel=rel), [])
                self.assertEqual(hits("# utf8-home: a copy with no repo beside it\nif __name__ == '__main__':\n    main()\n", kind="py", rel=rel), [])

    def test_the_guard_core_alias_is_the_helper(self):
        self.assertEqual(hits("def main():\n    guard._%s()\nif __name__ == '__main__':\n    main()\n" % CALL, kind="py", rel="hooks/tool.py"), [])

    def test_a_merge_file_without_a_main_guard_needs_no_call(self):
        for rel in self.FOLDERS:
            with self.subTest(rel=rel):
                self.assertEqual(hits("print(1)\ns = '__main__'\n", kind="py", rel=rel), [])
                self.assertEqual(hits("def f():\n    if __name__ == '__main__':\n        pass\n", kind="py", rel=rel), [])

    def test_merge_is_in_scope(self):
        for rel in self.FOLDERS:
            with self.subTest(rel=rel):
                self.assertEqual(chk.product_kind(rel, b""), "py")
        self.assertEqual(chk.product_kind(".github/scripts/ci-run", b"#!/usr/bin/env python3\n"), "py")
        self.assertIsNone(chk.product_kind(".github/scripts/ci-scope.sh", b"#!/bin/bash\n"))
        self.assertIsNone(chk.product_kind("merge/test_merge.py", b""))
        self.assertIsNone(chk.product_kind("janitor/test_sweep.py", b""))

    def test_unparsable_file_is_unknown(self):
        self.assertIsNotNone(chk.scan("bin/x", "bin", b"def (:\n")[1])

    def test_kinds(self):
        self.assertEqual(chk.product_kind("bin/tool", b"#!/usr/bin/env python3\n"), "bin")
        self.assertIsNone(chk.product_kind("bin/tool", b"#!/bin/sh\n"))
        self.assertEqual(chk.product_kind("hooks/a.py", b""), "py")
        self.assertIsNone(chk.product_kind("hooks/test_a.py", b""))
        self.assertIsNone(chk.product_kind(chk.HELPER_FILE, b""))
        self.assertEqual(chk.product_kind("docs/a.py", b""), "py")  # the scope is every tracked Python file, in any folder
        self.assertIsNone(chk.product_kind("docs/a.md", b""))


class Repo(unittest.TestCase):
    def test_this_repo_passes(self):
        done = subprocess.run([sys.executable, os.path.join(HERE, "check_one_utf8_home.py")], capture_output=True, text=True, encoding="utf-8")  # nowindow: a test child
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertTrue(done.stdout.startswith("check_one_utf8_home: PASS"), done.stdout)

    def test_a_bad_argument_is_unknown(self):
        self.assertEqual(chk.main(["--nope"]), 2)


if __name__ == "__main__":
    unittest.main()
