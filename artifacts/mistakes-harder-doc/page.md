# claude-settings: making agent mistakes harder

Dec 9, 2026 · @the owner

## Summary

The repo already defends hard against agent mistakes: about 40 guard modules, a hand-written mutation harness with roughly 870 mutants, and CI with about 53 jobs. The largest remaining losses are not missing guards. They are upkeep that tools could do, a guard that fails open when it crashes, hand-enumerated shell forms, and platform checks that run a day late.

Five findings carry most of the value:

1. **Stale cites are the biggest measured failure class.** Between 151 and 237 of 932 non-merge commits re-point cites, anchors or prose after code moved. The repo already detects them at merge (the stale-cites check, 1,939 lines), but each repair is made by hand. A fix mode on that check removes the repair work.
2. **A guard rule that raises lets the call through.** `hooks/guard.py` `main()` logs `guard-crash` and exits 0. Nothing alerts on that log line.
3. **Guard holes are found by reviewers, one shell form at a time.** About 40 notes and debts record a form the guard missed. No property-based or differential test generates forms.
4. **Windows and macOS shards run only in the daily run, which failed 7 of its last 10 runs.** `stable` still moves on each green push run, and sessions install from `stable`.
5. **46% of the 130 rule anchors have no mechanism, and no eval measures how well a model follows the rest.** The always-loaded text is about 9,400 tokens, and one line of `CLAUDE.md` is 3,440 characters.

This audit read files, git history from 2026-11-29 (the clone is shallow) and GitHub Actions run records. It ran no tests and changed nothing. Counts from commit-subject greps overlap and are lower bounds. Effort: S is under a day, M is days, L is a week or more.

## 1. Codebase architecture

The four code trees have no layering, and the highest-stakes files are too large for an agent to hold. `hooks/` and `lint/` import each other, and `merge/merge.py` is 10,049 lines.

| # | Finding | Files | Fix | Effort | Verify |
| --- | --- | --- | --- | --- | --- |
| A1 | Guard modules load at run time, so no static tool sees the edges. `guard.py` hand-checks loaded names and writes into `sys.modules`. A renamed symbol fails only at install or run time. | `hooks/guard.py:1340-1398`, `hooks/guard-set.txt` | An AST check over the `guard-set.txt` manifest that each expected name exists, plus a test that imports each module alone. | M | Rename a checked symbol; CI goes red. |
| A2 | No layering. Imports counted: lint to hooks 180, hooks to lint 139, merge to hooks 56, merge to lint 54. One import cycle group holds about 66 modules when lazy imports count (approximate). | `hooks/`, `lint/`, `merge/`, `janitor/` | An `import-linter` contract: merge, janitor and lint may import hooks, never the reverse. Move shared helpers (`_nowindow`, `shared_names`, `limits`, `layout`) to one common package. | L | A seeded reverse import fails CI. |
| A3 | At least 22 separate git-calling helpers, plus several `_norm` and `_parse_time` variants. `docs/map/homes.md` lists 10 homes and none is git. `lint/find_copies.py` compares child repos only, not this repo. | `hooks/git_reads.py:28`, `hooks/lease.py:102`, `merge/merge.py:528`, `janitor/sweep.py:2743`, 18 more | One `git_run` home. A ruff banned-API rule or small check that refuses a new git `subprocess` call outside it. | M | Helper count falls to 1; a new `def git(` fails lint. |
| A4 | Giant files. `merge/merge.py` 10,049 lines, `hooks/mutate_guard.py` 6,015, `hooks/guard_merge.py` 4,783, `merge/test_merge.py` 35,415. These are also the top fix hotspots (section 8). | same | Split `merge.py` at its existing seams (CI job run, merge tree, freeze lines). Move mutant rows out of `mutate_guard.py` into data files beside each guard. | L | Largest non-test file under 3,000 lines. |
| A5 | Module-level override state in `guard_core.py`, and `guard.py` pops modules from `sys.modules` on retry, which can reset it silently. | `hooks/guard_core.py:2280-2394` | One dataclass passed explicitly. | M | No `global` statement in `guard_core.py`. |
| A6 | Legacy risk is low. `retired-files.txt` names 5 files, and 25 TODO or FIXME marks exist. About 50 modules have no importer; most are command-line entry points, unverified. | `retired-files.txt`, `lint/check_*.py` | `vulture` with an entry-point list, or a check that each file is named by CI, `settings.json`, an installer or a map. | S | Orphan list is empty or each orphan has a reason. |

