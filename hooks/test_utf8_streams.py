#!/usr/bin/env python3
"""Cases for the one UTF-8 stream helper, hooks/utf8_streams.py.

    python3 hooks/test_utf8_streams.py

Incident: bin/red-run crashed on Windows' cp1252 pipe when a child printed a check mark, because each bin tool
carried its own copy of the stream switch and red-run carried none (decision `one-utf8-stream-function`).
"""
import io
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import utf8_streams  # noqa: E402  the helper under test

ROOT = os.path.dirname(HERE)


class Stream(io.TextIOWrapper):
    """A cp1252 text stream over bytes, like a Windows pipe."""
    def __init__(self):
        super().__init__(io.BytesIO(), encoding="cp1252")


class Helper(unittest.TestCase):
    def test_switches_stdout_and_stderr_to_utf8(self):
        out, err, old = Stream(), Stream(), (sys.stdout, sys.stderr)
        sys.stdout, sys.stderr = out, err
        try:
            utf8_streams.force_utf8_streams()
        finally:
            sys.stdout, sys.stderr = old
        self.assertEqual((out.encoding, err.encoding), ("utf-8", "utf-8"))
        self.assertEqual(out.errors, "strict")

    def test_no_errors_argument_keeps_each_streams_own_mode(self):
        for mode in ("backslashreplace", "surrogateescape"):
            out, err, old = Stream(), Stream(), (sys.stdout, sys.stderr)
            out.reconfigure(errors=mode)
            err.reconfigure(errors=mode)
            sys.stdout, sys.stderr = out, err
            try:
                utf8_streams.force_utf8_streams()
            finally:
                sys.stdout, sys.stderr = old
            self.assertEqual((out.errors, err.errors), (mode, mode))

    def test_errors_argument_is_applied(self):
        out, old = Stream(), sys.stdout
        sys.stdout = out
        try:
            utf8_streams.force_utf8_streams(errors="replace")
        finally:
            sys.stdout = old
        self.assertEqual(out.errors, "replace")

    def test_stdin_only_when_asked(self):
        inn, old = Stream(), sys.stdin
        sys.stdin = inn
        try:
            utf8_streams.force_utf8_streams()
            self.assertEqual(inn.encoding, "cp1252")
            utf8_streams.force_utf8_streams(stdin=True)
            self.assertEqual(inn.encoding, "utf-8")
        finally:
            sys.stdin = old

    def test_never_raises_on_a_stream_with_no_reconfigure(self):
        old = sys.stdout, sys.stderr
        sys.stdout = sys.stderr = io.StringIO()
        try:
            utf8_streams.force_utf8_streams(errors="replace", stdin=True)
        finally:
            sys.stdout, sys.stderr = old

    def test_a_cp1252_pipe_prints_a_check_mark_through_a_child(self):
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONUTF8", "PYTHONIOENCODING")}
        env["PYTHONIOENCODING"] = "cp1252"
        code = "import sys; sys.path.insert(0, %r); import utf8_streams; utf8_streams.force_utf8_streams(errors='replace'); print('\\u2714 ok')" % HERE
        done = subprocess.run([sys.executable, "-c", code], capture_output=True, env=env)  # nowindow: a test child
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.strip(), "\u2714 ok".encode("utf-8"))


if __name__ == "__main__":
    unittest.main()
