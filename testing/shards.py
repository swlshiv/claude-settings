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


def cut_shard(items, value, var, unit="item", count=True):
    """The one split rule. "" keeps every item. "<i>/<n>" (1 <= i <= n) keeps every n-th item from index i-1. Anything else, or a shard
    that holds no item, stops the run, naming var. With a value set and `count`, the number kept goes to stderr, so a reader sums the
    shards to see none dropped. A suite with its own main() calls this on the list of its units."""
    items = list(items)
    if value == "":
        return items
    m = re.fullmatch(r"([1-9][0-9]*)/([1-9][0-9]*)", value)
    if not m or int(m.group(1)) > int(m.group(2)):
        raise SystemExit(f"{var}={value!r}: want <i>/<n> with 1 <= i <= n. Nothing ran.")
    i, n = int(m.group(1)), int(m.group(2))
    keep = items[i - 1::n]
    if not keep:
        raise SystemExit(f"{var}={value!r}: this shard holds no {unit}. Nothing ran.")
    if count:
        print(f"{var}={value}: {len(keep)} of {len(items)} {unit}s run in this shard", file=sys.stderr)
    return keep


def select_shard(suite, value, var):
    """cut_shard over the tests of a unittest suite: "" gives the suite back."""
    if value == "":
        return suite
    return unittest.TestSuite(cut_shard(iter_tests(suite), value, var, unit="test", count=False))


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