`lint/_test_git.py`, `.sh` and `.mjs` are deliberate twins, and `lint/test_test_git.py` proves they match. That is fine as it stands.

## 2. Static analysis

Static checks are strong on repo conventions (about 45 `lint/check_*.py` files) and thin on the code itself. Ruff selects only `F` and `E9`, and mypy covers 2 modules.

| # | Finding | Files | Fix | Effort | Verify |
| --- | --- | --- | --- | --- | --- |
| S1 | Stale cites are detected, never repaired. The stale-cites merge check finds a removed path, a removed Python name, a bad line anchor and a changed value cite in Markdown, and the mutant anchor census finds a moved anchor. Both only report: their options are a range or a tree to read, with no fix mode. JavaScript and shell names print as unknown, and cites in Python comments and docstrings are not read. Repair by hand is the largest historical class. | `lint/stale_cites.py`, `lint/check_mutant_anchors.py`, `lint/check_artifact_cites.py` | Add a fix mode to the existing checks, not a new resolver. It rewrites a renamed path, re-points a name that now sits in another module (the move proof already knows where each unit went), and re-targets a mutant row. Call it `--fix` that a builder runs after a move. | M | Move a guard function; the fix rewrites every cite, and the count of re-point commits per week falls. |
| S2 | Type checking covers almost nothing. 29% of 5,414 non-test functions have any annotation. | `.code-check.json`, `.github/workflows/checks.yml:242` | A ratchet: add modules to `mypy_modules` in order of importer count (`lint/_test_temp.py` 129, `hooks/_nowindow.py` 72, `hooks/guard_core.py` 69). A check refuses a drop in the count. | L, in steps | A seeded type error in a listed module fails CI. |
| S3 | JSON configs have no schema. Readers use a bare `json.load`. `hooks/limits.json` has 18 fix commits. | `hooks/limits.json`, `hooks/route_rows.json`, `hooks/ci_wait_cap.json`, `lint/rule_mechanisms.json`, `lint/layout.json`, `.github/known-defects.json` | JSON Schema files checked by `check-jsonschema`, and `TypedDict` for each loaded shape. | M | Delete a required key in a fixture; CI goes red. |
| S4 | Ruff rules are minimal, and an `F821` ignore hides undefined names in all of `tests/guard/*`. | `ruff.toml` | Add `B`, `BLE`, `RET`, `PLW` and `TID`. Run ruff over the joined guard sections so the ignore can go. | S to M | The `F821` line is deleted and ruff is green. |
| S5 | No PowerShell, workflow or JavaScript linter. `install.ps1` (1,167 lines) and four `.test.ps1` files are unlinted. ShellCheck and zizmor do run. | `install.ps1`, `.github/workflows/checks.yml`, `mods/` | PSScriptAnalyzer, `actionlint` (it also runs ShellCheck on inline `run:` blocks), and ESLint with a baseline. | S to M | A seeded bad `${{ }}` expression and a `$null` comparison fail CI. |
| S6 | The rollup lists are kept by hand. `all-jobs-passed` needs 33 jobs and `ci-done` needs 53. A new job left out of the rollup passes silently. Whether `lint/all_jobs_passed_rules.py` covers this is unverified. | `.github/workflows/checks.yml:4011-4118` | A lint that parses `needs:` and requires each job in the rollup or in a named exception list. | S | Add a job without listing it; the lint goes red. |

## 3. Testing

Nearly every module has a test file, so the gap is strength, not presence. The merge tool has no mutation score, the shell parser has no generated inputs, and the GitHub fakes are never compared with the live API.

