"""The merge tool's claim line, as the tests of its readers build it: the one home of their copy.
It reads MERGE_CLAIM_PUSHED_LINE from hooks/shared_names.py. The literal fallback is the design's text, so a tree with no
constant fails a case on the missing behaviour, not on the import."""
import os
import sys

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hooks"))
import shared_names  # noqa: E402  the one home of the merge tool's printed lines

LINE = getattr(shared_names, "MERGE_CLAIM_PUSHED_LINE",
               "merge: the claim of #{n} is pushed to {branch} at {sha}. Nothing was merged. "
               "Run --confirm again when the new head is green.")


def claim_line(number, branch, sha):
    """The line for PR `number`, its head branch and the full sha of the claim commit."""
    return LINE.format(n=number, branch=branch, sha=sha)
