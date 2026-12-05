#!/usr/bin/env python3
"""Checks, on a lane draft run, that each mutation row's required case name is a case line its suite printed.

Input: argv[1], the verdict log of the Linux touched-tests run (lane-touched-tests.yml sets VERDICT_LOG for that step and passes the
path here). bin/verdict writes one `=== verdict run <time>: <cmd>` header per suite run, and the suite is the .py file <cmd> names.
A section is the lines under one header; a suite run in more than one section (shards) reads as one.

Each row of hooks/mutate_guard.py's MUTATIONS (the literal rows and the folder rows of hooks/mutants/, read through touched-tests.py's
`home()`) is judged by its suite's section:
  ok       a case line (`mutate_shared.case_lines`: PASS, PASS:, FAIL or `ok `) holds the row's required name
           (`mutate_shared.names_required`, the runner's own substring rule);
  FAIL     the suite ran and no case line holds it: the row's mutant can never be called killed for the right cause;
  unknown  the suite has no section, the row is platform-only on this OS, the suite is hooks/test_guard.py (a Linux shard prints
           a quarter of its cases, and most drafts skip the suite), the row has no required name, or the name is only on SKIP lines.
Prints `PASS mutation names: N rows judged, U unknown` and exits 0, or one FAIL line per row and a count line, and exits 1.
A log that cannot be read exits 1: an unknown read is red in CI.
"""
import importlib.util
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", ".."))
HEADER = re.compile(r"^=== verdict run \S+ \S+: (.*)$")
SUITE_FILE = re.compile(r"""[^\s'"]+\.py""")
GUARD_SUITE = "hooks/test_guard.py"


def load_home():
    """The hooks/mutate_guard.py module, through touched-tests.py's home(), the one loader of it."""
    spec = importlib.util.spec_from_file_location("touched_tests_home", os.path.join(HERE, "touched-tests.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.home()


def suite_of(command):
    """The repo-relative .py file a verdict header's command names, or None (a command with no .py file)."""
    m = SUITE_FILE.search(command)
    if not m:
        return None
    path = m.group(0).replace("\\", "/")
    return path[2:] if path.startswith("./") else path


def sections(text):
    """{suite: [lines]} over the log's sections. A header with no suite file starts a section that is dropped."""
    out, current = {}, None
    for line in text.splitlines():
        m = HEADER.match(line)
        if m:
            suite = suite_of(m.group(1))
            current = out.setdefault(suite, []) if suite else None
        elif current is not None:
            current.append(line)
    return out


def row_suite(home, target):
    """The repo-relative path of the suite a MUTATIONS target runs."""
    return os.path.relpath(home.TARGETS[target][1], REPO).replace("\\", "/")


def judge(home, by_suite):
    """-> (rows judged ok or FAIL, rows unknown, FAIL lines). One pass over every row."""
    shared = home.mutate_shared
    judged = unknown = 0
    fails = []
    for entry in home.MUTATIONS:
        label, _old, _new, target, required, only_on = home.mutation_parts(entry)
        suite = row_suite(home, target)
        if not required or shared.skip_reason(only_on) or suite == GUARD_SUITE or suite not in by_suite:
            unknown += 1
            continue
        lines = by_suite[suite]
        if shared.names_required(shared.case_lines(lines), required):
            judged += 1
            continue
        if any(line.startswith("SKIP") and required in line for line in lines):
            unknown += 1
            continue
        judged += 1
        fails.append("FAIL %s | suite %s | required name <%s> is in no case line the suite printed" % (label, suite, required))
    return judged, unknown, fails


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if len(argv) != 2:
        print("usage: mutation-names.py <verdict log>")
        return 1
    try:
        with open(argv[1], encoding="utf-8", errors="replace") as f:
            text = f.read()
    except FileNotFoundError:
        # No suite ran through bin/verdict (a mutation suite runs bare, or the step ended before its first file), so no row has a section.
        print("note: no verdict log at %s, so every row reads unknown" % argv[1])
        text = ""
    except OSError as e:
        print("FAIL mutation names: cannot read the verdict log %s (%s), so no row was read" % (argv[1], e))
        return 1
    judged, unknown, fails = judge(load_home(), sections(text))
    if fails:
        print("\n".join(fails))
        print("mutation names: %d of %d rows name a case no line printed (%d unknown)" % (len(fails), judged, unknown))
        return 1
    print("PASS mutation names: %d rows judged, %d unknown" % (judged, unknown))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
