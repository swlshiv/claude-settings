#!/usr/bin/env python3
"""Cases for hooks/send_fill.py, the PreToolUse command that fills the clock marks in a send call. Standard library only.

Run it from the repository root:

    python3 hooks/test_send_fill.py

Contract the hook codes to:
- Input: the PreToolUse payload as one JSON object on stdin, with `tool_name` and `tool_input`.
- A tool named in SEND_TOOLS (lint/_transcript.py) has each mark in each string of its tool_input filled: `@@NOW@@`,
  `@@NOW:full@@` and `@@NOW:iso@@`, through hooks/local_time.py fill(text, clock()). Strings nested in lists and objects
  are filled too. Numbers, booleans and null stay as they are.
- A call that changes a string prints one line of JSON on stdout:
  {"hookSpecificOutput": {"hookEventName": "PreToolUse", "updatedInput": <the whole tool_input, every string filled>}}
  with no permissionDecision key.
- No mark in any string, or a tool outside SEND_TOOLS: prints nothing on stdout and exits 0.
- Bad stdin, or hooks/local_time.py missing beside the script: exits 0, prints one line on stderr, nothing on stdout.
- Cost: one clock() read per run, no file written, no child process started. The cost case counts them with the probe
  in PROBE below, because testing/cost_probe.run_hook counts child starts and files but has no clock counter.

The clock is pinned with LOCAL_TIME_NOW. 2026-12-02 15:33 UTC is 09:33 CST in winter time. The expected strings are
written out here, so no case computes its answer with local_time.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
HOOK = os.path.join(HERE, "send_fill.py")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "lint"))
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (the one home, lint/_test_temp.py)
from _transcript import SEND_TOOLS  # noqa: E402  the one list of send tools (lint/_transcript.py)
sys.path.insert(0, os.path.join(HERE, "..", "testing"))
import cost_probe  # noqa: E402  the shared snapshot and written helpers (testing/cost_probe.py)
ROOT = _test_temp.run_folder()  # every temp folder of this run lives under it
FILL_INSTANT = "2026-12-02T15:33:00+00:00"  # 09:33 CST

SHIPPED = "Shipped at @@NOW@@; full @@NOW:full@@; iso @@NOW:iso@@."
SHIPPED_FILLED = "Shipped at 09:33 CST; full 2026-12-02 09:33 CST; iso 2026-12-02T09:33:00-06:00."
FILL_PAYLOAD = {"to": "cloud/sess-b", "message": SHIPPED}

# The probe runs the hook file as __main__ under a counted clock and a counted Popen. It logs one JSON line per event.
PROBE = r'''
import json, os, runpy, subprocess, sys
LOG, HOOK = os.environ["SEND_FILL_LOG"], os.environ["SEND_FILL_HOOK"]


def note(kind, value):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps([kind, value]) + "\n")


sys.path.insert(0, os.path.dirname(HOOK))
import local_time  # noqa: E402  the hook's clock (hooks/local_time.py), counted before the hook imports it
real_clock = local_time.clock


def counted_clock(*args, **kwargs):
    note("clock", 1)
    return real_clock(*args, **kwargs)


local_time.clock = counted_clock
real_popen = subprocess.Popen


class CountedPopen(real_popen):
    def __init__(self, args, *rest, **kwargs):
        note("child", [str(part) for part in (args if isinstance(args, (list, tuple)) else [args])])
        real_popen.__init__(self, args, *rest, **kwargs)


subprocess.Popen = CountedPopen
sys.argv = [HOOK]
runpy.run_path(HOOK, run_name="__main__")
'''


def payload(tool_name, tool_input):
    return json.dumps({"session_id": "send-fill", "tool_name": tool_name, "tool_input": tool_input})


def run_hook(stdin_text, hook=HOOK, cwd=None):
    """One run of the hook as a child process, with the clock pinned. Returns (exit code, stdout, stderr)."""
    folder = tempfile.mkdtemp(dir=ROOT)
    env = dict(os.environ, CLAUDE_CONFIG_DIR=os.path.join(folder, "config"), LOCAL_TIME_NOW=FILL_INSTANT)
    done = subprocess.run([sys.executable, hook], input=stdin_text.encode("utf-8"), cwd=cwd or folder, env=env,
                          capture_output=True, timeout=60)
    return done.returncode, done.stdout.decode("utf-8", "replace"), done.stderr.decode("utf-8", "replace")


def stderr_lines(err):
    return [line for line in err.splitlines() if line.strip()]


class SendFillTests(unittest.TestCase):
    def assert_fill(self, tool_name, tool_input, want):
        code, out, err = run_hook(payload(tool_name, tool_input))
        self.assertEqual(code, 0, "%s: exit %d, stderr %r" % (tool_name, code, err))
        lines = out.splitlines()
        self.assertEqual(len(lines), 1, "%s: want one line of JSON on stdout, got %r" % (tool_name, out))
        try:
            block = json.loads(lines[0]).get("hookSpecificOutput")
        except (ValueError, AttributeError) as e:
            self.fail("%s: stdout is not the hookSpecificOutput JSON (%s): %r" % (tool_name, e, lines[0]))
        self.assertIsInstance(block, dict, "%s: no hookSpecificOutput object in %r" % (tool_name, lines[0]))
        self.assertEqual(block.get("hookEventName"), "PreToolUse", "%s: hookEventName is %r" % (tool_name, block.get("hookEventName")))
        self.assertNotIn("permissionDecision", block, "%s: the fill sets a permissionDecision, which it must not" % tool_name)
        self.assertEqual(block.get("updatedInput"), want,
                         "%s: updatedInput is not the whole tool_input with every mark filled: want %r, got %r"
                         % (tool_name, want, block.get("updatedInput")))

    def test_each_send_tool_fills_the_three_marks_in_its_message(self):
        self.assertTrue(SEND_TOOLS, "lint/_transcript.py SEND_TOOLS is empty, so no send tool is named")
        for tool in SEND_TOOLS:
            with self.subTest(tool=tool):
                self.assert_fill(tool, FILL_PAYLOAD, {"to": "cloud/sess-b", "message": SHIPPED_FILLED})

    def test_sendmessage_fills_content_as_well_as_message(self):
        # SendMessage carries its text in two fields. A fill of `message` alone leaves `content` with the mark in it.
        self.assert_fill("SendMessage", {"to": "peer", "message": "Done at @@NOW@@.", "content": "Done at @@NOW@@."},
                         {"to": "peer", "message": "Done at 09:33 CST.", "content": "Done at 09:33 CST."})

    def test_nested_strings_are_filled_and_other_values_are_kept(self):
        tool_input = {"to": "peer", "message": "Status at @@NOW:iso@@",
                      "attachments": [{"label": "@@NOW:full@@", "count": 3, "ok": True, "gone": None}],
                      "meta": {"when": ["@@NOW@@", 7]}}
        want = {"to": "peer", "message": "Status at 2026-12-02T09:33:00-06:00",
                "attachments": [{"label": "2026-12-02 09:33 CST", "count": 3, "ok": True, "gone": None}],
                "meta": {"when": ["09:33 CST", 7]}}
        self.assert_fill("SendMessage", tool_input, want)

    def test_a_send_with_no_mark_prints_nothing_and_exits_0(self):
        code, out, err = run_hook(payload("SendMessage", {"to": "peer", "message": "No time here; @NOW is not a mark."}))
        self.assertEqual(code, 0, "no mark: exit %d, stderr %r" % (code, err))
        self.assertEqual(out, "", "no mark: the hook printed %r, so it changed a send that had no mark" % out)

    def test_a_tool_outside_send_tools_is_untouched(self):
        # `mcp__claude-code-remote__send_later` is a send-shaped name that SEND_TOOLS does not list, so it stays untouched.
        for tool, tool_input in (("Bash", {"command": "echo @@NOW@@"}),
                                 ("mcp__claude-code-remote__send_later", {"to": "peer", "message": "@@NOW@@"})):
            with self.subTest(tool=tool):
                code, out, err = run_hook(payload(tool, tool_input))
                self.assertEqual(code, 0, "%s: exit %d, stderr %r" % (tool, code, err))
                self.assertEqual(out, "", "%s is not a send tool, yet the hook printed %r" % (tool, out))

    def test_bad_stdin_fails_open_with_one_stderr_line(self):
        for stdin_text in ("not json", "[1, 2]"):
            with self.subTest(stdin=stdin_text):
                code, out, err = run_hook(stdin_text)
                self.assertEqual(code, 0, "bad stdin %r: exit %d, want 0 (fail open)" % (stdin_text, code))
                self.assertEqual(out, "", "bad stdin %r: the hook printed %r on stdout" % (stdin_text, out))
                self.assertEqual(len(stderr_lines(err)), 1, "bad stdin %r: want one stderr line, got %r" % (stdin_text, err))

    def test_missing_clock_module_fails_open_with_one_stderr_line(self):
        # The script alone, in a folder with no hooks/local_time.py beside it: the hook must not crash the call.
        if not os.path.isfile(HOOK):
            self.fail("hooks/send_fill.py is not in the checkout, so there is no script to run without its clock module")
        lone_folder = tempfile.mkdtemp(dir=ROOT)
        lone = os.path.join(lone_folder, "send_fill.py")
        shutil.copy(HOOK, lone)
        code, out, err = run_hook(payload("SendMessage", {"to": "peer", "message": SHIPPED}), hook=lone, cwd=lone_folder)
        self.assertEqual(code, 0, "no clock module: exit %d, want 0 (fail open), stderr %r" % (code, err))
        self.assertEqual(out, "", "no clock module: the hook printed %r on stdout" % out)
        self.assertEqual(len(stderr_lines(err)), 1, "no clock module: want one stderr line, got %r" % err)

    def test_one_clock_read_no_file_and_no_child(self):
        if not os.path.isfile(HOOK):
            self.fail("hooks/send_fill.py is not in the checkout, so the probe has no hook to count")
        folder = tempfile.mkdtemp(dir=ROOT)
        probe_dir = os.path.join(folder, "probe")
        config = os.path.join(folder, "config")
        os.makedirs(probe_dir)
        os.makedirs(config)
        before = cost_probe.snapshot(folder)
        env = dict(os.environ, CLAUDE_CONFIG_DIR=config, LOCAL_TIME_NOW=FILL_INSTANT, SEND_FILL_HOOK=HOOK,
                   SEND_FILL_LOG=os.path.join(probe_dir, "events.log"))
        done = subprocess.run([sys.executable, "-c", PROBE], input=payload("SendMessage", {
            "to": "peer", "message": "@@NOW@@ @@NOW:full@@ @@NOW:iso@@", "content": "@@NOW@@"}).encode("utf-8"),
            cwd=folder, env=env, capture_output=True, timeout=60)
        self.assertEqual(done.returncode, 0, "the probed run exited %d: %r" % (done.returncode, done.stderr.decode("utf-8", "replace")))
        out = done.stdout.decode("utf-8", "replace").splitlines()
        self.assertEqual(len(out), 1, "the probed run printed %r, not one fill line" % out)
        filled = json.loads(out[0])["hookSpecificOutput"]["updatedInput"]
        self.assertEqual(filled, {"to": "peer", "message": "09:33 CST 2026-12-02 09:33 CST 2026-12-02T09:33:00-06:00",
                                  "content": "09:33 CST"},
                         "the probed run did not fill the marks, so its counts prove nothing")
        with open(os.path.join(probe_dir, "events.log"), encoding="utf-8") as f:
            events = [json.loads(line) for line in f if line.strip()]
        clock_reads = [value for kind, value in events if kind == "clock"]
        children = [value for kind, value in events if kind == "child"]
        written = [path for path in cost_probe.written(before, cost_probe.snapshot(folder)) if not path.startswith("probe/")]
        self.assertEqual(len(clock_reads), 1, "one fill reads the clock once, not once per mark: got %d reads" % len(clock_reads))
        self.assertEqual(children, [], "the fill starts no child process: got %r" % children)
        self.assertEqual(written, [], "the fill writes no file: got %r" % written)


def tearDownModule():
    """test-temp-standard: teardown removes this run's folder."""
    shutil.rmtree(ROOT, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