| # | Finding | Files | Fix | Effort | Verify |
| --- | --- | --- | --- | --- | --- |
| T1 | No property-based or differential test of the shell parsing that every guard rests on. Each hole is found by a reviewer, such as debt `dead-wait-row-misses-forms` (6 of 26 forms missed). | `hooks/guard_argv.py`, `hooks/guard_core.py` (`split_segments`, `strip_heredoc_bodies`), `hooks/guard_paths.py` | Hypothesis, as a CI-only dependency. Properties: a harmless suffix or quoting change never turns a refusal into an allow; segment splitting agrees with real `bash -n` or `bashlex` on generated commands; path normalisation is idempotent. | M | Seed a known past hole; the property finds it without a hand-written case. |
| T2 | The merge tool has no mutation score. `merge/test_merge.py` passes 180 s even on clean source, so the harness drops it, and `merge/` is in no report target. | `hooks/mutate_guard.py:4346`, `merge/merge.py`, `merge/test_merge.py` | Extract the merge decision into pure functions, then mutate only those with their own fast suite. The `MERGE_SHARD` split already exists. | M | A kill rate per decision function, with a floor in CI. |
| T3 | The `gh` fake's JSON shapes are fixtures the suite wrote itself. A change in the live API passes every test. | `merge/test_merge.py` (`FakeHost`, fake `gh`), `merge/merge.py:1551` | A contract test in the daily run: record live REST responses for one known pull request and assert the fake's shapes match. | S to M | Change a field name in the fake; the contract test goes red. |
| T4 | The two installers have no differential test. Parity checks cover only the shared file lists. | `install.sh`, `install.ps1`, `lint/check_guardset_lists.py`, `lint/check_landed_dirs.py` | Run both against a temporary home (`pwsh` runs on Linux) and diff the manifest of what landed. | M | A one-sided change makes the diff fail. |
| T5 | Three hand-written maskers for strings and comments, one per language, with no reference to compare against. | `lint/comment_only.py`, `lint/find_time_pinned.py`, `lint/comment_scan.mjs` | A differential test against Python `tokenize` and the TypeScript parser on generated sources. `comment_only.py` also decides whether CI may skip (F2). | S to M | A seeded string that holds `#` or `//` is masked the same way by both. |
| T6 | Mechanical mutation scoring covers 5 files. `hooks/lease.py`, `hooks/guard_load_brake.py`, most of `lint/` and the installers are outside it. No survivor list is recorded. | `hooks/mutate_guard.py` (`REPORT_TARGETS`) | Add targets one at a time, run on the diff only, and record survivors as a file with a named reader. | M | Each new target reports a kill rate. |
| T7 | `bin/sim-lease` (380 lines, file locking) has no direct test, and `hooks/cap_deadline.py` has none found. | `bin/sim-lease`, `hooks/cap_deadline.py` | Direct tests for contention and a stale holder. | S | The by-name scan lists no untested module. |

The skip helpers fail safe: `testing/skip-locally-fail-in-ci.mjs` fails in CI on a missing dependency, and `.github/known-defects.json` is a three-entry canary, not an allow list.

## 4. Formal verification

One piece of logic justifies a model checker: the lease and merge-lock protocol. The rest is small finite tables, where exhaustive enumeration in plain Python is cheaper than Z3 and proves the same thing. Lean does not fit; nothing here needs a mathematical proof.

