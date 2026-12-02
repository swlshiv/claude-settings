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
