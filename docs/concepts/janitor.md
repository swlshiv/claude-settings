# Concept: janitor

Built from commit 1f412975dc2a3d0e8e4e14b063283e7e28633b96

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
Built from store commit b108bd43812c8f9708cd5a11e2c9817bfa407165

Built from records commit 1f412975dc2a3d0e8e4e14b063283e7e28633b96

- owner, 2026-11-14T19:57:58-06:00: `"a"` — store own-828-a-sessionend-this-repo-only, step watcher-builtin-hook-survey
- owner, 2026-11-07T15:05:00-06:00: `"a live-form lock whose pid is dead keeps the tree unless the agent's stop row and idle proof exist (owner pick 15:05 CST Nov 7, confirmed 07:51 CST Nov 12)"` — store dead-host-lock-keeps-tree, step backlog-drain
- owner, 2026-11-04T07:00:00-06:00: `"One repo at SessionEnd; machine-wide only in the daily job"` — store watchers-sessionend-250a, step watchers-plan-lanes
- record, no date: "One copy, in `janitor/`." — janitor-one-machine-wide-sweep, no step
- record, no date: "Parent and child." — janitor-one-machine-wide-sweep, no step
- record, no date: "A test run's leftover process is stopped once its folder is gone." — janitor-one-machine-wide-sweep, no step
- record, no date: "Stale registrations are pruned by git's own word." — janitor-one-machine-wide-sweep, no step
- record, 2026-12-23: "A stale agent lock does not keep a worktree." — janitor-one-machine-wide-sweep, no step
- record, no date: "Worktree removal." — janitor-one-machine-wide-sweep, no step
- record, no date: "Every `--confirm` run leaves a trace." — janitor-one-machine-wide-sweep, no step
- record, 2026-12-15: "One installer core, two thin installers." — janitor-one-machine-wide-sweep, no step
- record, no date: "The daily job's logs have a reader and no cap." — janitor-one-machine-wide-sweep, no step
- record, no date: "A branch leaves "checked out" with its worktree, in the same run." — janitor-one-machine-wide-sweep, no step
- record, no date: "`--tier1` is the one mode that acts without `--confirm`." — janitor-one-machine-wide-sweep, no step
- record, no date: "Leftover folders are deleted only when proven twice." — janitor-one-machine-wide-sweep, no step
- record, no date: "The sweep never runs code a repository supplies." — janitor-one-machine-wide-sweep, no step
- record, no date: "Automatic, and a repository opts out." — janitor-one-machine-wide-sweep, no step
- record, no date: "The default branch." — janitor-one-machine-wide-sweep, no step
- record, 2026-11-04: "Two triggers." — janitor-one-machine-wide-sweep, no step
- record, no date: "A reaped branch leaves a tombstone." — janitor-one-machine-wide-sweep, no step
- record, no date: "Liveness." — janitor-one-machine-wide-sweep, no step
- record, no date: "Proof." — janitor-one-machine-wide-sweep, no step
- record, no date: "Other tiers have their own records." — janitor-one-machine-wide-sweep, no step
- record, 2026-12-23: When a worktree may be removed, ruling text: `` An agent's worktree is a folder directly under `<repo>/.claude/worktrees/` named `agent-*`, or `wf_<run>-<n>` for a workflow agent (`sweep._is_agent_worktree`).… `` — when-a-worktree-may-be-removed, no step
- record, 2026-09-24: Unattended sweep stops proven orphans, ruling text: `` **What an unattended run can stop.** A `--confirm` run, run by the SessionEnd hook or the scheduled task, can send one signal to one process. `` — sweep-stops-proven-orphans, no step
- record, no date: Agent-end reap stops what a finished agent left, ruling text: `The goal: when an agent ends, each process it left under its own worktree stops.` — agent-end-reap-stops-leftovers, no step
- record, 2026-10-11: Build folders are reaped at agent end, ruling text: `Owner, 2026-10-11: the agent-end reap also deletes build folders.` — build-dirs-reaped-at-agent-end, no step
- record, no date: The SessionEnd sweep is armed, because Windows liveness is proven, ruling text: `` The `SessionEnd` hook in `settings.json` runs `janitor/session_end_sweep.py`. `` — session-sweep-armed-on-liveness, no step
- record, 2026-11-24: A session record whose folder is gone stands in no tree, ruling text: `A session record whose folder is gone stands in no tree, for a removal that the dirty, locked and unmerged keeps also guard (owner, 20:53 CST Nov 24 2026).` — session-record-gone-folder, no step
- record, no date: A branch is redundant by patch, not by ancestry, ruling text: `` The sweep (`janitor-one-machine-wide-sweep`, the janitor is one machine-wide sweep) reaps a local branch when the branch is an ancestor of the base, or when `gi… `` — branch-redundant-by-patch, no step
- record, 2026-10-22: Test temp files live in one run folder per test run, ruling text: `Each test run writes temp files only in its own run folder, under one temp root per repo, and removes that folder at teardown.` — test-temp-standard, no step
- record, 2026-11-20: A red run or mutant copies an old commit to the test temp root, and the copy goes when its run ends, ruling text: `Owner, 2026-11-20 13:26 CST: a red-run or mutant copy of an old commit is made where the guards allow and the sweep knows, and is removed when its run ends.` — red-run-copies-in-temp, no step
- record, 2026-11-23: A non-draft PR that is red and idle for 2 hours returns to draft, ruling text: `Owner ruling R6, typed 2026-11-23 10:54 CST.` — idle-red-pr-returns-to-draft, no step
- record, no date: A DerivedData folder whose workspace is gone is reaped after an hour, ruling text: `` The machine-wide sweep (`janitor-one-machine-wide-sweep`) removes an Xcode DerivedData folder whose project no longer exists. `` — gone-workspace-derived-data, no step
- unknown: record leftover-temp-reap has no ruling section
- unknown: record windows-temp-sweep has no ruling section
- unknown: record sweep-shuts-down-idle-simulators has no ruling section
<!-- concept-rulings:end -->
