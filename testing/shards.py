"""The one home for splitting a fixture suite into shards by an environment variable, `<var>=<i>/<n>`.

A suite's entry point passes shard_loader(var) to unittest.main. With var unset the whole suite runs. With
var=<i>/<n> the run keeps every n-th test from index i-1, in load order, so the n shards are disjoint and
together hold every test. A bad value stops the run before any test runs, and the error names var.

A run that names test cases on the command line loads them by name, not through loadTestsFromModule, so
that run is not sharded. CI runs each shard step with no names.
"""
import os
import re
import sys
import unittest


def iter_tests(suite):
    for t in suite:
        yield from iter_tests(t) if isinstance(t, unittest.TestSuite) else [t]


def select_shard(suite, value, var):
    """"" keeps every test. "<i>/<n>" (1 <= i <= n) keeps every n-th test from index i-1. Anything else stops the run, naming var."""
    if value == "":
        return suite
    m = re.fullmatch(r"([1-9][0-9]*)/([1-9][0-9]*)", value)
    if not m or int(m.group(1)) > int(m.group(2)):
        raise SystemExit(f"{var}={value!r}: want <i>/<n> with 1 <= i <= n. Nothing ran.")
    i, n = int(m.group(1)), int(m.group(2))
    keep = list(iter_tests(suite))[i - 1::n]
    if not keep:
        raise SystemExit(f"{var}={value!r}: this shard holds no test. Nothing ran.")
    return unittest.TestSuite(keep)


def _identity(suite):
    return suite


def shard_loader(var, narrow=_identity):
    """A TestLoader for unittest.main: narrow the module's suite, shard it by var, and count the shard on stderr."""
    class ShardLoader(unittest.TestLoader):
        def loadTestsFromModule(self, *args, **kwargs):
            value = os.environ.get(var, "")
            suite = select_shard(narrow(super().loadTestsFromModule(*args, **kwargs)), value, var)
            if value:  # the count a reader sums across shards to see none dropped
                print(f"{var}={value}: {suite.countTestCases()} tests run in this shard", file=sys.stderr)
            return suite
    return ShardLoader()