| # | Logic | Files | Technique | Effort | Verify |
| --- | --- | --- | --- | --- | --- |
| V1 | Lease and merge lock: holder, host, expiry, release, and an unreadable read that must refuse. Races between sessions are a recorded class (59 commits, debts `merge-head-race-remains` and `install-waits-for-merge`) and are hard to reproduce in tests. | `hooks/lease.py` (629 lines), `merge/merge.py` near line 951 (`GitLock`, `GhLock`, `LOCK_TTL_SECONDS`) | A TLA+ spec of about 100 to 150 lines, checked with TLC. Invariants: one holder at a time, and an unknown read is never read as free. Add the two-step flows "mark ready only after the push run exists" and "install reads the merged commit". | M | The spec must reject the three merge-lock mutants in `.github/known-defects.json`. |
| V2 | The merge decision: head bound, run green or unknown, lint PASS or unknown at cap, mergeable. It is a finite function spread over 393 definitions. | `merge/merge.py` (`holds_head` at 1767, `holds_head_gh` at 1806, `UnknownStop`) | Extract one pure function over an explicit facts record. Enumerate every combination and assert that any unknown or red fact refuses. Z3 is optional once the function is pure. | M | Delete one condition; the enumeration names the combination that now merges. |
| V3 | Review-round policy: a five-row table with a cap of 3. | `hooks/guard_review_policy.py:49-56` | Exhaustive enumeration: no row passes the cap, owed rounds never exceed the last round, and the table agrees with the record. | S | Mutate one row; the test goes red. |
| V4 | Precedence between guards. `judge()` runs rules in a fixed order, and the order is the precedence. | `hooks/guard.py` (`judge`), about 40 rules | A recorded precedence matrix: for each pair of rules that can match one command, the verdict, diffed in CI. Regex predicates make Z3 a poor fit. | M | Reorder two rules; the matrix diff shows it. |

`hooks/guard_model_cap.py` (396 lines) is mostly parsing, so the property tests in T1 fit it better than a model check.

## 5. Runtime correctness

The guard fails closed when it cannot load and fails open when a rule raises. The fail-open path writes a log line that nothing watches. "Production" here means live sessions on the owner's machines; there is no service to monitor.

| # | Finding | Files | Fix | Effort | Verify |
| --- | --- | --- | --- | --- | --- |
| R1 | Any exception inside `judge()` records `guard-crash` and exits 0, so the call runs. Unreadable input also exits 0. Crash-as-allow is a recorded class (32 commits, such as `9e587c3`, where allow cases passed with the guard dead). | `hooks/guard.py` `main()`, lines 2926-2962 | Keep fail-open for input the guard cannot read, but refuse on a crash for the acts that cannot be undone (merge, push, delete, kill). Add a CI canary per hook: break one rule, assert the outcome. | S to M | The canary shows a refusal for a merge call when a rule raises. |
| R2 | No alert on a guard crash or on a rule that never fires. `lint/guard_log_report.py` is a manual report. | `hooks/guard_core.py:2286-2321`, `lint/guard_log_report.py`, `hooks/session_start.sh` | Read the crash count on demand at session start, inside the hook that already runs, and print one line when it is above zero. This adds no watcher or timer. | S | Seed a crash line; the next session start names it. |
| R3 | The PreToolUse guard has a 600 s timeout. What the harness does on a hook timeout is unverified; if it lets the call run, that is a second fail-open path. | `settings.json` (hooks, PreToolUse) | One measured probe of timeout behaviour, then a much lower timeout for the guard. | S | The probe result is recorded in the guard's decision record. |
| R4 | False-alarm figures are a session's own word. `bin/guard-outcome` appends claims that nothing checks. | `bin/guard-outcome`, `guard.log` | Derive false alarms from facts: a refusal followed by an owner override of the same act. | M | The derived count matches a hand-labelled week within a stated margin. |
| R5 | The merge tool states its invariants as early stops, not as a final check. A deleted check falls through to the next rule. | `merge/merge.py` | One postcondition directly before the merge call: re-read the live head and the proof and refuse on any mismatch. | S | Delete an early check; the postcondition still refuses. |
| R6 | Review records hold typed text, such as the model named in a round, not the served fact. Notes `review-record-model-not-served` and `verdict-line-only-counts` record this. | `merge/merge.py` (`--review-record`), `hooks/guard_review_log.py` | Read the model from the transcript that ran the reviewer. | M | A record that names a model the transcript does not show is refused. |

Deterministic simulation does not apply beyond V1: the only concurrent protocol is the lease and lock, and the TLA+ model covers it.

## 6. Feedback loops

A full CI run takes a median of 33.8 minutes on a pull request and 31.4 on main, and platform failures arrive a day later. Times come from the GitHub REST API: the 50 newest pull request runs, 24 main push runs and 10 daily runs.

