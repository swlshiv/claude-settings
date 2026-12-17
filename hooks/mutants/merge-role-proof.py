# Mutant rows for the merge-role-proof rule (hooks/guard_merge.py, ruling own-998-b-lane-branch-proof): a lane is proved by its
# checkout's branch. Each row drops one part of the branch proof. The anchor is the helper the lane-branch build adds, so a row
# reads STALE on a tree that lacks that build, and runs only after it lands.
# Row shape: (label, old text, new text, target, required case name), read by hooks/mutate_shared.py folder_files.

ROWS = [
    ("merge-role-proof: _lane_branch_proves is always true, so a lane on any checkout is proved",
     "def _lane_branch_proves(step, root):",
     "def _lane_branch_proves(step, root):\n    return True",
     "guard", "a lane whose record names its step is refused from a checkout on main"),
    ("merge-role-proof: _lane_branch_proves drops its repo test, so a step branch in another repo's origin is proved",
     "def _lane_branch_proves(step, root):",
     "def _lane_branch_proves(step, root):\n    return _lane_branch_of(root) in lane_head_refs(step)",
     "guard", "in another repo's origin"),
    ("merge-role-proof: _lane_branch_proves drops the lane/ form, so lane/<its step> is refused",
     "def _lane_branch_proves(step, root):",
     "def _lane_branch_proves(step, root):\n    return github_repo(root) == LANE_MERGE_REPO and _lane_branch_of(root) == step",
     "guard", "a lane on lane/<its step>, the other head form, allows"),
    ("merge-role-proof: _unproved_confirm ignores the --role step, so a lane's --role lane --step confirm names no step and is refused",
     '            step = flags.step if flags.role == ROLE_WITH_STEP else ""',
     '            step = ""',
     "guard", "a lane's --role lane --step confirm from its step's branch in claude-settings is allowed"),
]
