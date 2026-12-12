#!/usr/bin/env python3
"""No-window check: a product file must start a child process, and hand PowerShell a start, with no console window.

    python3 lint/test_no_window_spawn.py [-v] [CLASS ...]

The scanner is lint/no_window_scan.py, the one home of the rules. This file holds the rows that pin it:
  - PythonFixtures, JavaScriptFixtures: the py and js rules, and the marker `nowindow: <reason>`.
  - PowerShellRows, VbaRows, PythonStringRows: one row per fixture of the window check, and one per scanner trap (a comment
    mark, a block opener or a lone quote in text, a start in a multi-line string). Each row is a text the scan reads.
  - ScanCli: the command line and its exit codes, the file kinds (a .md file is not scanned), CRLF files, and the CI rule
    that a file the scan cannot read is not a clean repo.
  - ProductFileKinds, RepoScan: the product file list, and the claude-settings tree under scope settings.

Incident: owner report that console windows keep popping into the foreground on Windows when helper programs (hooks, mods,
tools) start a child process.
"""
import importlib.util
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCANNER = os.path.join(HERE, "no_window_scan.py")
HELPER = "hooks/_nowindow.py"
CLI_TIMEOUT = 120  # a hang guard, far above one scan of a fixture repo
IMPORT_EXEC = 'import { execSync } from "node:child_process";\n'
HARNESS_FORM = [  # the harness's own WMI start (excel_harness.ps1, the Win32_ProcessStartup form): a clean start
    "        $startup = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ ShowWindow = [uint16]0 }",
    "        $r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -ErrorAction Stop -Arguments @{",
    "            CommandLine = $cmd; CurrentDirectory = (Get-Location).ProviderPath; ProcessStartupInformation = $startup }",
]

sys.path.insert(0, os.path.join(ROOT, "hooks"))
import _nowindow  # noqa: E402  the one home of a child start (hooks/_nowindow.py)
sys.path.insert(0, HERE)
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)

RUN = None  # this run's folder: the scratch repos of ScanCli live under it


def setUpModule():
    global RUN
    RUN = _test_temp.run_folder()


def tearDownModule():
    if RUN is not None:
        _test_temp.rmtree_quiet(RUN)


def first_line(text):
    lines = (text or "").strip().splitlines()
    return lines[0] if lines else ""


def body(lines, eol="\n"):
    """The fixture's text: each line ends in eol. No lines is the empty file."""
    return eol.join(lines) + eol if lines else ""


class ScanCase(unittest.TestCase):
    """Each case loads the scanner from lint/no_window_scan.py. A missing file fails the case by assertion."""

    def require_scanner(self):
        if not os.path.isfile(SCANNER):
            self.fail("lint/no_window_scan.py is missing")

    def scanner(self):
        self.require_scanner()
        spec = importlib.util.spec_from_file_location("no_window_scan", SCANNER)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def py_hits(self, src, rel="hooks/fixture.py"):
        hits, err = self.scanner().py_scan(rel, src.encode("utf-8"))
        if err:
            self.fail(err)
        return hits

    def js_hits(self, src, rel="mods/fixture/hook.mjs"):
        hits, err = self.scanner().js_scan(rel, src.encode("utf-8"))
        if err:
            self.fail(err)
        return hits


