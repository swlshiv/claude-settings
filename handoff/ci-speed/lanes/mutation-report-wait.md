# Lane mutation-report-wait: what each finished stage returned

In order: plan, refuter, red tests, build, review, fix tests, fix, fix check, as far as the lane came.

## Stage 1

### plan
Read at origin/main 099a57f8c4. No lane branch on origin yet. S = hooks/mutate_shared.py, R = hooks/test_mutate_replay.py. Nothing was run except banchi's selector.

## Premises
- HOLDS (code): every selected suite gets a clean run before any mutant (S:1681-1688). A mutant's suites run in series (S:1720).
- HOLDS, and worse than the brief says: the worker count is `min(jobs, max(len(suites), len(mutants)))` (S:1618), taken before `select` widens `suites` (S:1669). With 2 mutants and at most 2 changed suites, the clean runs also use only 2 workers. This is the cheapest part to fix.
- FAILS: "the same function serves --known-defects". That mode uses `run_known_defects` / `_known_defect` (S:1903-1976). It shares only `run_suite_file` and `run_in_group`. Its code stays untouched.
- HOLDS: a way to stop a group exists (`_kill_group`, S:987), but only `request_stop` uses it, for all groups at once. One mutant needs its own stop.
- FAILS for children: "seconds from a file the repo keeps". Only claude-settings was found to have one (.github/scripts/suite-seconds.json, long files only).
- HOLDS (decision hang-stop): no time cap.
- UNKNOWN: the share of banchi's 26 min that is clean runs; the cores of its runner; the author's grant to re-point tests (see Tests).
- Found: banchi's selector lists 48 suites for server/match.py, one being t7_store_and_seams.py, which names all 47 T7 group modules. A survivor therefore pays for T7 about twice.

## Acts (S unless named)
1. **`run_in_group`, `run_suite_file`: new last argument `stop=None`.** New class `RunStop` (flag plus live Popens) and `stop_runs(stop)`, which sets the flag and calls `_kill_group` on each, under `_LIVE_LOCK`. A set flag before Popen raises `RunStopped(Exception)`, not a RuntimeError, so it never reads as `request_stop`. Keep the line `_LIVE_LOCK = threading.RLock()` byte for byte: known defect df25a68d-rlock anchors on it.

2. **`suite_order(path, suites, changed, read)`, new.** Sort key:
   - 0 for the file's own suite (same name words after dropping `test`, `tests`, `unit`, `spec`, `selftest`, `tN`); 2 for a suite whose text names at least half of the other listed suites; else 1;
   - then larger share of name words in common; then changed suites; then name.
   For server/match.py: match_audit, match_claim first, t7_store_and_seams last. No new file, no process. "Fewest product files reached" is rejected: it needs one selector run per product file (10.6 s CPU each here).

3. **`_replay_in`.**
   - Make one checkout, run the selects in it, compute `allowed` from the listed suites, then set `count = max(1, min(jobs, number of (mutant, suite) pairs))` and make the other checkouts. Same "checkout failed" answer.
   - Delete the clean-run pool. Add `clean_run(dest, suite)`: one lock and one stored kind per suite, run in the caller's checkout after the clean text is back.
   - Replace `score` and `pool.map` with `count` workers that loop on `take()` under one lock. `take()` opens a new mutant while fewer than `count` are open. Otherwise it gives the next suite of the open mutant with the fewest started runs. So many mutants run as today, and spare cores help the last ones. After the deadline no new mutant opens (CUT), and an open one goes on, as today.
   - Judging a run: stopped -> ignore. Pass -> stands, no clean run. Any other kind -> `clean_run`; if that is not green, the suite goes to `unusable`, its result is dropped and its other pairs are skipped. A confirmed `assert` kills the mutant and calls `stop_runs`.
   - After a stopped or timed-out run, refill the tracked files: split the `checkout-index` part of `_make_checkout` into `_fill_checkout` with `-f`, plus the clean overrides.
   - Tally at the end over usable suites only. No usable result -> not_run. A deadline kill before a confirmed kill -> CUT.
   - A worker that raises makes `take()` return None for the others, and the error propagates.

4. **Lines.** New option `suite_progress=None` on `replay_pr`, passed only by `changed_main` (hooks/mutate_guard.py:4744). `--replay` output stays the same, and the two ProgressTests that count one line per mutant (R:2315, R:2329) stay unedited.

5. **Text.** The `replay_pr` docstring, the REPLAY MODE cost comment, one sentence in actions/mutation-report/action.yml, the Cost section of mutation-ci-report-and-replay. Also the replay cost paragraph of mutation-report-scores-suites: it says "one control run per suite" and "the quickest suites run first", which become false. That file is outside the brief's list.

