# Test map for test selection: brief and plan (Plan opus, 10:04 CST Dec 2, 2026)

## Brief, word for word

Plan only, no edits. Repo: C:\Users\ShivamSemwal\Clones\claude-settings (branch main; do not switch; `git fetch -q origin main`, then `git show origin/main:<path>`). Read docs/map/ first.

Outcome: a change runs exactly the tests and checks it can break, at each layer (a builder's proof, the ready pass before a PR is marked ready, the PR's CI run), so that nothing a change can break is first caught after the ready mark, and nothing unrelated is run.

Why now, measured on Dec 2, 2026: three times in one day CI caught a red after the ready mark in a suite the ready pass does not run (the STE lint action fixture suite, 26 min on this Windows PC; the Rule audit fixture suite, 30 s; the mutate-guard job, 391 to 740 s), and once a Linux-only test defect. The ready pass runs only the list in .github/stamp.json `merge.readyChecks`. The owner's open question 16 is how much local checking to do before a ready mark.

An idea from another repo of the same owner (ssemwal-cdc/ofci_capitalization, its PR 160 "Pick Tests By Function With A Traced Map"; you cannot read that repo, so judge the idea as described): run the suite once under a tracer (sys.settrace or sys.monitoring, standard library only) and record, per test file, which source functions ran. For a diff, map each changed line to its enclosing function with ast, then pick the test files that ran those functions. Measured there: by import closure 9 of 10 source files picked all 45 test files (about 2,630 tests, 2,600 to 2,900 s per merge); by the map a function in the big module reaches a median of 18 of 45 test files; the trace run cost 2,923 s once. Its safety rules: (1) fall back to the import closure when the map is stale, the function is unmapped, or the change is at module level; (2) also pick tests that name functions changed between the map's commit and the base; (3) find tests that start child processes by code, since the tracer does not follow them; (4) keep the map untracked and let each traced run rewrite its own entry, so no timer and no PR per refresh; (5) the closure stays as the net at the merge step. It fits poorly where a test's weight runs outside Python.

Task:
1. Say how claude-settings chooses tests today, with file:symbol: the test selector merged as PR 4132 (find it: grep for "selector" under .github/scripts, merge/, lint/, bin/ci-job), .github/scripts/touched-tests.py (its HEAVY list), lane-touched-tests.yml, ci-scope.sh, the stamp's readyChecks and lintJobs, the fixture-suite steps in .github/workflows/checks.yml. What does each key on (file path, declared reads, imports)?
2. Would a traced function map have picked the three suites that caught reds today, given each PR's diff? The three PRs: 4145 (hooks, the report guard finding gh on Windows), 4152 (merge/merge.py status labels; the Rule audit suite reads refusal texts), 4150 (hooks/reread_check.py and precompact handoff; the mutate-guard job copies a guard tree). Many claude-settings tests start child processes (hooks run as subprocesses, bash, git): how much of the suite would a tracer not follow? Count roughly from the test files.
3. Pick a route and say why the others lose: (a) the traced map as described; (b) extend today's selector (declared reads) to cover the gaps that bit today; (c) move suites into readyChecks by a rule (for example any suite under N seconds, measured); (d) something better. For the pick: home (one home, extend before building a second), cost (the trace run's time on Windows and Linux, where the map lives, how it refreshes with no timer; rule outcomes-mechanize-rules), the red test or measure that proves it, and what stays as the net.
Rulings to weigh as arguments: the owner's "no arbitrary time limits, only hangs" (decision hang-stop); "breaking things out into smaller pieces means it's easier to know what fails and then when a rerun is needed less stuff needs to be re run" (20:21 Nov 28); verification-green-proves-only-its-fixtures; building-one-home-per-capability; shared-savings-mandate (a practice that works in one repo should reach the others through the shared merge tool, and a repo changes to fit the shared tool, never the tool to fit one repo).

Report, at most 40 lines: today's selection in a short table; the answer to 2 per PR; the pick with home, cost and proof; risks; open questions for the owner as options with a recommendation.

## Plan, word for word

**Plan: run what the selector already picks, at each layer (read at origin/main 78c29ef6df; no edits)**

Finding that changes the question: today's selector already picks all three suites that went red. The gap is that no layer before the ready mark runs its pick. All paths below are under `C:\Users\ShivamSemwal\Clones\claude-settings\`.

