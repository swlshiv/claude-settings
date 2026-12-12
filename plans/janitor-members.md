# janitor: members

Source: Sonnet audit, 09:03 CST Nov 29 2026, of origin/main 97240a5c and origin/roadmap 38366d1a.

Purpose: sweeps, reaping, and temp files.

Test: a rule belongs here when it says how the janitor or a reap finds and removes machine leftovers, or what it keeps. Leftovers are branches, worktrees, orphan processes, temp or run folders, and idle simulators.

## Members

- record: the-janitor-is-one-machine-wide-sweep
- record: when-a-worktree-may-be-removed
- record: unattended-sweep-stops-proven-orphans
- record: agent-end-reap-stops-what-a-finished-agent-left
- record: build-dirs-reaped-at-agent-end
- record: session-end-sweep-is-disarmed-until-liveness-is-proven
- record: session-record-gone-folder
- record: leftover-temp-reap
- record: a-branch-is-redundant-by-patch-not-by-ancestry
- record: windows-temp-sweep
- record: test-temp-standard
- record: red-run-copies-in-temp
- record: sweep-shuts-down-idle-simulators
- record: idle-red-pr-returns-to-draft
- ruling: dead-host-lock-keeps-tree
- ruling: own-828-a-sessionend-this-repo-only
- ruling: watchers-sessionend-250a
