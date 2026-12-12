#!/usr/bin/env python3
"""Fixture and repo cases for the no-window check, lint/check_no_window_spawn.py.

    python3 lint/test_no_window_spawn.py [-v]

The scanner and the check's rules, offences and markers are documented in lint/check_no_window_spawn.py, and this file
imports them from there. PythonFixtures and JavaScriptFixtures feed the scanner one source at a time, ProductFileKinds
pins which files are product, RepoScan runs the scan on this repo, and CheckExit runs the check's command line on temp
repos for its exit codes and first line. Each case reads the check's own code, so a mutant of that file turns the matching
case red.

Incident: owner report that console windows keep popping into the foreground on Windows when helper programs (hooks,
mods, tools) start a child process.
"""
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from check_no_window_spawn import HELPER, js_scan, product_kind, py_scan, report, scan_repo  # noqa: E402  the one home of the scanner
import _test_temp  # noqa: E402  test-temp-standard: the run folder's one home (lint/_test_temp.py)
CHECK = os.path.join(HERE, "check_no_window_spawn.py")


def py_hits(src, rel="hooks/fixture.py"):
    hits, err = py_scan(rel, src.encode("utf-8"))
    if err:
        raise AssertionError(err)
    return hits


def js_hits(src, rel="mods/fixture/hook.mjs"):
    hits, err = js_scan(rel, src.encode("utf-8"))
    if err:
        raise AssertionError(err)
    return hits


IMPORT_EXEC = 'import { execSync } from "node:child_process";\n'


class PythonFixtures(unittest.TestCase):
    def test_raw_call_is_offence(self):
        self.assertEqual(py_hits("import subprocess\nsubprocess.run(['x'])\n"), [(2, "subprocess.run outside the no-window helper")])

    def test_creationflags_alone_is_still_offence(self):
        self.assertEqual(len(py_hits("import subprocess\nsubprocess.run(['x'], creationflags=0x08000000)\n")), 1)

    def test_helper_route_is_clean(self):
        self.assertEqual(py_hits("from hooks import _nowindow\n_nowindow.run(['x'])\n"), [])

    def test_module_alias_is_offence(self):
        self.assertEqual(len(py_hits("import subprocess as sp\nsp.Popen(['x'])\n")), 1)

    def test_from_import_alias_is_offence(self):
        self.assertEqual(len(py_hits("from subprocess import check_output as co\nco(['x'])\n")), 1)

    def test_lazy_import_inside_function_is_offence(self):
        self.assertEqual(len(py_hits("def f():\n    import subprocess\n    subprocess.check_call(['x'])\n")), 1)

    def test_names_that_are_not_spawns_are_clean(self):
        self.assertEqual(py_hits("import subprocess\nx = subprocess.DEVNULL\nraise subprocess.TimeoutExpired('x', 1)\n"), [])

    def test_other_objects_run_method_is_clean(self):
        self.assertEqual(py_hits("class R:\n    def run(self):\n        pass\nR().run()\nrunner.run(['x'])\n"), [])

    def test_marker_with_reason_on_line_above_excuses(self):
        self.assertEqual(py_hits("import subprocess\n# nowindow: needs a console (interactive)\nsubprocess.call(['x'])\n"), [])

    def test_marker_on_call_line_excuses(self):
        self.assertEqual(py_hits("import subprocess\nsubprocess.call(['x'])  # nowindow: needs a console\n"), [])

    def test_marker_without_reason_excuses_nothing(self):
        self.assertEqual(len(py_hits("import subprocess\n# nowindow:\nsubprocess.call(['x'])\n")), 1)

    def test_marker_inside_string_excuses_nothing(self):
        self.assertEqual(len(py_hits('import subprocess\nnote = "# nowindow: fake reason"\nsubprocess.call(["x"])\n')), 1)

    def test_comment_openers_inside_string_do_not_hide_the_defect(self):
        src = 'import subprocess\nurl = "http://a.test/#frag"; s = "# not a comment"; t = "/* not a comment"\nsubprocess.call(["x"])\n'
        self.assertEqual([line for line, _ in py_hits(src)], [3])

    def test_multiline_string_holding_a_call_is_clean(self):
        self.assertEqual(py_hits('import subprocess\nDOC = """\nsubprocess.run(["x"])\n"""\n'), [])

    def test_lone_quote_in_text_does_not_hide_the_defect(self):
        self.assertEqual([line for line, _ in py_hits("import subprocess\nnote = \"Don't\"\nsubprocess.run(['x'])\n")], [3])

    def test_helper_file_itself_is_exempt(self):
        hits, err = py_scan(HELPER, b"import subprocess\nsubprocess.run(['x'])\n")
        self.assertEqual((hits, err), ([], None))

    def test_unparseable_file_is_unknown_not_clean(self):
        hits, err = py_scan("hooks/broken.py", b"def (:\n")
        self.assertIsNotNone(err)
        self.assertTrue(err.startswith("UNKNOWN hooks/broken.py"))


