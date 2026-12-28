#!/usr/bin/env python3
"""Fixture and repo cases for the no-window check, lint/check_no_window_spawn.py.

    python3 lint/test_no_window_spawn.py [-v]

The scanner and the check's rules, offences and markers are documented in lint/check_no_window_spawn.py, and this file
imports them from there. PythonFixtures and JavaScriptFixtures feed the scanner one source at a time,
PowerShellRows, VbaRows and PythonStringRows hold one row per fixture and trap of the PowerShell, VBA and Python-string
scans, ScanCli runs the command line's --scope, ProductFileKinds pins which files are product, RepoScan runs
the scan on this repo, and CheckExit runs the check's command line on temp repos for its exit codes and first line. Each case reads the check's own code, so a mutant of that file turns the matching
case red.

Incident: owner report that console windows keep popping into the foreground on Windows when helper programs (hooks,
mods, tools) start a child process.
"""
import inspect
import os
import re
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_no_window_spawn as scan_module  # noqa: E402  the module object: the PowerShell, VBA and string scans are read off it by name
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

    def test_marker_word_must_stand_alone(self):
        self.assertEqual(len(py_hits("import subprocess\n# my-nowindow: needs a console\nsubprocess.call(['x'])\n")), 1)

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

    def test_marker_word_must_stand_alone(self):
        self.assertEqual(len(js_hits(IMPORT_EXEC + "// my-nowindow: needs a console\nexecSync(\"x\");\n")), 1)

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


def body(lines, eol="\n"):
    """The fixture's text: each line ends in eol. No lines is the empty file."""
    return eol.join(lines) + eol if lines else ""


def first_line(text):
    lines = (text or "").strip().splitlines()
    return lines[0] if lines else ""


class RowCase(unittest.TestCase):
    """Rows of the PowerShell, VBA and Python-string scans, which live in lint/check_no_window_spawn.py beside py_scan and js_scan."""

    def scan_fn(self, name):
        fn = getattr(scan_module, name, None)
        if fn is None:
            self.fail("lint/check_no_window_spawn.py has no %s()" % name)
        return fn


HARNESS_FORM = [  # the harness's own WMI start (excel_harness.ps1, the Win32_ProcessStartup form): a clean start
    "        $startup = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ ShowWindow = [uint16]0 }",
    "        $r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -ErrorAction Stop -Arguments @{",
    "            CommandLine = $cmd; CurrentDirectory = (Get-Location).ProviderPath; ProcessStartupInformation = $startup }",
]

