# The merge tool splits into one module per family

## The ruling

- **Split the merge tool by family. `merge.py` stays the entry point.** The owner raised the split in three messages:
  - owner, 2026-12-12 13:53 CST: asked why `merge/merge.py` is one file, and whether that makes sense.
  - owner, 2026-12-12 14:02 CST: asked why the quick check, `lane_lint`, sits in a larger file while the test files are split out, as the decision records are.
  - owner, 2026-12-16 19:41 CST: time to split `merge.py`.
- **Flat or folder: not ruled.** The owner has not chosen flat modules or a folder. The flat layout below is the lane's reading. A refuter checked it, with verdict holds. The owner may overrule it.

## What it means

The lane reads the owner's items this way (lane's reading, 2026-12-16 19:48 CST).

- One flat module per family: `merge/merge_<family>.py`, beside `merge/merge.py`. The first family is `lane_lint`, at about lines 4191 to 6230 of `merge.py`, with its tests. Later families are chosen by the lane that moves each one.
- `merge.py` stays the entry point. It keeps every name that another file imports from it.
- A new function goes in its family's module. `merge.py` takes no new family body.
- Each split PR moves one family and its tests into `merge/test_merge_<family>.py`. The full merge suites in CI prove the move. The case count must not drop.
- A family PR lands after the open PRs that edit its lines, or takes their changes by a plain merge of main. No rebase.
- A moved module never does `import merge`. Under the guard, the loaded module is named `merge_tool`, so that import would load a second copy. No circular import: a moved module imports no module that imports it back.
- A plain `import merge_x` fails where `merge/` is not on `sys.path`. `hooks/guard_merge.py` loads `merge.py` by file path, which puts nothing on `sys.path`. How a moved module reaches the names that stay in `merge.py`, and how `merge.py` loads a sibling, is settled per family in that family's PR. The helper `sibling_module(name)` already exists.
- A test that patches `merge.X` for a name that moved must still reach the call. A patch that reaches nothing passes silently, so that is the main risk. Each family PR carries a test that no patch names a moved name. Today 161 patches in `merge/test_merge.py` and 6 in `merge/test_ready_pass.py` use `patch.object(merge, ...)`.
- `.github/scripts/ci-scope.sh` has the arm `merge/merge.py)`, which sets the guard and `checks_windows_merge` flags, and the catch-all `merge/*)`, which sets fewer flags. The flags of the `merge/merge.py)` arm must also cover each new `merge/merge_*.py`, so each family PR gives its new module those flags. A module left out falls to the catch-all.
- Each move also checks `hooks/mutate_guard.py`, `.github/known-defects.json`, `docs/map` and `map.config.json`.

Departs from: `docs/decisions/guard-split-by-family.md`. It gave "installers copy files" as the reason for flat files. This record reaches flat for a different reason: `merge/` is run from a checkout and is already flat.

## Why flat

- `bin/merge` runs `merge/launch.py` in a whole-tree worktree. Line 34 of `launch.py` runs `import merge` with `sys.path[0]` set to that tree's `merge` folder (launch.py run). So a sibling module imports with no change.
- No installer copies files from `merge/`. The reason in the guard record does not apply here. Flat is chosen for fit: `merge/` is already flat, with `combine_train.py`, `idle_prs.py` and `queue_runs.py` beside `merge.py`, and the guard split sets the precedent.
- The `merge_` prefix keeps a sibling from hiding a standard module name. Under `launch.py`, `sys.path[0]` is the merge folder, so a sibling named `calendar.py` would hide the standard library.

## The mistake and its harm

- Read at origin/main commit `3a0b69b703`: `merge/merge.py` is 11,064 lines with 412 functions. `merge/test_merge.py` is 37,888 lines in 239 classes. `merge/test_lane_lint.py` is 9,995 lines. The quick check `lane_lint` starts at line 5260 of `merge.py`.
- Harm: lanes clash on one file. A PR that changes only `merge/merge.py` lists no test class units (debt `merge-only-no-class-units`). A change to a widely imported file makes lane lint pick many suites (debt `lane-lint-hub-cost`).
- Unmeasured: whether a split lowers the suites that lane lint picks. The debt counts 11 suites for a change to `merge/merge.py`.

## State

- Built: nothing yet. This record is the ruling.
- Next: the `lane_lint` family PR, with its tests. One PR per family.

## Related

- Decision `guard-split-by-family`: the same split for `hooks/guard.py`.
- Debt `merge-only-no-class-units`.
- Debt `lane-lint-hub-cost`.

Kind: process
Home: merge/merge.py
