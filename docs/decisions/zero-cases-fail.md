# A run of zero cases is a failure

## The ruling

A suite run directly must exit 1 when it runs no case. A suite whose cases all skip still exits 0.

- A hand runner with an empty case list prints `<runner> FAIL: no cases ran, so nothing was checked` and exits 1. In `hooks/test_config_watch.py` `main`, `MUTATE_ONLY` filters the cases before the check, so a value that names no case fails the same way (probe: `MUTATE_ONLY=no_such_case_name_zz python3 hooks/test_config_watch.py` prints `test_config_watch FAIL: no cases ran, so nothing was checked`). `run_cases` in `hooks/case_runner_test.py` makes the same check on its case list. There, a `MUTATE_ONLY` value that fits no case runs every case, and the mutation run then finds no line that names the case.
- A skipped case counts as a case that ran. A run of skips exits 0.
- A mods test collector exits 1 when its results list is empty. Its helper never skips: each result is a PASS or a FAIL.
- A `test_*.py` or `*_test.py` file that defines a TestCase and whose direct run reaches no runner is a problem. `lint/check_suites_have_main.py` reports it.
- In a child repo the same holds for each file that a command starts with `python`, `python -m` or `./`, whatever its name. A file that only a loader runs is in shape when the loader fails a run of zero cases.
- A flag that lets a run of zero cases pass (`--pass-with-no-tests`, `--passWithNoTests`, `passWithNoTests: true`) is a gap in a child repo.

## The mistake

A suite that loses every case (a filter that matches none, a renamed case list, a missing `unittest.main()` call) or drops its runner's result still exits 0, so its checks read as proven.

- Commit adfab4906a, on `origin/tests-no-real-config`, 2026-11-25 00:03 CST. `lint/test_test_temp.py` and `lint/test_tests_set_config.py` had no `unittest.main()` block. `python3 lint/<file>`, the form `checks.yml` runs, exited 0 with zero cases. The commit adds the block.
- The all-suites audit of 2026-11-24 found the gap across the suites (brief; no tracked record of that audit).

## The harm

CI stays green while a suite tests nothing. CI runs most steps without `bin/verdict`, the one place that fails a run of zero tests.

## What is built

- `no_cases_exit(cases, runner)` in `hooks/case_runner_test.py`. It returns 1 and prints the line when `cases` is empty. A runner calls it first in `main()`.
- The 11 hand runners call it: `hooks/test_agent_brief.py`, `test_config_watch.py`, `test_config_watch_fast_exit.py`, `test_feedback_inbox.py`, `test_guard_load_os.py`, `test_page_link_check.py`, `test_reply_judge.py`, `test_rm_prompt_answer.py`, `test_shared_names.py`, `test_waiting_export.py`, `test_wrappers.py`.
- The three mods collectors fail when their results array is empty (`length === 0`): `mods/token-weather`, `mods/session-board`, `mods/plain-diff`.
- `lint/check_suites_have_main.py`, the checker. It reads each `test_*.py` and `*_test.py` as a syntax tree. A class is a TestCase when a base name ends in `TestCase`, or a base reaches one through the repo's own files (imports, star and relative imports, rebinds; the same folder wins). A file is clean when a direct run reaches `unittest.main` (also an imported or aliased `main`), `pytest.main`, `run_class` or a TextTestRunner's `run`. Its reach walk follows the module's statements and each module-level function they call or name. A runner in an `if False:` body, under `__name__ != "__main__"` or in an uncalled function does not count. A TestCase with no `test*` or `runTest` method that another file imports is an abstract base. A `run_cases(...)` call that is a bare statement on that path is a problem: it drops the count, so a failure exits 0. A bare `pytest.main(...)` statement on that path is a problem too: it drops the exit code, so a failure or a run of zero cases exits 0. `ALLOWED` is empty.
- The `suites` group of `lint/compliance_probes.py` (`probe_suites`), which `strict` runs on a child. It takes `findings` from the checker, `started` for how the child's commands start each file, and the flag readers. A file that `python`, `python -m` or `./` starts is a gap, also after `if`, `elif`, `while`, `until` or `!`. A bare `pytest.main` in such a file is a gap, and unknown in a file with no known start. Each `run:` step is its own shell. A file that only a loader runs is in shape: `unittest` by path, name or `discover`, `pytest` (unless the repo sets `python_files`; a run with no path loads `testpaths`), or a runner of the child's own that calls `loadTestsFrom*` or `discover` and compares `countTestCases()` or `testsRun`. Anything that no read can tell is unknown, with the edit that clears it.
- `make_variant` (`lint/test_zero_case_runs.py` `make_variant`) writes the copy of a mods file. Its rewriter (`lint/test_zero_case_runs.py` `REWRITER`) runs under node with TypeScript's scanner, so it changes code and never text.
- `run_class` (`testing/cost_probe.py`) fails a class with no test methods: it prints one line and returns False.
- `hooks/test_local_time.py` `main` exits by the runner's result when no case failed, so a run with no cases exits 1.
- `checks.yml` job `checks-10` runs the steps 'Case runner suite', 'Zero-case runs suite' (always on) and 'Suites have main suite'. Job `checks-9` runs 'Suites have main check'.
- Tests: `hooks/test_case_runner.py` (the `CASES` list); `lint/test_zero_case_runs.py` (classes `HandRunnersWithNoCases`, `TokenWeatherCollectorWithNoTests`, `ModsCollectorsWithNoTests` with awaited `test(` calls disabled, `VariantRewriteCases`, `FilterMatchingNoCase`); `lint/test_suites_have_main.py` (classes `FixtureCases`, `ReachCases`, `RunClassCases`, `RepoRun`); `lint/test_compliance_probes.py` (class `ChildSuites`).

