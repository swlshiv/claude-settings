# A hand-made change to the waiting store is refused

Status: built, as of 2026-12-11 18:18 CST, on branch `raw-commit-guard`.

## The question

Should a hand-made change to the waiting store be refused, and which changes pass?

The waiting store is the record branch's `waiting/` folder. It holds the waiting page's copy.

## The ruling

Owner, 2026-11-13 13:20 CST, typed "565 a": a guard refuses a session write to `waiting/answers/**`. The ruling is stored as `own-565-a-poll-30s`.

The ruled scope is `waiting/answers/**`. The built scope is wider. See Named limits.

## The mistake and the harm

Mistake: a session hand-edits or hand-commits the waiting store.

Incident: commit `2c1a483799` removed one waiting item file by hand. It was made 2026-11-18 20:39 CST (2026-11-19 02:39 UTC).

Harm: the store writer's hit list is skipped, and the generated view goes stale. The waiting page's copy and its view then disagree, and the owner reads a stale page.

## What it refuses

- A Write or Edit to a path under `waiting/`, in a checkout whose tree holds a `waiting/` folder.
- A Bash `git add`, `git rm`, `git mv` or `git commit` that names a path under `waiting/`. A commit that names one is refused with or without `-a`.
- A bare `git commit -a` (no path), as set in the lane's picks below.

The refusal names no path. Its remedy names the store writer, `skills/waiting-page/export_page.py`, which writes the copy, its view and its commit together.

## What it passes

- Reads: any git verb other than `add`, `rm`, `mv` and `commit`.
- A path outside `waiting/`.
- A checkout with no `waiting/` folder in its tree.
- A Bash call with no `git` word, such as a run of the store writer. The writer makes its commits inside its own process, which this check does not read.
- A string or comment that holds a git line.
- A call that an owner override lifts. An owner override lifts the refusal.

## The lane's picks, open to the owner

These two picks are the lane's, not the owner's.

- A bare `git commit -a` is refused only when `git status --porcelain --untracked-files=no -- waiting/` lists a tracked change, because `-a` would commit it.
- A checkout counts as holding the store only when its tree has a `waiting/` folder.

## Named limits

- Passes unguarded: `git add .` or `git add -A` that reaches the store without naming it, a `bash -c` string, and a magic pathspec (`:(...)`), which the check does not read.
- A failed `git status` passes. The sibling record `agent-tree-scratch` refuses on a failed read. Decision `guard-hooks-fail-closed` covers a guard that crashes or times out. It does not name a failed read.
- Scope is wider than the ruling. The ruled scope is `waiting/answers/**`, per decision `page-moves-off-claude-artifacts`. The built guard covers all of `waiting/`. The incident's item file is outside `answers/**`, so the ruled scope alone would not have stopped it. This record cites no ruling for the wider scope.

## Cost

- One substring test on each Write, Edit and Bash call: the path for a Write or Edit, the word `git` for a Bash call.
- A stat walk runs only for a path that holds `waiting`, or for a `git add`, `rm`, `mv` or `commit` segment.
- One `git status` runs only for a bare `git commit -a` in a checkout with a `waiting/` folder, pinned by `hooks/test_guard_waiting_raw.py`.
- No log, timer or process.

## Home

Kind: process
Home: hooks/guard_waiting_raw.py
