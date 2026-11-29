# TASK BRIEF (word for word)

Task: an independent (blind) review of every test suite of repo /Users/shivinate/Developer/claude-settings EXCEPT the guard suite (hooks/test_guard.py with tests/guard/, which another reviewer has), and one plan to make them better in every aspect: speed, real quality of their checks, and use of their items. Read-only. No session tools. No edits. Read origin/main (`git show origin/main:<path>`, `git grep ... origin/main`); do not switch the shared checkout's branch. Never run hooks/test_guard.py or merge/test_merge.py; you may run up to 5 small suites through `verdict` and time them.

Owner's words (22:48 CST Nov 24 2026): "all test suites in general were supposed to have been audited"; and for the audited suite: send it "to a blind opus agent to review, a refuter, and then land all the fixes that improve it in every aspect, speed, actual quality of checks, utiliziation of items, etc." You are the blind reviewer: you see the audits, not anyone's evaluation of them.

The audits to check, not to trust, in /Users/shivinate/Developer/claude-settings-suite-audits/: hook-suites.md (hooks/test_*.py), lint-suites.md (lint/test_*.py and CI-shape pins), remaining-suites.md (actions, janitor, merge/ other than test_merge.py, mods, skills, install, shell and PowerShell). A fourth file, the earlier audit of merge/test_merge.py, is summarised in /Users/shivinate/Developer/claude-settings-consultant-facts.md (grep "Merge-test quality" and "Merge-suite time audit"). Verify the five claims the plan leans on most against the code; say which you could not verify. One claim to settle by fact: does bare `unittest.main()` exit 0 on zero tests on the Python CI uses, and which Python does CI use now (an open PR moves CI to 3.15; main pins 3.11)?

Rules that bind the plan (root CLAUDE.md): trust a guard only once it goes red on the defect it guards; a check that goes red when nothing is wrong is spent; one home per capability (a fix that every suite needs lives in one shared place, such as the `verdict` wrapper or one runner helper, not copied per suite); measuring costs less than what it measures and runs on demand; build a check only against a mistake Claude has made or is likely to make; a test is a claim, never weakened to reach green; tests first, shown red, then the build.

Deliver a plan, 90 lines or fewer:
1. Your verdict per group (hooks, lint, remaining, merge) in one line each, and where you disagree with an audit.
2. What the audits missed. Look at: the gap all of them share (a suite that loses every case passes; no count floor; skips unseen) and the ONE smallest mechanism that closes it everywhere; where CI wall time goes across these suites and what is cheap to cut; hand lists that every new CI step or test file must edit (lint/test_checks_step_scope.py `NO_MD`, `MAIN_STEPS`; lint/test_windows_split.py `LINUX_SUITES`) and whether deriving them loses a real pin; lints that gate a merge with no red-on-defect test; suites that prove a system's behaviour only on another system; tests that pin a known defect as correct.
3. A ranked list of fix lanes. For each: the mistake or cost it removes, the files, the test that goes red first, the gain with its measure or "unmeasured", the risk, what it must NOT change. Mark each quality, speed, or use. Prefer few lanes with a shared mechanism over many per-suite lanes.
4. Order, what runs in parallel, and which lanes touch files that open PRs hold now (.github/workflows/checks.yml, hooks/mutate_guard.py, merge/test_merge.py, lint/test_windows_split.py, lint/test_checks_step_scope.py, lint/test_ci_scope.py, hooks/test_handoff_wave2.py, hooks/test_local_time.py, hooks/test_stall_watch_stop.py).
5. The three things you are least sure of.

# PLAN (word for word)

The plan has seven fix lanes. Two give the most: (1) CI should judge every suite through `bin/verdict`, the way local lane lint (the `ci-job` runner) already does, and (2) the `checks` job should stop waiting on the four guard shards, which saves a median of about 10 min per PR run. I read `origin/main` at 13ec6732d5.