# Rows of the PowerShell, VBA and Python-string scans. Each row: (name, lines, the line numbers the scan must name, eol).
# A row with no line numbers is a clean fixture. The rows are the excel-ui-kit's tests/test_check_hidden_starts.py fixtures,
# with its `foreground:` marker spelled `nowindow:`, plus the traps and marker-word rows the window check adds.
PS_ROWS = [
    # PowerShell that shows a window. Each is named on the line its statement begins on.
    ("red_ps_cim_incident",
     ['$r = Invoke-CimMethod Win32_Process -MethodName Create -Arguments @{CommandLine=$cmd}'], (1,)),
    ("red_ps_cim_multiline",
     ['$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{',
      '    CommandLine = $cmd; CurrentDirectory = (Get-Location).ProviderPath }'], (1,)),
    ("red_ps_cim_showwindow_1",
     ['$startup = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ ShowWindow = [uint16]1 }',
      '$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{',
      '    CommandLine = $cmd; ProcessStartupInformation = $startup }'], (2,)),
    ("red_ps_start_no_style",
     ["Start-Process -FilePath powershell -ArgumentList '-NoProfile', '-File', $script -PassThru"], (1,)),
    ("red_ps_start_minimized",
     ['Start-Process -FilePath notepad.exe -WindowStyle Minimized'], (1,)),
    ("red_ps_start_no_style_crlf",
     ['Start-Process -FilePath notepad.exe -PassThru'], (1,), "\r\n"),
    ("red_ps_start_last_line_long",
     ["$step%d = %d" % (i, i) for i in range(1, 2001)] + ['Start-Process notepad.exe'], (2001,)),
    ("red_ps_wmimethod_no_startup",
     ['$r = Invoke-WmiMethod -Class Win32_Process -Name Create -ArgumentList $cmd'], (1,)),
    ("red_ps_cmd_start",
     ['cmd /c start "" notepad.exe'], (1,)),
    ("red_ps_start_alias",
     ['start notepad.exe'], (1,)),
    ("red_ps_saps_alias",
     ['saps -FilePath notepad.exe -PassThru'], (1,)),
    ("red_ps_cim_showwindow_later_1",
     ['$s = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly', '$s.ShowWindow = 1',
      '$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine=$cmd; ProcessStartupInformation=$s}'],
     (3,)),
    ("red_ps_cim_showwindow_classname_later",
     ['$s = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly', '$s.ShowWindow = 0',
      '$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine=$cmd; ProcessStartupInformation=$s}'],
     (3,)),
    ("red_ps_empty_opt_in",
     ['Start-Process notepad.exe  # nowindow:'], (1,)),
    # PowerShell traps: a comment mark, a block opener, a lone quote, an opt-in or a comment opener inside a string, and a
    # start after a here-string closes. A string or comment is text; a real start after it is still named.
    ("red_ps_comment_mark_in_string",
     ['$label = "step # 2"; Start-Process notepad.exe'], (1,)),
    ("red_ps_nowindow_in_string",
     ['Start-Process notepad.exe -ArgumentList "# nowindow: not an opt-in"'], (1,)),
    ("red_ps_block_opener_in_string",
     ['$s = "<#"', 'Start-Process notepad.exe'], (2,)),
    ("red_ps_lone_quote_comment",
     ["# Don't wrap this one: it must stay visible.", 'Start-Process notepad.exe'], (2,)),
    ("red_ps_lone_quote_in_double_string",
     ['$msg = "Don\'t"', 'Start-Process notepad.exe'], (2,)),
    ("red_ps_double_slash_in_string",
     ['$u = "http://a.test/"; Start-Process notepad.exe'], (1,)),
    ("red_ps_block_comment_opener_in_string",
     ['$s = "/* not a comment"; Start-Process notepad.exe'], (1,)),
    ("red_ps_start_after_here_string",
     ["$body = @'", 'Start-Process calc.exe', "'@", 'Start-Process notepad.exe'], (4,)),
    ("red_ps_nowindow_word_must_stand_alone",
     ['Start-Process notepad.exe  # my-nowindow: a reason'], (1,)),
    # PowerShell that is hidden, opted in, or only text. Clean.
    ("ok_ps_harness_form", HARNESS_FORM, ()),
    ("ok_ps_start_hidden",
     ['Start-Process -FilePath powershell -WindowStyle Hidden -PassThru -ArgumentList $argList'], ()),
    ("ok_ps_start_no_new_window",
     ['Start-Process -FilePath notepad.exe -NoNewWindow -Wait'], ()),
    ("ok_ps_start_hidden_continued",
     ['$watch = Start-Process -FilePath powershell -PassThru `', "    -WindowStyle Hidden -ArgumentList @('-File', $script)"], ()),
    ("ok_ps_start_nowindow",
     ['Start-Process notepad.exe  # nowindow: the owner asked to see the file'], ()),
    ("ok_ps_cim_nowindow",
     ['$r = Invoke-CimMethod Win32_Process -MethodName Create -Arguments @{CommandLine=$cmd}  # nowindow: demo for the owner'], ()),
    ("ok_ps_comments_only",
     ['# Start-Process notepad.exe would show a window here.', '<#', 'Invoke-CimMethod Win32_Process -MethodName Create', '#>'], ()),
    ("ok_ps_here_string_text",
     ["$body = @'", 'Start-Process notepad.exe', 'Invoke-CimMethod Win32_Process -MethodName Create', "'@",
      'Set-Content -Path $f -Value $body'], ()),
    ("ok_ps_start_in_double_string",
     ['Write-Output "Start-Process notepad.exe"'], ()),
    ("ok_ps_empty", [], ()),
    ("ok_ps_cim_showwindow_same_line",
     ['$s = New-CimInstance -CimClass (Get-CimClass -ClassName Win32_ProcessStartup) -ClientOnly; $s.ShowWindow = 0',
      '$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine=$cmd; ProcessStartupInformation=$s}'],
     ()),
    ("ok_ps_cim_showwindow_next_line",
     ['$c = Get-CimClass -ClassName Win32_ProcessStartup', '$s = New-CimInstance -CimClass $c -ClientOnly', '$s.ShowWindow = 0',
      '$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{',
      '    CommandLine = $cmd; ProcessStartupInformation = $s }'], ()),
    ("ok_ps_cim_cmd_reg_hidden",
     ["$startup = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ ShowWindow = [uint16]0 }",
      "$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = 'cmd /c reg query HKCU > $log 2>&1'; ProcessStartupInformation = $startup }"],
     ()),
    ("ok_ps_start_splat_hidden",
     ["$sp = @{ FilePath = 'powershell'; ArgumentList = @('-File', $script); WindowStyle = 'Hidden'; PassThru = $true }",
      '$p = Start-Process @sp'], ()),
    ("ok_ps_start_hidden_continued_crlf",
     ['$watch = Start-Process -FilePath powershell -PassThru `', "    -WindowStyle Hidden -ArgumentList @('-File', $script)"], (),
     "\r\n"),
    ("ok_ps_start_hidden_value_continued",
     ['$w = Start-Process -FilePath powershell -PassThru -WindowStyle `', '    Hidden -ArgumentList $argList'], ()),
    ("ok_ps_wmimethod_hidden",
     ['$startup = ([wmiclass] "Win32_ProcessStartup").CreateInstance()', '$startup.ShowWindow = 0',
      '$r = Invoke-WmiMethod -Class Win32_Process -Name Create -ArgumentList $cmd, $null, $startup'], ()),
    ("ok_ps_start_alias_hidden",
     ['start -WindowStyle Hidden notepad.exe'], ()),
    ("ok_ps_start_word_not_command",
     ['$start = Get-Date', 'Start-Sleep -Seconds 1', "Write-Output 'start the job'", '$saps = 1'], ()),
]

