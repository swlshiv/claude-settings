# Interim round 3 review of PR #5594 (the archive guard judges an untagged session by its work)

Reviewer agent a3c16cfe0854bd5cb (claude-sonnet-5-6), stopped 22:35 CST Dec 23, 2026 for the owner's pause. Head 76d1f6638866b7f3d1ab9c17bcd09f9ab69f9858 against main 64ed66a944c. No verdict yet.

## Proved
- F13 [Important] hooks/mutate_guard.py:3467-3470, row "load-brake: a newer own record does not clear an earlier set_session_tags call": its anchor `newest, tagged_after, newest_ccr = ccr["tags"], False, ccr` is stale. The line in hooks/own_session.py is now `newest, tagged_after, newest_ccr, bare = ...`. CI "added mutants" is red on it. Re-point the row.
- F14 [Important] hooks/mutants/lane-closes-after-records.py row 1, "a named branch with no evidence counts as covered": its anchor `        if not held:\n` matches twice (hooks/guard_merge.py:4668 and hooks/guard_readonly.py:277), so `mutate_shared.find_anchor` raises AmbiguousMutant. CI stops at F13 first, so fix both together.
- A local check of all 1078 mutant rows found only these two bad anchors.

## Unchecked, in this order
1. Possible fail-open crash: `_target_work` is called outside any `try` at hooks/guard_merge.py:4843. In `_scan`, a start call with no list tags and no brief line may raise KeyError at `made[made_id] = ... or creates[...]`, inside a `try` that catches KeyError. Not probed.
2. F9, F10, F11: run cases 4, 5 and 6 of scratchpad/r2-5594/probe.py.
3. F4 and F12: record wording against the code.
4. Behaviour 7: which caller of the shared tag reader has no case.
5. Whether each new mutant row is killed by its named case (row 2's anchor is unique).
6. The desktop topic case; `_brief_start_tags` when LANE_BRIEF_LINE does not match (looks safe by reading).
7. False alarms and bypasses in `archive_hit` and `_branch_repos`; test practices; glossary; earlier review comments; a probe on main.

Files: /private/tmp/claude-501/s/678554279291/scratchpad/r3-mutants.log (CI log), p5594/probe.py and r2-5594/probe.py in the same scratchpad (read, not run). Worktree: .claude/worktrees/agent-a3c16cfe0854bd5cb, detached at the head.
