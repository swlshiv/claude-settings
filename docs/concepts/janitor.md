# Concept: janitor

Janitor covers sweeps, reaping, and temp files. A rule belongs here when it says how the janitor or a reap finds and removes machine leftovers, or what it keeps. Leftovers are branches, worktrees, orphan processes, temp or run folders, and idle simulators. Each ruling or record that governs that work is a member below: a ruling by its id in the ruled store, a record by its slug. The rulings list is not kept here. CI writes it to the branch `pages`: `git show origin/pages:docs/concepts/janitor.md`.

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
- record: gone-workspace-derived-data

## Rulings

<!-- concept-rulings:begin -->
<!-- concept-rulings:end -->
