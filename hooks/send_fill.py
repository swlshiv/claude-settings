#!/usr/bin/env python3
"""PreToolUse hook: the clock writes the times in a send call. Standard library only.

For a tool in SEND_TOOLS (lint/_transcript.py), fills each `@@NOW@@`, `@@NOW:full@@` and `@@NOW:iso@@` mark in each string
of tool_input, nested ones too, through local_time.fill, and prints updatedInput with no permissionDecision. A call with
no mark prints nothing. Fails open: one stderr line, exit 0. Cost: one clock read, no file, no child process.
Decision local-time-central.
"""
import json
import os
import sys


def filled(value, fill):
    """`value` with `fill` run over every string in it; other values are kept."""
    if isinstance(value, str):
        return fill(value)
    if isinstance(value, list):
        return [filled(item, fill) for item in value]
    if isinstance(value, dict):
        return {key: filled(item, fill) for key, item in value.items()}
    return value


def main():
    try:
        here = os.path.dirname(os.path.realpath(__file__))
        sys.path.insert(0, here)
        sys.path.append(os.path.join(here, "..", "lint"))  # appended: a lint module never shadows a hooks module
        import local_time
        import _transcript
        # Bytes, so a Windows code page cannot change the text that goes back as updatedInput.
        call = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        if call.get("tool_name") not in _transcript.SEND_TOOLS:
            return 0
        given = call["tool_input"]
        at = local_time.clock()
        new = filled(given, lambda text: local_time.fill(text, at))
        if new != given:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "updatedInput": new}}))
    except Exception as e:
        print("send fill failed open: %s" % " ".join(("%s: %s" % (type(e).__name__, e)).split()), file=sys.stderr)
    return 0


if __name__ == "__main__":
    try:  # this hook fails open: a missing helper must not stop the send
        import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    except ImportError:
        pass
    else:
        utf8_streams.force_utf8_streams()
    sys.exit(main())