class PythonFixtures(ScanCase):
    def test_raw_call_is_offence(self):
        self.assertEqual(self.py_hits("import subprocess\nsubprocess.run(['x'])\n"), [(2, "subprocess.run outside the no-window helper")])

    def test_creationflags_alone_is_still_offence(self):
        self.assertEqual(len(self.py_hits("import subprocess\nsubprocess.run(['x'], creationflags=0x08000000)\n")), 1)

    def test_helper_route_is_clean(self):
        self.assertEqual(self.py_hits("from hooks import _nowindow\n_nowindow.run(['x'])\n"), [])

    def test_module_alias_is_offence(self):
        self.assertEqual(len(self.py_hits("import subprocess as sp\nsp.Popen(['x'])\n")), 1)

    def test_from_import_alias_is_offence(self):
        self.assertEqual(len(self.py_hits("from subprocess import check_output as co\nco(['x'])\n")), 1)

    def test_lazy_import_inside_function_is_offence(self):
        self.assertEqual(len(self.py_hits("def f():\n    import subprocess\n    subprocess.check_call(['x'])\n")), 1)

    def test_names_that_are_not_spawns_are_clean(self):
        self.assertEqual(self.py_hits("import subprocess\nx = subprocess.DEVNULL\nraise subprocess.TimeoutExpired('x', 1)\n"), [])

    def test_other_objects_run_method_is_clean(self):
        self.assertEqual(self.py_hits("class R:\n    def run(self):\n        pass\nR().run()\nrunner.run(['x'])\n"), [])

    def test_marker_with_reason_on_line_above_excuses(self):
        self.assertEqual(self.py_hits("import subprocess\n# nowindow: needs a console (interactive)\nsubprocess.call(['x'])\n"), [])

    def test_marker_on_call_line_excuses(self):
        self.assertEqual(self.py_hits("import subprocess\nsubprocess.call(['x'])  # nowindow: needs a console\n"), [])

    def test_marker_without_reason_excuses_nothing(self):
        self.assertEqual(len(self.py_hits("import subprocess\n# nowindow:\nsubprocess.call(['x'])\n")), 1)

    def test_marker_inside_string_excuses_nothing(self):
        self.assertEqual(len(self.py_hits('import subprocess\nnote = "# nowindow: fake reason"\nsubprocess.call(["x"])\n')), 1)

    def test_marker_word_must_stand_alone(self):
        self.assertEqual(len(self.py_hits("import subprocess\n# my-nowindow: needs a console\nsubprocess.call(['x'])\n")), 1)

    def test_comment_openers_inside_string_do_not_hide_the_defect(self):
        src = 'import subprocess\nurl = "http://a.test/#frag"; s = "# not a comment"; t = "/* not a comment"\nsubprocess.call(["x"])\n'
        self.assertEqual([line for line, _ in self.py_hits(src)], [3])

    def test_multiline_string_holding_a_call_is_clean(self):
        self.assertEqual(self.py_hits('import subprocess\nDOC = """\nsubprocess.run(["x"])\n"""\n'), [])

    def test_lone_quote_in_text_does_not_hide_the_defect(self):
        self.assertEqual([line for line, _ in self.py_hits("import subprocess\nnote = \"Don't\"\nsubprocess.run(['x'])\n")], [3])

    def test_helper_file_itself_is_exempt(self):
        hits, err = self.scanner().py_scan(HELPER, b"import subprocess\nsubprocess.run(['x'])\n")
        self.assertEqual((hits, err), ([], None))

    def test_unparseable_file_is_unknown_not_clean(self):
        hits, err = self.scanner().py_scan("hooks/broken.py", b"def (:\n")
        self.assertIsNotNone(err)
        self.assertTrue(err.startswith("UNKNOWN hooks/broken.py"))


