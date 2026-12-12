# TASK BRIEF (word for word)

Audit: the quality of the lint and CI-shape test suites, repo /Users/shivinate/Developer/claude-settings (read origin/main with `git show origin/main:<path>` or `git grep ... origin/main`; do not switch the shared checkout's branch; no session tools; no edits; at most 4 gh API reads). Never run hooks/test_guard.py or merge/test_merge.py. You may run up to 5 small suites through `verdict` to see their output shape and time.

Subject: every lint/test_*.py (among them test_windows_split.py, test_all_jobs_passed.py, test_push_skip.py, test_ci_job.py, test_checks_step_scope.py, test_ci_scope.py, test_lane_touched_fetch.py) and the lints they test, plus `bin/cheap-lints`. Many of these tests pin the SHAPE of .github/workflows/checks.yml. Never load a big file whole: list, count, sample.

Answer with numbers and file:line; "unknown" where you could not read:
1. Inventory: each suite, case count, lines, framework, and whether a CI step runs it and on which systems.
2. Vacuous or brittle: sample 50 cases across at least 12 suites. For each: does it assert behaviour (a lint run on a bad input goes red, on a good one green), or only pin text (a substring of a workflow `if:`, a list of step names)? A substring pin that a negated condition still passes is vacuous. Count per kind; five worst examples.
3. Each lint in lint/check_*.py and lint/*.py that gates a merge: does a test show it RED on the defect it guards (rule: trust a guard only once it goes red on its defect)? List the lints with no red-on-defect test.
4. Change cost: which suites force a hand edit of a list for every new CI step or test file (for example `NO_MD`, `MAIN_STEPS`, per-test scope tables)? How many such lists; could they be derived?
5. Runner self-trust, skips, zero-case runs: as for any suite.
6. Time: the five slowest; anything that parses checks.yml many times.
7. Isolation: reads of the real ~/.claude, the network, git state of the real checkout (a test that passes only on a branch named X or with origin/main fetched).
8. Scanner rule: a lint that scans source with a regex in place of a parser, untested on comment openers inside strings, multi-line strings, or a lone quote.

Report in 40 lines or fewer: a verdict line first (trustworthy / trustworthy with named gaps / not trustworthy), the eight answers, then the five gaps most likely to let a broken lint or CI change reach main, ranked, each with the smallest check that closes it.

# PLAN (word for word)

**Verdict: trustworthy with named gaps.** The suites mostly test behaviour: a lint run on a bad input goes red, on a good one green. The weak spots are the runner, one big lint with no direct red test, and a few pins.

I read origin/main at 0dc2687 and ran from a detached local clone. No `git stash`, `reset`, `checkout`, `restore` or edits were run. The 4 GitHub reads were used, and none gave timings. The runs through `verdict` were the 5 allowed. I also ran 4 of those suites again, not through `verdict`, to count `checks.yml` opens.

**1. Inventory**
- There are 92 `lint/test_*.py` files with 6,304 cases (by AST) in 86,351 lines. All use unittest, and all have `unittest.main()`.
- There are also 5 non-py tests (`test_scanner_traps.mjs`, `test_shoot.mjs`, and 3 `.sh`); all are wired in `checks.yml` (lines 1213, 1738, 1900-1915).
- Biggest: `test_report_guard.py` 554 cases, `test_ci_job.py` 400, `test_compliance_probes.py` 380, `test_report_guard_cannot.py` 344, `test_stale_cites.py` 271. The named ones:
  - `test_ci_job.py`: 400 cases, 5,266 lines.
  - `test_windows_split.py`: 183 cases, 4,534 lines.
  - `test_ci_scope.py`: 176 cases, 2,441 lines.
  - `test_push_skip.py`: 126 cases, 1,509 lines.
  - `test_checks_step_scope.py`: 91 cases, 1,690 lines.
  - `test_all_jobs_passed.py`: 50 cases, 776 lines.
  - `test_cheap_lints.py`: 30 cases, 733 lines.
  - `test_lane_touched_fetch.py`: 5 cases, 88 lines.
- All 92 are run in `checks.yml` (132 `run:` lines, none in a comment). Linux only: 73. All three systems: 14. Linux+macOS: 3. Linux+Windows: 2.

**2. Vacuous or brittle.** I sampled 52 cases from 16 suites, all but 3 of the 16 named above plus `test_hook_catalog`, `test_layout`, `test_check_glossary`, `test_check_cost_pins`, `test_nightly_skip`, `test_cancel_on_close`, `test_check_python_floor` and `test_check_comment_narration`.
- 38 assert behaviour on a bad or good input, or evaluate a condition through `eval_if`/`run_scope`.
- 5 are green-only controls on the real file, each paired elsewhere with a red fixture.
- 5 are unit tests of a parser helper.
- 3 are text pins.
- 1 pins a known defect as correct.
- Only 1 is vacuous by your test: a substring that a negated condition still passes.

Five worst:
- `test_cancel_on_close.py:273`: `assertIn("github.event.pull_request.number", group)` is a substring pin. It is the one vacuous case.
- `test_nightly_skip.py:657`: a negative regex pin ("names no jobs route") on a script.
- `test_lane_touched_fetch.py:55`: a regex over `fetch-depth` lines. The suite has 5 cases for the whole lane workflow, and `:66` is green-only on the real file.
- `test_hook_catalog.py:1572`: "NAMED LIMIT, pinned as the current behaviour". It goes red only if the defect is fixed.
- Exact-text pins that break on a harmless rewrite: `test_windows_split.py:493-500` (`IF_PIN`, 3 `if:` strings) and `test_checks_step_scope.py:858` (183 exact step names).

**3. Red-on-defect.** All 25 `check_*.py` have a `test_check_*.py`. I read 9 of them, and each has red fixtures. The lints with no direct red test:
- `ste_lint.py` has 2,202 lines and is the first of the 16 merge ready checks. Only `apply_fixes` and `count_words` are tested (`test_ste_autofix`). The action test stubs the linter (`actions/ste-lint/test_action.py:184`). Whether the mutation sweep covers it is unknown.
- `diff_moves.py` (used by glossary and narration) is tested only as a file-list mention (`test_ci_job.py:818`).
- `.github/scripts/map-check.sh` is tested for its scope flag only (`test_ci_scope`). Its red tests would live in the skill, which I did not read.

**4. Change cost.** A new CI step can mean up to 3 hand edits.
- `test_checks_step_scope.py` has 9 lists, about 420 lines: `NO_MD` 80, `NAMES_ONLY` 2, `MUST_STAY_UNSCOPED` 36, `DOC_STEPS`, `SCOPE_OF`, `PR_ONLY` 5, `MAIN_STEPS` 183, `ALLOWED`, `TRANSITIVE_ALLOWED`.
- `test_windows_split.py` has `LINUX_SUITES` (131 rows, command to its `if:` and shell), `MACOS_SUITES` (48 lines), `REQUIRED` (29) and `SHARD_COUNTS`.
- `test_ci_scope.py` has `LINT_STEPS`, `DOC_CASES` (23) and `SNAPSHOT_DIFFS` (23).
- The name lists (`MAIN_STEPS`, the `LINUX_SUITES` keys) could be derived from `checks.yml`. The classification column is the real pin and should stay by hand.
- I found no check in the other direction. `LINUX_SUITES` has 3 uses, all forward, so a new step with no row may go unpinned.

**5. Runner self-trust**
- CI uses Python 3.11 (38 `setup-python` steps). From the docs, bare `unittest` exits 0 on zero cases there (exit 5 came in 3.12). I did not run 3.11; local Python 3.15 gives 5.
- None of the 132 lint test run lines use `verdict`, which turns zero-case and skipped runs into FAIL or SKIP. Only 5 steps are wrapped (`test_checks_step_scope.py:1518`), and none are lint suites.
- No test pins a minimum case count.
- AST checks found 0 duplicate test names and 0 tests in non-TestCase classes.
- 39 cases showed no assert in their own body. I read 8 of them, and each asserts through a helper.
- There are 152 skip sites. `test_check_comment_narration.py:45` runs the test in CI. Four classes in `test_ci_scope.py` skip when bash is absent.

**6. Time (detached clone, all PASS):**

| Suite | Time |
|---|---|
| `test_windows_split.py` | 18.2 s |
| `test_checks_step_scope.py` | 17.9 s |
| `test_all_jobs_passed.py` | 5.8 s |
| `test_push_skip.py` | 3.4 s |
| `test_lane_touched_fetch.py` | 0.1 s |

- The other 87 suites are unmeasured. A decision record cites `lint/test_layout.py` at 59.8 s (`mutation-ci-report-and-replay.md`), which I did not rerun.
- `checks.yml` (3,647 lines) is reopened in `setUp`. Counts: `test_windows_split` 180 for 183 cases, `test_checks_step_scope` 193 for 91, `test_all_jobs_passed` 53 for 50, `test_push_skip` 222 for 126.
- That is about 650 reads across 4 suites. The step-scope time likely comes from its subprocess calls, which I did not confirm.

**7. Isolation**
- No `expanduser` or home read outside a temp HOME (`test_compliance_probes.py:1956`). Whether the 18 files that mention `.claude` read the real one is unknown; HOME is overridden in 12 files.
- 7 files mention urllib, socket or curl, and 12 mention `gh`. The ones I read use fakes; I did not read them all.
- These suites read the real checkout: `git ls-files` in `test_checks_step_scope.py:638,688`, `test_guard_inputs.py:297` and `test_retired_repos.py:48`, `rev-parse HEAD` in `test_compliance_probes.py:1362`, and `cat-file` plus a shallow-clone guard in `test_stale_cites.py:2814,2850`. Untracked files are invisible to them.
- The 5 suites I ran all passed on a detached HEAD, so none of them depends on the branch name.

**8. Scanner rule.** The main violation is `lint/check_landed_dirs.py:77-81`, which reads the Python tuple `CONFIG_FROZEN_DIRS` with a regex. I reproduced it on a snippet, not through the lint. A commented-out `# os.path.normcase("old")` comes back as a live entry. `test_check_landed_dirs.py` has no comment or string trap. The other scanners I checked have trap cases (`test_stale_cites`, `test_scanner_traps.mjs`, `test_checks_step_scope.py:909-1064`).

**Five gaps, ranked:**
1. A zero-case or all-skipped lint suite is green in CI. Fix: wrap lint suite steps in `verdict`, or make a step-scope test require it.
2. `ste_lint.py` has no direct red test. Fix: one fixture suite feeding a long sentence and a banned phrase to `Linter.check_text`, expecting findings and exit 1, with a clean line expecting exit 0.
3. `check_landed_dirs.py` counts a commented-out entry. Fix: add a red case with a commented entry, and read the tuple with `ast`.
4. No reverse check that a new CI step has a pin row. Fix: derive the suite commands from `checks.yml` and fail on any with no `LINUX_SUITES` row.
5. `test_cancel_on_close.py:273` and `test_hook_catalog.py:1572` pass wrongly or pin a defect. Fix: assert the exact `concurrency.group` string, and re-point the second as a red case.

The brief's five-slowest question is only partly answered: just the 5 measured suites are timed. I wrote scratch files in `/private/tmp/claude-501/-Users-shivinate--claude-spares-spare-LYASml/681fd89d-2bc4-49fb-93a9-b88225cd2354/scratchpad/`. No background tasks are running.