# One shared test picker for every repo

Kind: process

Refuter: refuter opus, 2026-12-24, holds with changes, all four in the text below (run a9283345c455fba16)

Step `test-map-design` (the shared test map). It replaces the draft plan of pull request 5250 (a map made from code) and takes in pull request 5256 (a data file as a read). Rulings, on the record branch: `own-repos-may-take-test-picker`, `own-draft-keeps-edited-tests`, `own-skills-ensure-tests-mapped`, `own-test-map-covers-all-tests`, `own-child-repos-copy-test-split`.

## What it is for

A picker takes one changed file and prints the tests that can catch a mistake in it. degen, home, ios-adblock and mailaudit each keep their own, and so do q_max, banchi, joyous and tile_windows. One shared picker gives fewer missed tests and one program to maintain. It saves no CI time in the children today: only the mutation report and `pick_check.py` read a child's pick. A draft run and a child's lane lint keep to the edited tests.

Measured, 2026-12-24: each picker ran on its repo's planted defects (`.github/known-defects.json`). In 3 of 19, all in ios-adblock, the pick left out the suite that catches the defect. Nothing went red. Since lane 3, `pick_check.py` finds no such miss in ios-adblock (measured by the lane's builder at 05cc0e8e43).

## The parts

- **One home.** `lint/shared_picker.py`, with `lint/shared_picker_js.mjs` for JavaScript and `lint/shared_picker_py.py` for Python. A child takes it through the `select` entry of its `REPLAY_PROFILES` row, so there is no new action and no installer change. A child keeps only that row and the `reads:` lines in its suites.
- **Readers.** Python: `ast` and `tokenize`, which follow imports, strings and paths joined from literals. JavaScript and TypeScript: the tokenizer of the map skill (`source-text.mjs`), which needs no install. Shell: the splitter in `hooks/guard_core.py`, with new code that follows `$root/` paths. Data files: a string or path that names the file. Swift: a folder-to-suites row in the profile, with no name matching. Reads that no reader sees: a `reads:` line, and an entry that matches no file is an error.
- **Unknown is said.** A suite that does not parse is always picked. Any other unknown prints `all: <reason>` alone and exits 0, never nothing. An exit code other than 0 reads as a failed picker, which under `--changed` runs only the changed suites. Every reader takes an `all:` line with no suite beside it as every test, and keeps a list that has one: `_select_suites` in `hooks/mutate_shared.py` and `path_tests` in `pick_check.py`.
- **The proof.** `pick_check.py` also asks whether the pick for each planted defect's file holds the suite that catches it. If not, it prints `pick-miss`, which the strict check grades as a gap. It reads a catcher named with dots (a unittest name) too. It runs only inside a `ci-hygiene` or strict run: no timer and no hook.
- **The test list.** The profile's `tests` list is derived, or each tracked test outside it is reported. A list typed by hand would hide a new test.

## The lanes, in order

1. The `all:` line in the mutation tool. **Landed:** main, PR 5823 (merge b1446cc540).
2. The catcher check in `pick_check.py`, with its half of the `all:` line. It starts from `lane/test-pick-fair`. **Landed:** claude-settings pull request 5855.
3. Two `reads:` lines in ios-adblock, so its three misses are gone. **Landed:** ios-adblock pull request 220 (merge 616dd880c3).
4. The shared picker, with ios-adblock as its first user. Then an ios-adblock pull request deletes its own picker and the CI step that tests it, and moves its cases to the shared table.
5. Home, then mailaudit, the same way. mailaudit's `test/tests-for-real.json` goes with its picker, and its rule for `app.test.mjs` stays as a profile key.
6. Degen, after its test split. Its gap report moves into the shared tool as a mode run by hand. Its own Python picker goes only if every pick is equal or wider. Its Swift picker stays, because it answers in test classes for a Mac run.
   - **In the shared Python reader, for every repo.** A loader call: a function that hands a parameter to `import_module` or `__import__` imports the literal a call gives it. A test helper counts by the names a suite uses only when it is plain; otherwise it counts whole (module docstring of `lint/shared_picker.py`).
   - **Measured, 2026-12-27.** Files that pick over half of a repo's suites (Swift suites aside), before and after: degen 50 and 46 of 320 (under `server/` 47 and 43; its own picker 7 on 2026-12-26), home 2 and 2, mailaudit 1 and 1, ios-adblock 0 and 0. No path of the four lost its last suite.
   - **Left before degen's own picker goes.** degen is still far wider. A measured, unbuilt setting that does not follow a product file's imports gives 12 wide files (10 under `server/`). Against degen's own picker over every tracked file, one pick is not equal or wider: `server/main.py` lacks one suite, which passes with a raise planted at the end of that file.
7. q_max, banchi, joyous and tile_windows get a plan of their own after mailaudit.

In each of lanes 4 to 6, no path loses a test that can catch a mistake in it. Read each path that names fewer tests after the switch than before it.

## Left out

- A stored map from recorded runs: tests ran 1.66 times as slow, and the map goes stale.
- A narrower merge queue by data file: at most 0.2 percent of queue job time.
- Narrowing any child's CI by this pick. Before that, the child needs a full run each day and stored red runs with no miss.
