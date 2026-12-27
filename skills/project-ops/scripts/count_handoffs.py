#!/usr/bin/env python3
"""Count one session's main-session tool calls by the kinds a role should hand to agents. Run by hand only.

    python3 skills/project-ops/scripts/count_handoffs.py --transcript FILE [--since START]

START is an ISO 8601 time with a UTC offset. It prints `all: N`, then commit or push, GitHub (reads and writes,
a `gh` command or a GitHub MCP tool), page data, file reads (the Read tool, not a shell `cat`) and agent calls,
each as `K (P%)` of all calls. A call that does two kinds counts once in each, so the shares need not sum to 100.
A sidechain call and a second copy of one tool_use id add nothing. With --since, a record with no timestamp is
left out. A line that is no record is skipped. An input it cannot count prints one `unknown: <reason>` line and
exits 0. It prints no transcript text and writes no file.
"""
import argparse
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "..")
sys.path.insert(0, os.path.join(ROOT, "hooks"))
sys.path.insert(0, os.path.join(ROOT, "lint"))
import _transcript  # noqa: E402  the shared transcript readers
import pace_numbers  # noqa: E402  the record time, the window time and the spawn tools
from ci_wake import shell_segments  # noqa: E402  the shell readers the hooks use
from guard_merge import gh_call_of, git_call_of  # noqa: E402
from shared_names import SHELL_TOOLS  # noqa: E402  the one home of the shell tool names

GITHUB_MCP = "mcp__github__"
AGENT_TOOLS = pace_numbers.SPAWN_TOOLS + ("Workflow",)
KINDS = ("commit or push", "GitHub", "page data", "file reads", "agent calls")


def kinds_of(use):
    """The kinds of one tool_use block, from KINDS."""
    name = use.get("name") if isinstance(use.get("name"), str) else ""
    found = set()
    if name in SHELL_TOOLS:
        inp = use.get("input")
        command = inp.get("command") if isinstance(inp, dict) else None
        if isinstance(command, str):
            for segment in shell_segments(command, name == "PowerShell"):
                git = git_call_of(segment)
                if git and git[0] in ("commit", "push"):
                    found.add("commit or push")
                if gh_call_of(segment) is not None:
                    found.add("GitHub")
    if name.startswith(GITHUB_MCP):
        found.add("GitHub")
    if _transcript.is_page_call(name, use.get("input")):
        found.add("page data")
    if name == "Read":
        found.add("file reads")
    if name in AGENT_TOOLS:
        found.add("agent calls")
    return found


def count(records, since):
    """(calls, {kind: calls}) of the main session from `since` on, or None with no assistant record to count."""
    seen, total, counts, counted = set(), 0, dict.fromkeys(KINDS, 0), False
    for rec in records:
        if rec.get("isSidechain") or rec.get("type") == _transcript.BLOB_TYPE:
            continue
        when = pace_numbers.record_time(rec)
        inside = since is None or (when is not None and when >= since)
        counted = counted or (inside and rec.get("type") == "assistant")
        for use in _transcript.tool_uses(rec):
            use_id = use.get("id")
            # An id is marked before the time test: a later copy of an earlier call is no new call.
            if not isinstance(use_id, str) or use_id in seen:
                continue
            seen.add(use_id)
            if not inside:
                continue
            total += 1
            for kind in kinds_of(use):
                counts[kind] += 1
    return (total, counts) if counted else None


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--transcript", required=True)
    ap.add_argument("--since", metavar="START")
    args = ap.parse_args(argv)
    try:
        since = pace_numbers.window_moment(args.since).timestamp() if args.since else None
    except ValueError as err:
        ap.error(str(err))
    # No reason holds an exception's message: it can quote the transcript.
    try:
        result = count(_transcript.read_transcript(args.transcript), since)
    except OSError as err:
        print("unknown: cannot read the transcript (%s)" % err.strerror)
        return 0
    except UnicodeDecodeError:
        print("unknown: the transcript is not valid UTF-8")
        return 0
    except Exception as err:
        print("unknown: cannot count the transcript (%s)" % type(err).__name__)
        return 0
    if result is None:
        print("unknown: the transcript holds no main-session assistant record%s"
              % (" from that start" if args.since else ""))
        return 0
    total, counts = result
    print("all: %d" % total)
    for kind in KINDS:
        print("%s: %d (%d%%)" % (kind, counts[kind], round(100 * counts[kind] / total) if total else 0))
    return 0


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main(sys.argv[1:]))