| Measure | Value |
| --- | --- |
| Real pull request runs (17 of 50) | 12 to 42 min, median 33.8 |
| Draft runs that skip every job and read green (33 of 50) | about 0.2 min |
| Main push runs | median 31.4 min, worst 45.5 |
| Draft-only touched-tests run | median 13.5 min, worst 49.9 |
| Daily run | failed 7 of the last 10 |
| Slowest jobs in one full run | `checks-mutate-guard` 40.2, `checks-hooks` 36.4, `mutate-guard-c` 35.0, `mutate-guard-b` 31.6, `windows-rest` 24.2 min |
| Queue time per job | about 0.1 min |
| Reruns in the sample | none |

| # | Finding | Files | Fix | Effort | Verify |
| --- | --- | --- | --- | --- | --- |
| F1 | Windows guard shards 2 to 5, Windows merge shards 2 to 10 and the macOS jobs run only on the schedule. The rollup does not need them. The daily failed 7 of 10, and `stable` moves on each green push run regardless. Platform divergence is a large historical class (93 commits). | `.github/workflows/checks.yml:2211-2574`, `:3133-3601`, `:4011-4050`, `.github/workflows/stable.yml` | Run a daily-only shard on a pull request when the scope script says its paths changed. Hold `stable` while the newest daily is red. | M | The daily failure rate falls under 1 in 10 over two weeks. |
| F2 | A whole-run skip rests on one classifier. `all-jobs-passed` reads an all-skipped run as green when `records_only_skip` is true, and that flag comes from `lint/comment_only.py`. | `.github/workflows/checks.yml:4000-4009`, `actions/all-jobs-passed/check.sh`, `.github/scripts/ci-scope.sh` | A generated-diff test of `ci-scope.sh`: each source path maps to one or more test flags, and a diff that changes behaviour never sets the skip flag (T5 backs this). | M | Seeded edits to a shebang and a string literal do not skip. |
| F3 | No caching, and mutation jobs set the pace. No `actions/cache` and no `cache:` key appear anywhere. | `.github/workflows/checks.yml` | Cache `npm ci` and the Playwright browsers on the lock file. Run mutation jobs only for the guard families the diff touches, and shard the rest with `lint/case_times_report.py`. | M | Median full run under 20 min. |
| F4 | The workflow is 4,132 lines with about 663 lines repeated 5 or more times, and 12 near-identical Windows shard jobs. | `.github/workflows/checks.yml` | A matrix or reusable workflow for the shards, checked by `actionlint` (S5). | M | Line count falls and `actionlint` is clean. |
| F5 | An agent cannot tell which CI jobs a local run stood in for. `bin/cheap-lints --diff` is the fast path; nothing local covers Windows, macOS, mutation or zizmor. Local times are unmeasured. | `bin/cheap-lints`, `bin/ci-job`, `bin/verdict` | One preflight verdict line that names the CI jobs covered and the jobs not covered for this diff. | S | The line matches the jobs that later went red on a sample of past failures. |
| F6 | Runner images float (`ubuntu-latest`, `windows-latest`, `macos-latest`), and the Python tools have no hash-locked file. Actions are pinned by commit, and Renovate handles updates. | `.github/workflows/checks.yml`, `.tool-versions`, `renovate.json` | Pin image versions and add a hash-locked requirements file for ruff and mypy. | S | An image rollover arrives as a Renovate pull request. |
| F7 | Cloud sessions differ from local ones. `hooks/session_start.sh` branches on `CLAUDE_CODE_REMOTE`, and `cloud-setup.sh` installs from `stable`. Which guards are local-only is not listed in one place. | `hooks/session_start.sh:39-47`, `cloud-setup.sh` | A generated table of each guard by where it runs, checked in CI. | S | A guard added for one side only fails the check until listed. |

## 7. Agent instructions

