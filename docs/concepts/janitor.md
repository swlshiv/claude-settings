# Concept: janitor

Janitor covers sweeps, reaping, and temp files. A rule belongs here when it says how the janitor or a reap finds and removes machine leftovers, or what it keeps. Leftovers are branches, worktrees, orphan processes, temp or run folders, and idle simulators. Each ruling or record that governs that work is a member below: a ruling by its id in the ruled store, a record by its slug. The list under "Rulings" is generated from those members and is never edited by hand: change the member list, then run `python3 lint/hook_catalog.py --concepts`.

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
Built from store commit aa62ce2f10f944b09a891dbf10ae270a8e48c346

Built from records commit ea72d8918d929bd9cdce2b7030f3010376650fc7

- 2026-11-14T19:57:58-06:00, store text: `Owner, page item 828 (pick-sessionend-machine-wide), option a, saved 19:57:58 CST Nov 14:…` — store own-828-a-sessionend-this-repo-only, step watcher-builtin-hook-survey
- 2026-11-07T15:05:00-06:00, store text: `Owner pick, 15:05 CST Nov 7, confirmed 07:51 CST Nov 12, as reported in the body of PR 2783 (the PR decision text calls it a coordinator pick).` — store dead-host-lock-keeps-tree, step backlog-drain
- 2026-11-04T07:00:00-06:00, store text: `Owner, page item 250 (watchers-sessionend-sweep), pick a: one repo at SessionEnd, machine-wide only in the daily job.` — store watchers-sessionend-250a, step watchers-plan-lanes
- record, no date: "One copy, in `janitor/`." — the-janitor-is-one-machine-wide-sweep, no step
- record, no date: "Parent and child." — the-janitor-is-one-machine-wide-sweep, no step
- record, no date: "Stale registrations are pruned by git's own word." — the-janitor-is-one-machine-wide-sweep, no step
- record, 2026-10-25: "A stale agent lock does not keep a worktree." — the-janitor-is-one-machine-wide-sweep, no step
- record, no date: "Worktree removal." — the-janitor-is-one-machine-wide-sweep, no step
- record, no date: "Every `--confirm` run leaves a trace." — the-janitor-is-one-machine-wide-sweep, no step
- record, no date: "The daily job's logs have a reader and no cap." — the-janitor-is-one-machine-wide-sweep, no step
- record, no date: "A branch leaves "checked out" with its worktree, in the same run." — the-janitor-is-one-machine-wide-sweep, no step
- record, no date: "`--tier1` is the one mode that acts without `--confirm`." — the-janitor-is-one-machine-wide-sweep, no step
- record, no date: "Leftover folders are deleted only when proven twice." — the-janitor-is-one-machine-wide-sweep, no step
- record, no date: "The sweep never runs code a repository supplies." — the-janitor-is-one-machine-wide-sweep, no step
- record, no date: "Automatic, and a repository opts out." — the-janitor-is-one-machine-wide-sweep, no step
- record, no date: "The default branch." — the-janitor-is-one-machine-wide-sweep, no step
- record, 2026-11-04: "Two triggers." — the-janitor-is-one-machine-wide-sweep, no step
- record, no date: "A reaped branch leaves a tombstone." — the-janitor-is-one-machine-wide-sweep, no step
- record, no date: "Liveness." — the-janitor-is-one-machine-wide-sweep, no step
- record, no date: "Proof." — the-janitor-is-one-machine-wide-sweep, no step
- record, no date: "Other tiers have their own records." — the-janitor-is-one-machine-wide-sweep, no step
- record, 2026-10-27: When a worktree may be removed, ruling text: `` Four idle limits. 30 min: agent-end reap. 1 h: unattended `--confirm`, a merged tree. 4 h: session-end agent rule. 24 h: unattended `--confirm`, a pushed tree t… `` — when-a-worktree-may-be-removed, no step
- record, 2026-09-24: Unattended sweep stops proven orphans, ruling text: `` **What an unattended run can stop.** A `--confirm` run, run by the SessionEnd hook or the scheduled task, can send one signal to one process. `` — unattended-sweep-stops-proven-orphans, no step
- record, no date: Agent-end reap stops what a finished agent left, ruling text: `The goal: when an agent ends, each process it left under its own worktree stops.` — agent-end-reap-stops-what-a-finished-agent-left, no step
- record, 2026-10-11: Build folders are reaped at agent end, ruling text: `Owner, 2026-10-11: the agent-end reap also deletes build folders.` — build-dirs-reaped-at-agent-end, no step
- record, no date: The SessionEnd sweep is armed, because Windows liveness is proven, ruling text: `` The `SessionEnd` hook in `settings.json` runs `janitor/session_end_sweep.py`. `` — session-end-sweep-is-disarmed-until-liveness-is-proven, no step
- record, 2026-11-24: A session record whose folder is gone stands in no tree, ruling text: `A session record whose folder is gone stands in no tree, for a removal that the dirty, locked and unmerged keeps also guard (owner, 20:53 CST Nov 24 2026).` — session-record-gone-folder, no step
- record, no date: A branch is redundant by patch, not by ancestry, ruling text: `` The sweep (`the-janitor-is-one-machine-wide-sweep`, the janitor is one machine-wide sweep) reaps a local branch when the branch is an ancestor of the base, or w… `` — a-branch-is-redundant-by-patch-not-by-ancestry, no step
- record, 2026-10-22: Test temp files live in one run folder per test run, ruling text: `Each test run writes temp files only in its own run folder, under one temp root per repo, and removes that folder at teardown.` — test-temp-standard, no step
- record, 2026-11-20: A red run or mutant copies an old commit to the test temp root, and the copy goes when its run ends, ruling text: `Owner, 2026-11-20 13:26 CST: a red-run or mutant copy of an old commit is made where the guards allow and the sweep knows, and is removed when its run ends.` — red-run-copies-in-temp, no step
- record, 2026-11-23: A non-draft PR that is red and idle for 2 hours returns to draft, ruling text: `Owner ruling R6, typed 2026-11-23 10:54 CST.` — idle-red-pr-returns-to-draft, no step
- record, no date: A DerivedData folder whose workspace is gone is reaped after an hour, ruling text: `` The machine-wide sweep (`the-janitor-is-one-machine-wide-sweep`) removes an Xcode DerivedData folder whose project no longer exists. `` — gone-workspace-derived-data, no step
- unknown: record leftover-temp-reap has no ruling section
- unknown: record windows-temp-sweep has no ruling section
- unknown: record sweep-shuts-down-idle-simulators has no ruling section
<!-- concept-rulings:end -->
