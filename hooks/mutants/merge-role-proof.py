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
    ("merge-role-proof: _checkout_is_lane drops its repo condition, so a step lease or a lane/ branch in another repo is judged a lane",
     "    if not repo or repo.lower() != LANE_MERGE_REPO.lower():\n        return False\n    branch = ",
     "    if not repo:\n        return False\n    branch = ",
     "guard", "an untagged record holding the step lease in another repo: an MCP ready mark is allowed"),
    ("merge-role-proof: _checkout_is_lane drops the lane/ prefix, so any branch of claude-settings is judged a lane",
     "    if branch.startswith(LANE_BRANCH_PREFIX) and not",
     "    if branch and not",
     "guard", "an untagged record on the bare step slug with no role file: an MCP ready mark is allowed"),
    ("merge-role-proof: _own_step_lease_held passes on a failed lease read, so an unread lease proves no lane",
     "    except Exception:\n        return True\n\n\ndef _checkout_is_lane",
     "    except Exception:\n        return False\n\n\ndef _checkout_is_lane",
     "guard", "an untagged record whose step lease read fails in claude-settings: an MCP ready mark is refused"),
    ("merge-role-proof: agent_send_hit reads the lease before spawn_kinds, so a send to an unnamed spawn is refused on an unread lease",
     '    if (spawn_kinds(transcript) or {}).get(target) != "named":\n        return None\n',
     '    if _own_record_is_lane(transcript, folder):\n        return "deny", "SendMessage to a bare agent id"\n'  # glossary-ok: "deny" is the hook API's decision value, which the guard emits
     '    if (spawn_kinds(transcript) or {}).get(target) != "named":\n        return None\n',
     "guard", "an unreadable step lease and a send to an unnamed spawn's bare id: allowed, the lease is read last"),
    ("merge-role-proof: _checkout_is_lane drops the batch runner's exemption, so a batch runner on lane/<step> is judged a lane",
     "    if branch.startswith(LANE_BRANCH_PREFIX) and not _lease_proves((LEASE_BATCH,), own_id, root):",
     "    if branch.startswith(LANE_BRANCH_PREFIX):",
     "guard", "a batch runner on lane/<step> in claude-settings with its batch lease: an MCP ready mark is allowed"),
]