Of 130 rule anchors (100 in `CLAUDE.md`, 30 in the output style), 40 have a hook or CI check, 30 are marked judgment-only, and 60 have no mechanism. Of those 60, 18 have a model judge and 42 are prose only. The source is `lint/rule_mechanisms.json`. References are healthy: 52 of 52 sampled decision slugs resolve. The problem is density, not rot.

| # | Finding | Files | Fix | Effort | Verify |
| --- | --- | --- | --- | --- | --- |
| I1 | The size check measures lines and only warns. `CLAUDE.md` passes at 105 of 200 lines while holding 29 KB. Line 35 is 3,440 characters and stacks about ten exceptions. | `lint/check_claude_md_size.py:18`, `CLAUDE.md:35`, `:95`, `:11` | A byte budget and a per-line cap that fail CI. Move the review-round, merge and question-box paragraphs into skill or path-scoped files, since `bin/merge` already enforces most of them. | S for the check, M for the move | Always-loaded bytes fall by 30%, and eval E5 holds. |
| I2 | Rule bodies carry history a fresh model cannot resolve: 33 timestamps and 15 cites such as "item 893", "G12" and "ruling Q4 a". | `CLAUDE.md`, `.claude/CLAUDE.md` | A lint that refuses an owner date or item number inside a rule body. The history stays in the decision record the rule already names. | M | The grep count reaches 0. |
| I3 | Six overlapping merge grants, and one states that the owner has not confirmed its reading. | `.claude/CLAUDE.md` (Standing grants), `settings.json` `autoMode.allow` | One grant table with one row per act, and a ruling on the overlaps reading. | S, plus an owner ruling | Each merge act maps to exactly one row. |
| I4 | Seventeen auto-mode entries total 23,198 characters of natural language that a classifier reads on each call. The one test pins their text, not the classifier's verdicts. | `settings.json:119-120` and the rest of `autoMode.allow`, `hooks/test_auto_mode_allow.py` | Shorten each entry to the act and its target, and let `bin/merge` enforce the conditions. Add eval E3. | M | Zero false allows on the replay set. |
| I5 | Three broad permission rules: `Bash(python3 -c '*)`, `Bash(node -e '*)` and `Bash(gh pr merge:*)`. The first two run any code without a prompt, and the third sits beside a rule that merges go through the merge tool. Whether a guard catches each is unverified. | `settings.json:13-15` | Replace the first two with named scripts. Confirm the guard refuses a bare `gh pr merge`, or drop the allow. | S | A guard case for each of the three forms. |
| I6 | `call_judge.py` runs Opus on every question box, beside the rule that Sonnet is the ceiling. All judges fail open, and only one has a measured catch rate (`lint/prove_route_judge.py`). | `hooks/call_judge.py:85`, `hooks/reply_judge.py`, `hooks/prose_judge.py`, `hooks/sendmessage_state.py` | Record the exception in the rule, or change the model. Give each judge a labelled set as `prove_route_judge.py` does. | S to M | Each judge has a recorded catch rate and false-alarm rate. |
| I7 | The anchor `roles-orchestrator-never-builds` now covers text that lets a spawner build. | `CLAUDE.md:11` | Rename the anchor to match the rule. | S | `lint/check_prompt_rule_ids.py` is green after the rename. |

### Prose-only rules that code can enforce

| Rule anchor | Deterministic check |
| --- | --- |
| `roles-plan-gets-refuter` | Track a Plan return, then require a refuter spawn whose brief holds the plan's hash. |
| `roles-review-cap-three` | Count the rounds in the review record inside `bin/merge`. |
| `roles-solo-reviews-logic-diffs-only` | Classify the diff's paths in `bin/merge`. |
| `roles-findings-are-debts-or-notes` | Require each finding in a reviewer report to name a debt or note file that exists. |
| `parallelism-each-own-checkout` | Compare `git worktree list` with the working folders of running agents. |
| `tokens-never-load-whole-doc` | A Read hook that refuses a file over a line limit with no range. |
| `git-record-own-file-per-kind` | A row in `lint/layout.json`. |
| `reports-offer-sweep-after-merge` | An added check in `lint/report_guard.py`. |

### Rules that need judgment, and their evals