VBA_ROWS = [
    # VBA that shows a window. Each is named on the line its Shell statement begins on.
    ("red_vba_normal_focus", ['pid = Shell("notepad.exe", vbNormalFocus)'], (1,)),
    ("red_vba_normal_nofocus", ['pid = Shell("notepad.exe", vbNormalNoFocus)'], (1,)),
    ("red_vba_maximized_focus", ['pid = Shell("notepad.exe", vbMaximizedFocus)'], (1,)),
    ("red_vba_minimized_nofocus",
     [r'pid = CLng(Shell("""" & Application.Path & "\EXCEL.EXE"" /x", vbMinimizedNoFocus))'], (1,)),
    ("red_vba_no_style", ['pid = Shell("notepad.exe")'], (1,)),
    ("red_vba_numeric_style", ['pid = Shell("notepad.exe", 4)'], (1,)),
    ("red_vba_continued", ['pid = Shell("notepad.exe", _', '    vbNormalFocus)'], (1,)),
    ("red_vba_lowercase", ['pid = shell("notepad.exe", vbnormalfocus)'], (1,)),
    # VBA traps: an apostrophe inside a string, a lone apostrophe in a comment, and an opt-in inside a string. A VBA string
    # has no lines of its own, so the trap set has no multi-line case here.
    ("red_vba_apostrophe_in_string", ['note = "a \' b": pid = Shell("notepad.exe", vbNormalFocus)'], (1,)),
    ("red_vba_lone_quote_comment",
     ["' Don't hide this one; the user wants to see it.", 'pid = Shell("notepad.exe", vbNormalFocus)'], (2,)),
    ("red_vba_nowindow_in_string",
     ['msg = "\' nowindow: not an opt-in": pid = Shell("notepad.exe", vbNormalFocus)'], (1,)),
    ("red_vba_nowindow_word_must_stand_alone",
     ["pid = Shell(\"notepad.exe\", vbNormalFocus)  ' my-nowindow: a reason"], (1,)),
    # VBA that is hidden, opted in, or only text. Clean.
    ("ok_vba_hide", ['pidD = CLng(Shell("ping -n 120 127.0.0.1", vbHide))'], ()),
    ("ok_vba_hide_numeric", ['x = Shell("ping -n 1 127.0.0.1", 0)'], ()),
    ("ok_vba_escaped_quotes_hidden",
     [r'pid = CLng(Shell("""" & Application.Path & "\EXCEL.EXE"" /x", vbHide))'], ()),
    ("ok_vba_nowindow",
     ["pid = Shell(\"notepad.exe\", vbNormalFocus)  ' nowindow: the owner asked to see the file"], ()),
    ("ok_vba_comment_only", ["' pid = Shell(\"notepad.exe\", vbNormalFocus)"], ()),
    ("ok_vba_shell_in_string", ['msg = "pid = Shell(""notepad.exe"", vbNormalFocus)"'], ()),
]

