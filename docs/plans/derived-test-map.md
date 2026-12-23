# Plan: a derived test map for every test, in this repo and each child repo

Roadmap step `test-map-design`. Design only: nothing here is built, and nothing changes what a test run picks until the owner rules on it.

Refuter: refuter opus, 2026-12-23, revise (run ad2c3b247246fa1a5)

Owner, typed in chat. 2026-12-20 12:40 CST: "i think more valuable would just be that like derived mapping table that lets tests be determined / identified specific to the changes of the PR so less jobs overall need to run". 2026-12-21 19:41 CST: "i mean it's more like the ci hygiene skill itself when ran should force this kind of check ran on the repo that i run the skill on, make sense?" 2026-12-21 17:00 CST: "isn't the test map supposed to be derived and for all tests across this repo and ideally somehow part of the ci hygiene skill and thereby mechanized for my child repos ++ going fwd every test is automatically deerived into that test map?" and "i'd imagine that saves a lot of time and if not itm eans our tests arent well split out no?" 2026-12-23 01:11 CST, on closing #5256: "I thought it would be moreso part of your consenus / larger/greater build of test map design and scanners of reading all lagnauges etc?"

## Goal

A change runs the tests that can fail because of it, and no others. Every test is in the map without anyone adding it. A job with nothing picked does not start.

## Most of the map already exists

- Each of the seven child repos has a `tests-for` tool that names the tests of a changed file, and `REPLAY_PROFILES` in `hooks/mutate_guard.py` reads them through one `select` contract.
- This repo derives its pick on each run (`suites_for_paths`), so a new test is in it at once. The merge queue runs that narrowed pick already (owner, 01:18 CST Dec 14 2026; decision `push-skip-on-proven-tree`).
- What is missing is CI use in most child repos, splitting, and the fallbacks below.

## Why a pick saves little today

1. **Tests that run on every change.** Here, `WHOLE_TREE_SUITES` names 68 test files that run on every push and queue run.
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

Step 1, partial (2026-12-23, `select` alone, an agent's figures from main at `e79ef8e91de`). Its rules differ from the table above, so the two do not compare.

| Repo | Changes that skip a test | Test-file runs skipped over 20 changes |
|---|---|---|
| q_max | 18 of 20 | 8411 of 11700 |
| home | 2 of 20 | 86 of 880 |
| mailaudit | 2 of 20 | 35 of 380 |
| banchi | 3 of 20 | 50 of 1360 |
| joyous | 1 of 20 | 17 of 720 |
| degen, ios-adblock | 0 of 20 | 0 |

- Seconds skipped are unmeasured in every child repo.
- No CI miss is confirmed. `select` alone would skip `lint/test_check_cost_pins.py` on a doc change (run 51256268452), but `checks.yml` runs it on `doc_any`. A proof of a narrowed pick counts what CI adds to `select`.
- A mod's `.mjs` test (run 51258163356) is outside this repo's profile, so the check cannot see it.
- This repo, newest 5 changes only, `WHOLE_TREE_SUITES` counted as always run: 3 of 5 skip a test, and 4153 of 25850 listed seconds are skipped (16%). About 516 skipped suite runs have no listed seconds.
- banchi red runs 51030241278 and 51011071691 failed in `tests/stability.spec.ts`. `select` does not cover browser specs, so `select` alone picks neither. banchi's CI picks both through `browser-scope.py`. So the check scores a pick that CI does not use there.
- mailaudit red run 50921126894 failed a build check, not a test. The red-run logs of home, joyous, ios-adblock and q_max have expired, and degen has no recent red pull request run, so misses there are unmeasured.
- Swift is outside the check. The degen row of `REPLAY_PROFILES` names only its Python selector (read on main), so the check never reads degen's Swift pickers, `scripts/native_swift_select.py` and `native_ui_select.py`. ios-adblock has Swift tests and no Swift picker (another session's read, unchecked). `rea` has `scripts/ci/test-selection.mjs`, and no profile names it.

## Where a pick saves CI time now

- Here, and in banchi and mailaudit, whose `checks.yml` starts by itself (read 2026-12-23).
- In q_max, home, joyous, ios-adblock and degen it starts by hand only. A pick saves nothing in CI there until the repo is brought to compliance and its CI is on again (decision `private-repos-no-ci`). Those repos also have no daily full run to catch a miss. A pick still shortens a lane's own local test run.

