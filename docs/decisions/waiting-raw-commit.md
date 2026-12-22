# A hand-made change to the waiting store is refused

Status: built, as of 2026-12-11 19:13 CST, on branch `raw-commit-guard`.

## The question

Should a hand-made change to the waiting store be refused, and which changes pass?

The waiting store is the record branch's `waiting/` folder. It holds the page's copy.

## The ruling

Owner, 2026-11-13 13:20 CST, typed "565 a": a guard refuses a session write to `waiting/answers/**`. The ruling is stored as `own-565-a-poll-30s`.

The ruled scope is `waiting/answers/**`. The built scope is wider. See Named limits.

## The mistake and the harm

Mistake: a session hand-edits or hand-commits the waiting store.

Incident: commit `2c1a483799` removed one waiting item file by hand. It was made 2026-11-18 20:39 CST (2026-11-19 02:39 UTC).

Harm: the store writer's hit list is skipped, and the generated view goes stale. The page's copy and its view then disagree, and the owner reads a stale page.

## What it refuses

The rule reads a store path as `waiting/` or anything under it, in any letter case. It acts only in a checkout whose tree holds a `waiting/` folder. On a case-folding disk (the macOS default) that folder matches in any letter case. On a case-sensitive disk only `waiting/` counts. Cite: `hooks/guard_waiting_raw.py` `under_store` (lowercases the path) and `store_top` (the checkout must hold a `waiting` folder). Tests: `test_a_bare_commit_all_in_a_checkout_with_no_store_runs_no_git_status` and `test_a_write_under_a_waiting_path_in_a_checkout_with_no_store_runs_no_git_status` in `hooks/test_guard_waiting_raw.py`. No test covers a mixed-case path.

It refuses, in such a checkout:

- A Write or Edit to a path under the store. Cite: `hooks/guard_waiting_raw.py` `hit`; tests `test_a_write_under_the_store_runs_no_git_status` and `test_an_edit_of_a_store_item_runs_no_git_status`.
- A Bash shell write to a store path, by any verb: a remove, a move, `sed -i`, a redirect, or a `git checkout` or `git restore` of a path, from any revision or the index. A `git checkout` that makes a branch (`-b`, `-B`, `--orphan`) passes, and so does a `git restore --staged` alone, which rewrites the index only. Cite: `shell_write_in_store` in `hooks/guard_waiting_raw.py` calls `_shell_write_hit` in `hooks/guard_frozen.py`; the branch and `--staged` exemptions are its lines 268-272. No test in `hooks/test_guard_waiting_raw.py` covers these forms.
- A Bash `git add`, `git rm`, `git mv` or `git commit` that names a store path. A commit that names one is refused with or without `-a`. Cite: `segment_hit` in `hooks/guard_waiting_raw.py`; test `test_a_git_add_of_a_store_path_runs_no_git_status`. No test covers `git rm`, `git mv` or a named commit.
- A `git commit -a` that names no store path, when the store holds a tracked change that `-a` would take. See The lane's picks below. Cite: `segment_hit` and `commit_all_changes_store` in `hooks/guard_waiting_raw.py`; test `test_a_bare_commit_all_with_a_changed_store_runs_git_status_once_and_is_refused`.

The refusal names no path. Its remedy names the store writer, `export_page.py`, which writes the copy, its view and its commit together.

## What it passes

- Reads: any call that is not one of the refused forms above, such as `cat` or `git status` on a store path.
- A path outside `waiting/`.
- A checkout with no `waiting/` folder in its tree.
- A run of the store writer. Its writes happen inside its own process, which this check does not read.
- A quoted string or comment that holds a git line, such as `echo "git add waiting/x"`. A `bash -c` script is read; a `bash -c` inside another is a named limit below.
- A call that an owner override lifts. An owner override lifts the refusal.

## The lane's picks, open to the owner

These two picks are the lane's, not the owner's.

- A `git commit -a` that names no store path is refused only when one `git status --porcelain --untracked-files=no` over the commit's pathspec (else over `waiting/`) lists a tracked change under the store, since `-a` would commit it. A failed status passes.
- A checkout counts as holding the store only when its tree has a `waiting/` folder.

## Named limits

- Passes unguarded: `git add .` or `git add -A` that reaches the store without naming it.
- Passes unguarded: a git call whose glob reaches the store without naming it. The rule reads a glob only up to its first glob character, so `git add w*` names nothing it reads.
- Passes unguarded: `git commit` with no `-a` and a pathspec that reaches the store without naming it, such as `.`. Git commits the working-tree state of the pathspec, so a store change in the tree goes in. Recorded as note `commit-pathspec-reaches-store`, not a debt: judged rare in normal work.
- Passes unguarded: `git add` or `git commit` on a store path inside a `bash -c` script that is itself inside another `bash -c` script. In one `bash -c` script both are refused.
- Passes unguarded: a magic pathspec (`:(...)`), which the check does not read.
- Passes unguarded: a `git checkout` or `git restore` of a path in the store, run as `git -C <store>` from another folder, when the store is clean. A probe allowed `git -C ../s <checkout or restore> waiting/view.json`. `cd <store> && ...` and the bare form inside the store are refused.
- A failed `git status` passes. The sibling record `agent-tree-scratch` refuses on a failed read. Decision `guard-hooks-fail-closed` covers a guard that crashes or times out. It does not name a failed read.
- Scope is wider than the ruling. The ruled scope is `waiting/answers/**`, per decision `page-moves-off-claude-artifacts`. The built guard covers all of `waiting/`. The incident's item file is outside `answers/**`, so the ruled scope alone would not have stopped it. This record cites no ruling for the wider scope.

## Cost

- At most one substring test runs per call, on the path of a Write or Edit, or on the command of a Bash call. That count is unmeasured.
- A stat walk runs only for a path that holds `waiting`, or for a git `add`, `rm`, `mv` or `commit` segment.
- At most one `git status --porcelain --untracked-files=no` runs per call, and only for a `git commit -a` that names no store path, in a checkout with a `waiting/` folder. It runs over the commit's pathspec, else over `waiting/`.
- `hooks/test_guard_waiting_raw.py` pins the bare `git commit -a` case only: refused with a changed store, allowed with a clean one. No cost test pins a `git commit -a` with a pathspec.
- No log, timer or process.

## Home

Kind: process
Home: hooks/guard_waiting_raw.py