PY_STRING_ROWS = [
    # Python that hands PowerShell text to powershell. Each start in such a string is named on the line that holds it.
    ("red_py_handed_helper",
     ['import base64', 'import subprocess', '', '', 'def ps_run(script):',
      "    encoded = base64.b64encode(script.encode('utf-16-le')).decode('ascii')",
      "    return subprocess.run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-EncodedCommand', encoded],",
      '                          capture_output=True, text=True)', '', '',
      'def reg_wmi(cmd):',
      '    script = ("$r = Invoke-CimMethod Win32_Process -MethodName Create -Arguments @{CommandLine=%s}; "',
      '              "Wait-Process -Id $r.ProcessId" % cmd)',
      '    return ps_run(script)'], (12,)),
    ("red_py_command_literal",
     ['import subprocess', '',
      "subprocess.run(['powershell.exe', '-NoProfile', '-Command', 'Start-Process notepad.exe'], check=True)"], (3,)),
    # Python traps: a `#` or `/*` inside a string, a lone quote in a comment or a string, a continuation line, and a
    # triple-quoted string whose lines are counted as they are in the source.
    ("red_py_hash_in_string",
     ['import subprocess', '',
      "subprocess.run(['powershell.exe', '-NoProfile', '-Command', \"$label = 'step # 2'; Start-Process notepad.exe\"], check=True)"],
     (3,)),
    ("red_py_block_opener_in_string",
     ['import subprocess', '',
      "subprocess.run(['powershell.exe', '-NoProfile', '-Command', \"$s = '/* not a comment'; Start-Process notepad.exe\"], check=True)"],
     (3,)),
    ("red_py_lone_quote_comment",
     ['import subprocess', '', "# Don't hide this one: the owner wants the window.",
      "subprocess.run(['powershell.exe', '-NoProfile', '-Command', 'Start-Process notepad.exe'], check=True)"], (4,)),
    ("red_py_lone_quote_in_string",
     ['import subprocess', '', 'note = "Don\'t"',
      "subprocess.run(['powershell.exe', '-NoProfile', '-Command', 'Start-Process notepad.exe'], check=True)"], (4,)),
    ("red_py_start_continuation_line",
     ['import subprocess', '', "subprocess.run(['powershell.exe', '-NoProfile', '-Command',",
      "                  'Start-Process notepad.exe'], check=True)"], (4,)),
    ("red_py_triple_quoted_lines",
     ['import subprocess', '', 'script = """',
      '$r = Invoke-CimMethod Win32_Process -MethodName Create -Arguments @{CommandLine=$cmd}',
      '$p = Start-Process notepad.exe -PassThru', '"""',
      "subprocess.run(['powershell.exe', '-NoProfile', '-Command', script], check=True)"], (4, 5)),
    ("red_py_triple_backslash_lines",
     ['import subprocess', '', 'script = """\\',
      '$p = Start-Process notepad.exe', 'Start-Process calc.exe"""',
      "subprocess.run(['powershell.exe', '-NoProfile', '-Command', script], check=True)"], (4, 5)),
    ("red_py_optin_covers_other_start",
     ['import subprocess', '',
      'script = ("$r = Invoke-CimMethod Win32_Process -MethodName Create -Arguments @{CommandLine=$cmd}; "',
      '          "Start-Process notepad.exe")  # nowindow: the owner asked to see the file',
      "subprocess.run(['powershell.exe', '-NoProfile', '-Command', script], check=True)"], (3,)),
    ("red_py_optin_first_line_covers_next",
     ['import subprocess', '',
      'script = ("$r = Invoke-CimMethod Win32_Process -MethodName Create -Arguments @{CommandLine=$cmd}; "  # nowindow: demo for the owner',
      '          "Start-Process notepad.exe")',
      "subprocess.run(['powershell.exe', '-NoProfile', '-Command', script], check=True)"], (4,)),
    # The same start with its window hidden, and a docstring that only describes the start. Both clean.
    ("ok_py_handed_hidden",
     ['import base64', 'import subprocess', '', '', 'def ps_run(script):',
      "    encoded = base64.b64encode(script.encode('utf-16-le')).decode('ascii')",
      "    return subprocess.run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-EncodedCommand', encoded],",
      '                          capture_output=True, text=True)', '', '',
      'def reg_wmi(cmd):',
      '    script = ("$s = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ ShowWindow = [uint16]0 }; "',
      '              "$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine=%s; ProcessStartupInformation=$s}; "',
      '              "Wait-Process -Id $r.ProcessId" % cmd)',
      '    return ps_run(script)'], ()),
    ("ok_py_docstring_only",
     ['"""Describes the WMI start, Invoke-CimMethod Win32_Process -MethodName Create, and Start-Process notepad.exe, as prose."""',
      'import subprocess', '', '',
      'def show_date():',
      '    """Invoke-CimMethod Win32_Process -MethodName Create is the WMI start; this docstring only describes it."""',
      "    return subprocess.run(['powershell.exe', '-NoProfile', '-Command', 'Get-Date'], capture_output=True, text=True)"], ()),
]


