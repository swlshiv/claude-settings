# Mutant rows for the merge-confirm-repo refusal text (hooks/guard_merge.py): which lane step the refusal names. The anchor is
# `_step_note(step, root)`, which returns the sentence about the step on record ("" for none), so a row reads STALE on a tree that
# lacks that build. The last row shadows `_lane_merge_repos`, which `_step_note` calls before it prints a remedy.
# Row shape: (label, old text, new text, target, required case name), read by hooks/mutate_shared.py folder_files.

ROWS = [
    ("merge-confirm-repo: _step_note says nothing, so a wrong step on record is not named",
     "def _step_note(step, root):",
     'def _step_note(step, root):\n    return ""',
     "guard", "a confirm with another step on record is refused and names that step"),
    ("merge-confirm-repo: _step_note says nothing when no step is on record",
     "def _step_note(step, root):",
     'def _step_note(step, root):\n    if not step:\n        return ""',
     "guard", "a confirm with no step on record is refused and says so"),
    ("merge-confirm-repo: _step_note says nothing for a checkout on no lane branch",
     "def _step_note(step, root):",
     'def _step_note(step, root):\n    if step and not (_lane_branch_of(root) or "").startswith(LANE_BRANCH_PREFIX):\n        return ""',
     "guard", "a confirm from a checkout on no lane branch is refused, says so"),
    ("merge-confirm-repo: _step_note takes every repo as listed, so it prints a remedy the role rule refuses",
     "def _step_note(step, root):",
     "def _step_note(step, root):\n    _lane_merge_repos = lambda: [_origin_repo(root)]",
     "guard", "a confirm in a repo the list does not name gets no step remedy"),
]
