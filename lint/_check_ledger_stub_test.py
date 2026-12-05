"""A stand-in for lint/check_ledger.py: the same names, and it judges nothing.

lint/test_check_ledger.py runs its cases against it with --stand-in lint/_check_ledger_stub_test.py (the red run).
Each refusal case then fails on its own assert, never on a missing module. HANDOFF_FILES is empty here, so the
case that needs a listed handoff file fails on its scope assert first.
"""
from collections import namedtuple

Problem = namedtuple("Problem", "rule path line message remedy")

HANDOFF_FILES = ()


def problems(folder, base_tree, repo, *, dropped=(), handoff=None, prune=False, transcript=None, rev="HEAD",
             name="claude-settings"):
    """No problem for any push: every refusal case fails on its assert, and the pass cases pass."""
    return []
