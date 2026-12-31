# The merge tool splits into one module per family

## The ruling

- owner, 2026-12-12 (time 13:53 CST from the asking lane's note, not checked in the repo): asked why `merge/merge.py` is one file, and whether that makes sense.
- owner, 2026-12-12 (time 14:02 CST from the asking lane's note, not checked in the repo): asked why the quick check, `lane_lint`, sits in a larger file while the test files are split out, as the decision records are.
- owner, 2026-12-16 (time 19:41 CST from the asking lane's note, not checked in the repo): said it is time to split `merge.py`.
- owner, 2026-12-17 12:45 CST, typed: "why do you keep throwing cards to split the fmailies out of merge . py rther than doing them yourself (and why are you going iteratively rather than in parallel?"
- **Flat or folder: not ruled.** owner, 2026-12-16 (time 19:41 CST from the asking lane's note, not checked in the repo), asked this lane in chat what splitting into folders or files means; no answer yet. The owner may overrule the lane's flat reading in "What it means".

## What it means

The lane reads the owner's items this way (lane's reading, 2026-12-16 19:48 CST).

- The lane's design, not an owner ruling: split the merge tool into one flat module per family, `merge/merge_<family>.py`, beside `merge/merge.py`. `merge.py` stays the entry point and keeps every name that another file imports from it.
- The first family is `lane_lint`: the code `lane_lint` calls, not a line span. Its body (lines 5260 to 5497) calls these 18 functions, defined between lines 4191 and 5242 of `merge.py`: `add_lane_lint_worktree`, `combine_hint`, `drop_worktree`, `lane_head_and_base`, `refuse_unstacked_head`, `is_unknown_reason`, `cross_measure`, `ci_job_run`, `carried_count`, `lane_changes_the_tool`, `tool_key`, `saved_pass_read`, `saved_pass_write`, `mutate_run_check`, `run_touched_tests`, `refuse_incomplete_tree`, `mergeable_into_branch`, `refuse_full_disk`. Across its body, `lane_lint` calls 39 module-level names. The other 21 sit outside that range: 16 functions (`sh`, `git`, `merge_dates`, `ancestor`, `say`, `head_claim`, `head_config_refusal`, `fetch_pr_head`, `open_named`, `reopen_dropped`, `draft_run_verdict` (line 7163 at commit 3a0b69b703; now in `merge/merge_ready_pass.py`), `lint_body` (line 5791 on main at commit e08a82e44b8; now in `merge/merge_review_read.py`), `hand_off_pass` (now there too), `default_branch`, `merge_reason`, `is_integration_pr`) and 5 classes (`Stop`, `Liftable`, `UnknownStop`, `LintFail`, `Host`). The first PR's own plan settles the exact set. A line span is wrong: the span 4191 to 6230 holds functions `lane_lint` never calls, such as `base_verdict` (about line 6175).
- Later families are chosen by the lane that moves each one.
- A split PR moves one or more families, each in its own commit. It also moves that family's tests that sit in other files, into `merge/test_merge_<family>.py`. `merge/test_lane_lint.py` keeps the shared base of the `lane_lint` tests; groups of its cases move to `merge/test_merge_lane_<group>.py`. The full merge suites in CI prove the move. The case count must not drop.
- A family PR lands after the open PRs that edit its lines, or takes their changes by a plain merge of main. No rebase.
- A moved module never does `import merge`. Under the guard, the loaded module is named `merge_tool`, so that import would load a second copy. No circular import: a moved module imports no module that imports it back.
- A plain `import merge_x` fails where `merge/` is not on `sys.path`. `hooks/guard_merge.py` loads `merge.py` by file path, which puts nothing on `sys.path`. How a moved module reaches the names that stay in `merge.py`, and how `merge.py` loads a sibling, is settled per family in that family's PR. The helper `sibling_module(name)` already exists.
- A test that patches `merge.X` for a name that moved must still reach the call. A patch that reaches nothing passes silently, so that is the main risk. The rule has two sides. The second family settled both: `merge/test_merge_split_loader.py` checks both over every test file in `merge/`. Side one: a patch on `merge` must not name a name the family file reads itself, because the patch reaches nothing there. Side two: a patch through the family's handle, `merge._pj` for the prose judge family, must not name a name `merge.py`'s own code reads, because `merge.py`'s callers never see it.
- A split test file that `checks.yml` runs with `MERGE_SHARD` goes in `HEAVY` and `PLAIN_HEAVY` of `.github/scripts/touched-tests.py`. `MergeShardSuitePins` in `lint/test_touched_tests.py` checks this.
- `merge/test_merge_audit_prs.py` runs unsharded and takes about 172 s whole, so it is in both lists too. The `AuditFamilySelection` cases pin it in both lists.
- `.github/scripts/ci-scope.sh` has two arms for merge code. The arm `merge/merge.py|merge/merge_*.py)` sets `checks_windows_merge`, `checks_windows`, `checks_macos`, `code` and `guard`. The catch-all `merge/*)` sets `checks_windows_merge`, `shell_macos` and `code`. A family module matches the arm's glob, so a family PR needs no edit to this script.
- Each move also reads `hooks/mutate_guard.py`, `.github/known-defects.json`, `docs/map` and `map.config.json`. Where a name moved, the move also edits them.

Departs from: `docs/decisions/guard-split-by-family.md`. It gave "installers copy files" as the reason for flat files. This record reaches flat for a different reason: `merge/` is run from a checkout and is already flat.

Departs from: the rule in "What it means" that a family's tests move with it. The seventh family, the ready pass, moved without its tests. 183 cases followed to `merge/test_merge_ready_pass.py`; `DraftReadyRowsJudge`, `ReadyMarkHost`, `ReadyUsage` and `ReadyBatchReadsLint` stay in `merge/test_merge.py`, and so do the ready cases in `merge/test_lane_lint.py`. The new file took 179 s on one Mac; Windows time is unmeasured.

Departs from: the rule in "What it means" that a family's code and tests move whole. The ninth family moves 34 names and three test classes. Most reader tests followed later to `merge/test_merge_review_read.py`, and `ReviewLogDraws` to `merge/test_merge_review_log.py`; the classes that test `merge.py`'s own code stay in `merge/test_merge.py`. Windows time for the moved classes is unmeasured. The PR list and the release readers moved in the eleventh family.

Departs from: the rule in "What it means" that a family's tests move with it. The tenth family, `Host`, moved without its tests. Five classes followed to `merge/test_merge_host.py` and four to `merge/test_merge_head_runs.py`. `GhHalf` stays in `merge/test_merge.py`, because other classes borrow its helpers.

Departs from: the rule in "What it means" that a family's tests move with it. The eleventh family moved without its tests; `ReviewedList`, `ReleaseCheck` and `ReviewedRoots` followed to `merge/test_merge_pr_ledger.py`. `UnparsedRecordStanding` moved later, to `merge/test_merge_role.py`, with the code it tests. `ReviewedRoots` tests `reviewed_roots`, which stays in `merge/merge.py`.

Departs from: the rule in "What it means" that a family's tests move with it. The after-land, trees and freeze families moved without their tests. Some of the heal family's tests moved with other classes: `RecordsRebuild` to `merge/test_merge_records.py`, and `TwoStepConfirm` to `merge/test_merge_claim.py`. `StaleMergeTrees` and `AfterMergeLock` stay in `merge/test_merge.py`.

## Why flat

- `merge/launch.py` runs `merge/merge.py` from a detached temporary worktree (`launch.py` line 4), and `bin/merge` starts `launch.py`. Line 34 of `launch.py` runs `import merge` with `sys.path[0]` set to that tree's `merge` folder (launch.py run). So a sibling module imports with no change.
- No installer copies files from `merge/`. The reason in the guard record does not apply here. Flat is chosen for fit: `merge/` is already flat, with `combine_train.py`, `idle_prs.py` and `queue_runs.py` beside `merge.py`, and the guard split sets the precedent.
- The `merge_` prefix keeps a sibling from hiding a standard module name. Under `launch.py`, `sys.path[0]` is the merge folder, so a sibling named `calendar.py` would hide the standard library.

## The mistake and its harm

- Read at origin/main commit `3a0b69b703`: `merge/merge.py` is 11,064 lines with 412 functions. `merge/test_merge.py` is 37,888 lines in 239 classes. `merge/test_lane_lint.py` is 9,995 lines. The quick check `lane_lint` starts at line 5260 of `merge.py`.
- Harm: lanes clash on one file. A PR that changes only `merge/merge.py` lists no test class units (debt `merge-only-no-class-units`). A change to a widely imported file makes lane lint pick many suites (debt `lane-lint-hub-cost`).
- Unmeasured: whether a split lowers the suites that lane lint picks. The debt counts 11 suites for a change to `merge/merge.py`.

## State

- Built: the first family, `lane_lint`, merged on main in PR 4948 (the lane_lint family move): `merge/merge_lane_lint.py`, with its tests in `merge/test_merge_lane_lint.py` (classes `NoneLaneLint` and `RepoDirFlag`).
- Built: the second family, the prose judge and the where-else judge, in PR 5085 (the prose judge family move): `merge/merge_prose_judge.py`, with its tests in `merge/test_merge_prose_judge.py`.
- Built: the third family, in PR 5140 (the lost-work family move): the lost-work rows, the ledger and the review tally, in `merge/merge_lost_work.py`. Its tests stay in their files.
- Built: the fourth family, in PR 5152 (the audit family move): the audit and status-label code, in `merge/merge_audit_prs.py`, loaded as `_ap`.
- Built: the fifth family, in PR 5165 (the main-run family move): the main-run verdict readers, in `merge/merge_main_run.py`, loaded as `_mr`. The head-check group (`head_not_green`, `head_check_red` and the rest) stays in `merge/merge.py`: its callers are there.
- Built: the sixth family, in PR 5184 (the queue family move): the enqueue, the clash read, the take-out and the queue hint, in `merge/merge_queue.py`, loaded as `_q`. `combine_hint` and the ready list stay in `merge.py`, because the lane lint family calls `combine_hint`.
- Built: the seventh family, the ready pass (58 names), in PR 5204 (the ready pass family move), merged as commit e521e7f26e0: `merge/merge_ready_pass.py`, loaded as `_rp`. Its tests moved later, to `merge/test_merge_ready_pass.py`.
- Built in PR 5258, merged as commit 39dcc4b78fc: the eighth family, the review log parser (18 names: 10 functions, 8 constants), in `merge/merge_review_log.py`, loaded as `_rl`. Its tests moved to `merge/test_merge_review_log.py`.
- Built in PR 5345, merged as commit fea8dc490fd: the ninth family, the review log readers (34 names), in `merge/merge_review_read.py`, loaded as `_rr`. `round_three_refusal` and `edits_outside_conflict` stay in `merge/merge.py`, because a moved list line reads as a copy. Three test classes move to `merge/test_merge_review_read.py`.
- Built in PR 5357: the tenth family, the class `Host` (1,335 lines, 86 methods; `merge.py` lines 1447 to 2781 at origin/main `3e575db75d4`), in `merge/merge_host.py`, loaded as `_ho`, above the `_ll` line. The module holds only `_m` and the class. No helper moves. Its loader test reads the file from a method's `__code__.co_filename`, because `load_family` does not register the module, and a class is not a module function. Its tests stay in their files.
- Built in PR 5370, merged as commit 15f597c8880: the eleventh family, the PR list and the release readers (15 names: five `PR_` constants, five helper functions, `reviewed_read`, three `RELEASE_` constants and `release_check`), in `merge/merge_pr_ledger.py`, loaded as `_pl`, after the `_rr` line. `rollup_green` stays in `merge/merge.py`. Its tests stay in their files, as the tenth family's did.
- Built as new code, not a move, on branch `worktree-pace-after-merge`: the pace family, the four pace lines after a merge lands (decision `pace-numbers-reader`), in `merge/merge_pace.py`, loaded as `_pc`; `pace_lines` stays readable as `merge.pace_lines`. Its tests are `merge/test_merge_pace.py`.
- Built in this PR (its number is set at merge): the twelfth family, the merge lock (17 names: the lock ref, its holder and the `GitLock` and `GhLock` backends), in `merge/merge_lock.py`, loaded as `_lk`, with its tests in `merge/test_merge_lock.py`. `LockHolder` and `SignalReleasesLock` stay in `merge/test_merge.py`.
- The owner asked for the split. The flat layout is the lane's pick, not an owner ruling.
- Built: the cloud allow and repo merge rule tests (`ShellScan`, `CloudAllow`, `RepoMergeRules`) moved to `merge/test_cloud_allow.py`. No code moved.
- Built in PR 5473, seven families, each loaded by `merge.py` under its handle:
  - `merge/merge_after_land.py`, `_al`, 13 names: the acts after a merge lands.
  - `merge/merge_net.py`, `_nt`, 25 names: the calls to GitHub, their retries and the App token. Tests: `merge/test_merge_net.py`.
  - `merge/merge_heal.py`, `_hl`, 11 names: whether a head merges cleanly with main, the push and revert of a claim, and the proven head.
  - `merge/merge_trees.py`, `_tr`, 16 names: the temporary work trees and run folders. `open_worktree` stays in `merge.py`.
  - `merge/merge_records.py`, `_rc`, 14 names: the record claim and its commit. Tests: `merge/test_merge_records.py` and `merge/test_merge_claim.py`.
  - `merge/merge_config.py`, `_cf`, 17 names: the config and the job limits read from the base. Tests: `merge/test_merge_config.py`.
  - `merge/merge_freeze.py`, `_fz`, 10 names: the freeze lines and the replaced pull requests. Its tests stay in their files.
- Built in PR 5473, tests with no new code family: `merge/test_merge_host.py` and `merge/test_merge_head_runs.py`; `CloudProxy`, `Race` and `Unlock` joined `merge/test_merge_lock.py`; `merge/test_merge_lane_touched.py`, `merge/test_merge_lane_tree.py` and `merge/test_merge_lane_ready_checks.py` left `merge/test_lane_lint.py`. On Windows, the claim, net, config and host files run on the daily and a manual run, not in the merge queue: they hold no Windows-marked case (decision `windows-prs-run-marked-tests`). In the queue they took about 21 min of the job `checks-windows-merge` (PR 5473's queue run, 2026-12-23, one run). The `Race`, `CloudProxy` and `Unlock` cases in the lock file also run in the merge queue, which they did not do before; the lock file's step took 2 min on that run. The Windows time of the other new files is unmeasured. `QUEUE_WHOLE_FILES` in `lint/test_windows_split.py` names which whole-file family suites of that job the queue runs. A new family step that `FULL_OFF_READY_PR` lists fails a case there when the queue runs it with no line in `QUEUE_WHOLE_FILES`.
- Built in PR 5556: the merge role family (16 names: the role a session holds, its proof and the refusals that read it), in `merge/merge_role.py`, loaded as `_ro`, after the `_fz` block. Tests: `merge/test_merge_role.py`, which runs on Windows outside the merge queue only, as its cases did before.
- Built in PR 5556, tests with no new code family: `merge/test_merge_lane_pass.py`, `merge/test_merge_lane_resume.py` and `merge/test_merge_lane_mutate.py` left `merge/test_lane_lint.py`. The `test_mutation_test_*` cases of `LaneLint` are now the class `LaneLintMutation`, so their test ids changed; three helpers that both classes read moved up to `LaneFixture`.
- Built in the pull request after 5556, two code families and one test file:
  - `merge/merge_args.py`, `_ag`, 11 names: the command line's parser and the types of its arguments. `merge/merge.py` keeps its usage text as `USAGE`, which the parser reads.
  - `merge/merge_confirm.py`, `_cn`, 6 names: `preview`, `confirm`, `confirm_merged` and the texts they print. Their tests stay in their files.
  - `merge/test_merge_review_rounds.py`: the review round classes of `merge/test_merge.py`, which runs on Windows outside the merge queue only, as its cases did before. `ReviewEnv` and the helpers that other test files read stay in `merge/test_merge.py`.
- Not split: `combine_hint` and `run_main` stay in `merge/merge.py`.

## Related

- Decision `guard-split-by-family`: the same split for `hooks/guard.py`.
- Debt `merge-only-no-class-units`.
- Debt `lane-lint-hub-cost`.

Kind: process
Home: merge/merge.py
