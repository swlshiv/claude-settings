"""Pins for lint/quiet_gap_report.py, the on-demand report of each CI step's longest quiet gap (decision hang-stop).
Named failure: a run that was read shows no rows or the wrong 1.5 x, a step with no figure is left out, or a failed read
prints as an empty report. Every read is a fake: no network."""
import io
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import quiet_gap_report as report  # noqa: E402

STAMP = "2026-12-25T17:54:51.2580992Z "
LOG = "\n".join(STAMP + t for t in (
    "##[group]Run python3 a.py",
    "##[group]Run python3 b.py",
    "##[group]Run actions/checkout@08c6903cd8c0fde910a37f88322edcfb5dd907a8",
    "##[group]Run python3 hooks/mutate_guard.py",
    "verdict: longest quiet gap: seconds=10 run=python3 a.py",
    "verdict: longest quiet gap: seconds=25 run=python3 a.py",
    "verdict: longest quiet gap: seconds=7 run=python3 hooks/mutate_guard.py",
    "echo \"verdict: longest quiet gap: seconds=999 run=quoted\"",
))


def reader(jobs=None, log=LOG, fail=None, refuse_without_flag=False):
    calls = []

    def read(args):
        calls.append(args)
        path = args[-1]
        if fail and fail in path:
            return 1, "", "HTTP 502"
        if path.endswith("/logs"):
            if refuse_without_flag and report.ESCAPE_FLAG not in args:
                return 1, "", "the response holds escape sequences: pass --allow-escape-sequences"
            return 0, log, ""
        if "/jobs" in path:
            rows = jobs if jobs is not None else [{"id": 7, "name": "checks", "conclusion": "success"},
                                                  {"id": 8, "name": "skipped job", "conclusion": "skipped"}]
            return 0, json.dumps({"total_count": len(rows), "jobs": rows}), ""
        if "checks.yml" in path and "event=push" in path:
            return 0, json.dumps({"workflow_runs": [{"id": 1}]}), ""
        return 0, json.dumps({"workflow_runs": []}), ""

    read.calls = calls
    return read


def printed(read):
    out = io.StringIO()
    rc = report.main([], read=read, out=out)
    return rc, out.getvalue()


class Report(unittest.TestCase):
    def test_each_step_gets_its_longest_gap_and_one_and_a_half_times_it(self):
        rc, out = printed(reader())
        self.assertEqual(rc, 0, out)
        self.assertIn("25s window=38s runs=1 checks | python3 a.py", out)
        self.assertNotIn("999", out, "a quoted line was read as a gap line")
        self.assertIn("longest of any step: 25s window=38s", out)

    def test_a_step_with_no_figure_is_listed_as_unmeasured_and_a_uses_step_is_not(self):
        rc, out = printed(reader())
        self.assertIn("unmeasured: checks | python3 b.py", out)
        self.assertNotIn("actions/checkout", out)

    def test_a_mutation_step_says_the_beat_masks_its_silence(self):
        rc, out = printed(reader())
        line = next(l for l in out.splitlines() if "mutate_guard" in l)
        self.assertIn("beat", line)

    def test_a_skipped_job_is_not_read_and_the_calls_are_counted(self):
        read = reader()
        rc, out = printed(read)
        self.assertFalse([a for a in read.calls if "/jobs/8/logs" in a[-1]], read.calls)
        self.assertIn("gh calls: %d" % len(read.calls), out)

    def test_a_refused_log_is_read_once_more_with_the_escape_flag(self):
        read = reader(refuse_without_flag=True)
        rc, out = printed(read)
        self.assertEqual(rc, 0, out)
        self.assertIn("python3 a.py", out)

    def test_a_failed_read_prints_unknown_and_exits_1(self):
        rc, out = printed(reader(fail="/logs"))
        self.assertEqual(rc, 1)
        self.assertIn("unknown", out)
        self.assertNotIn("window=", out)

    def test_no_gap_line_anywhere_says_so(self):
        rc, out = printed(reader(log=STAMP + "##[group]Run python3 a.py"))
        self.assertEqual(rc, 0, out)
        self.assertIn("no run read carries the gap line", out)


if __name__ == "__main__":
    unittest.main()
