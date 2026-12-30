# Worktree reuse: a new agent claims a finished agent's tree

## The ruling

- owner, 2026-12-28 11:20 CST: keep Windows Defender as light on this PC as we can, as part of the brake work. Defender scans each file we write. Debt `win-defender-scans-our-churn` tracks the cost.
- owner, 2026-12-28 12:17 CST: reusing a pool of worktrees is a good idea, and he is open to it. The design below claims one finished tree at a time. It keeps no pool.
- owner, 2026-12-28 12:17 CST: he will hear out ideas on sparse checkouts and on fewer worktrees.
- owner, 2026-12-29 12:39 CST, "Build it here", on whether `create` should also reuse a finished agent's tree inside the session that is still running: yes.
- owner, 2026-12-30 03:05 CST, "yes", on whether `create` should write one log line per call (the time, fresh or reused, and the files it rewrote), so the cut in files written can be measured: yes. Defender's own scan recording needs admin rights (`New-MpPerformanceRecording`: "Access is denied", 0x80070005, measured 2026-12-30 03:04 CST), so files written stays the measure.

The design below is the lane's.

## The design

A new agent takes over a finished agent's tree and moves it. It does not add a new tree. Git rewrites only the files that differ.

- This repo's `.claude/settings.json` wires the `WorktreeCreate` hook (the Claude Code hook that makes a worktree) to `session-setup create --base head`.
- `--base head` cuts the new branch from HEAD of the hook payload's `cwd` checkout. That keeps the agent base set by the user setting `worktree.baseRef: head`. Without the flag, `create` cuts from origin's default branch.
- Before `git worktree add`, under the add lock, `create` looks for one agent tree of the same repo. The tree must be one that the agent-end reap would remove now. The reap's test is `sweep.decide_agent_end_worktree`, with the idle limit `AGENT_END_IDLE_SECONDS` (30 minutes). `_ignored_keep` must keep nothing in the tree.
- If it finds one, `create`:
  1. lifts the stale agent lock on the tree,
  2. moves the tree to the new path,
  3. runs `git switch --no-track -c worktree-<name> <base>`.
- Any failed read, move or switch falls back to a fresh `git worktree add`.
- `create` locks each tree it hands out as `claude agent <name> (pid N start <date>)`. N is the host claude process. Claude Code puts no lock on a tree that a hook makes, so this lock marks the tree as in use.
- There is no parked state, no pool limit and no timer.

## Fewer worktrees

- The design-reviewer keeps `isolation: worktree`. It switches its own `agent-<id>` tree to the lane's branch to render screens. Decision `readonly-agent-moves-no-checkout` (a read-only agent moves no checkout it does not own) allows that, because the tree is its own.
- Sparse checkout is not built. Agents edit anywhere in a tree, and lint reads the whole tree.

## Facts

Measured 2026-12-28.

- A fresh checkout of this repo writes about 5,262 files (11:20 CST).
- `git worktree move` plus `switch -c`, with `core.autocrlf=true`, rewrote 3 of 200 files. A refuter measured this.
- A Haiku probe at 15:15 CST, on Claude Code 2.1.352, showed:
  - `WorktreeCreate` fires for `isolation: worktree` agents.
  - The payload has `cwd` and `name: agent-<id>`, and no base.
  - The agent runs in the path that the hook prints.
  - Claude Code puts no lock on a tree that a hook makes.

## Unmeasured

- How often a claimable tree exists when `create` runs. A tree becomes claimable when its newest `index`, `HEAD` or `logs/HEAD` mtime is 30 minutes old. The next agent end reaps it.
- Limit: `create` claims a tree under a live host lock only when all of these hold. The agent's own newest stop row in the payload log passes `agent_end_reap.agent_finished`. The stop payload has this session's id. It lists no running task of the agent (`own_task_running` is False; True or unknown keeps the tree). The host is this session's own claude process (`host_is_session_root`). No process runs in the tree. A `WorktreeCreate` payload has no `background_tasks`, so the proof comes from the stop row. Any other live-locked tree is kept. Cost: when a candidate holds any lock and the first reap decision keeps it, at most one payload-log read per create and at most one more reap decision for that tree.
- Defender CPU before and after the change. Files written is the proxy.

## Scope

- Only a repo whose `WorktreeCreate` calls `session-setup create` reuses trees.
- banchi gets the claim on its next create.
- Other repos' entries are the owner's call.

## The cost

Per `create` call: one worktree list, the reap decision's reads for candidate trees up to the first claim, one move and one switch. No long-lived process.

Kind: build
Plan: docs/decisions/worktree-reuse.md#the-ruling (all)
Home: hooks/session_setup.py
