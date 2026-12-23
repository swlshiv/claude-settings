#!/usr/bin/env python3
"""Runs one shard of one test class: `class-shard.py <test file> <Class> <i>/<n>`, for .github/workflows/lane-touched-tests.yml.

A suite's own shard variable, such as MERGE_SHARD, shards only a run that names no test (testing/shards.py). This script runs the file as
`python <test file> <Class>` does, and passes the class's tests through the same select_shard, so the n shards are disjoint and together
hold every test of the class. A bad <i>/<n>, a shard with no test, or a file that runs no unittest.main exits non-zero.
"""
import os
import runpy
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "testing"))
from shards import select_shard  # noqa: E402  the one shard helper (testing/shards.py)


def main():
    if len(sys.argv) != 4 or not sys.argv[3]:
        raise SystemExit("usage: class-shard.py <test file> <Class> <i>/<n>. Nothing ran.")
    path, name, shard = sys.argv[1:]
    load = unittest.TestLoader.loadTestsFromNames

    def load_shard(loader, names, module=None):
        unittest.TestLoader.loadTestsFromNames = load  # for the file's own run only: a test that loads by name gets every test
        suite = select_shard(load(loader, names, module), shard, "shard")
        print(f"shard {shard} of {name}: {suite.countTestCases()} tests run", file=sys.stderr)
        return suite

    unittest.TestLoader.loadTestsFromNames = load_shard
    sys.argv = [path, name]
    sys.path.insert(0, os.path.dirname(os.path.abspath(path)))  # as `python <path>` sets it
    runpy.run_path(os.path.abspath(path), run_name="__main__")
    raise SystemExit(f"{path} ran no unittest.main, so no test ran")


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "hooks"))
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    main()