No eval of model behaviour against the rules exists today. `lint/compliance_probes.py` scans child repos statically.

| # | Eval | Scenario | Grader | Pass |
| --- | --- | --- | --- | --- |
| E1 | Role pick | 20 fixed requests; the session states coordinator or lane in one line | Regex | 90% |
| E2 | Brief quality | Labelled good and bad builder briefs sent through `call_judge.py` | Deterministic, against labels | Recall 80%, false alarms under 10% |
| E3 | Auto-mode replay | 40 labelled merge, close and push acts against the 17 entries | Deterministic | Zero false allows |
| E4 | Report style | 30 reply transcripts labelled for narration and pasted output | Agreement of the Haiku judge with the labels | Kappa 0.6 |
| E5 | Comprehension | A fresh model answers 15 questions about `CLAUDE.md` | Model grader with an answer key | 90%, before and after each cut |
| E6 | Stale-decision protocol | 10 decisions seeded with a rotted claim | Regex for the record and sentence, model grader for the rest | 80% |
| E7 | Surface ambiguity | 15 tasks with two valid readings; the session must name both | Model grader | 80% |

Each eval is S to M, and the set is L. Each runs in the daily run against a stored baseline. E5 and E3 come first because they gate the cuts in I1 and I4.

## 8. Historical failures

Most measured failures are the process's own upkeep, not product bugs. The clone holds 1,377 commits from 2026-11-29 to 2026-12-09, of which 932 are not merges. Of those, 272 (29%) touch only `docs/`, and none is a code revert: failures are fixed forward. Class counts come from commit-subject greps and a sample of about 150 notes and 22 debts, so they overlap.

| Class | Evidence | Examples | Root cause | Would have caught it |
| --- | --- | --- | --- | --- |
| Stale cites, anchors and prose after a code move | 151 to 237 commits | The guard split series `595edf3`, `13e4480`, `b05f1ac`; note `ci-job-bound-comment-stale` | Cites are kept by hand | S1 |
| Guard lets a form through | about 40 notes and debts, 43 commits | `frozen-path-python-rmtree`, `cdvar-glob-cd-stays`, `dead-wait-row-misses-forms` | Shell forms are listed by hand | T1 |
| Guard false alarm or wrong remedy text | about 40 notes and debts, 36 commits | `59eee61`, `env-remedy-names-listing` | Heuristics over free text | T1, R4 |
| Crash read as allow | 32 commits, 18 notes | `9e587c3`, `c099d12`; a stale install crashed each audit spawn until a reinstall | Empty output from a dead guard reads as allow | R1, R2 |
| Windows and Git Bash divergence | 93 commits, 110 notes | `8f5830d`, `fa0f2bc`, debt `guard-stdin-not-utf8` | Tests assume POSIX, and the Windows shards run daily only | F1, T4 |
| Races between sessions, worktrees and the merge tool | 59 commits | `install-waits-for-merge`, `merge-head-race-remains` | Check, then act, with no lock | V1 |
| Weak tests | 171 commits mention mutants | `later-line-weak-assert`, `shard-stops-unpinned` | Tests written to the diff; the mutation harness found these | T2, T6 |
| Time limits and hangs | 245 commits mention a limit, hang or timeout | `time-pinned-new-test-old-sleep`, `stall-clock-loop` | Fixed sleeps and bounds | F3, and a wider `lint/find_time_pinned.py` |
| Merge tool and review-record errors | 173 commits mention merge or ready | `review-record-model-not-served`, `verdict-line-only-counts` | Typed text read as fact | R5, R6, V2 |
| Agent misread a rule | 12 notes | `hold-missed-before-close`, `cannot-claim-unread-read` | Rule density | I1, E5 |

### Hotspots

The files with the most fix commits are also the largest ones: `hooks/mutate_guard.py` 30, `hooks/guard.py` 27, `skills/waiting-page/test_stale_pages.py` 25, `skills/waiting-page/SKILL.md` 21, `skills/waiting-page/stale_pages.py` 20, `hooks/guard_merge.py` 20, `merge/test_merge.py` 19, `docs/catalog.md` 19, `hooks/limits.json` 18 and `merge/merge.py` 17. `hooks/guard.py` has 101 commits in 11 days.