def row_case(scan_name, lines, flags, eol):
    """One test method: the scan named by scan_name, run on the row's text, must name exactly the flagged lines."""
    def test(self):
        hits = self.scan_fn(scan_name)(body(lines, eol))
        got = [hit[0] for hit in hits]
        for hit in hits:
            self.assertTrue(isinstance(hit[1], str) and hit[1].strip(), "a named start has no reason: %r" % (hit,))
        if flags:
            msg = "the scan must name the start on line(s) %s; it named %s" % (list(flags), got)
        else:
            msg = "a clean row: the scan must name no line; it named %s" % (got,)
        self.assertEqual(got, list(flags), msg)
    return test


def add_rows(cls, scan_name, rows):
    for row in rows:
        name, lines, flags = row[0], row[1], row[2]
        eol = row[3] if len(row) > 3 else "\n"
        setattr(cls, "test_" + name, row_case(scan_name, lines, flags, eol))


class PowerShellRows(RowCase):
    """One row per PowerShell fixture and trap (ps_scan)."""


class VbaRows(RowCase):
    """One row per VBA fixture and trap (vba_scan)."""


class PythonStringRows(RowCase):
    """One row per Python-string fixture and trap (pytext_scan)."""


add_rows(PowerShellRows, "ps_scan", PS_ROWS)
add_rows(VbaRows, "vba_scan", VBA_ROWS)
add_rows(PythonStringRows, "pytext_scan", PY_STRING_ROWS)