## What the clean run gave, and what holds now
- False kill (suite red on clean source by another case and red on the mutant): the clean run is red, so it is unusable and never a kill. Same as today.
- `unusable`: now names only suites that went red on a mutant and on clean source. It can be shorter, and can vary with timing when a kill stops the rest.
- "no suite is green on the clean source": kept word for word, when not `select_all`, `suites` is not empty and every suite is in `unusable`; made stays 0.
- Quickest first: replaced by act 2.
- One changed answer: a suite red on clean source but green on every mutant now counts as a pass. The mutant reads survived where it could read not_run.

## Answer texts
- Suite line: `  suite run <letters>: <green|red|crashed|build error|timeout|stopped>  <suite>  on <path>:<line>, <N>s, <K> of <M> runs left`
- Clean line: `  clean run <letters>: <green|red|crashed|build error|timeout>  <suite>, <N>s`
  `<letters>` is the `_PROGRESS_NAMES` counter in letters, because the hang stop ignores digits (S:1737). `red` is kind `assert`.
- Unchanged: `not green on the clean source (<kind>)`, `the suites that reach it are unusable`, `no suite is green on the clean source`, `no mutant ran (N not run)`, the mutant line, `catch share:`, `untested:`.
- action.yml: "A suite runs on the clean source only after it went red on a mutant, and a mutant's first confirmed kill stops its other suites."
- Decision Cost: "A replay costs one run per (mutant, suite) pair until the mutant's first confirmed kill, and one clean run for each suite that went red. The pairs share all cores. The suite named after the file runs first; a suite that names most of the others runs last. No new file, no timer." Add the fixture table.

## Tests (P2, P3, P5, P9, P12 of test-practices)
Red on 099a57f8c4, in R:
- Re-point EarlyStopTests:2037: second suite's runs 1 -> 0.
- Re-point the SelectTests counts (R:2088-2205): drop each `1 +`, and `{"a": 1, "b": 1}` -> 0, 0.
- New: one mutant, `select_all`, jobs=2, two suites that each wait for the other's marker file. Assert both met.
- New: suite a kills only once b has started. Assert b started, never finished, and its pid is gone.
- New: jobs=1, the file's own suite sorts late by name but runs first; the other suite has 0 runs. Same for a suite that names all others: last.
- New, in hooks/test_mutate_ci.py: `--changed` prints a suite line per run, no two alike under `VARIES`. Control: `--replay` prints none.
- New: 8 suites, one mutant, the first kills, jobs=1 -> 2 starts (9 today). No assert on seconds.
Pins, red by `bin/red-run` on a mutant of the new code: a suite red on clean source for another reason gives killed 0, is named unusable, and has one clean run (mutant: accept red with no clean run); a crash on clean source is not counted crashed.
Must be re-fixtured: R:2619 (gamma has no checks). A strong alpha now kills before gamma is asked. Give that fixture an alpha that misses one mutant; keep both asserts.
Controls that stay green unedited: R:2046, 1267, 1286, 1983, 2230; the budget, log and KnownDefects cases.
The re-points expect exactly what act 1 removes, but the brief names no ruling for them. The author should confirm this before the test commit.

Proof: both suites through `verdict`; `bin/red-run` for the pins; the 8 x 2 s fixture at 4 jobs, before and after. My estimate: before 9 starts and 18 s; after about 4 s and up to 8 starts, since idle cores start suites ahead of the kill.

## Judged: job outside all-jobs-passed
No. The replay is a step of the same job, so it would stop being required. The run would still end only when the job ends, so a whole-run wait gains nothing. It would need a second job and an action input. Return to it only if banchi stays slow.

## Child repos
Banchi uses the action (`limit` 2, or 10 on a batch, per part). My search of the other child checkouts failed on a shell pattern, so their use is unknown.

## Risks
- With 2 cores the gain is smaller: read the count from the next banchi run.
- More suites at once in banchi, up to the core count: a suite with a fixed port or path could go red. The clean run may then be red too, and hide a real killer.
- A killed suite can leave untracked files in its checkout or temp folder.
- Many mutants with a slow own suite can take longer than quickest-first.
- A survivor in banchi still pays for T7 about twice. Follow-up in banchi: drop the aggregator when all its groups are listed.
- An `assert` waits for its clean run, so a kill costs that suite twice.

## Stage 2

### verdict
HOLDS WITH CHANGES

