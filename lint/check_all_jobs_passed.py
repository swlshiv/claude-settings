#!/usr/bin/env python3
"""All-jobs-passed check: the workflow's all-jobs-passed job needs exactly the jobs that run on a pull request. Standard library only.

    python3 lint/check_all_jobs_passed.py --workflow PATH     # PATH is this repo's checks.yml

Exit 0 PASS, 1 FAIL, 2 UNKNOWN. The first line of output is `check_all_jobs_passed: PASS|FAIL|UNKNOWN: ...`; a FAIL
then prints one line per problem. The rules are all_jobs_passed_rules.all_problems (the cs rules: the job's shape, its
needs, its checkout pin, the jobs kept off it, the scope skips, and ci-done), run through all_jobs_passed_rules.check_workflow.
A file that cannot be read, a file with no `jobs:` mapping that holds a job (a `jobs:` line with a comment or a flow mapping after it
counts as none: the rules read a bare `jobs:` line only), or a rule run that raises, is UNKNOWN, never a pass.

A child repo's workflow takes the child rules instead: python3 lint/all_jobs_passed_rules.py --workflow PATH.
The fixture cases, and the cases that read the macOS jobs and the rollup's if, are lint/test_all_jobs_passed.py.
"""
import contextlib
import io
import os
import re
import sys

JOBS_MAPPING = re.compile(r"^jobs:[ \t]*\n(?:[ \t]*(?:#.*)?\n)*[ \t]+[A-Za-z0-9_'\"-]+:", re.MULTILINE)  # the jobs: key, then a job key under it
JOBS_WITH_TEXT = re.compile(r"^jobs:[ \t]*\S", re.MULTILINE)  # a jobs: line with a comment or a flow mapping after it: a mapping the rules' reader does not read
HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
from all_jobs_passed_rules import all_problems, check_workflow  # noqa: E402  the one home of the rules and of the file run


def main(args):
    if len(args) != 2 or args[0] != "--workflow":
        print("check_all_jobs_passed: UNKNOWN: usage: check_all_jobs_passed.py --workflow PATH")
        return 2
    path, out, code = args[1], io.StringIO(), None
    try:
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
            if not JOBS_MAPPING.search(text):  # no jobs: mapping with a job under it: no workflow this reader can judge
                if JOBS_WITH_TEXT.search(text):
                    print("check_all_jobs_passed: UNKNOWN: %s writes text after jobs: (a comment or a flow mapping), which the rules do not read; "
                          "put the jobs on indented lines under a bare jobs: line" % path)
                else:
                    print("check_all_jobs_passed: UNKNOWN: %s has no jobs: mapping with a job in it, so it is not read as a workflow" % path)
                return 2
    except (OSError, UnicodeDecodeError):
        pass  # check_workflow below names the cause of a file that cannot be read
    try:
        with contextlib.redirect_stdout(out):
            check_workflow(path, rules=all_problems)
    except SystemExit as done:  # check_workflow ends in sys.exit: 0 clean, 1 problems, 2 unreadable
        code = done.code
    except Exception as why:
        print("check_all_jobs_passed: UNKNOWN: the rules could not run on %s: %r" % (path, why))
        return 2
    lines = out.getvalue().splitlines()
    if code == 0:
        print("check_all_jobs_passed: PASS: %s" % path)
        return 0
    if code == 1:
        print("\n".join(["check_all_jobs_passed: FAIL: %d problems in %s" % (len(lines), path)] + ["  " + line for line in lines]))
        return 1
    print("check_all_jobs_passed: UNKNOWN: %s" % (lines[0] if lines else "the file could not be checked"))
    return 2


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hooks"))
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    sys.exit(main(sys.argv[1:]))