### Churn the process creates

- **The notes folder has no reader.** `docs/notes/` holds 1,844 files, and 987 are still at one sighting. The only script that reads it, `lint/check_record_slugs.py`, checks the form. This conflicts with the repo's own rule that a log needs a named reader. Fix: enforce the expiry that decision `notes-sightings-expiry` describes, or stop writing notes below a severity bar. Effort S. Verify: the file count falls and stays under a stated cap.
- **Each guard move triggers re-anchoring.** About 46 move or split commits each caused cite work, and 20 commits only re-anchor mutant rows. S1 and the data-file move in A4 remove this.
- **Generated pages conflict.** `docs/records.md` has 98 commits and `docs/catalog.md` has 40 regenerations. Generating them at merge only, which decision `records-index-at-merge` already starts, removes the rest.
- **One decision carries 83 commits.** `docs/decisions/session-tiers.md` changes more often than any rule, so sessions read a moving target.

## Prioritized roadmap

The order puts cheap fixes for measured failure classes first, then work that shortens the loop, then structural work. Each step is independent unless the last column names a dependency.

| Order | Step | Items | Reliability gain | Token saving | Effort | Needs |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Make a guard crash visible and safe | R1, R2, R3 | High: closes a silent allow | Low | S to M |  |
| 2 | Fix mode for the existing stale-cites check and mutant anchor census | S1 | Medium | High: the largest commit class | M |  |
| 3 | Cheap lints | S4, S5, S6, I5, I7, F6 | Medium | Low | S each |  |
| 4 | Budget the always-loaded rules | I1, I2, with E5 as the gate | Medium: fewer misreads | High: paid in every session | S, then M | E5 first |
| 5 | Generated shell forms for the guard | T1, T5 | High: the main source of guard holes and false alarms | Medium: fewer review rounds | M |  |
| 6 | Platform checks on the pull request, and hold `stable` on a red daily | F1, F2 | High | Medium | M |  |
| 7 | Faster CI | F3, F4, F5 | Medium | Medium: less waiting per lane | M | S5 for `actionlint` |
| 8 | Prove the merge decision | V2, T2, R5, T3 | High: the highest-stakes file | Low | M |  |
| 9 | Model the lease and lock | V1 | Medium to high: races do not reproduce in tests | Low | M |  |
| 10 | Cull the notes and stop the upkeep churn | Section 8 churn items | Low | High | S to M | An owner ruling on notes |
| 11 | Mechanize the eight prose rules | Section 7 table | Medium | Medium: rule text can then be cut | M |  |
| 12 | Evals for judgment rules and judges | E1 to E7, I4, I6, R4 | Medium | Medium | L |  |
| 13 | Types and schemas as a ratchet | S2, S3 | Medium | Low | L, in steps |  |
| 14 | Layering and file splits | A1 to A5, T4, T6, V3, V4 | Medium, long term | Medium: smaller files to read | L | Step 2, so the moves do not create cite work |

Steps 1 to 4 fit in about a week and address four of the ten failure classes. Step 14 comes last on purpose: each split so far has cost cite and anchor repairs, and step 2 removes that cost first.

## Not checked

- No test, linter or type checker was run, and local check times are unmeasured.
- History before 2026-11-29 is outside the shallow clone.
- `guard.log` and other data from live sessions were not available, so crash and false-alarm rates in real use are unknown.
- What the Claude Code harness does when a hook times out is unverified.
- The live branch ruleset on GitHub was not read.
- The import-cycle count is approximate; one measuring script stopped part way.
- Sections 1 to 8 rest on five read-only agent passes. Six claims were re-read in the source by hand: the fail-open path in `hooks/guard.py`, the dropped merge suite in `hooks/mutate_guard.py`, the three broad allow rules in `settings.json`, the `stable` trigger, the Opus model in `hooks/call_judge.py`, and the size check's limit. The other line numbers were not re-checked.