### changes
1. Make the late clean run and the new order apply only under `select_all` (the `--changed` mode). For `--replay`, keep the clean-run pool before the mutants, the `unusable` list from it, and the quickest-first order. One memoised `clean_run` can serve both modes: `--replay` fills it up front. The brief says the `--replay` answers must not change, and the plan changes them.
2. With change 1, leave these unedited: EarlyStopTests (R:2037), the `select_run` counts, and the gamma case (R:2619). common.md forbids a re-point that the brief does not name. Only the four `replay_select_all` cases (R:2175, 2183, 2189, 2196) then expect the old clean run. `assert_every_suite_ran` is shared by both modes, so it needs the clean-run count as an argument. The author still needs a yes for those four. Write the new cases with `select_all=True`.
3. With change 1, drop the edit to decision mutation-report-scores-suites. Its replay cost paragraph stays true, and the file is outside the brief's list.
4. After a stopped run, throw the checkout away and make a new one with `_drop_checkout` and `_make_checkout`. Do not refill with `checkout-index -f` and do not add `_fill_checkout`. Add a case: a stopped suite leaves an untracked file that turns the next suite red, and the next mutant must not read killed.
5. Give each suite run its own temp folder (`TMPDIR`, plus `TEMP` and `TMP`) under the replay's `own` folder, and remove it after the run. Pass it from the replay only, so `--known-defects` and report mode stay the same. Add a case: two suites that write and delete one fixed name in the temp folder both stay green when they run at once.
6. State the deadline rule for the clean run. When `expired` is set, a clean run that was killed or refused (`RuntimeError`) stores no result, adds nothing to `unusable`, and leaves its mutant CUT. Add a `--changed --budget` case whose deadline falls inside a clean run.
7. Start no clean run for a mutant that already has a confirmed kill.
8. Replace the `take()` scheduler with one flat list of (mutant, suite) pairs, sorted by (mutant index // count, suite rank, mutant index), run through the present `pool.map` and `borrow`. A pair returns at once when its mutant is decided, or when the deadline passed before the mutant's first run. The error path stays as it is today.
9. `suite_order` must read a `file::family` name through `split_suite`, for its name words and for its text. The claude_settings selector prints such lines.

### why
Read at 099a57f8c4. Child repos were read from local clones, so they may be behind. I ran no suite.

**Premises that hold**
- The worker count is taken before `select` widens the suites (S:1618 against S:1669).
- Every suite gets a clean run first (S:1681-1682), and a mutant's suites run in series.
- `--known-defects` has its own code (`run_known_defects`, `_known_defect`).
- `_kill_group` is used for a whole-replay stop, not for one mutant.
- Keeping the job inside all-jobs-passed is right.

**Premise that fails: "`--replay` output stays the same" (act 4)**
- `format_replay_row` prints each `unusable` suite and each note. Under the plan that list shrinks and varies with timing.
- The plan also admits that a mutant can move from not_run to survived. That can turn an UNKNOWN row into an OK row with a rate.
- Limiting the change to `select_all` removes this. It also removes most of the test re-points and the extra decision edit. It gives up speed only in `--replay`, which is run by hand.

**Breaches the plan lets pass (a false kill)**
- Leftover files: `checkout-index -f` restores tracked files only. A suite killed by SIGKILL runs no cleanup, so its untracked files stay. The next suite in that checkout can go red on them. If its one stored clean run was made in another checkout, it reads green, and the red counts as a kill. The plan lists the leftovers as a risk but not this result.
- Shared temp path: banchi's harness/tests/t7/orders.py:5452 writes, reads and deletes the fixed file `t7-order-fetch.env` in the temp folder. By the plan's own finding, t7_store_and_seams.py covers all 47 T7 modules, so it runs the same checks. The plan can run both at once on one mutant, which today's series run never does. One can delete the file before the other reads it. A later clean run is green, so the red reads as a kill. The window is short and I did not measure it. The plan names only the opposite harm, a hidden killer.

**Gap: the deadline**
- `request_stop` kills a clean run too. Under the plan's rule, "not green" sends the suite to `unusable` and drops its good results on other mutants. The CI action passes no budget, so this touches local `--budget` runs only.

**Simpler route**
- The flat sorted list gives the same spread, the same early order and the same budget rule. It needs no open-mutant count, no lock around `take()` and no new error path. It gives up a little balance at the edge between two groups of mutants.

**Child repos (the plan says unknown)**
- mailaudit, home, ios-adblock, degen and q_max all call `actions/mutation-report@stable`, as banchi does. The change reaches all six when `stable` moves.
- home's add-on runner builds `.replay-venv` inside the checkout. A kill during that install leaves it half made. Change 4 covers this.

**Not binding, but measure it**
- Running t7_store_and_seams last leaves one long suite on one core for each survivor. The profile comment (hooks/mutate_guard.py:4367) says whole T7 takes minutes. Read this from banchi's next runs before calling the order final.
- The fixture proof drops only from 9 starts to about 8 by the plan's own estimate. The gain there is wall time, so report both numbers.

## Stage 3

### head
1139195a9911e8971f79dd6dec791106b9ac9bbc

### report
Done
- BUILT: 8 new cases, commit 1139195a on lane/mutation-report-wait. Worktree /home/user/claude-settings/.claude/worktrees/wf_c7133d20-6b4-3. hooks/test_mutate_replay.py (class ChangedModeSpreadTests, 7 cases, plus one control line in ProgressTests); hooks/test_mutate_ci.py (1 case in ChangedTests).
- Checks: all 8 are red by assert on c8bef6ae (origin/main now). ProgressTests, EarlyStopTests, SelectTests and PrBudgetTests pass; in ChangedTests only the new case fails; check_red_run passes. No green run of the new cases exists, since nothing is built.
Contract (--changed, i.e. select_all, only; --replay answers and order stay)
- Clean run only after a suite went red on a mutant, one per suite. A suite red on clean is `unusable`, never a kill and never crashed.
- Order: the file's own suite by name (read the file part of `file::family`); a suite naming at least half of the others last; then name.
- (mutant, suite) pairs run side by side up to `jobs`. A confirmed kill stops the mutant's other suites (whole process group). Remake that checkout; a leftover untracked file turns the test red.
- Each suite run gets its own TMPDIR/TEMP/TMP.
- A clean run killed by the budget deadline leaves the mutant not_run and adds nothing to `unusable`.
- Lines: `  suite run <a-p>: <green|red|crashed|build error|timeout|stopped>  <suite>  on <path>:<line>, <N>s, <K> of <M> runs left` and `  clean run <a-p>: <kind>  <suite>, <N>s`. No two alike under VARIES. `--replay` prints neither.
Deviations
- cheap-lints --diff origin/main: its final summary line was not captured, so its verdict is unknown. I saw no FAIL line in the step logs.
Input Needed
- Four old cases will fail after the build: the `replay_select_all` cases in SelectTests (a list then `all:`, `all:` never reads as no tests, a plain list, `all:` for one file). They expect the up-front clean run. I did not edit them, since the brief names no ruling for the re-point. Recommended: grant it. The edit drops each `1 +` in those four, and gives `assert_every_suite_ran` a clean-run argument (1 for `says-all`, which is --replay; 0 for `all-mode`).
Next
- No row under hooks/mutants/ yet: its anchors do not exist until the build. After the build, red-run mutants: checkout reused after a stop; shared temp folder; red accepted with no clean run.
- The builder also owes the 8 x 2 s before/after timing.

### unknown
[
 "cheap-lints --diff origin/main: no final summary captured",
 "No case pins 'no clean run for a mutant that already has a confirmed kill': it is a race that I found no deterministic fixture for",
 "Whether the new cases pass on a correct build",
 "Windows and macOS behaviour of the new cases"
]

## Stage 4

### head
1139195a9911e8971f79dd6dec791106b9ac9bbc

### blocked
builder-test-edit: the code this lane must change is in mutation-test files a builder may not edit. These are hooks/mutate_shared.py and hooks/mutate_guard.py (owner ruling 2026-11-08 17:19 CST, page item 447 a; `AUTHOR_MUTATION_TESTS` in hooks/guard_paths.py). The orchestrator needs to assign the build to a test-author.

### report
Done
- OTHER: nothing built, committed or pushed. lane/mutation-report-wait is still at 1139195a (the red cases). My worktree is clean: /home/user/claude-settings/.claude/worktrees/wf_c7133d20-6b4-4.
- The guard refused my one edit command, and none of it ran. I did not retry by another route. The refusal is correct under decision builders-cannot-edit-tests, so it is not a false alarm.
Deviations
- The brief's build and done-check are not met.
Input Needed
- Send the build to a test-author. It covers hooks/mutate_shared.py and one option in hooks/mutate_guard.py (`changed_main` passes `suite_progress`). The action.yml sentence and the Cost text in mutation-ci-report-and-replay should land with the code.
Next (notes from my read, none of them run)
- `run_in_group` and `run_suite_file` need a `stop` argument (`RunStop`, `stop_runs`, `RunStopped`). `run_suite_file` also needs a temp folder argument.
- In `_replay_in`, `--changed` queues one (mutant, suite) pair per task, sorted by (mutant // count, suite rank, mutant). `--replay` keeps one task per mutant and fills the clean-run memo first.
- Make a new checkout after a stopped or timed-out run, before any clean run. Create the new one before dropping the old, so a failure cannot empty the queue.
- A clean run that the deadline killed stores nothing. Tally only suites that are not red on clean source.
- The four old `replay_select_all` cases should stay green only if re-pointed: the test-author's report says they expect the up-front clean run.

### unknown
[
 "Whether the 8 new cases pass on any implementation: nothing was built or run.",
 "The 8 x 2 s before/after timing: not measured."
]