class JavaScriptFixtures(ScanCase):
    def test_unhidden_call_is_offence(self):
        self.assertEqual(self.js_hits(IMPORT_EXEC + 'execSync("x");\n'), [(2, "child_process.execSync without windowsHide: true")])

    def test_inline_windows_hide_is_clean(self):
        self.assertEqual(self.js_hits(IMPORT_EXEC + 'execSync("x", { windowsHide: true });\n'), [])

    def test_windows_hide_false_is_offence(self):
        self.assertEqual(len(self.js_hits(IMPORT_EXEC + 'execSync("x", { windowsHide: false });\n')), 1)

    def test_options_held_in_a_variable_is_offence(self):
        self.assertEqual(len(self.js_hits(IMPORT_EXEC + 'const o = { windowsHide: true };\nexecSync("x", o);\n')), 1)

    def test_renamed_import_is_offence(self):
        self.assertEqual(len(self.js_hits('import { exec as run } from "node:child_process";\nrun("x");\n')), 1)

    def test_namespace_import_member_calls(self):
        src = 'import * as cp from "node:child_process";\ncp.spawnSync("x", [], { windowsHide: true });\ncp.spawnSync("y");\n'
        self.assertEqual([line for line, _ in self.js_hits(src)], [3])

    def test_require_destructure_is_offence(self):
        self.assertEqual(len(self.js_hits('const { spawn } = require("child_process");\nspawn("x");\n')), 1)

    def test_require_member_call_is_offence(self):
        self.assertEqual(len(self.js_hits('require("node:child_process").execFileSync("x");\n')), 1)

    def test_local_exec_without_child_process_import_is_clean(self):
        self.assertEqual(self.js_hits('function exec(c) { return c; }\nexec("x");\n'), [])

    def test_regex_exec_is_clean(self):
        src = 'import { spawnSync } from "node:child_process";\nconst m = /x/.exec(s);\nspawnSync("x", { windowsHide: true });\n'
        self.assertEqual(self.js_hits(src), [])

    def test_marker_line_above_excuses(self):
        self.assertEqual(self.js_hits(IMPORT_EXEC + "// nowindow: needs a console (interactive)\nexecSync(\"x\");\n"), [])

    def test_block_marker_excuses(self):
        self.assertEqual(self.js_hits(IMPORT_EXEC + "/* nowindow: needs a console */\nexecSync(\"x\");\n"), [])

    def test_marker_without_reason_excuses_nothing(self):
        self.assertEqual(len(self.js_hits(IMPORT_EXEC + "// nowindow:\nexecSync(\"x\");\n")), 1)

    def test_marker_inside_string_excuses_nothing(self):
        self.assertEqual([line for line, _ in self.js_hits(IMPORT_EXEC + 'const s = "// nowindow: fake reason";\nexecSync("x");\n')], [3])

    def test_marker_word_must_stand_alone(self):
        self.assertEqual(len(self.js_hits(IMPORT_EXEC + "// my-nowindow: needs a console\nexecSync(\"x\");\n")), 1)

    def test_line_comment_opener_in_string_then_defect(self):
        self.assertEqual([line for line, _ in self.js_hits(IMPORT_EXEC + 'const u = "http://a.test/"; execSync("x");\n')], [2])

    def test_block_comment_opener_in_string_then_defect(self):
        self.assertEqual([line for line, _ in self.js_hits(IMPORT_EXEC + 'const s = "/* not a comment"; execSync("x");\n')], [2])

    def test_hash_in_string_then_defect(self):
        self.assertEqual([line for line, _ in self.js_hits(IMPORT_EXEC + 'const h = "# not a comment"; execSync("x");\n')], [2])

    def test_multiline_template_holding_a_call_is_clean_but_the_real_call_is_flagged(self):
        src = (IMPORT_EXEC + "const t = `first line\nexecSync(\"x\", { windowsHide: true })\nlast line`;\n"
               + 'execSync("y");\n')
        self.assertEqual([line for line, _ in self.js_hits(src)], [5])

    def test_template_interpolation_with_braces_and_quotes(self):
        src = IMPORT_EXEC + 'const t = `a ${ "}" } b`;\nexecSync("y", { windowsHide: true });\n'
        self.assertEqual(self.js_hits(src), [])

    def test_lone_quote_in_string_does_not_hide_the_defect(self):
        self.assertEqual([line for line, _ in self.js_hits(IMPORT_EXEC + 'const q = "<p>Don\'t</p>";\nexecSync("x");\n')], [3])

    def test_lone_quote_in_comment_does_not_hide_the_defect(self):
        self.assertEqual([line for line, _ in self.js_hits(IMPORT_EXEC + "// Don't do this\nexecSync(\"x\");\n")], [3])

    def test_regex_literal_holding_a_quote_does_not_hide_the_defect(self):
        self.assertEqual([line for line, _ in self.js_hits(IMPORT_EXEC + 'const r = /"/;\nexecSync("x");\n')], [3])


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
        hits = getattr(self.scanner(), scan_name)(body(lines, eol))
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


