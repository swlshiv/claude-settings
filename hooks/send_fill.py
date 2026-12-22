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
        import shared_names
        # guard.py fills a lane brief itself, with its prior-work block: only one hook's rewrite reaches a call.
        if call["tool_name"] == shared_names.REMOTE_SERVER + "__send_message" \
                and shared_names.lane_brief_first_line(given, "message"):
            return 0
        at = local_time.clock()
        new = filled(given, lambda text: local_time.fill(text, at))
        if new != given:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "updatedInput": new}}))
    except Exception as e:
        print("send fill failed open: %s" % " ".join(("%s: %s" % (type(e).__name__, e)).split()), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
