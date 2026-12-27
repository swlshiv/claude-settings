# Concept: janitor

Janitor covers sweeps, reaping, and temp files. A rule belongs here when it says how the janitor or a reap finds and removes machine leftovers, or what it keeps. Leftovers are branches, worktrees, orphan processes, temp or run folders, and idle simulators. Each ruling or record that governs that work is a member below: a ruling by its id in the ruled store, a record by its slug. The rulings list is on the branch `pages`, not on main; see the GLOSSARY row "generated index".

## Members

- record: janitor-one-machine-wide-sweep
- record: when-a-worktree-may-be-removed
- record: sweep-stops-proven-orphans
- record: agent-end-reap-stops-leftovers
- record: build-dirs-reaped-at-agent-end
- record: session-sweep-armed-on-liveness
- record: session-record-gone-folder
- record: leftover-temp-reap
- record: branch-redundant-by-patch
- record: windows-temp-sweep
- record: test-temp-standard
- record: red-run-copies-in-temp
- record: sweep-shuts-down-idle-simulators
- record: idle-red-pr-returns-to-draft
- ruling: dead-host-lock-keeps-tree
- ruling: own-828-a-sessionend-this-repo-only
- ruling: watchers-sessionend-250a
- record: gone-workspace-derived-data

## Rulings

<!-- concept-rulings:begin -->
<!-- concept-rulings:end -->
