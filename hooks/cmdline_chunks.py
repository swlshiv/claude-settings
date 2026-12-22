#!/usr/bin/env python3
"""Cut a long list of arguments into chunks that each fit one command line.

Windows caps a command line at 32,767 characters (hooks/limits.json, row windows-cmdline-chars). Past it, subprocess raises
FileNotFoundError (WinError 206) and the tool never starts. This module is the one home of the cut; a caller runs the tool
once per chunk. Standard library only: actions/code-check imports it from the repo the action is pinned to.
"""
import os
import subprocess
import sys

COMMAND_LINE_LIMIT_ROW = "windows-cmdline-chars"
FALLBACK_LIMIT = 32767  # used only when hooks/limits.py cannot answer; the same number as the row above  # time-pinned-ok: the Windows CreateProcessW limit, read from the windows-cmdline-chars row and copied here only as the no-reader fallback


def command_line_limit():
    """The command-line limit row's value, or FALLBACK_LIMIT when the limits file cannot be read."""
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.append(here)
    try:
        import limits  # the one home of the outsiders' numbers
        return int(limits.limit(COMMAND_LINE_LIMIT_ROW))
    except (ImportError, KeyError, ValueError, OSError):
        return FALLBACK_LIMIT


def chunks(prefix, items, slack=0):
    """`items` cut, in order, into lists whose command line (`prefix` then the chunk) stays under the limit. The count is the
    exact Windows line (subprocess.list2cmdline, the string Python hands CreateProcess), and the limit includes the
    terminating NUL, so a line of at most limit - 1 characters fits. `prefix` is the launcher and flags, so the fixed part
    of the line is counted. `slack` leaves room for a launcher that a start resolves to a longer path. An item too long to
    fit alone still gets its own chunk: the tool fails on it, as one call always did. No items gives no chunks."""
    limit = command_line_limit() - slack
    fixed = len(subprocess.list2cmdline([str(p) for p in prefix]))
    out, chunk, used = [], [], fixed
    for item in items:
        cost = 1 + len(subprocess.list2cmdline([str(item)]))  # the space before the argument, then the argument
        if chunk and used + cost >= limit:
            out.append(chunk)
            chunk, used = [], fixed
        chunk.append(item)
        used += cost
    if chunk:
        out.append(chunk)
    return out
