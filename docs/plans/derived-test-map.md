# Plan: a derived test map for every test, in this repo and each child repo

Roadmap step `test-map-design`. Steps 1 and 2 of the Order are being built: step 1 under the ruling it names, and the faster runs of step 2, which drop no test. Nothing changes what a draft run picks, or a child repo, until the owner rules on it (Choices).

Refuter: refuter opus, 2026-12-23, revise (run ad2c3b247246fa1a5)

Step 1 has its own refuters: four, 2026-12-23, holds with changes, all taken (run wf_c9fc2b4b-1e3). Step 2's skip has four, 2026-12-23, holds with changes; it is parked since, because it shortens no wait. Step 3 has one, 2026-12-23, revise: no pull request of its own, taken. Steps 5 and 6 have one, 2026-12-23, revise: its simpler route is taken (step 6 below).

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

- What sets the wait there (2026-12-23): in banchi the browser shards (merge queue 632 s), in mailaudit one iPhone Duo UI test job (about 5380 s, of which one test class takes 3050 to 3730 s). A cut of that job shortens the wait, and a pick by file does not. mailaudit's coordinator has the cut.

So the build covers every language, and the languages of the repos with live CI come first.

## What CI spends here, measured

24 green merge queue runs, 23:47 CST Dec 22 to 03:08 CST Dec 23, 2026, from GitHub's own job and step times: 561740 job-seconds.

| Change | Runs | Job-seconds each | Wait to green |
|---|---|---|---|
| Code, or code with other files | 11 | 38403 to 44144 | 28 to 33 min |
| In between | 3 | 14380 to 16956 | 29 min |
| Records only: decisions, debts, notes, plans | 10 | 5429 to 6334 | 17 to 30 min |

- **Job time costs nothing here.** The repo is public, so its minutes are free, and no job waits for a machine: 1176 jobs of these runs started 7 s after they were created (the middle one; 99 percent within 11 s). Only the wait to green counts, and the slowest job sets it. In a private repo job time is billed.
- **The heavy runs do not pick.** They cost about the same whatever changed. PR #5420 changed one mod and a mockup and cost 40534. PR #5424 changed `lint/report_guard.py` and one test and cost 38403. Hand-written flags in `ci-scope.sh` start most of that. The guard's fixture and mutation jobs are about 40 percent of a heavy run.
- **Records-only runs test the checkers, not the records.** 65 test steps take about 5040 of the 5980 job-seconds. The 25 checks that read the records take about 120.
- **A strict reader is no use.** A static reader that counts everything a test can reach picks 5144 of 5500 test-file runs over 20 changes. Today's picker picks 2516. Almost every test reaches almost every file through a few shared modules.
- `suite-seconds.json` lists only the slower files, so a share of it is not a share of CI.

**What a map of real reads would save.** A throwaway CI run recorded every file that each Linux test step used, looked for or listed (23 jobs, 333 steps, 2026-12-23). The last 400 merges, replayed on that record:

| Change | Merges | Test time a map by file still runs |
|---|---|---|
| Code, or code with other files | 223 | 80 percent on average, 87 percent for the middle merge |
| Records only | 117 | 30 percent |

So the owner's guess holds for code: the saving is small because the tests are not split well. Six shared files feed nearly every test: `merge/merge.py`, `checks.yml`, `hooks/guard.py`, `hooks/mutate_guard.py`, `lint/report_guard.py` and `hooks/shared_names.py`. What pays instead is one cut per kind of change, in the order below. The record has one blind spot: it does not see a test that lists file names through git.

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

**Not taken: a stored map of recorded reads.** The recorder works in every language at once, but it makes a test 1.66 times as slow, its map is up to a day old, and on code changes it saves a fifth of the test time at most (the table above). The record stays a measuring tool: it shows which tests a rule may leave out, and a rule is then proven by running those tests on a scrubbed tree.

**Where it lives.** The parts go behind `reading_suites` in `hooks/mutate_guard.py`, which every picker here already calls. It returns only `test_*.py` files, and the mod tests start on a flag, so it grows to name tests of every language. No second core. Four callers ask different questions, and each keeps its own answer: `--tests-for`, `--lint-suites` for the push and queue runs, `--lint-suites` for a draft run and for the local lint proof (`bin/ci-job`), and the draft picker `.github/scripts/touched-tests.py`. The new reads are off unless a caller turns them on. The draft run, the local proof and the draft picker keep them off until choice 1, and a test holds their picks unchanged. The shell, JS, PowerShell and mod rules in `touched-tests.py` move into the parts then.

