#!/usr/bin/env python3
"""Cases for skills/project-ops/scripts/count_handoffs.py. Standard library only.

    python3 skills/project-ops/tests/test_count_handoffs.py

Form under test: `count_handoffs.py --transcript FILE [--since START]`, START an ISO time with a UTC offset.
It prints six lines, in this order:

    all: N
    commit or push: K (P%)
    GitHub: K (P%)
    page data: K (P%)
    file reads: K (P%)
    agent calls: K (P%)

- A call is a main-session tool_use: a sidechain record and an api-request-blob copy add nothing, and one id counts once.
- With --since, a call before START is left out; a call at START counts.
- commit or push: a Bash or PowerShell command that runs `git commit` or `git push`. Words in a quoted string or a
  comment run nothing.
- GitHub (reads and writes, one kind): a command that runs `gh`, or a GitHub MCP tool. page data: the names that start
  under a PAGE_DATA_NAMES name. file reads: Read. agent calls: Agent, Task, Workflow.
- An input it cannot read, or with no record to count, prints one `unknown: <reason>` line and exits 0.
- It prints no transcript text and writes no file.

Each case runs the script as a subprocess, so a missing script fails on an assert, not on an import.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
sys.path.append(os.path.join(SKILL, "..", "..", "hooks"))
sys.path.append(os.path.join(SKILL, "..", "..", "lint"))
import _nowindow  # noqa: E402
import _test_temp  # noqa: E402  the one home of the run folder
import _transcript  # noqa: E402  the shared transcript readers

SCRIPT = os.path.join(SKILL, "scripts", "count_handoffs.py")
RUN = _test_temp.run_folder()
HANG_CAP = 60  # seconds; the script reads a few KB, so the cap sits far above a run
MARKER = "MARKER-transcript-text-7f3a"
KINDS = ("commit or push", "GitHub", "page data", "file reads", "agent calls")


def at(hm):
    """A transcript timestamp in UTC with milliseconds, as the real records write it."""
    return "2026-11-25T%s:00.000Z" % hm


def record(*calls, hm="10:00", sidechain=False, **extra):
    """One assistant record holding the (id, name, input) calls, with the marker in its text."""
    content = [{"type": "text", "text": MARKER}]
    content += [{"type": "tool_use", "id": i, "name": n, "input": inp} for i, n, inp in calls]
    return dict({"type": "assistant", "timestamp": at(hm), "isSidechain": sidechain,
                 "message": {"role": "assistant", "content": content}}, **extra)


# A page data call under each name form, a renamed server's among them (ruling own-tool-name-translator).
PAGE_DATA_NAMES = ("ArtifactData", "mcp__ArtifactData", "mcp__plugin_x_claude-artifacts__db_get")


def shell(use_id, command, name="Bash"):
    return (use_id, name, {"command": command})


def mixed_records():
    """20 main-session calls: 5 commit or push, 2 GitHub, 3 page data, 1 file read, 3 agent calls, 6 of no kind."""
    commands = [
        'git commit -m "%s"' % MARKER,
        "git -C /repo push origin HEAD:lane/x",
        "cd /repo && git commit -am y",
        """echo "// /* # it's here" && git push""",
        "git log --grep commit",
        'echo "git push"',
        "ls # git commit",
        "printf 'first line\ngit push\nlast line'",
    ]
    records = [record(shell("c%d" % n, command)) for n, command in enumerate(commands)]
    records.append(record(shell("ps", "git push", name="PowerShell")))
    records.append(record(shell("gh", "gh pr view 1"), ("mcp", "mcp__github__pull_request_read", {"note": MARKER})))
    records.append(record(*[("p%d" % n, prefix, {"action": "get", "slug": MARKER, "collection": MARKER})
                            for n, prefix in enumerate(PAGE_DATA_NAMES)]))
    read = record(("r", "Read", {"file_path": "/tmp/%s" % MARKER}))
    records += [read, read]  # one id logged twice is one call
    records.append(record(("a1", "Agent", {"prompt": MARKER}), ("a2", "Task", {}), ("a3", "Workflow", {})))
    records.append(record(("ts", "TaskStop", {}), ("g", "Grep", {"pattern": "x"})))
    records.append(record(("s1", "Read", {}), shell("s2", "git push"), ("s3", "Agent", {}), sidechain=True))
    records.append(record(shell("blob", "git push"), type="api-request-blob"))
    return records


MIXED_LINES = ["all: 20", "commit or push: 5 (25%)", "GitHub: 2 (10%)", "page data: 3 (15%)",
               "file reads: 1 (5%)", "agent calls: 3 (15%)"]


def write_bytes(data):
    folder = tempfile.mkdtemp(dir=RUN)
    path = os.path.join(folder, "session.jsonl")
    with open(path, "wb") as f:
        f.write(data)
    return path


def transcript(records):
    return write_bytes("".join(json.dumps(r) + "\n" for r in records).encode("utf-8"))


def run(path, since=None, cwd=RUN, home=None):
    argv = [sys.executable, SCRIPT, "--transcript", path]
    if since:
        argv += ["--since", since]
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    if home:
        env.update(HOME=home, USERPROFILE=home)
    # -> (exit code, stdout and stderr in one text)
    return _nowindow.run_until_hang(argv, hang=HANG_CAP, cwd=cwd, env=env, stderr=subprocess.STDOUT)[:2]


def tree(folder):
    """{path: size} of every file and folder under `folder`."""
    found = {}
    for root, dirs, files in os.walk(folder):
        for name in dirs + files:
            path = os.path.join(root, name)
            found[os.path.relpath(path, folder)] = os.path.getsize(path) if name in files else None
    return found


class CountCase(unittest.TestCase):
    def assert_counts(self, result, expected):
        code, out = result
        self.assertEqual((code, out.splitlines()), (0, expected), "counts differ")

    def test_fixture_reads_as_intended(self):
        # Green control: the shared reader sees the raw calls the fixture means to hold, the excluded ones too.
        ids = [b["id"] for r in _transcript.read_transcript(transcript(mixed_records()))
               for b in _transcript.tool_uses(r)]
        self.assertEqual((len(ids), len(set(ids))), (24, 23))

    def test_a_mixed_transcript_gives_the_known_counts_and_shares(self):
        self.assert_counts(run(transcript(mixed_records())), MIXED_LINES)

    def test_since_leaves_out_the_calls_before_it(self):
        path = transcript([record(("old", "Read", {}), hm="09:59"), record(("edge", "Agent", {}), hm="10:00"),
                           record(("new", "Read", {}), hm="10:01")])
        # 04:00 at -06:00 is 10:00 UTC.
        self.assert_counts(run(path, since="2026-11-25T04:00:00-06:00"),
                           ["all: 2", "commit or push: 0 (0%)", "GitHub: 0 (0%)", "page data: 0 (0%)",
                            "file reads: 1 (50%)", "agent calls: 1 (50%)"])

    def test_a_readable_transcript_with_no_call_counts_zero(self):
        code, out = run(transcript([record()]))
        lines = out.splitlines()
        self.assertEqual((code, lines[:1]), (0, ["all: 0"]), out)
        self.assertEqual([line.split(" (")[0] for line in lines[1:]], ["%s: 0" % kind for kind in KINDS])


class UnknownCase(unittest.TestCase):
    def assert_unknown(self, result):
        code, out = result
        lines = out.splitlines()
        self.assertEqual((code, len(lines)), (0, 1), "not one line with exit 0: %r" % out)
        self.assertRegex(lines[0], r"^unknown: \S")
        self.assertNotIn(MARKER, out)

    def test_a_missing_file_is_unknown(self):
        self.assert_unknown(run(os.path.join(tempfile.mkdtemp(dir=RUN), "absent.jsonl")))

    def test_bytes_that_are_not_utf8_are_unknown(self):
        self.assert_unknown(run(write_bytes(b"\xff\xfe\x00 not utf-8\n")))

    def test_an_empty_file_is_unknown(self):
        self.assert_unknown(run(write_bytes(b"")))

    def test_lines_that_are_no_record_are_unknown(self):
        self.assert_unknown(run(write_bytes(("{%s\n[1]\nplain text\n" % MARKER).encode("utf-8"))))

    def test_a_start_after_the_last_record_is_unknown(self):
        self.assert_unknown(run(transcript(mixed_records()), since="2026-11-26T00:00:00+00:00"))


class NoTraceCase(unittest.TestCase):
    def test_counting_prints_no_transcript_text(self):
        path = transcript(mixed_records())
        with open(path, "a", encoding="utf-8") as f:
            f.write("not json %s\n" % MARKER)
        code, out = run(path)
        self.assertIn("all: ", out, "scope: nothing was counted")
        self.assertNotIn(MARKER, out)

    def test_counting_writes_no_file(self):
        path = transcript(mixed_records())
        cwd, home = tempfile.mkdtemp(dir=RUN), tempfile.mkdtemp(dir=RUN)
        folders = (cwd, home, os.path.dirname(path))
        before = [tree(f) for f in folders]
        code, out = run(path, cwd=cwd, home=home)
        self.assertEqual(out.splitlines(), MIXED_LINES, "scope: the counts are wrong or absent")
        self.assertEqual([tree(f) for f in folders], before)


if __name__ == "__main__":
    unittest.main()
