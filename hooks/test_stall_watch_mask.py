#!/usr/bin/env python3
"""The STALL report of hooks/stall_watch.py masks GitHub tokens. Standard library only.

Run it from the repository root:

    python3 hooks/test_stall_watch_mask.py

It has its own short file because hooks/test_stall_watch.py takes minutes and no case name. It calls report() in this
process, with a stand-in process table and no lsof, so it lists no real process. Every token is a fake.
"""
import contextlib
import io
import os
import sys
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.append(os.path.join(HERE, "..", "lint"))  # appended: a lint module never shadows a hook module
import _test_temp  # noqa: E402  test-temp-standard: one run folder per run (lint/_test_temp.py)
import stall_watch  # noqa: E402  the module under test
from case_runner_test import run_cases  # noqa: E402  the one case runner (hooks/case_runner_test.py)

RUN = _test_temp.run_folder()
CLASSIC = "gho_Fake0123456789abcdefghijklmnopqrstuv"  # in the process command line
FINE = "github_pat_Fake0123456789_abcdefghijklmnop"  # in the last output lines


def report_masks_tokens_in_command_lines_and_output():
    log = os.path.join(RUN, "job.log")
    with open(log, "w", encoding="utf-8") as f:
        f.write("cloning with %s now\n" % FINE)
    rows = [("4242", "S", "00:05", "curl -H token:%s https://example.invalid" % CLASSIC)]
    out = io.StringIO()
    with mock.patch.object(stall_watch, "job_tree", return_value=rows), \
            mock.patch.object(stall_watch.shutil, "which", return_value=None), contextlib.redirect_stdout(out):
        stall_watch.report(4242, 2, log)
    text = out.getvalue()
    checks = (("curl -H token:" in text and "cloning with " in text, "the report lost the command line or the output line"),
              (CLASSIC not in text, "the report shows the token in a process command line"),
              (FINE not in text, "the report shows the token in the last output lines"),
              ("token:gho_*** https://example.invalid" in text, "the gho_ token is not cut to its prefix and ***"),
              ("cloning with github_pat_*** now" in text, "the github_pat_ token is not cut to its prefix and ***"))
    return [problem for ok, problem in checks if not ok]


if __name__ == "__main__":
    sys.exit(run_cases([report_masks_tokens_in_command_lines_and_output]))
