# A desktop self archive is refused as a false alarm

- **What.** The archive guard refuses a desktop `self` archive, the call `mcp__ccd_session_mgmt__archive_session` with `session_id: "self"`. The refusal is a false alarm. Review of pull request 4681, the archive guard extension, found that every desktop `self` archive is refused. That pull request merged as commit 67be593. A prior-work search also found commits de6f92034b, 5c7d18d9a2 and ca237e5f68. Their content is not read for this record.
- **Where.** `hooks/guard_merge.py`, `archive_hit`, in the branch for the desktop tool when the target is `ARCHIVE_SELF`. The branch resolves the caller with `override.remote_session_id()`. That function reads `CLAUDE_CODE_REMOTE_SESSION_ID` (`hooks/override.py`). When that variable is unset, the branch refuses with `ARCHIVE_SELF_REASON`.
  - The review named a different cause: `hooks/lease.py` reads `CLAUDE_CODE_HOST_SESSION_ID`, and the test harness does not strip it. A code read for this record shows the lease reads that variable only to write a `local:` line into a lease record. The archive path does not read it. So the review's cause does not explain this refusal. Show the real cause with a red test before any fix.
  - Review also found these open gaps. None is re-measured here.
    - The folder order (`worktreePath`, the main checkout cut from it, `cwd`, `originCwd`) has pinning cases for `originCwd` and for the cut before `cwd`; none pins `cwd` alone.
    - A `prState` that is neither `MERGED` nor `CLOSED` is refused as open. No test pins that.
    - `origin/main` is hard-coded in `_desktop_branch_landed` and `_desktop_unheld`.
    - A lane with `MERGED` or `CLOSED` passes with no branch read.
    - The remedy text for an explicit session id has no pinning test.
    - `shared_names.REMOTE_OUTWARD_TOOLS` lacks the desktop tool. `lint/test_settings_matcher.py` reads that tuple, so it does not check the desktop tool's matcher.
    - Doc drift in `docs/decisions/auto-mode-owner-acts.md`. The decision names only the remote archive tool, not the desktop tool. The exact drift is not measured.
- **Decision.** `session-tiers`, the lane-close rules the archive guard enforces. It does not name this refusal.
- **Retire.** A case in `hooks/test_guard.py`, family `lane-closes-after-records`. It runs a desktop `self` archive of a lane whose pull request is merged, with the caller's own session id set in `CLAUDE_CODE_REMOTE_SESSION_ID`, and expects the archive to be allowed. Red first on the current code. Run `env GUARD_FAMILY=lane-closes-after-records python3 hooks/test_guard.py`.