| Layer | Chooser (file:symbol) | Keys on |
|---|---|---|
| Builder proof / lane lint | `hooks/mutate_guard.py:lint_suites_main` → `suites_for_paths` → `reading_suites` (PR 4132), called by `bin/ci-job:select_suites` | per changed path: sibling `test_<stem>*.py`, `ast` imports with chain, declared reads (path expressions, globs, one call hop) |
| Draft CI | `.github/scripts/touched-tests.py:candidates` and `main` (same home, no chain), `lane-touched-tests.yml` | same reads plus name rules for sh, ps1 and mjs; drops `HEAVY` (test_guard, tests/guard/*, test_merge, test_sweep, test_install_src.sh) and any suite no Windows or macOS job names |
| Ready pass | `merge/merge.py:run_ready_checks` and `ready_job_groups` over `.github/stamp.json` `merge.readyChecks` (17 names) | a fixed list; `--scoped` only removes steps |
| Lint family | stamp `lintJobs` (checks, checks-2, checks-3) and `lintSuites` (5 steps) | step command shape (`python3 lint/…`, `actions/…`); listed steps by files named in command position |
| PR CI | `.github/scripts/ci-scope.sh` case table → `if:` flags on `checks.yml` steps | file path only; unmapped path turns everything on |
| Mutation run | CI: scope flag `guard`. Local: `merge/merge.py:MUTATE_TEST_FILE` (`hooks/mutate_*`) | two different keys for one job |

**Question 2, per PR.** I ran `suites_for_paths` on each PR's changed paths, on the merged tree rather than the pre-fix heads. With chain it picks 186, 144 and 149 of 220 suites; without, 70, 42 and 65.
- **4145:** the selector picks `actions/ste-lint/test_action.py`. The traced map would not: the red check (lines 1196-1231) reads `hooks/_nowindow.py` with `ast.parse` and `bin/ste-changed` by regex, as data. It would be caught only through fallback rule 1, because the diff added a function and a module-level import; a body-only edit would be missed.
- **4152:** the selector picks `lint/test_rule_audit.py`. The traced map misses it: `_hooks_world` (line 2174) reads `merge/merge.py` as text, no merge function runs, and the changed functions are mapped by `test_merge.py`, so no fallback fires.
- **4150:** neither picks it. The red is the mutation job, not a test file, and the cause was a `.md` prompt missing from the copied guard tree (fix 0a6571dffe). Before the fix the diff touched guard files but no `hooks/mutate_*`, so the local key stayed off while CI's `guard` flag was on.
- **Tracer reach:** 168 of 220 Python test files start a child process (144 name `sys.executable`), holding 259,834 of 285,247 test lines. Another 49 test files are sh, mjs or ps1, and 146 guard section files load through one runner.

**Pick: (d), which is (b) aimed at the run layers.** Home: the one selector in `hooks/mutate_guard.py`; no second one.
1. **Linux leg in draft CI.** `touched-tests.py` `OS_RUNNERS` gains ubuntu, so a suite only Linux jobs name stops being skipped as "no CI job runs it". This covers the Rule audit suite, the 26 min STE action suite (run on Linux, not this PC) and the Linux-only defect.
2. **Ready pass reads the pick.** `run_ready_checks` refuses unless each selector-picked step has a pass at the head, from ci-job's saved or carried pass or from the draft run (the read exists: `merge.py` `DRAFT_TOUCHED`, line 1881). `readyChecks` stays as the floor.
3. **One key for the mutation run.** Replace `MUTATE_TEST_FILE` with the input set `verdict_digest` already hashes (hooks/, `GUARD_READ_FOLDERS`, `GUARD_READ_FILES`, tests/guard), and run the clean-layout control first.

- **Cost:** one selector run per pass, with a 60 s stop; the ci-job header says about 10 s at 123 suites, and it is unmeasured at 220. No map, no refresh, no timer. The Linux leg's minutes are unmeasured.
- **Proof (red today):** a `lint/test_touched_tests.py` case where a `merge/merge.py` diff lists `lint/test_rule_audit.py` on Linux; a `merge/test_merge.py` case where `--ready` refuses a head whose picked suite has no pass; a case where a guard-file diff with no `mutate_*` file starts the control. Measure: reds first seen after the ready mark, from the PR ledger (4 on Dec 2).
- **Net:** the PR's `checks.yml` run under `ci-scope.sh`, then main's run.

**Why the others lose.**
- **(a) traced map:** it misses 2 of 3 by the map and cannot see the third. Its fallbacks would cover most of this suite, and the fallback is the closure we already have. It narrows; today's failures were things not run.
- **(c) by seconds:** it is a time limit by another name, against hang-stop. It admits only the 30 s suite, and a fixed list runs unrelated checks.
- **Shared-savings:** steps 1 and 2 sit in the shared merge tool behind each repo's existing `select` command (`REPLAY_PROFILES`), so other repos get them without bending the tool.

**Risks.**
- Over-pick: `hooks/_nowindow.py` alone picks 186 of 220, so the Linux leg may be long.
- `_load_profile` says its list of read forms is not complete.
- `HEAVY` suites still wait for the ready run.
- A Windows lane lint cannot pass today (debt `windows-lane-lint-cannot-pass`), so step 2 leans on the draft run.

**Open questions for the owner.**
- **Q16, what gates the ready mark:** (a) `readyChecks` only, as today; (b) `readyChecks` plus a pass at the head for every picked suite, read from the draft run with the Linux leg — recommended; (c) a full local lane lint every time.
- **Mutation before ready:** (a) control only, on the digest set — recommended once its time is measured; (b) whole shards on the Linux leg; (c) leave to CI.
- **Over-pick:** (a) leave and measure the Linux leg — recommended; (b) drop chain at ready; (c) pilot the traced map on `merge/test_merge.py` only, the one in-process heavy suite.

**Deviations:** I did not read the PRs through gh; 4150's head came from a local object. No pre-fix head was replayed.

### Critical Files for Implementation
- C:\Users\ShivamSemwal\Clones\claude-settings\hooks\mutate_guard.py
- C:\Users\ShivamSemwal\Clones\claude-settings\.github\scripts\touched-tests.py
- C:\Users\ShivamSemwal\Clones\claude-settings\merge\merge.py
- C:\Users\ShivamSemwal\Clones\claude-settings\.github\workflows\lane-touched-tests.yml
- C:\Users\ShivamSemwal\Clones\claude-settings\bin\ci-job

## Refuter verdict (opus, 10:17 CST Dec 2, 2026): HOLDS WITH CHANGES

- The route holds: no traced map, extend the one selector, close the gap in the run layers.
- Fails: "the Linux leg covers the STE action suite". The draft workflow's selector runs without chain (touched-tests.py docstring lines 18-20); on PR 4145's pre-fix diff (head 89be620123) no-chain picks 68 suites and leaves out actions/ste-lint/test_action.py; chain picks 186 and includes it. The plan measured on the merged tree.
- Fails: "(c) is a time limit against hang-stop". hang-stop rules only on stopping a running step; readyChecks is already chosen by measured cost (merge/merge.py pre_ready_rows leaves out the Glossary suite at 112.4 s). (c) loses only because it runs unrelated checks.
- Unknown: whether the clean-layout control would have gone red on PR 4150's missing .md prompt; the STE action suite's time on Linux.
- Step 1 needs four edits: lane-touched-tests.yml "Keep the legs" (line 108) and a Linux step with a commands_linux output; touched-tests.py OS_RUNNERS/LINUX_RUNNERS; merge/merge.py DRAFT_TEST_JOB (line 1882). The Linux leg must use the chain pick, so cost is the main risk (186 of 220 on _nowindow.py).
- Step 1 departs from owner item 400 a in docs/decisions/draft-until-reviewed.md: "A draft-only job runs just the test files a lane touches, on Windows and macOS." Owner question.
- Step 2 simpler: merge/merge.py draft_step calls the existing host.draft_run_state(head) and refuses anything but pass (as lane lint does at line 4616); drop the per-suite join; judge the draft run on info["head"], the head before the main merge.
- Step 3 needs a --controls flag in hooks/mutate_guard.py main, or drop "control first".
- Fix the stale comment at merge/merge.py:1881. Gap in the table: bin/ci-job --lint already runs both red suites as lint steps (checks.yml lines 497, 708); the real gap is that no Linux runner does it before the ready mark on a Windows PC (debt windows-lane-lint-cannot-pass).

## Second half: brief and plan (Plan opus, 10:34 CST Dec 2, 2026)

### Brief, word for word

Follow-up, plan only, no edits. The owner says the idea had two halves and your plan covers one. His words (10:27 CST Dec 2): "it was just supposed to give you a way of being efficient in testing by knowing what needs to run when and always pick the right ones yanno? and then atop of that splice longer tests into multiple shorter ones so less duration may be needed even if there were more parts bc they're grainier". His earlier ruling (20:21 Nov 28): "breaking things out into smaller pieces means it's easier to know what fails and then when a rerun is needed less stuff needs to be re run".
Add the second half: (1) which suites are long enough that splitting pays: list the HEAVY suites and the longest others with a measured time each and its source (CI job durations by `gh api` on a recent main run, ci-job headers, lane notes; say unmeasured where none), and how many test functions and lines each holds; (2) what already splits them (tests/guard section files and shards, decision guard-split-by-family, any merge test split) and what is left whole (hooks/test_guard.py, merge/test_merge.py, test_sweep, the STE action suite at 26 min on Windows); (3) how the selector would then pick a PART of a suite: does `suites_for_paths` key on files, so that splitting one big test file into several by the source area each part reads makes the existing selector grainier with no selector change; (4) the first two splits to do, with the expected saving stated only from measures; (5) risks (shared fixtures, import cost paid per part, Windows process-start cost). Also answer in one line: with the pick fixed as the refuter said (wide pick on a Linux leg), does the owner's aim "always pick the right ones" hold, and where does it still fail.
Report at most 30 lines.

### Plan, word for word

**Second half: splitting long suites (plan only, no edits; origin/main 78c29ef6df)**

Times are step seconds from `gh api` on scheduled full run 46822597082 (head 4a36cbf3a, Dec 2). That run was red in `checks-macos`; the steps cited here ran.

**1. Which suites are long enough**

| Suite | Lines / tests | Linux | Windows | macOS |
|---|---|---|---|---|
| `merge/test_merge.py` (HEAVY) | 33,483 / 2,467 in 222 classes | 1,610 whole | 10 shards, 961–1,494 each (sum 12,883) | not read |
| `hooks/test_guard.py` + `tests/guard/*` (HEAVY) | 1,291 runner + 146 section files, 64,540 lines; case count not read | 4 shards, 609–817 | 5 shards, 905–1,494 | slice 468 |
| `hooks/test_install_src.sh` (HEAVY) | 7,410 / not counted | 3 shards, 476–645 | — | 2,596 whole (longest step in the run) |
| `janitor/test_sweep.py` (HEAVY) | 13,452 / 625 in 93 classes | 81 | 622 | 298 |
| Guard mutation run | not a suite | 3 shards, 1,060–1,360 | — | — |
| `actions/ste-lint/test_action.py` | 1,944 / 242 `check()` calls, no test functions | 65 | 26 min local (your figure) | — |
| `lint/test_rule_audit.py` | 3,506 / 258 | 34 | not read | — |

Other long steps: Mutation CI report suite 705 (Linux), Guard wrappers 555 (Windows), Session start 426 (Windows), Job runner 224 (Linux).

**2. What already splits them**
- **Guard:** split by area already. Decision `guard-split-by-family` gives one `guard_<family>.py` per family, the sections live in `tests/guard/`, and `GUARD_FAMILY=<name>` runs one family. `mutate_guard.py:tests_for_main` already prints `hooks/test_guard.py::<family>` for a family module.
- **Shards:** `GUARD_SHARD` and `MERGE_SHARD` take every n-th case. That cuts wall time only: any change still runs every shard, and a red names a shard, not an area.
- **Left whole:** `test_merge.py` as one file, `test_sweep.py`, `test_action.py` (one top-to-bottom script), and `test_install_src.sh` on macOS.

**3. Would the selector pick a part with no change?**
Yes on the test side: `reading_suites` judges each tracked `test_*.py` by its own imports and reads, so new files are new units. But the source side is also keyed by file. Every part of a split `test_merge.py` imports `merge`, so any `merge/merge.py` edit still picks all parts. A split narrows the pick only where the source is split too (guard families) or the parts read different files.

**4. First two splits**
- **Use the guard split that exists.** Let `lint_suites_main` and `touched-tests.py` take the `::<family>` pick and run `GUARD_FAMILY`, instead of skipping the guard suite as HEAVY in draft. A one-family change then replaces 4 Linux shards (609–817 s each) or 5 Windows shards (905–1,494 s each) with one family run. Family run time is unmeasured, so I state no saving in seconds.
- **Split `test_merge.py` into files by area (222 classes to group).** The measures support two gains: a rerun after one red repeats one part instead of a 961–1,494 s shard or the 1,610 s whole, and the red names the area. They support no selection gain until `merge.py` itself has parts. Part times are unmeasured.
- **Not first:** `test_action.py` is 65 s on the Linux leg, so a split saves at most that. The macOS install suite needs the Linux shard switch reused, not a split.

**5. Risks**
- **Shared fixtures:** the merge stand-ins would move to one helper module. The chain then picks every part when that helper changes, which is correct but wide.
- **Import cost per part:** about 0.25 s per load of `merge.py`, from the `bin/ci-job` header.
- **Windows:** one tenth of the merge tests takes 961–1,494 s against 1,610 s for all of them on Linux. The cost is per test, so more files do not shrink it, and each new job adds a checkout and Python setup (unmeasured).
- **Names move:** `checks.yml` steps, the `ci-scope.sh` table, `HEAVY`, `lint/test_windows_split.py`, mutation `TARGETS`, and debt Retire lines that cite test names all need updating. The case and kill counts must not drop (ruling in `guard-split-by-family`).

**One line on "always pick the right ones":** with the wide pick on a Linux leg it holds for misses on Python suites (3 of 3 today), and still fails on over-pick (144–186 of 220), the mutation run (its own key), HEAVY suites skipped in draft, Windows or macOS behaviour of suites run only on Linux, the 49 non-Python suites keyed by name, and the read forms `_load_profile` says it does not follow.

**Deviation:** I used `gh api` for one run's jobs, as this brief named; macOS and Windows times for several suites were not read.