**The answer.** For a change: the test files, or `all` with the reason. Test classes come only where a repo has them today (degen's Swift picker). Here `reached_test_classes` reads the changed lines of a test file, not product code, so classes from product code are a later step. "Nothing found" is never an empty answer. It means `all`.

**What the reader adds.** Today's selector and its reach stay as they are. Each language part only adds links from a file to its tests. A pick leaves out a test that today's run starts in two cases only: today runs everything and a rule now covers the path, or the test always runs and a daily check proves that this kind of change cannot turn it red (steps 1 and 2 below). A test holds that.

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
- Drop, once the readers replace them: proof by file name alone, and the text search over other languages. That search is today the only proof that no shell, JS or YAML file reads the data file. Drop now: and its `ci-scope.sh` block, which conflicts with main.
- It closes when the data part lands with the last reader it needs.

## Order

The measure is the wait to green, on the 24 runs above. Job-seconds count where they are billed, or where jobs wait for a machine. The largest safe cut of the wait comes first.

1. **Records-only changes**, in push and queue runs only. Three pull requests:
   - PR #5513, merged: the queue leaves out the 24 always-run test files that no record can turn red. A daily check runs each of them on two copies of the repo, one without the records and one with junk in place of every record, and fails on one that goes red.
   - PR #5509, merged: the Stop-hook guard suite no longer reads this repo's records. It is hardly faster (686 s, 728 s before), because its time is about 3,500 child starts. Its step stays as it is, because a narrower flag would change what a draft runs.
   - PR #5529, merged: the same as the first for five more, whose steps also run on a doc flag: Stale prose, STE lint action, Python floor, Glossary and Session start.
   - Replayed on the 10 records-only runs: 5967 job-seconds go to 3622 with the first and to 2814 with the last. The wait goes from 18.6 minutes to 15.8 and then 14.1.
   - The first real run with PR #5513 (run 51382583292, 2026-12-23) left out all 24. It took 3445 job-seconds and 14.6 minutes. The ten runs before took 5429 to 6334 job-seconds and 17 to 30 minutes. The Stop-hook guard suite ended it last (709 s).
   - It rests on the ruling that a queue run runs what the change touches plus the mandatory gates (owner, 01:18 CST Dec 14, 2026; decision `push-skip-on-proven-tree`). It closes the records part of debt `whole-tree-census-coarse`. The records-only short run of a pull request (decision `lanes-run-no-full-ci-job`) skips whole jobs and stays as it is.
2. **The guard's own tests**, about 40 percent of a code run.
   - They get faster before anything is skipped, in one pull request that drops no test. A shard of the fixture suite runs one process per CPU. A run of one named case, which each mutant starts, does only that case: it leaves out a check that no mutant needs, and three suites that ran whole now pick the case.
   - One trial in CI (runs 51364123956 and 51367043550), against the 11 code runs. In job-seconds, the four Linux shards took 2247, the two Windows shards 2104 and the eight mutation shards 4359, with all 1067 mutants killed. The means before were 5251, 2533 and 7567. Runners differ in speed, so the saving is a range: 6640 job-seconds against the means (16 percent of a code run), and about 3160 against the fastest run of each shard (8 percent), where Windows shows no gain. The first merge runs on the new code settle it.
   - That alone does not shorten the wait to green, because other jobs run longer. A model on the job times of 12 code runs gives a middle wait of 44.7 minutes with the Windows merge job at 2432 s, 26.7 with that job cut in three, and 19.0 with the Windows and Linux hook jobs cut too. Those cuts are built on branch `windows-hook-jobs`: all their jobs were green on real machines, at 437 to 926 s (runs 51410076141 and 51431716837).
   - Steps that run side by side inside a job (`background: true`, one wait at the end) pay in a job of many short suites: the lint job took 283 and 419 s, and 608 and 695 s in a row (run 51418882151). They do not pay in a job with one long suite, and the Windows merge job had a red that way (run 51421267354). So the lint jobs take them, after PR #5541 lands, and the hook and merge jobs are cut up instead.
   - **Parked: a queue run that skips the mutants.** It saves job time only: no mutation shard ended one of the 11 code runs last. In the smallest form that meets the refuters' conditions, a run judges all mutants or none. It judges none when the change touches no mutant row, guard module, section or suite, nothing that a suite loads, and neither `checks.yml` nor `ci-scope.sh`. That holds for 67 of the 223 code merges and saves at most 1300 job-seconds a code run (3 percent). Reopen it when jobs start to wait for a machine, or when a mutation shard ends a run last. An unread base then runs all, and the daily run judges all.
   - Its fixture shards cannot be skipped by file. They use 520 files, and 210 of the 223 code merges touch one. What can be picked is a case file: 98 of the 174 name no file outside the guard's own modules.
3. **The changes that run everything without need**: 52 of the last 400 merges hold a file that the scope table does not name, 11 of them for that alone. Examples: a mockup, the roadmap builder, a small script. It saves little: at most 3.3 percent of the queue's job-seconds over those 400 merges if every such file were proven, 1.0 for mockups alone and 0.2 for data files alone (an agent's replay on the step times of the 24 runs, 2026-12-23). Its own queue run costs about 41000 job-seconds, more than data files save in 400 merges. So it is no pull request of its own. The data part of #5256 waits until each language that can read a data file has a reader: until then such a file runs every suite in the queue, and the link changes nothing. A mockup's line goes into the next change of `ci-scope.sh`. The flags then come from the map, not from a hand-written list.
4. **Split the shared files** that feed nearly every test, so that a pick can be small. `merge/merge.py` is being split already (PR #5473, another lane). `hooks/mutate_guard.py` holds both the picker and the mutation test, so an edit to one starts all of the other.
5. **The safety net, before a code change picks fewer tests by the new map.** One pull request:
   - The queue's pick moves out of `lint_suites_main` (`hooks/mutate_guard.py`) into one function that takes the changed paths, each path's status and a root. The queue and the replay both call it. A second copy would differ: the queue also adds the readers of an added file and each changed suite itself.
   - `pick_check.py` replays real red runs, stored one file each under the skill, because GitHub deletes old logs. A case holds the run, whether it ran everything, the changed paths with their status, and the failed tests. No path of a private repo is stored here.
   - Its lines: `pick-miss` when the pick leaves a failed test out, and `stale-case`, which reads as unknown, when a stored path or test is gone. The replay judges the picker, not the whole queue run, so a miss counts on a run that ran everything too: such a run hides a dropped test until its path is narrowed.
   - A case in CI replays the stored runs on the real tree. Today CI runs only the fixtures of `pick_check.py`, so a change of the picker could lose a stored case and stay green.
   - First case: run 51420808795, where `settings.json` changed and `hooks/test_auto_mode_allow.py` failed. Today's pick holds that test.
   - It saves no time, and its own queue run is a full one.
6. **The first reader: Python tools with no file extension**, such as `bin/wait-until`. The chain follows `.py` files only, so a narrowed queue run misses links today: `lint/test_wait_until.py` runs `bin/wait-until`, which imports `hooks/wait_common.py`, and a change to that module does not pick the test. Two agents counted 14 such links on main, at most 12 of them real. No red that reached main is known from one.
   - It needs no new parser, and it only adds tests: a merge that narrows still narrows.
   - It adds only the modules that a tool imports directly. That touches about 4 of the 81 narrowed merges in the last 400. The whole chain would add a suite in about 65 of them, because most tools reach about 115 modules. A break deeper in a tool's imports waits for the daily run.
   - The link is on for push and queue runs only. The draft run, the draft picker and `bin/ci-job` keep today's pick, and a case holds each.
   - A changed path that no test covers runs everything, except the guard's own sections, mutants and fixtures. With those left out, none of the 81 narrowed merges would have become a full run.
   - Tests that only the queue picks show their first red there, and that drops the pull request (debt `reached-suite-red-in-queue`).
   - The planted miss for Python is this link. Each later reader brings its own.
   - Why not another language first, by the last 400 merges: shell is the only thing that forces every suite in 15, JS and TS in 2, Swift in none here. banchi's browser shards have their own picker, and mailaudit's Swift job on `checks.yml` takes about two minutes. Shell comes next.
7. **Start no job with nothing picked** (`actions/all-jobs-passed` has to accept that skip).
8. **Child repos**, one pull request each on the owner's yes. The shared action that carries the split, and its first use in banchi, are built by the session "Skill compliance enforcement across child repos". This plan supplies the pick inside that action. A repo takes the pick only with live CI, a daily full run, real red runs replayed with no miss, and a real saving. The other repos wait for their CI to come back on, which is their own compliance work. Until a repo moves, its own selector stays.

## Choices for the owner

None blocks steps 1 to 7.

1. After step 6: may a draft run use the new map? The answer here holds for the child repos too. This changes the Dec 13 and Dec 14 rulings on what a draft runs. Gain: an earlier red. Lose: draft runs run more tests.
2. Per child repo, once step 8 allows it: may its files and CI take the shared pick? Gain: fewer billed minutes in a private repo. Lose: a miss reaches main before the daily run shows it.