So the build covers every language, and the languages of the repos with live CI come first.

## What CI spends here, measured

24 green merge queue runs, 23:47 CST Dec 22 to 03:08 CST Dec 23, 2026, from GitHub's own job and step times: 561740 job-seconds.

| Change | Runs | Job-seconds each | Wait to green |
|---|---|---|---|
| Code, or code with other files | 11 | 38403 to 44144 | 28 to 33 min |
| In between | 3 | 14380 to 16956 | 29 min |
| Records only: decisions, debts, notes, plans | 10 | 5429 to 6334 | 17 to 30 min |

- **The heavy runs do not pick.** They cost about the same whatever changed. PR #5420 changed one mod and a mockup and cost 40534. PR #5424 changed `lint/report_guard.py` and one test and cost 38403. Hand-written flags in `ci-scope.sh` start most of that. The guard's fixture and mutation jobs are 39 percent of a heavy run.
- **Records-only runs test the checkers, not the records.** 65 test steps take about 5040 of the 5980 job-seconds. The 25 checks that read the records take about 120. With no test step at all, the wait would be about 5 minutes and not 19 (computed from the step times).
- **A strict reader is no use.** A static reader that counts everything a test can reach picks 5144 of 5500 test-file runs over 20 changes. Today's picker picks 2516. Almost every test reaches almost every file through a few shared modules.
- `suite-seconds.json` lists only the slower files, so a share of it is not a share of CI.

## Child repos copy this repo's split

Owner, 2026-12-23 01:56 CST: "child repos should just copy what claude-settings has divied up tests as between draft/ready/merge queue run". So a child repo gets no split of its own. The split here (decisions `draft-until-reviewed` and `push-skip-on-proven-tree`):

- Draft: the lint jobs with the tests picked for them, the tests the change edits, the Mac tests it reaches, and each suite of `REACHED_SUITES` that it feeds.
- Ready: the install checks for a code change, and nothing the draft run already passed.
- Merge queue: the picked tests, plus the ones that always run.
- Once a day: every test.

The ready part rests on a merge queue. Of the eight child repos, only banchi has one (GitHub rules, read 2026-12-23). mailaudit is public and has none. The other six are private and have none. In a repo with no queue, the ready run does the queue's job. When a ruling changes the split here, the child repos take the change through the same shared action.

## Design

One shared reader, with a part for each language, works out the map on each run and stores nothing. PR #5256 (data files pick their tests) is part of this build, not a separate change.

Routes not taken:

- Each repo's own selector behind one contract: there are eight today with no shared code, and an empty answer can mean "unknown".
- An outside tool: tree-sitter gives syntax only, and Pants and Bazel need build files.

**Open: record the reads while the tests run.** One recorder on Linux sees each file a test opens, in every language at once. This repo already uses one such record for the guard tests (`TRACED_READS`, decision `guard-reads-turn-guard-on`), taken by hand. A test with no record yet always runs, so a new test is safe. The cost is a stored map, up to a day old. A CI run on a throwaway branch (`probe-trace-test-reads`) records every Linux test step now. Replaying the 24 changes above on that record decides between it and the static parts below.

**Where it lives.** The parts go behind `reading_suites` in `hooks/mutate_guard.py`, which every picker here already calls. It returns only `test_*.py` files, and the mod tests start on a flag, so it grows to name tests of every language. No second core. Four callers ask different questions, and each keeps its own answer: `--tests-for`, `--lint-suites` for the push and queue runs, `--lint-suites` for a draft run and for the local lint proof (`bin/ci-job`), and the draft picker `.github/scripts/touched-tests.py`. The new reads are off unless a caller turns them on. The draft run, the local proof and the draft picker keep them off until choice 1, and a test holds their picks unchanged. The shell, JS, PowerShell and mod rules in `touched-tests.py` move into the parts then.