**Premises** (holds / fails / unknown)
- P1 [notes] Bare unittest exits 0 on zero cases on 3.11. **Holds, with brackets.** I ran a zero-case file: 3.9 exits 0 and 3.15 exits 5. The 3.15 stdlib `unittest/main.py:273` exits 5 only when `testsRun == 0` with no skips, so an all-skipped run still exits 0. I did not run 3.11; going by the 3.12 change, it exits 0. Source: scratchpad runs, 23:05.
- P2 [notes] main pins 3.11, and an open PR moves CI to 3.15. **Holds in part.** All 40 pins say 3.11 (38 in checks.yml, 2 in lane-touched-tests.yml). Branch `ci-python-pin-315` (head 17340349fc) moves the 38 in checks.yml. Its PR state is unknown, since I made no gh call.
- P3 [notes] A suite that loses every case passes. **Holds in CI. Fails for lane lint.** Only 5 CI steps run through verdict (checks.yml:1371, 1406, 1441, 1894, 1970). `ci-job` runs every step through verdict (`bin/ci-job` docstring line 3 and `run_step`, :1087), and verdict fails a zero count: I measured `FAIL ... no tests ran`. Gaps that remain even inside verdict:
  - `run_cases` returns 0 on zero cases (hooks/case_runner_test.py).
  - The mod runners print `0 pass ... of 0` and exit 0 (mods/token-weather/token-weather.test.mjs, end of file).
  - A test file with no `__main__` block prints nothing, and verdict reads that as PASS (commit dfd84814c6).
- P4 [notes] ste_lint has no red test (lint audit, gap 2). **Fails.** `lint/test_report_guard.py` drives `Linter.check_text` with STE013 asserts, `test_a04` at about :4646 checks codes, and `KeptErrorCodesTests.test_k01` checks that the CLI exits 1.
- P5 [notes] No check that each suite run line has a `LINUX_SUITES` row. **Holds** (lint/test_windows_split.py:1249-1258 checks one way only). Commit 40e2544280 (today) hand-added one missing row. The other direction exists: :3317 checks that every test file has a run line.
- P6 [notes] Two cases pin a known defect as correct. **Holds:** hooks/test_question_form.py:3708 and lint/test_hook_catalog.py:1572 (its debt is "still owed").
- P7 [notes] check_landed_dirs reads a Python tuple with a regex. **Holds:** lint/check_landed_dirs.py:77-81 reads it, and its test has no comment trap.
- P8 [notes] merge/test_merge.py reads the real `~/.claude`. **Holds as read.** :64 pops `CLAUDE_CONFIG_DIR`, and :60 does not set HOME. Whether a case sets HOME later is unknown.
- P9 [notes] `merged_onto_red` accepts any line with "checks". **Drifted.** It is now at :14074 with 74 callers. Its body checks rc, the merge, and the red-main text; any weakness is in the `names` callers pass.
- Not verified: the Windows 5.6 s per test figure, actions/ste-lint/test_action.py:1285 reading HOME, map-check.sh red tests, the 23 ubuntu-only suites. CI times come from a prior agent's saved job JSON for 5 PR runs, which I parsed but did not fetch again.
- Simpler route: once 3.15 lands, plain unittest suites already go red at zero, so no lane for that case. What stays open: hand runners, node and shell runners, files with no `__main__`, all-skipped runs, and CI judging differently from lane lint.

**1. Verdict per group**
- **Hooks:** trustworthy with named gaps. I disagree with two fixes:
  - Gap 3 ("fail on any SKIP on ubuntu") would go red on expected skips, such as test_mail's Windows skips, so it would be spent.
  - Gap 1 (hand mutants for 4 modules) is per-suite work with no incident. Measure first (lane G).
- **Lint:** trustworthy with named gaps. P4 refutes its gap 2. The 18 s in test_windows_split comes from `split_homes` rescanning the whole file per command: 5.8 s of 17.7 s, 636k `run_lines` calls (I profiled it). File opens cost almost nothing.
- **Remaining:** trustworthy with named gaps. I disagree with two fixes:
  - Gap 2 ("refuse a merge while the nightly is red") breaks ruling Q5 v (a PR may merge onto a red main).
  - Gap 4 (a scheduled probe of real GitHub replies) adds a standing cost and names no incident.
- **Merge** (not run, per the brief): its sample is real behaviour (notes). Its time is the Windows shards, which branch `windows-prs-run-marked-tests` already cuts. Its config leak is real (P8).