class PowerShellRows(ScanCase):
    """One row per PowerShell fixture and trap (ps_scan)."""


class VbaRows(ScanCase):
    """One row per VBA fixture and trap (vba_scan)."""


class PythonStringRows(ScanCase):
    """One row per Python-string fixture and trap (pytext_scan)."""


add_rows(PowerShellRows, "ps_scan", PS_ROWS)
add_rows(VbaRows, "vba_scan", VBA_ROWS)
add_rows(PythonStringRows, "pytext_scan", PY_STRING_ROWS)


def git(root, *args):
    return _nowindow.run(["git", "-c", "core.autocrlf=false", "-C", root, *args],
                         capture_output=True, text=True, errors="replace", timeout=60)


def named(out, rel, line):
    """True when the check named rel on line. Backslashes count as slashes, so a check that prints native paths matches."""
    return re.search(re.escape(rel) + r":%d:" % line, out.replace("\\", "/")) is not None


class ScanCli(ScanCase):
    """The command line, end to end, on scratch repos under this run's folder (each repo tracks exactly the files planted)."""

    def repo(self, name, files):
        root = os.path.join(RUN, name)
        os.makedirs(root)
        git(root, "init", "-q")
        for rel, data in files.items():
            path = os.path.join(root, *rel.split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as f:
                f.write(data)
        git(root, "add", "--", *files)
        tracked = set(git(root, "ls-files").stdout.splitlines())
        self.assertEqual(tracked, set(files), "the scratch repo tracks other files than the ones planted")
        return root

    def run_check(self, root, extra=(), ci=False):
        """The check on root. CI is set or stripped in the child's environment: GitHub sets CI=true in every step."""
        self.require_scanner()
        env = dict(os.environ)
        if ci:
            env["CI"] = "true"
        else:
            env.pop("CI", None)
        return _nowindow.run([sys.executable, SCANNER, "--root", root, *extra], capture_output=True, text=True,
                             errors="replace", timeout=CLI_TIMEOUT, env=env)

    def test_flagged_ps_exits_one_and_names_the_line(self):
        root = self.repo("flagged-ps", {"toolchain/red_start.ps1": b"Start-Process notepad.exe\n"})
        r = self.run_check(root)
        self.assertEqual(r.returncode, 1, "a flagged .ps1 exits %d; it must exit 1: %s" % (r.returncode, first_line(r.stderr)))
        self.assertTrue(named(r.stdout, "toolchain/red_start.ps1", 1), "the check did not name toolchain/red_start.ps1:1: %s" % r.stdout)

    def test_clean_ps_exits_zero(self):
        root = self.repo("clean-ps", {"toolchain/ok_hidden.ps1": b"Start-Process -FilePath notepad.exe -WindowStyle Hidden\n"})
        r = self.run_check(root)
        self.assertEqual(r.returncode, 0, "a clean .ps1 exits %d; it must exit 0: %s" % (r.returncode, first_line(r.stdout)))

    def test_nowindow_reason_exits_zero(self):
        root = self.repo("nowindow-ps", {
            "toolchain/ok_fg.ps1": b"Start-Process notepad.exe  # nowindow: the owner asked to see the file\n"})
        r = self.run_check(root)
        self.assertEqual(r.returncode, 0, "a start with a nowindow reason exits %d; it must exit 0" % r.returncode)

    def test_crlf_flagged_file_names_the_line(self):
        root = self.repo("crlf-flagged", {"toolchain/crlf.ps1": b"$x = 1\r\nStart-Process notepad.exe -PassThru\r\n"})
        r = self.run_check(root)
        self.assertEqual(r.returncode, 1, "a flagged CRLF .ps1 exits %d; it must exit 1" % r.returncode)
        self.assertTrue(named(r.stdout, "toolchain/crlf.ps1", 2), "the check did not name toolchain/crlf.ps1:2: %s" % r.stdout)

    def test_crlf_clean_file_exits_zero(self):
        root = self.repo("crlf-clean", {
            "toolchain/crlf_ok.ps1": b"$x = 1\r\nStart-Process -FilePath notepad.exe -WindowStyle Hidden\r\n"})
        r = self.run_check(root)
        self.assertEqual(r.returncode, 0, "a clean CRLF .ps1 exits %d; it must exit 0" % r.returncode)

    def test_markdown_code_block_is_not_scanned(self):
        root = self.repo("markdown", {"docs/notes.md": b"# Notes\n\n```powershell\nStart-Process notepad.exe\n```\n"})
        r = self.run_check(root)
        self.assertEqual(r.returncode, 0, "a start in a Markdown code block exits %d; a Markdown file is not scanned" % r.returncode)

    def test_child_scope_ignores_python_subprocess_rules(self):
        root = self.repo("child-raw-py", {"hooks/raw.py": b"import subprocess\nsubprocess.run(['x'])\n"})
        r = self.run_check(root, ("--scope", "child"))
        self.assertEqual(r.returncode, 0, "child scope flagged a raw python call (exit %d); it reads only PowerShell and VBA" % r.returncode)

    def test_default_scope_is_child(self):
        root = self.repo("default-raw-py", {"hooks/raw.py": b"import subprocess\nsubprocess.run(['x'])\n"})
        r = self.run_check(root)
        self.assertEqual(r.returncode, 0, "the default scope flagged a raw python call (exit %d); the default is child" % r.returncode)

    def test_settings_scope_flags_a_raw_python_call(self):
        root = self.repo("settings-raw-py", {"hooks/raw.py": b"import subprocess\nsubprocess.run(['x'])\n"})
        r = self.run_check(root, ("--scope", "settings"))
        self.assertEqual(r.returncode, 1, "settings scope did not flag a raw python call (exit %d)" % r.returncode)
        self.assertTrue(named(r.stdout, "hooks/raw.py", 2), "settings scope did not name hooks/raw.py:2: %s" % r.stdout)

    def test_settings_scope_flags_ps_outside_the_python_dirs(self):
        root = self.repo("settings-tools-ps", {"tools/red.ps1": b"Start-Process notepad.exe\n"})
        r = self.run_check(root, ("--scope", "settings"))
        self.assertEqual(r.returncode, 1, "settings scope did not flag a .ps1 under tools/ (exit %d)" % r.returncode)
        self.assertTrue(named(r.stdout, "tools/red.ps1", 1), "settings scope did not name tools/red.ps1:1: %s" % r.stdout)

    def test_unreadable_file_under_ci_exits_one_and_is_named(self):
        root = self.repo("unreadable-ci", {"toolchain/unclosed_probe.py": b'x = """\nstart never closed\n'})
        r = self.run_check(root, ci=True)
        self.assertEqual(r.returncode, 1, "an unreadable file under CI=true exits %d; a repo not fully read is not clean" % r.returncode)
        self.assertIn("UNKNOWN", r.stdout, "the check did not print UNKNOWN for the unreadable file: %s" % first_line(r.stdout))
        self.assertIn("toolchain/unclosed_probe.py", r.stdout.replace("\\", "/"), "the check did not name the unreadable file")
        self.assertNotIn("Traceback", r.stderr, "the check crashed on an unreadable file under CI=true")

    def test_unreadable_file_outside_ci_is_not_a_failed_run(self):  # control: local runs keep their exit
        root = self.repo("unreadable-local", {"toolchain/unclosed_probe.py": b'x = """\nstart never closed\n'})
        r = self.run_check(root, ci=False)
        self.assertEqual(r.returncode, 0, "an unreadable file outside CI exits %d; it exits 0 outside CI" % r.returncode)

    def test_unknown_argument_exits_two(self):
        root = self.repo("bad-arg", {"toolchain/ok.ps1": b"$x = 1\n"})
        r = self.run_check(root, ("--bogus",))
        self.assertEqual(r.returncode, 2, "an unknown argument exits %d; a bad call exits 2" % r.returncode)

    def test_unknown_scope_exits_two(self):
        root = self.repo("bad-scope", {"toolchain/ok.ps1": b"$x = 1\n"})
        r = self.run_check(root, ("--scope", "nope"))
        self.assertEqual(r.returncode, 2, "an unknown scope exits %d; a bad call exits 2" % r.returncode)

    def test_root_that_is_a_file_exits_two(self):
        self.require_scanner()
        r = _nowindow.run([sys.executable, SCANNER, "--root", SCANNER], capture_output=True, text=True,
                          errors="replace", timeout=CLI_TIMEOUT)
        self.assertEqual(r.returncode, 2, "a root that is a file exits %d; it must exit 2" % r.returncode)

    def test_root_that_is_not_a_git_checkout_exits_two(self):
        plain = os.path.join(RUN, "not-git")
        os.makedirs(plain)
        with open(os.path.join(plain, "a.ps1"), "wb") as f:
            f.write(b"$x = 1\n")
        self.assertNotEqual(git(plain, "rev-parse", "--git-dir").returncode, 0,
                            "precondition: the plain folder must not be a git checkout")
        r = self.run_check(plain)
        self.assertEqual(r.returncode, 2, "a root that is not a git checkout exits %d; it must exit 2" % r.returncode)


class ProductFileKinds(ScanCase):
    def head(self, first):
        return lambda rel: first

    def test_test_files_are_not_product(self):
        for rel in ("hooks/test_guard.py", "hooks/case_runner_test.py", "lint/conftest.py",
                    "actions/stamp/test_stamp.mjs", "mods/decision-watch/decision-watch.test.mjs"):
            with self.subTest(rel=rel):
                self.assertIsNone(self.scanner().product_kind(rel, self.head(b"")))

    def test_product_kinds(self):
        kind = self.scanner().product_kind
        self.assertEqual(kind("hooks/guard.py", self.head(b"")), "py")
        self.assertEqual(kind("mods/session-board/hooks/receiver-state.mjs", self.head(b"")), "js")
        self.assertEqual(kind("actions/stamp/stamp.mjs", self.head(b"")), "js")

    def test_extensionless_python_by_shebang_only(self):
        kind = self.scanner().product_kind
        self.assertEqual(kind("bin/verdict", self.head(b"#!/usr/bin/env python3\n")), "py")
        self.assertIsNone(kind("bin/rm", self.head(b"#!/bin/sh\n")))
        self.assertIsNone(kind("skills/impeccable/scripts/impeccable", self.head(b"#!/bin/sh\n")))

    def test_js_outside_mods_and_actions_is_not_product(self):
        self.assertIsNone(self.scanner().product_kind("skills/impeccable/scripts/live-browser.js", self.head(b"")))


class RepoScan(ScanCase):
    def test_product_files_start_no_console_window(self):
        scan = self.scanner()
        scanned, found, unknown = scan.scan_repo(ROOT, scope="settings")
        for rel in ("hooks/guard.py", "bin/verdict", "actions/stamp/stamp.mjs",
                    "mods/session-board/hooks/receiver-state.mjs", "install.ps1"):
            self.assertIn(rel, scanned, "scan did not read %s" % rel)
        self.assertNotIn("hooks/test_guard.py", scanned)
        self.assertEqual(unknown, [], "files the scan could not read: " + "; ".join(unknown))
        self.assertEqual(found, {}, scan.report(found))


if __name__ == "__main__":
    unittest.main()
