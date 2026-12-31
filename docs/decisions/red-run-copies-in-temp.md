---
id: pending
slug: red-run-copies-in-temp
---

# A red run or mutant copies an old commit to the test temp root, and the copy goes when its run ends

## The ruling

Owner, 2026-11-20 13:26 CST: a red-run or mutant copy of an old commit is made where the guards allow and the sweep knows, and is removed when its run ends.

Mistake: 69 `git archive` copies of old commits sat in the session scratchpad. They took 8.6 GB. The disk filled, and no agent could start.

Mistake, 2026-11-24: a test-author could not get a red-first proof for a case that lists tracked files. The copy has no `.git`, so `testing/tracked_tree.py` raised, and the `run_in_copy` cases of `lint/test_check_landed_dirs.py` could not run in a copy.

- `bin/red-run <commit> [--add <path>]... [--link <path>]... [--replace <path> <old> <new>]... [--cwd <path>] -- <test command>` makes one copy per run. It exports the commit's tree (`hooks/tree_export.py`) into a run folder of the test temp root (`lint/_test_temp.py`, `<temp>/claude-settings-test-temp/<pid>-<uuid>`). The copy has no `.git` in it or above it. The test command runs in the copy's root. `--cwd <path>` runs it in that folder of the copy instead: a path read from the repo root (`--add` and `--replace` paths are read from the caller's cwd), `.` for the root, given at most once.
- `--link <path>` puts a link to this checkout's folder at the same path in the copy, with no copy of its files. The link is a symlink, else a junction on Windows (`link_dir` in `hooks/tree_export.py`). It is for an untracked dependency folder, such as a gitignored `node_modules`, which the export never carries. The folder must exist in this checkout and may itself be a link; the copy's link then points at the real folder. A `--link` of a path the copy already holds exits 2. The links are not listed in the manifest. The end of the run removes each link as a link (`unlink_dir`), then the copy; if a link will not go, the copy is kept, never deleted through it. An `--add` or `--replace` at or under a `--link` exits 2 and names the path. A test that writes through the link writes the caller's folder. Why: `--add node_modules/<pkg>` copies the folder, and on this PC (LongPathsEnabled 0) a copy under the temp root passes the 260-character limit. Plan this builds on: roadmap step `red-run-links-node-modules` (link each `node_modules`, no copy); decision `guard-linked-node-modules` names the harm a recursive delete through such a link does. `link_dir` is the one home of a folder link; `link_packages` (`lint/check_debt_retire.py`) and `_link_deps` (`hooks/mutate_shared.py`) move onto it later.
- The test command's program, when it is a bare name, is found with `_nowindow.resolve_program`, as `bin/verdict`, `bin/hang-shell` and `bin/ci-job` do: a `.cmd` shim (npm, npx, vitest) starts, and `bash` is Git's, not the WSL launcher in System32. A name with a path separator is the copy's own file and is not looked up.
- The export also writes a manifest at the copy's root. Its name is the `MANIFEST` constant in `hooks/tree_export.py`. It lists each archived file and symlink path, one per line, from the archive stream the export already reads. `export_tree` writes it for every caller, `bin/ci-job` included. It is written only when the export succeeds.
- `testing/tracked_tree.py` lists a root with no `.git` from that manifest. A root with neither a `.git` nor a manifest raises, and the error names both.
- The guards have no checkout to refuse. The copy sits in the temp root, which no checkout holds (decision `agent-outside-home-tree-stops`, "Outside the clone passes").
- The sweep knows it. `lint/_test_temp.py` removes a run folder that a dead process left (`janitor/GUIDE.md`, the leftovers table).
- `bin/red-run` removes its copy when the run ends: on a pass, a fail or a crash, and on TERM, HUP or INT.
- Retired: the `git archive` copy into the session scratchpad, and the red-run checkout made with `git worktree add --detach` under `<repo>/.claude/worktrees/`.

Why: a copy that its run removes on exit cannot pile up. The retired routes left a folder that each agent had to remove by hand, and 69 of them stayed in the scratchpad. The manifest lets a case that lists tracked files run in its copy.

Cost: a copy per run (`--link` adds one link per path, no file copy), made by a tree export and removed when the run ends. The copy's size is unmeasured. The manifest adds a text file to each copy, with a line for each archived path, and no git call: its paths come from the archive stream the export reads anyway. No long-lived process, no log, no timer. `--cwd` adds no process, file or copy; it only sets the test command's start folder. Each run starts git child processes, then the test command.

Limits:
- `--add` lists each file it puts in the copy. `bin/red-run` calls `manifest_add`, which appends each path not already listed. A folder lists each file under it, and `RedRunTrackedCopyCases` pins that.
- A tracked path with a newline fails the export, and the error names the path. `manifest_add` raises on one too, and `--add` of one exits 2 and names it.
- The `.sh` and `.ps1` helpers (`testing/tracked_tree.sh`, `testing/TrackedTree.ps1`) list with `git ls-files` only and have no manifest mode. In a copy with no `.git`, they fail.
- Outside `lint/find_copies.py`, the claim that no checker trips on the manifest rests on a recorded run of eight checkers, not on a case.
- On macOS no manifest case skips. The export's newline case skips only where `make_fixture` cannot create a newline in a name. The four `/proc` hold cases in `RunFolderSweepTest` (`lint/test_find_copies.py`) test the sweep and the merge tool's hold check, not `lint/find_copies.py`, and skip there (no `/proc`). The PowerShell helper case in `lint/test_tracked_tree.py` skips without `pwsh`. Neither is a manifest case. On macOS, `FindCopiesTest.test_a_child_holding_the_export_manifest_reads_the_same_as_one_without_it` is the case that proves `lint/find_copies.py` leaves the manifest out of its file list.

Kind: process
Home: bin/red-run
Done check: `lint/test_red_run.py`. Its cases pin the copy's tree, the `--add` and `--replace` operations, the exit codes, and the removal of the copy on a pass, a fail, a crash, and on TERM, HUP and INT. The `--cwd` run cases (`RedRunCopyCases`) are `test_cwd_runs_the_test_command_in_that_folder_of_the_copy`, `test_cwd_is_read_from_the_repo_root_not_the_callers_folder`, `test_cwd_dot_from_the_repo_root_runs_in_the_copy_root` and `test_cwd_dot_from_a_subfolder_runs_in_the_copy_root`. Its four refusals (`RedRunBadCallCases`) are `test_a_cwd_above_the_repo_exits_2_and_names_the_path`, `test_an_absolute_cwd_outside_the_repo_exits_2_and_names_the_path`, `test_a_cwd_the_copy_lacks_exits_2_and_names_the_path` and `test_a_second_cwd_exits_2_and_names_it`. The manifest cases are `ManifestCases` in `lint/test_tracked_tree.py`; `TreeExportManifestCases` (`test_manifest_add_writes_a_path_already_listed_or_given_twice_once`) and `TreeExportPathCases` (the export's newline case, `test_a_path_with_a_newline_fails_the_export_and_names_the_path`, and the `manifest_add` newline case, `test_manifest_add_refuses_a_path_with_a_newline_and_names_it`) in `hooks/test_tree_export.py`; `RedRunTrackedCopyCases` (the `--add` file and folder cases) and `RedRunBadCallCases` (`test_an_add_of_a_path_with_a_newline_exits_2_and_names_the_path`) in `lint/test_red_run.py`; and `FindCopiesTest.test_a_child_holding_the_export_manifest_reads_the_same_as_one_without_it` in `lint/test_find_copies.py`.