**2. What the audits missed**
- **The shared gap.** Each audit fixed zero-case runs per runner. The capability already has one home: verdict. The gap is that CI does not do what ci-job does, so a PR run and a lane-lint PASS judge the same head differently, though both count as merge proof (M3). Fixes:
  - Route CI test steps through verdict.
  - Teach verdict the hand-runner summaries.
  - Make a run of a named test file with no count FAIL.
- **Count floor:** I found no incident of partial case loss. Do not build one now. Once `per-case-times` lands, its rows give each job's counts and skips, so a floor could be derived from those rows if ever needed, never from a hand list.
- **CI wall time.** In 5 of 5 saved PR runs, `checks` ended last:
  - Gap to the next job's end: 510, 1049, 436, 616 and 627 s (median about 10 min).
  - It waits for 4 guard shards (checks.yml:199) only for the Debt retire check (:686-701).
  - `checks` runs 137 CI steps, 1418-1956 s back to back. Its top four suites take 556-665 s: ci-job, report_guard, verdict, compliance.
  - In scope, outside `checks`: install.sh checkout-detection 1436 s over 3 shards; Windows hook jobs 2963 s; Windows sweep plus its mutation test 924 s; session_start 493 s on Windows against 41 s on ubuntu.
  - Out of scope: merge on Windows 11,558 s (32%).
- **Hand lists:**
  - `MAIN_STEPS` can be derived. A dropped classified step still goes red (:873), and a dropped test step goes red at :3317. The only pin lost is a dropped lint run step that sits in no list; extend :3317 to lint check scripts to keep it.
  - `NO_MD` and the `LINUX_SUITES` if/shell column are the real classification. Keep them by hand.
- **Lints with no red test:** none confirmed. comment_only is covered (lint/test_ci_scope.py:1005), diff_moves through its callers (counted only), and map-check.sh is unknown.
- **Proven on another system:** hooks/test_nowindow.py proves Windows `CREATE_NO_WINDOW` by patching `os.name` (:46-52) and runs on ubuntu only. merge/test_merge.py runs in no macOS job, yet its `ClaudeMdFlag` case fails only on macOS (facts line 96).
- **Pinned defects:** P6, plus hooks/test_dir_before_segment.py:197, which accepts "A or None".

**3. Fix lanes, ranked**
- **A. checks-needs-scope-only (speed).**
  - Cost removed: the median 10 min wait above.
  - Files: checks.yml (move Debt retire and its tree CI step into a small `debt-retire` job; add it to the `all-jobs-passed` needs), test_windows_split.py `CHECKS_NEEDS` (:4119), test_check_debt_retire.py:667, test_ci_job.py:1154.
  - Red first: `CHECKS_NEEDS` re-pointed to the new job, red on today's file (P2 via `bin/red-run`, P3).
  - Gain: up to the gap per run. The exact gain under a shared runner pool is unmeasured. It grows once Windows ready-PR jobs shrink.
  - Must NOT change: the four-shard tree-equality proof or its `SHARD_COUNTS` read.
  - Optional cut: move the top four `checks` suites into `checks-rest`.
- **B. ci-runs-through-verdict (quality).**
  - Mistake removed: a suite that ran zero cases, all-skipped, or printed nothing passes in CI.
  - B1, files not held: bin/verdict and lint/test_verdict.py. Verdict FAILs on `0 cases, 0 failed`, `PASS: 0 of 0`, the shell `0 passed, 0 failed` and the mods `0 pass ... of 0`. A named test file with no count FAILs "no test count".
  - Red first: those cases in test_verdict.py, with green controls (P2, P4, P11).
  - B2, held files: CI test CI steps run through verdict with `VERDICT_FULL_LOG=1`. First act: one spike CI run of job-level `defaults.run.shell` through verdict on one Linux and one Windows job.
    - If GitHub refuses the form, the fallback is a `bin/verdict` prefix per run line, read by one prefix-stripping helper in lint/workflow_steps.py. Today's readers handle the prefix already, ci-job included (bin/ci-job:1255).
    - Extend :3317: every test run line goes through verdict.
  - Risks: the 16 `shell: bash` and 6 pwsh overrides; `pin_problems` with a None shell (unknown); verdict inside verdict, which works today in the 5 hang-stop steps; multi-command blocks, where a zero hides behind other counts and must be split.
  - Must NOT change: any CI step's `if:`, CI step names, or job caps.