**The answer.** For a change: the test files, or `all` with the reason. Test classes come only where a repo has them today (degen's Swift picker). Here `reached_test_classes` reads the changed lines of a test file, not product code, so classes from product code are a later step. "Nothing found" is never an empty answer. It means `all`.

**What the reader adds.** Today's selector and its reach stay as they are. Each language part only adds links from a file to its tests. A new pick never drops a test that today's pick runs, except where today runs everything and a rule now covers the path. A test holds that.

**How sure it is.** This is not a proof. A path built at run time can hide a link, today and after this build. What catches a miss: the replay of real red runs, planted misses for each language, the always-run list, and the daily full run.

**Swift** matches the types and functions a file declares, because files in one Swift module do not import each other. degen's `native_swift_select.py` already picks this way, so the shared part starts from it, and it follows names through product files too. In degen, app code that no test names runs no Swift test, by the owner's Dec 12 ruling (its decision `native-milestone-suite`), and that stays.

| Kind of file | How it maps |
|---|---|
| Python | `ast`: imports, loader calls, paths, subprocess arguments |
| JS, TS | the TypeScript parser where the repo has it, else the tokenizer in the plain-English map's `import-reader.mjs`; a computed import reports itself, where today it vanishes |
| Swift | declared names and path literals, code inside `\(...)` included; XCTest and Swift Testing |
| Shell | sourced files, run paths and `$root/...` paths |
| Data and docs | whichever test or product file reads it, in any language |
| CSS, HTML | `@import`, `url()`, `src` and `href` |
| Lockfiles, build files, CI config, PowerShell | runs `all` |
| Mockups and screenshots | a folder declared unread; the check goes red if code reads it |

**New tests.** The tool finds test files by name and content in `git ls-files`, so nobody adds one to a list. A check goes red on a file that holds tests and matches no rule.

**The table.** One command prints the whole map when someone asks.

**The skill.** Each `ci-hygiene` run already runs `pick_check.py`. It gains the new reader, so a child repo gets a report with no setup. The skill text is with the skill-compliance session.

**Misses.** A red in any full run is replayed: would the pick, plus what CI adds, have run that test? Each real miss becomes a test case. The daily full run stays the backstop: it shows a miss later and does not stop one.

**Cost.** One `python3` and at most one `node` start per CI run. No file written, no timer, nothing on a tool call. A test holds that.

## What happens to #5256

- Keep: the step from a data file to the module that reads it, its "no rule" signal, and its test cases.
- Drop: proof by file name alone, the text search over other languages, and its `ci-scope.sh` block, which conflicts with main.
- It closes when step 4 lands.

## Order

The measure is real queue time: job-seconds and the wait to green, on the 24 changes above.

1. **Records-only changes**, in push and queue runs only: start only the test steps that read, list or may read the four record folders. The recorded run is the proof. The checks that read records always run. A draft run does not change.
   - It rests on the ruling that a queue run runs what the change touches plus the mandatory gates (owner, 01:18 CST Dec 14, 2026; decision `push-skip-on-proven-tree`). It closes the records part of debt `whole-tree-census-coarse`.
   - The records-only short run of a pull request (decision `lanes-run-no-full-ci-job`) skips whole jobs. It stays as it is.
2. **Choose the map** by replaying the 24 changes on the recorded reads, against today's picker.
3. **The safety net, before any other pick narrows.** `pick_check.py` replays real red runs and keeps each one as a test case, because GitHub deletes old logs. One planted miss per language goes red. A changed path that no test covers runs everything, but for a Markdown record under `docs/`. The selector exits non-zero for that, because `ci-scope.sh` loses a printed `all`.
4. **The changes that run everything without need**, such as a mod or a data file. This takes the data part from #5256. The flags in `ci-scope.sh` come from the map, not from a hand-written list.
5. **Start no job with nothing picked** (`actions/all-jobs-passed` has to accept that skip).
6. **Child repos**, one pull request each on the owner's yes, through one shared action pinned by SHA that carries the split above. A repo moves only with live CI, a daily full run, real red runs replayed with no miss, and a real saving. banchi and mailaudit come first. The other repos wait for their CI to come back on, which is their own compliance work and not part of this build. Until a repo moves, its own selector stays.

## Choices for the owner

None blocks steps 1 to 5.

1. After step 4: may a draft run use the new map? The answer here holds for the child repos too. This changes the Dec 13 and Dec 14 rulings on what a draft runs. Gain: an earlier red. Lose: draft runs run more tests.
2. Per child repo, once step 6 allows it: may its files and CI take the shared pick? Gain: fewer runner-seconds. Lose: a miss reaches main before the daily run shows it.