class ProductFileKinds(unittest.TestCase):
    def head(self, first):
        return lambda rel: first

    def test_test_files_are_not_product(self):
        for rel in ("hooks/test_guard.py", "hooks/case_runner_test.py", "lint/conftest.py",
                    "actions/stamp/test_stamp.mjs", "mods/session-board/session-board.test.mjs"):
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
        self.assertIn("scope", inspect.signature(scan_repo).parameters, "scan_repo takes no scope argument")
        scanned, found, unknown = scan_repo(scope="settings")
        for rel in ("hooks/guard.py", "bin/verdict", "actions/stamp/stamp.mjs",
                    "mods/session-board/hooks/receiver-state.mjs", "install.ps1"):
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
        data = text if isinstance(text, bytes) else text.encode("utf-8")  # bytes: a fixture whose line ends or bytes are its point
        with open(path, "wb") as handle:
            handle.write(data)
    subprocess.run(["git", "-C", root, "init", "-q"], check=True, capture_output=True)
    subprocess.run(["git", "-C", root, "add", "-A"], check=True, capture_output=True)
    return root


def check_run(*args, ci=False):
    """(exit code, output lines) of the check's command line. The caller's GIT_* variables are stripped, so git reads the
    --root folder and nothing else. CI is set to true or stripped: GitHub sets CI=true in every step."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k != "CI"}
    if ci:
        env["CI"] = "true"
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


def named(lines, rel, line):
    """True when the check named rel on line. Backslashes count as slashes, so a check that prints native paths matches."""
    return re.search(re.escape(rel) + r":%d:" % line, "\n".join(lines).replace("\\", "/")) is not None


class ScanCli(unittest.TestCase):
    """The command line with --scope, on scratch repos under this run's folder (each repo tracks exactly the files planted).
    The default scope stays today's (settings); the PowerShell and VBA rows run under --scope child, the form a child repo's action uses."""

    def test_flagged_ps_exits_one_and_names_the_line(self):
        code, lines = check_run("--root", git_repo({"toolchain/red_start.ps1": b"Start-Process notepad.exe\n"}), "--scope", "child")
        self.assertEqual(code, 1, "a flagged .ps1 exits %d; it must exit 1: %s" % (code, first_line("\n".join(lines))))
        self.assertTrue(named(lines, "toolchain/red_start.ps1", 1), "the check did not name toolchain/red_start.ps1:1: %r" % lines)

    def test_clean_ps_exits_zero(self):
        code, lines = check_run("--root", git_repo({"toolchain/ok_hidden.ps1": b"Start-Process -FilePath notepad.exe -WindowStyle Hidden\n"}),
                                "--scope", "child")
        self.assertEqual(code, 0, "a clean .ps1 exits %d; it must exit 0: %s" % (code, first_line("\n".join(lines))))

    def test_nowindow_reason_exits_zero(self):
        code, lines = check_run("--root", git_repo({
            "toolchain/ok_fg.ps1": b"Start-Process notepad.exe  # nowindow: the owner asked to see the file\n"}), "--scope", "child")
        self.assertEqual(code, 0, "a start with a nowindow reason exits %d; it must exit 0: %s" % (code, first_line("\n".join(lines))))

    def test_crlf_flagged_file_names_the_line(self):
        code, lines = check_run("--root", git_repo({"toolchain/crlf.ps1": b"$x = 1\r\nStart-Process notepad.exe -PassThru\r\n"}),
                                "--scope", "child")
        self.assertEqual(code, 1, "a flagged CRLF .ps1 exits %d; it must exit 1" % code)
        self.assertTrue(named(lines, "toolchain/crlf.ps1", 2), "the check did not name toolchain/crlf.ps1:2: %r" % lines)

    def test_crlf_clean_file_exits_zero(self):
        code, lines = check_run("--root", git_repo({
            "toolchain/crlf_ok.ps1": b"$x = 1\r\nStart-Process -FilePath notepad.exe -WindowStyle Hidden\r\n"}), "--scope", "child")
        self.assertEqual(code, 0, "a clean CRLF .ps1 exits %d; it must exit 0: %s" % (code, first_line("\n".join(lines))))

    def test_markdown_code_block_is_not_scanned(self):
        code, lines = check_run("--root", git_repo({
            "docs/notes.md": b"# Notes\n\n```powershell\nStart-Process notepad.exe\n```\n", "toolchain/ok.ps1": b"$x = 1\n"}),
            "--scope", "child")
        self.assertEqual(code, 0, "a start in a Markdown code block exits %d; a Markdown file is not scanned: %s"
                         % (code, first_line("\n".join(lines))))

    def test_child_scope_ignores_python_subprocess_rules(self):
        code, lines = check_run("--root", git_repo({"hooks/raw.py": b"import subprocess\nsubprocess.run(['x'])\n"}), "--scope", "child")
        self.assertEqual(code, 0, "child scope flagged a raw python call (exit %d); it reads only PowerShell, VBA and Python strings: %s"
                         % (code, first_line("\n".join(lines))))

    def test_settings_scope_flags_a_raw_python_call(self):
        code, lines = check_run("--root", git_repo({"hooks/raw.py": b"import subprocess\nsubprocess.run(['x'])\n"}), "--scope", "settings")
        self.assertEqual(code, 1, "settings scope did not flag a raw python call (exit %d)" % code)
        self.assertTrue(named(lines, "hooks/raw.py", 2), "settings scope did not name hooks/raw.py:2: %r" % lines)

    def test_settings_scope_flags_ps_outside_the_python_dirs(self):
        code, lines = check_run("--root", git_repo({"tools/red.ps1": b"Start-Process notepad.exe\n"}), "--scope", "settings")
        self.assertEqual(code, 1, "settings scope did not flag a .ps1 under tools/ (exit %d)" % code)
        self.assertTrue(named(lines, "tools/red.ps1", 1), "settings scope did not name tools/red.ps1:1: %r" % lines)

    def test_unreadable_file_under_ci_exits_one_and_is_named(self):
        code, lines = check_run("--root", git_repo({"toolchain/unclosed_probe.py": b'x = """\nstart never closed\n'}), "--scope", "child", ci=True)
        out = "\n".join(lines).replace("\\", "/")
        self.assertEqual(code, 1, "an unreadable file under CI=true exits %d; a repo not fully read is not clean" % code)
        self.assertIn("UNKNOWN", out, "the check did not print UNKNOWN for the unreadable file: %s" % first_line(out))
        self.assertIn("toolchain/unclosed_probe.py", out, "the check did not name the unreadable file")
        self.assertNotIn("Traceback", out, "the check crashed on an unreadable file under CI=true")

    def test_unreadable_file_outside_ci_is_not_a_failed_run(self):  # control: local runs keep their exit
        code, lines = check_run("--root", git_repo({"toolchain/unclosed_probe.py": b'x = """\nstart never closed\n'}), "--scope", "child")
        self.assertEqual(code, 0, "an unreadable file outside CI exits %d; it exits 0 outside CI: %s" % (code, first_line("\n".join(lines))))

    def test_unknown_scope_exits_two(self):  # control
        code, lines = check_run("--root", git_repo({"toolchain/ok.ps1": b"$x = 1\n"}), "--scope", "nope")
        self.assertEqual(code, 2, "an unknown scope exits %d; a bad call exits 2" % code)

    def test_root_that_is_not_a_git_checkout_exits_two(self):  # control
        plain = os.path.join(RUN_FOLDER, "not-git")
        os.makedirs(plain)
        with open(os.path.join(plain, "a.ps1"), "wb") as handle:
            handle.write(b"$x = 1\n")
        code, lines = check_run("--root", plain, "--scope", "child")
        self.assertEqual(code, 2, "a root that is not a git checkout exits %d; it must exit 2" % code)


if __name__ == "__main__":
    unittest.main()
