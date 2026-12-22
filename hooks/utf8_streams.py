"""The one home of the switch of a process's text streams to UTF-8.

Why: a Windows pipe defaults to cp1252. A check mark, an arrow or an em dash then raises, or reaches a reader that
decodes UTF-8 as one wrong character. Each tool carried its own copy of this switch and bin/red-run carried none
(decision `one-utf8-stream-function`). lint/check_one_utf8_home.py fails a second copy and a bin tool that skips the call.

`errors` is the stream's error mode: "replace" for a tool that echoes text it did not write (a child's output, a file),
None to keep the stream's own mode, which the guard and hooks want. `stdin` adds stdin, for a tool that reads a body.
It never raises: a stream can be a StringIO (a test's redirect), or a wrapper with no `reconfigure`, and a failure
leaves the old encoding in place rather than stopping the tool.
"""
import sys


def force_utf8_streams(errors=None, stdin=False) -> None:
    for stream in ((sys.stdin,) if stdin else ()) + (sys.stdout, sys.stderr):
        try:
            # reconfigure(encoding=...) alone resets errors to "strict", so the stream's own mode is passed back.
            stream.reconfigure(encoding="utf-8", errors=stream.errors if errors is None else errors)
        except Exception:
            pass