class JavaScriptFixtures(unittest.TestCase):
    def test_unhidden_call_is_offence(self):
        self.assertEqual(js_hits(IMPORT_EXEC + 'execSync("x");\n'), [(2, "child_process.execSync without windowsHide: true")])

    def test_inline_windows_hide_is_clean(self):
        self.assertEqual(js_hits(IMPORT_EXEC + 'execSync("x", { windowsHide: true });\n'), [])

    def test_windows_hide_false_is_offence(self):
        self.assertEqual(len(js_hits(IMPORT_EXEC + 'execSync("x", { windowsHide: false });\n')), 1)

    def test_options_held_in_a_variable_is_offence(self):
        self.assertEqual(len(js_hits(IMPORT_EXEC + 'const o = { windowsHide: true };\nexecSync("x", o);\n')), 1)

    def test_renamed_import_is_offence(self):
        self.assertEqual(len(js_hits('import { exec as run } from "node:child_process";\nrun("x");\n')), 1)

    def test_namespace_import_member_calls(self):
        src = 'import * as cp from "node:child_process";\ncp.spawnSync("x", [], { windowsHide: true });\ncp.spawnSync("y");\n'
        self.assertEqual([line for line, _ in js_hits(src)], [3])

    def test_require_destructure_is_offence(self):
        self.assertEqual(len(js_hits('const { spawn } = require("child_process");\nspawn("x");\n')), 1)

    def test_require_member_call_is_offence(self):
        self.assertEqual(len(js_hits('require("node:child_process").execFileSync("x");\n')), 1)

    def test_local_exec_without_child_process_import_is_clean(self):
        self.assertEqual(js_hits('function exec(c) { return c; }\nexec("x");\n'), [])

    def test_regex_exec_is_clean(self):
        src = 'import { spawnSync } from "node:child_process";\nconst m = /x/.exec(s);\nspawnSync("x", { windowsHide: true });\n'
        self.assertEqual(js_hits(src), [])

    def test_marker_line_above_excuses(self):
        self.assertEqual(js_hits(IMPORT_EXEC + "// nowindow: needs a console (interactive)\nexecSync(\"x\");\n"), [])

    def test_block_marker_excuses(self):
        self.assertEqual(js_hits(IMPORT_EXEC + "/* nowindow: needs a console */\nexecSync(\"x\");\n"), [])

    def test_marker_without_reason_excuses_nothing(self):
        self.assertEqual(len(js_hits(IMPORT_EXEC + "// nowindow:\nexecSync(\"x\");\n")), 1)

    def test_marker_inside_string_excuses_nothing(self):
        self.assertEqual([line for line, _ in js_hits(IMPORT_EXEC + 'const s = "// nowindow: fake reason";\nexecSync("x");\n')], [3])

    def test_line_comment_opener_in_string_then_defect(self):
        self.assertEqual([line for line, _ in js_hits(IMPORT_EXEC + 'const u = "http://a.test/"; execSync("x");\n')], [2])

    def test_block_comment_opener_in_string_then_defect(self):
        self.assertEqual([line for line, _ in js_hits(IMPORT_EXEC + 'const s = "/* not a comment"; execSync("x");\n')], [2])

    def test_hash_in_string_then_defect(self):
        self.assertEqual([line for line, _ in js_hits(IMPORT_EXEC + 'const h = "# not a comment"; execSync("x");\n')], [2])

    def test_multiline_template_holding_a_call_is_clean_but_the_real_call_is_flagged(self):
        src = (IMPORT_EXEC + "const t = `first line\nexecSync(\"x\", { windowsHide: true })\nlast line`;\n"
               + 'execSync("y");\n')
        self.assertEqual([line for line, _ in js_hits(src)], [5])

    def test_template_interpolation_with_braces_and_quotes(self):
        src = IMPORT_EXEC + 'const t = `a ${ "}" } b`;\nexecSync("y", { windowsHide: true });\n'
        self.assertEqual(js_hits(src), [])

    def test_lone_quote_in_string_does_not_hide_the_defect(self):
        self.assertEqual([line for line, _ in js_hits(IMPORT_EXEC + 'const q = "<p>Don\'t</p>";\nexecSync("x");\n')], [3])

    def test_lone_quote_in_comment_does_not_hide_the_defect(self):
        self.assertEqual([line for line, _ in js_hits(IMPORT_EXEC + "// Don't do this\nexecSync(\"x\");\n")], [3])

    def test_regex_literal_holding_a_quote_does_not_hide_the_defect(self):
        self.assertEqual([line for line, _ in js_hits(IMPORT_EXEC + 'const r = /"/;\nexecSync("x");\n')], [3])


