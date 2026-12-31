#!/usr/bin/env python3
"""Cases for the one-home check, lint/check_one_home.py.

    python3 lint/test_one_home.py

Incidents: bin/red-run crashed on a cp1252 pipe because each bin tool kept its own stream switch (decision
`one-utf8-stream-function`). "Is this process running" and "is this a cloud session" were each built many times,
each copy with its own faults (decision `tool-names-one-table`). Each case reads the check's own code, so a mutant of that file turns the matching case red.
"""
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_one_home as chk  # noqa: E402  the check under test
import _test_temp  # noqa: E402,F401  drops the caller's MAILBOX_REPO, so no run reaches the real mail repo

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


LIVENESS = ("hooks/_nowindow.py", "pid_running")
CLOUD = ("hooks/shared_names.py", "is_cloud")
KILL = "import os\nos.kill(pid, 0)\n"
READ = "import os\nx = os.environ.get('CLAUDE_CODE_REMOTE')\n"
CLOUD_READS = (
    "x = os.environ['CLAUDE_CODE_REMOTE']",
    "x = os.environ.get('CLAUDE_CODE_REMOTE')",
    "x = os.environ.get('CLAUDE_CODE_REMOTE', '')",
    "x = os.getenv('CLAUDE_CODE_REMOTE')",
    "x = env.get('CLAUDE_CODE_REMOTE')",
    "x = env['CLAUDE_CODE_REMOTE']",
    "x = (case.get('env') or {}).get('CLAUDE_CODE_REMOTE')",
    "x = 'CLAUDE_CODE_REMOTE' in os.environ",
    "x = 'CLAUDE_CODE_REMOTE' not in os.environ",
)


def product(src, rel="hooks/tool.py"):
    """Offences of a product file with no entry point, so only the raw-call rules and UTF-8 rule 1 can speak."""
    return hits(src, kind="py", rel=rel)


class RawCalls(unittest.TestCase):
    def assert_one(self, found, line, home):
        self.assertEqual(len(found), 1, "the raw call is not flagged once: %r" % found)
        self.assertIn("hooks/tool.py:%d:" % line, found[0], "the refusal does not name the call's place")
        self.assertIn(home[0], found[0], "the refusal does not name the home file")
        self.assertIn(home[1], found[0], "the refusal does not name the home's function")
        self.assertIn("# system-home:", found[0], "the refusal does not show the marker form")

    def test_a_signal_zero_kill_is_refused(self):
        self.assert_one(product(KILL), 2, LIVENESS)

    def test_each_read_of_the_cloud_variable_is_refused(self):
        for src in CLOUD_READS:
            with self.subTest(src=src):
                self.assert_one(product("import os\n%s\n" % src), 2, CLOUD)

    def test_each_home_may_make_its_own_call_only(self):
        self.assertEqual(product(KILL, rel=LIVENESS[0]), [], "the liveness home is refused its own call")
        self.assertEqual(product(READ, rel=CLOUD[0]), [], "the cloud home is refused its own read")
        self.assertEqual(len(product(KILL, rel=CLOUD[0])), 1, "the cloud home may not probe a process")
        self.assertEqual(len(product(READ, rel=LIVENESS[0])), 1, "the liveness home may not read the cloud variable")

    def test_a_marker_with_a_reason_on_the_line_or_above_excuses_the_call(self):
        for src in ("import os\nos.kill(pid, 0)  # system-home: a copy with no repo beside it\n",
                    "import os\n# system-home: a copy with no repo beside it\nos.kill(pid, 0)\n",
                    "def f():\n    # system-home: a case's own env dict\n    return env.get('CLAUDE_CODE_REMOTE')\n"):
            with self.subTest(src=src):
                self.assertEqual(product(src), [])

    def test_a_marker_that_does_not_qualify_excuses_nothing(self):
        for src in ("import os\nos.kill(pid, 0)  # system-home:\n",
                    "import os\n# system-home:   \nos.kill(pid, 0)\n",
                    "# system-home: two lines up\nimport os\nos.kill(pid, 0)\n",
                    "s = '''\n# system-home: inside a string'''\nos.kill(pid, 0)\n",
                    "s = '# system-home: inside a string'; os.kill(pid, 0)\n",
                    "import os\n# utf8-home: the other rule's marker\nos.kill(pid, 0)\n"):
            with self.subTest(src=src):
                self.assertEqual(len(product(src)), 1)

    def test_the_system_marker_does_not_excuse_a_reconfigure(self):
        self.assertEqual(len(product("s.reconfigure(encoding='x')  # system-home: not this rule\n")), 1)

    def test_a_write_a_removal_and_a_bare_name_are_no_read(self):
        for src in ("env['CLAUDE_CODE_REMOTE'] = 'true'",
                    "os.environ.pop('CLAUDE_CODE_REMOTE', None)",
                    "del os.environ['CLAUDE_CODE_REMOTE']",
                    "env = {'CLAUDE_CODE_REMOTE': 'true'}",
                    "QUEUE_VARS = ('CI', 'CLAUDE_CODE_REMOTE', 'COMPILE_SLOTS')",
                    "x = os.environ.get('CLAUDE_CODE_REMOTE_SESSION_ID')",
                    "x = 'CLAUDE_CODE_REMOTE_SESSION_ID' in os.environ"):
            with self.subTest(src=src):
                self.assertEqual(product("import os\n%s\n" % src), [])

    def test_other_signals_and_system_tests_are_not_flagged(self):
        src = ("import os, signal, sys\nos.kill(pid, sig)\nos.kill(pid, signal.SIGTERM)\nos.kill(pid, 9)\n"
               "x = os.name == 'nt' or sys.platform == 'darwin'\nos.replace(a, b)\n")
        self.assertEqual(product(src), [])

    def test_a_test_folder_is_out_of_scope(self):
        src = "def f():\n    os.kill(pid, 0)\n    return env.get('CLAUDE_CODE_REMOTE')\n"
        for rel in ("tests/guard/s00000-x.py", "testing/x.py"):
            with self.subTest(rel=rel):
                self.assertEqual(product(src, rel=rel), [])
        self.assertEqual(len(product(src, rel="lint/_test_x.py")), 2, "control: a file outside both folders is refused twice")

    def test_a_call_named_in_text_is_not_a_call(self):
        for src in ("# os.kill(pid, 0) and os.environ['CLAUDE_CODE_REMOTE']\n",
                    'def f():\n    """os.kill(pid, 0) is CTRL_C_EVENT here"""\n',
                    's = "# os.kill(pid, 0)"\n',
                    's = "/* // os.getenv(\'CLAUDE_CODE_REMOTE\')"\n',
                    "s = '''\nos.kill(pid, 0)\n# os.environ.get('CLAUDE_CODE_REMOTE')\n'''\n",
                    's = "don\'t os.kill(pid, 0)"\n'):
            with self.subTest(src=src):
                self.assertEqual(product(src), [])

    def test_a_call_after_a_lone_quote_is_still_refused(self):
        self.assertEqual(len(product('s = "don\'t"\nos.kill(pid, 0)\n')), 1)


class Repo(unittest.TestCase):
    def test_this_repo_passes(self):
        done = subprocess.run([sys.executable, chk.__file__], capture_output=True, text=True, encoding="utf-8")  # nowindow: a test child
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertTrue(done.stdout.startswith("check_one_home: PASS"), done.stdout)

    def test_a_bad_argument_is_unknown(self):
        self.assertEqual(chk.main(["--nope"]), 2)


if __name__ == "__main__":
    unittest.main()