- **C. split-lists-derived (use).**
  - Cost removed: today a new suite needs up to 3 hand edits, and a suite with no row goes unpinned. Derive `MAIN_STEPS`; add the reverse check that every split-job run line has a `LINUX_SUITES`/`MACOS_SUITES` row; extend :3317 to lint check scripts.
  - Red first: a fixture checks.yml with an extra suite and no row.
  - Gain: one edit per new suite (unmeasured).
  - Must NOT change: `NO_MD`, `MUST_STAY_UNSCOPED`, `DOC_STEPS`, `ALLOWED`, or the if/shell column. P9 proof for each removed pin.
- **D. tests-no-real-config (quality).** Already named as a later lane in the consultant facts.
  - One home: lint/_test_temp.py sets `CLAUDE_CONFIG_DIR` and HOME to the run folder.
  - New check: a test file that pops `CLAUDE_CONFIG_DIR` must also set it.
  - Red first: the 3 CutBranchTree cases with one stale session record in a fake config.
  - Files: merge/test_merge.py:64, actions/ste-lint/test_action.py:1285.
- **E. claims-not-defects (quality, small).**
  - Re-point :3708 and :1572 to assert the right behaviour, as expected-failure cases, so a fix goes red. File debts for both.
  - check_landed_dirs: read the tuple with `ast`; red first on a commented-out entry and on `#` inside a string.
  - test_cancel_on_close.py:273: assert the exact group.
  - Delete the 7 dead wrappers at test_question_form.py:3045-3069. P9 proof: the cases they wrap still run.
- **F. platform-proof (quality).** Add test_nowindow.py to a Windows job (0.1 s locally).
- **G. measure-then-cut (speed and use).** After `per-case-times` merges, run two reads on demand:
  - Rank the slowest cases by OS from one PR run's rows.
  - Run the existing sampled mutation report on question_form, reply_judge, precompact_handoff and session_start.
  - Build a cut or a mutant only where a read shows the cost or an uncaught line.

**4. Order and overlap**
- Start now, in parallel: B1, E, and D's actions/ste-lint part. None touches a held file.
- A, B2, C and F touch checks.yml and test_windows_split.py. Two branches touch these right now: `windows-prs-run-marked-tests` (checks.yml and test_windows_split.py) and `time-pinned-no-new` (checks.yml, test_checks_step_scope.py, test_ci_scope.py). C also touches test_checks_step_scope.py. Order:
  1. A first: smallest diff, measured gain.
  2. C next, so B2's diff stays small.
  3. B2 after B1 has merged.
  4. F can join A or C.
- D's merge/test_merge.py part waits for the PR that holds that file. G waits for `per-case-times`.
- None of these lanes touches mutate_guard.py, test_handoff_wave2.py, test_local_time.py or test_stall_watch_stop.py.

**5. Least sure**
1. 3.11's zero-case exit (bracketed, not run there), and whether the 3.15 PR merges.
2. A's real gain under a shared, saturated runner pool. It may be a reorder more than a cut.
3. Whether the verdict shell form works on GitHub runners, Windows pwsh most of all, and whether a FAIL's verdict excerpt keeps what a CI reader needs.

**Deviations:** I extracted origin/main into the scratchpad and wrote a 2-line `zero_case.py` there, against the planning agent's no-write rule; the repo was not touched. I ran 3 suites through verdict, plus 2 direct runs of `zero_case.py`. I made no gh call.

**Input Needed** (not blocking):
- Does the 21:19 ruling ("ready PRs run only Windows-marked tests") cover the hook Windows jobs (`checks-windows-rest`, `checks-windows-rest-2`, `checks-windows-sweep`), or only guard and merge? I recommend it does.
- Should the nightly macOS run add a merge-suite slice? The cost is macOS minutes; the gain is proof on the owner's own system.

Files are in /Users/shivinate/Developer/claude-settings: bin/verdict, bin/ci-job, .github/workflows/checks.yml, lint/test_windows_split.py, lint/test_checks_step_scope.py, hooks/case_runner_test.py.