class ProductFileKinds(unittest.TestCase):
    def head(self, first):
        return lambda rel: first

    def test_test_files_are_not_product(self):
        for rel in ("hooks/test_guard.py", "hooks/case_runner_test.py", "lint/conftest.py",
                    "actions/stamp/test_stamp.mjs", "mods/decision-watch/decision-watch.test.mjs"):
            with self.subTest(rel=rel):
                self.assertIsNone(product_kind(rel, self.head(b"")))

    def test_product_kinds(self):
        self.assertEqual(product_kind("hooks/guard.py", self.head(b"")), "py")
        self.assertEqual(product_kind("mods/session-board/hooks/receiver-state.mjs", self.head(b"")), "js")
        self.assertEqual(product_kind("actions/stamp/stamp.mjs", self.head(b"")), "js")

    def test_extensionless_python_by_shebang_only(self):
        self.assertEqual(product_kind("bin/verdict", self.head(b"#!/usr/bin/env python3\n")), "py")
        self.assertIsNone(product_kind("bin/rm", self.head(b"#!/bin/sh\n")))
        self.assertIsNone(product_kind("skills/impeccable/scripts/impeccable", self.head(b"#!/bin/sh\n")))

    def test_js_outside_mods_and_actions_is_not_product(self):
        self.assertIsNone(product_kind("skills/impeccable/scripts/live-browser.js", self.head(b"")))


class RepoScan(unittest.TestCase):
    def test_product_files_start_no_console_window(self):
        scanned, found, unknown = scan_repo()
        for rel in ("hooks/guard.py", "bin/verdict", "actions/stamp/stamp.mjs",
                    "mods/session-board/hooks/receiver-state.mjs"):
            self.assertIn(rel, scanned, "scan did not read %s" % rel)
        self.assertNotIn("hooks/test_guard.py", scanned)
        self.assertEqual(unknown, [], "files the scan could not read: " + "; ".join(unknown))
        self.assertEqual(found, {}, report(found))



RUN_FOLDER = None  # set by setUpModule: every temp repo of CheckExit is made under it


def setUpModule():
    global RUN_FOLDER
    RUN_FOLDER = _test_temp.run_folder()


def tearDownModule():
    if RUN_FOLDER and os.path.isdir(RUN_FOLDER):
        _test_temp.rmtree_quiet(RUN_FOLDER)


def git_repo(files):
    """A git repo under this run's folder whose tracked files are `files` ({path: text}). Returns its path."""
    root = tempfile.mkdtemp(prefix="nowindow-", dir=RUN_FOLDER)
    for rel, text in files.items():
        path = os.path.join(root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
    subprocess.run(["git", "-C", root, "init", "-q"], check=True, capture_output=True)
    subprocess.run(["git", "-C", root, "add", "-A"], check=True, capture_output=True)
    return root


def check_run(*args):
    """(exit code, output lines) of the check's command line. The caller's GIT_* variables are stripped, so git reads the
    --root folder and nothing else."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    done = subprocess.run([sys.executable, CHECK, *args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                          env=env, timeout=120)
    return done.returncode, (done.stdout + done.stderr).splitlines()


class CheckExit(unittest.TestCase):
    """The check's exit codes and first line: 0 PASS, 1 FAIL, 2 UNKNOWN, and `check_no_window_spawn: PASS|FAIL|UNKNOWN: ...` first."""

    def assert_first_line(self, lines, verdict):
        first = lines[0] if lines else ""
        self.assertTrue(first.startswith("check_no_window_spawn: %s: " % verdict), "first line is %r, want %s" % (first, verdict))

    def test_clean_tree_exits_0_with_a_pass_line(self):
        code, lines = check_run("--root", git_repo({"hooks/ok.py": "import os\n"}))
        self.assertEqual(code, 0, "\n".join(lines))
        self.assert_first_line(lines, "PASS")

    def test_an_offence_exits_1_with_a_fail_line(self):
        code, lines = check_run("--root", git_repo({"hooks/bad.py": "import subprocess\nsubprocess.run(['x'])\n"}))
        self.assertEqual(code, 1, "\n".join(lines))
        self.assert_first_line(lines, "FAIL")

    def test_an_unreadable_root_exits_2_unknown(self):
        code, lines = check_run("--root", os.path.join(RUN_FOLDER, "no-such-folder"))
        self.assertEqual(code, 2, "\n".join(lines))
        self.assert_first_line(lines, "UNKNOWN")

    def test_an_empty_tree_exits_2_unknown(self):
        code, lines = check_run("--root", git_repo({}))
        self.assertEqual(code, 2, "\n".join(lines))
        self.assert_first_line(lines, "UNKNOWN")

    def test_a_product_file_that_does_not_parse_exits_2_unknown(self):
        code, lines = check_run("--root", git_repo({"hooks/ok.py": "import os\n", "hooks/broken.py": "def (:\n"}))
        self.assertEqual(code, 2, "\n".join(lines))
        self.assert_first_line(lines, "UNKNOWN")

    def test_a_tracked_file_that_cannot_be_read_is_unknown_under_its_own_name(self):
        """git still lists a file deleted from the disk, so its read fails. That failure is the file's UNKNOWN, named by its
        path, not a failure of the git listing."""
        root = git_repo({"hooks/ok.py": "import os\n", "hooks/gone.py": "import os\n"})
        os.remove(os.path.join(root, "hooks", "gone.py"))
        code, lines = check_run("--root", root)
        self.assertEqual(code, 2, "\n".join(lines))
        self.assert_first_line(lines, "UNKNOWN")
        self.assertTrue(any(line.startswith("UNKNOWN hooks/gone.py: ") for line in lines),
                        "the failed read is not labelled as hooks/gone.py's UNKNOWN: %r" % lines)


if __name__ == "__main__":
    unittest.main()