## Other test runners

| Runner | A run of zero cases | Source |
|---|---|---|
| playwright | exit 1; 0 with `--pass-with-no-tests` | measured |
| node --test (22.24) | a glob with no match: exit 0. A file with no `test()`: exit 0, counted as 1 pass. A missing path: exit 1 | measured |
| unittest discover | 3.13: exit 5. Older than 3.12: exit 0 | 3.13 measured, older from memory |
| pytest | exit 5 | from memory |
| vitest, jest | exit 1; 0 with `--passWithNoTests` | from memory |
| swift test | exit 0 | from memory; no swift was at hand |

## Cost

- Checker: one walk of the repo tree, which skips `.git`, `node_modules`, `__pycache__` and `.claude/worktrees`. Then one `ast` parse per test-named file and per helper a base comes from, with garbage collection paused. It writes no file and starts no timer. Run time: not pinned.
- The `suites` group: `git ls-files`, then reads of tracked files inside the strict run. No network and no test run. Run time: not pinned.
- Zero-case checks: a length test on a list or a results array. No read and no process.
- `lint/test_zero_case_runs.py` starts 12 runner processes: the 11 hand runners in `RUNNERS`, and `hooks/test_config_watch.py` again under `MUTATE_ONLY` (`FilterMatchingNoCase`). It also starts two `node` processes per mods file, and one `node` start per rewriter case (not pinned: no test counts these starts). Each rewrite loads `typescript.js` (size and time unmeasured). Every process has a 300 s limit.

## Limits

- The checker judges per file, not per TestCase class: a file with two classes where `run_class` covers one passes.
- A name reference counts as reached: `print(run)` passes, though `run` never runs.
- A runner held in a list (`RUNNERS[0].run(...)`) is not recognised, so a false alarm. `ALLOWED` clears a file with a reason.
- An aliased import (`from x import run_cases as rc`) with a bare `rc(...)` call is not flagged: the checker matches the name `run_cases` only.
- The checker reads the syntax tree, not the flow.
- `suites`, starts not read: `actions/touched-tests` profiles, a start inside a Python or JavaScript subprocess list, `xargs`, a quoted `bash -c` text, and `.github/stamp.json` (it names steps, not commands).
- `suites`, not judged: a loader's own skip list (a file it skips, and that nothing starts, reads as in shape), a `pytest` run narrowed by `-k`, `-m` or `--ignore`, and a pytest-style file of bare `def test_*` functions.
- `suites`, flags not read: a workflow `env:` value, a matrix value run as `run: ${{ matrix.cmd }}`, a `with: command:` input, a quoted `bash -c` text, and a shell script on a test path (`TEST_PATH` of `lint/compliance_probes.py`).
- Not graded: `node --test` and `swift test` have no flag to read, so a node glob that matches nothing passes.
- A suite that loses some but not all cases is not caught. A count compare is a later lane.
- The exit-1 check covers the 11 hand runners, the four mods collectors, and the callers of `run_cases` from `hooks/case_runner_test.py`. Of the 49 `hooks/test_*.py` files with no `no_cases_exit` call (`grep -L`, this commit), those callers are guarded by `run_cases`; the rest are not checked.
- `RUNNERS` in `lint/test_zero_case_runs.py` is a hand list. A hand runner not in it is not checked there. The file's own comment names `hooks/test_guard.py` and `lint/check_guardset_lists.py` as left out.
- The copy rewrites only code. It changes an import or export whose specifier starts `./` or `../`, a dynamic `import()` of one, `import.meta.url`, and an awaited `test(...)` statement. It does not change `require(...)`, a specifier without `./` or `../`, or a `test(` call that is not an awaited statement. A run with such a call still exits 1 when its own test fails, so the mods case would pass without a zero-test run.
- `lint/test_zero_case_runs.py` needs `tsc` and `node` on PATH for 11 of its 13 cases, or they skip. The `CI` variable makes them run anyway, so a missing `tsc` fails there. `npm ci --ignore-scripts --prefix actions/code-check/tools` puts `tsc` on PATH (CI does this).
- Not this question: `bin/verdict` fails a zero-test run it reads (PR 3705).

Basis: commit adfab4906a (incident); the all-suites audit of 2026-11-24 (brief).
Kind: process
Home: hooks/case_runner_test.py
