# Plan: a derived test map for every test, in this repo and each child repo

Roadmap step `test-map-design`. Design only: nothing here is built, and nothing changes what a test run picks until the owner rules on it.

Refuter: refuter opus, 2026-12-21, revise (run a7e41792e00723a7b)

Owner, typed in chat. 2026-12-20 12:40 CST: "i think more valuable would just be that like derived mapping table that lets tests be determined / identified specific to the changes of the PR so less jobs overall need to run". 2026-12-21 19:41 CST: "i mean it's more like the ci hygiene skill itself when ran should force this kind of check ran on the repo that i run the skill on, make sense?" 2026-12-21 17:00 CST: "isn't the test map supposed to be derived and for all tests across this repo and ideally somehow part of the ci hygiene skill and thereby mechanized for my child repos ++ going fwd every test is automatically deerived into that test map?" and "i'd imagine that saves a lot of time and if not itm eans our tests arent well split out no?"

## Goal

A change runs the tests that can fail because of it, and no others. Every test is in the map without anyone adding it. A job with nothing picked does not start.

## Most of the map already exists

- Each of the seven child repos has a `tests-for` tool that names the tests of a changed file, and `REPLAY_PROFILES` in `hooks/mutate_guard.py` reads them through one `select` contract.
- This repo derives its pick on each run (`suites_for_paths`), so a new test is in it at once. The merge queue runs that narrowed pick already (owner, 01:18 CST Dec 14 2026; decision `push-skip-on-proven-tree`).
- What is missing is CI use in most child repos, splitting, and the fallbacks below.

## Why a pick saves little today

1. **Unsplit tests.** Here, `WHOLE_TREE_SUITES` run on every change that picks: 3624 listed seconds, against 5945 for every row of `.github/scripts/suite-seconds.json`. `merge/test_merge.py` and `hooks/test_guard.py` have no row, so the share is too low.
2. **Hub files.** In q_max, about 370 of 530 test files reach two shared files (its decision `lane-runs-the-tests-for-names`). Splitting tests does not fix that; splitting the shared files can.
3. **Run-everything fallbacks.** Here, a change to a file that is neither `.py` nor a docs record runs every suite (`ci-scope.sh`; debt `whole-tree-census-coarse`, with work on branch `picker-data-hop`).
4. **Jobs start anyway.** A pick skips steps inside a job. Dropping an empty job is a separate act.

## Measured already

q_max replayed 20 batch merges: the median pick ran 100 percent of the full run, and 92 percent with its shared-file rule off, so its tool is not used as CI selection for batches. A single lane's change is narrower and is unmeasured there.

A replay of 20 single-lane changes in each of the eight repos (2026-12-21, unchecked) asks how many changes would skip anything, where a change to a path the picker's rules do not cover runs every suite. Six repos ran on a checkout 3 to 97 commits behind, so their rows are approximate.

| Repo | Suites | Changes that skip anything | Median share picked, rules alone |
|---|---|---|---|
| claude-settings | 256 | 6 of 20 | 6% |
| q_max | 586 | 4 of 20 | 19% |
| banchi | 66 | 4 of 20 | 74% |
| mailaudit | 19 | 1 of 20 | 0% |
| degen, home, ios-adblock, joyous | 314, 44, 12, 36 | 0 of 20 | 0% |

- In total 15 of 160 changes would skip anything. The usual cause is a changed path no rule covers.
- "Rules alone" counts such a path as picking nothing, so it is the most a pick could save if every path were covered, not what it saves now.
- One shared file reaches 47 to 61 of 66 suites in banchi, and 70 to 78 percent of degen's.
- home's `select` is `tools/tests-for.mjs` (`HOME_SELECT` on main).
- Seconds per suite are not measured.

Step 1, partial (2026-12-23, `select` alone, a subagent's figures from main at `e79ef8e91de`). Its rules differ from the table above, so the two do not compare.

| Repo | Changes that skip a test | Test-file runs skipped over 20 changes |
|---|---|---|
| q_max | 18 of 20 | 8411 of 11700 |
| home | 2 of 20 | 86 of 880 |
| mailaudit | 2 of 20 | 35 of 380 |
| banchi | 3 of 20 | 50 of 1360 |
| joyous | 1 of 20 | 17 of 720 |
| degen, ios-adblock | 0 of 20 | 0 |

- Seconds skipped are unmeasured in every repo, and this repo's replay did not finish.
- No CI miss is confirmed. `select` alone would skip `lint/test_check_cost_pins.py` on a doc change (run 51256268452), but `checks.yml` runs it on `doc_any`. A proof of a narrowed pick counts what CI adds to `select`.
- A mod's `.mjs` test (run 51258163356) is outside this repo's profile, so the check cannot see it.
- Child repo red runs are not checked: the load brake stopped the replay.
- Swift is outside the check. The degen row of `REPLAY_PROFILES` names only its Python selector (read on main), so the check never reads degen's Swift pickers, `scripts/native_swift_select.py` and `native_ui_select.py`. ios-adblock has Swift tests and no Swift picker, and `rea` and `sillage` have no selector (both from another session's read, unchecked). The design has to cover Swift and TypeScript, not only Python.

So the first work is rules that cover more paths, then the shared files, before any CI wiring.

## Design

- **Picker:** call each repo's `select` command from one shared action, pinned by SHA like `actions/push-skip`. No new picker and no stored map. This gives up one identical reader for every language.
- **Skill:** each run of `ci-hygiene` on a repo runs the test-pick check on that repo. The run is not complete without its result. One command does the check, so no session works it out by hand. It reports:
  1. how many of the last 20 single changes would skip any tests;
  2. the changed paths that no picker rule covers;
  3. the shared files that reach most tests;
  4. the tests that run on every change, and why;
  5. a picker that does not run, such as a `select` path that no longer exists.
  The skill then fixes each finding or records it, and wires the pick into CI only where the replay shows it pays. It runs when someone runs the skill, so it adds no timer and no cost per tool call.
- **New tests:** extend `WholeTreeCensus` (`lint/test_ci_scope.py`) so each run-on-every-change suite carries a reason and its seconds, and a new one goes red.
- **Misses:** a static reader does not know what it missed (`CENSUS_BLIND_SUITES`; debt `selector-misses-script-tests`). The daily full run is the backstop. It shows a miss later and does not stop one: `stable` moves on each green push run.

## Order

1. Replay recent per-lane changes through each repo's existing `select`: seconds skipped and, where a later run went red, whether the pick would have run that test.
2. Here: split the largest run-always suites, then narrow the run-everything fallback and drop empty jobs.
3. Turn the replay into the one command, add the `ci-hygiene` step and the shared action, and run the skill on each child repo.

## Choices for the owner

1. After step 1: may a draft run here add the tests a product change reaches? This changes the Dec 13 ruling that a draft runs edited tests only. Gain: an earlier red. Lose: draft runs run more tests.
2. Per child repo, after step 1: may its merge queue run the narrowed pick? Gain: fewer runner-seconds. Lose: a miss reaches main before the daily run shows it.
