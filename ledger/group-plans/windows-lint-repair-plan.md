# Windows lane-lint repair (question 31c): brief and plan (Plan opus, 09:13 CST Dec 2, 2026)

## Brief, word for word

Plan only, no edits. Repo: C:\Users\ShivamSemwal\Clones\claude-settings (branch main; do not switch; read main with `git show origin/main:<path>`; run `git fetch -q origin main` first). This is a Windows 11 PC with Git Bash and Python 3.14. Read docs/map/ first.

Outcome: a lane on Windows can merge on a local lane-lint PASS (`merge <pr> --lane-lint`), as a Mac lane can. Today the lint cannot pass on Windows.

Ruling (owner, 08:52 CST Dec 2, 2026), on the option "31c, repair the lint on Windows. Gain: the route as planned. Lose: the largest build.": "this is correct". Earlier ruling: question 23, 09:56 CST Dec 1, "approved", for the fast local route whose goal line reads "a lane on Windows or Mac can merge on a local lane-lint PASS".

Read first:
- C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\fast-local-route-plan.md (whole; the plan and its refuter verdicts; lanes L1 to L4).
- On main: docs/notes/windows-lint-m1-suites.md and the debt windows-lane-lint-cannot-pass (find it under docs/debts/): the measure M1, the 5 worst suites all fail alone here, 18 cases.
- On main, the notes on other Windows-only reds: grep docs/notes/ for "windows" (ste-fixture-windows-fails, lane-touched-fetch-win-bash, red-run-export-141, and others) and decision docs for `resolve_program`, `hang-stop`, `lanes-run-no-full-ci-job`.
- merge/merge.py: the lane-lint step list and `LINT_SECONDS = 3600` (about line 2673); merge/lane_lint* files; .github/stamp.json.
Known Windows-only reds on main, as measured by lanes this week (verify each before relying on it): test_mutate_ci 5; lint/test_check_glossary.py 2 (symlink); merge/test_merge_beat.py 1; test_check_stable_readers 2; test_prove_route_judge 18; test_stall_watch 4; hooks/test_tree_export.py 8; the STE lint action fixture suite 4 (about 26 min here); lint/test_lane_touched_fetch.py 7; these do not finish here: test_cheap_lints, skills/roadmap/test_build.py, hooks/test_guard_beat.py, merge/test_lane_lint.py, merge/test_merge.py whole; lint/test_hook_catalog.py PermissionError; 48 unexplained skips in lint/test_verdict.py. Memory on this PC ran 91 to 96% of 63 GB today; a ready pass takes 244 to 855 s; lanes run one whole suite at a time.

Task: plan the repair as lanes that can run in parallel where files do not overlap. For each failing or non-finishing suite: the root cause class (path form, symlink, process tree, bash resolution, encoding, timing, a test that assumes POSIX), whether the defect is in product code or in the test, and the fix home. Group suites that share one cause into one lane. Say which suites must pass for a lane-lint PASS on Windows and which are outside it. Order the lanes by how many reds each clears per unit of work. Say what one measure proves the route at the end (a whole `merge <pr> --lane-lint` PASS here, with its wall time against the 3600 s cap).
Do not run whole suites yourself beyond one single named case at a time; other sessions share this PC.

Rulings to weigh as arguments: outcomes-tests-are-statements (never weaken or skip a test to reach green; a Windows skip needs a stated reason and a record); building-fix-cause-not-symptom; building-one-home-per-capability; verification-green-proves-only-its-fixtures; parallelism-no-guessed-lane-cap; the rule that a repo changes to fit a shared tool, never the tool to fit a repo.
Failure classes: a fix that makes Windows green by skipping; a fix that changes what Mac or Linux CI proves; a suite that passes alone but not in the lint's own order.

Report, at most 45 lines: the lane list (slug of 32 characters or fewer, files, cause, first red case, proof command), what can run in parallel, what is unknown and the one measure that would settle each, risks, and open questions for the owner as options with a recommendation.

## Plan, word for word

**Done** (read only; main 5469e922c7; single named cases run, no whole suite)

A plain `merge <pr> --lane-lint` cannot PASS here for three reasons: red suites, a missing tool, and wall time. It runs the lint steps of jobs `checks`, `checks-2` and `checks-3` (about 168 steps, 4 workers, `bin/ci-job:825`).

**Lanes, most reds cleared per unit of work first**
1. `win-lint-tools-present` (no code). `--plan` prints `unknown Workflow supply-chain audit (zizmor): tool missing: pipx`, and an unknown step prints no PASS line (`merge/merge.py:4759`). This blocks every PASS. Proof: `python bin/ci-job checks --lint --plan --base origin/main` shows no `unknown` row.
2. `win-standin-programs` (21 reds). A POSIX shebang stub on PATH is not reached by a list-form start on Windows.
   - Files: `lint/test_prove_route_judge.py:156` (18), `lint/test_check_comment_narration.py:1522-1549` (3), and one new helper, `lint/_test_standin.py`, that writes the stub and a `.cmd` twin.
   - Product: `hooks/decision_watch.py:709` (bare `claude`) and `lint/check_comment_narration.py:830-832` (bare `node`, `npx`) go through `_nowindow.resolve_program`.
   - First red, run: `ControlTests.test_stub_claude_answers_the_real_invoke_model`, "the stub was not reached".
   - Proof: `python bin/ci-job checks-2 --lint --base origin/main --step "Route judge measure fixture suite"`.
3. `win-path-literal-fixtures` (9 reds). Test defect in `lint/test_cheap_lints.py:277`: a backslash path goes into a `python3 -c "..."` step under bash.
   - First red, run: `BaseRun.test_passes_on_base_names_the_base_and_says_this_change_broke_it`, 0 base copies and "also fails on".
   - Fix: slash the path with `to_python_literal_path`, moved from `hooks/test_config_watch.py:63` to a shared `lint/_test_paths.py`.
   - Proof: `--step "Cheap-lints fixture suite"`.
4. `win-bare-bash-tests` (7 sure, up to 4 more). Test defect: bare `["bash", "-c", ...]` starts the System32 WSL launcher.
   - Files: `lint/test_lane_touched_fetch.py:199,244`; the same form in `hooks/test_stall_watch.py`, `hooks/test_guard_beat.py`, `lint/test_check_debt_retire.py` and `lint/test_verdict.py` (not run).
   - First red, run: `LegsMatrix.test_no_files_starts_no_leg`, exit 127, `/bin/bash: line 1: C:\Python314\python.exe: command not found`, 60 s for one case.
   - Fix: `hooks/git_bash.find_git_bash` and a slashed path.
   - Proof: `python bin/ci-job checks-3 --lint --base origin/main --step "Lane checkout depth fixture suite"`.
5. `win-ste-encoding-cache-home` (4 reds; read from code, not run, since the suite has no case selector).
   - Encoding: `text=True` with no encoding reads `café.md` as cp1252, in the test (`actions/ste-lint/test_action.py:684`) and in product (`bin/ste-changed:64,68`).
   - Cache home: the control sets HOME (`:1413-1418`), but `cache_folder` (`bin/ci-job:841`) reads LOCALAPPDATA on Windows, so the test also writes the real cache.
   - Proof: `--step "STE lint action fixture suite"`.
6. `win-symlink-fixtures` (2 sure, up to 9 more). Test fixture defect: `os.symlink` works here, so the skip does not fire, but the fixture repo has `core.symlinks=false`; git shows ` M`, not ` T`.
   - Files: `lint/test_check_glossary.py:1034,1113,1126`. Fix: the fixture sets `core.symlinks=true` when the link was made.
   - Candidates, unverified: `hooks/test_tree_export.py` (8) and the one compliance-probes failure (`lint/test_compliance_probes.py:2459,3233`).
   - Retires debt `windows-glossary-symlink-reds`. Proof: `--step "Glossary fixture suite"`.
7. `win-lint-wall-time` (largest; after the measure below). Under load, compliance probes ran about 39 min, silent undo about 50 min and the STE fixture about 26 min. Single silent-undo cases took 6, 31 and 44 s here. The cause class is process start cost in fixtures that build a git repo per case. Fix home: the fixture builders, with the same case count.

**Inside and outside the PASS**
- Inside always: the steps of the three jobs above. A SKIP counts as a pass (`bin/ci-job:1572`).
- Inside only when the diff picks them, or with `--touched-tests`: `hooks/test_mutate_ci.py`, `merge/test_merge_beat.py`, `hooks/test_stall_watch.py`, `hooks/test_tree_export.py`, `skills/roadmap/test_build.py`, `hooks/test_guard_beat.py`, `merge/test_lane_lint.py`. These are a second wave.
- Never inside: `merge/test_merge.py` (HEAVY, `.github/scripts/touched-tests.py:87`).

**Parallel:** lanes 1 to 6 share no file, so all can run at once; lane 7 waits for its measure.

**Each lane's proof also needs:** the PR's Linux run green, with the same ran and skipped counts as main for each touched suite.

**Unknown, and the one measure for each**
- Named cases behind 5 items: `test_check_stable_readers` (2; both `test_4` cases pass alone), the `test_hook_catalog` PermissionError, the 48 skips in `lint/test_verdict.py`, silent undo's 2 errors and 1 failure (5 cases pass alone, so load or order), and the compliance-probes failure. Measure: each suite once, alone, with `--step "<name>"` and `-v`, on a quiet PC.
- Cold wall time. Measure: per-step seconds from one finished `bin/ci-job checks --lint` log.
- Whether real `npx` starts on Windows. Measure: one `lint/check_comment_narration.py` run on a `.ts` diff.

**End measure:** on a clean head of main, plain `merge <pr> --lane-lint` with no `--lint-unknown-ok` and a fresh `XDG_CACHE_HOME` prints `PASS: lint of <sha9> against main passes` in under 3600 s. Record the cold and warm times. It retires debt `windows-lane-lint-cannot-pass`.

**Risks**
- A suite passes alone and fails among 4 workers that share the test temp folder and the pass cache.
- Lanes 2 and 5 change product; on POSIX `shutil.which` gives the same program, and the Linux run must show it.
- Saved passes can hide a cold lint that is over the cap.

**Input Needed**
- Q1, pipx: (a) install pipx on this PC and record it in the setup record, recommended; (b) lift with `--lint-unknown-ok` each time, which prints no PASS, so the route stays shut.
- Q2, stand-ins: (a) product resolves `claude`, `node` and `npx` through `resolve_program`, recommended (one home; by reading, `npx.cmd` cannot start today); (b) skip those arms on Windows with a recorded reason, which leaves 21 cases unproven here.
- Q3, a cold lint over 3600 s after the reds: (a) build lane 7, recommended; (b) accept that a second run finishes from saved passes; (c) raise the cap, against the Dec 1 words.

**Deviations:** the STE cause and the candidates in lanes 4 and 6 are read from code, not run.

**Next:** Q1; start lanes 2 to 6 together; run the unknowns measure one suite at a time.

## Refuter verdict (opus, 09:21 CST Dec 2, 2026): HOLDS WITH CHANGES. These changes are part of the plan.

1. Every proof command in lanes 2 to 6 drops `--lint`: `--lint` with `--step` is a usage error (bin/ci-job:116-117). Form: `python bin/ci-job checks-2 --base origin/main --step "Route judge measure fixture suite"`.
2. Lane 1: no install under AppData from Bash (machine rule). This PC already has pipx outside AppData: `PIPX_HOME='C:\Users\ShivamSemwal\.local\pipx'` with `C:\Users\ShivamSemwal\.local\python\Python314\Scripts` on PATH (the lanes' ready passes use it; Sim Manager's note, verify). So lane 1 is: run the lint with that environment and show `--plan` has no `unknown` row; a cold run fetches zizmor==1.30.1 and needs the network. Owner question Q1 is dropped unless that fails.
3. The unknowns measure BLOCKS the end measure: compliance probes (1 red), silent undo (3 reds), stable readers and hook catalog all run inside the PASS and have no lane yet.
4. Lane 4 keeps only lint/test_lane_touched_fetch.py and lint/test_check_debt_retire.py:729. hooks/test_stall_watch.py and hooks/test_guard_beat.py are outside the PASS; lint/test_verdict.py's bare bash sits behind run-time skips. Those move to the second wave.
5. Lane 5's cache-home fix goes in the test (actions/ste-lint/test_action.py:1413-1418 sets HOME but leaves LOCALAPPDATA); the product's cache_folder is right.
6. Lanes 2 and 3 update decision `bare-bash-on-windows-can-resolve-to-the-wsl-stub` (its caller list; the home of to_python_literal_path).
7. Lane 3 puts to_python_literal_path in hooks/git_bash.py, not a new lint/_test_paths.py.
8. Q2 is settled by rule, not asked: option (a), product resolves claude, node and npx through resolve_program (a skip of 21 cases is barred by outcomes-tests-are-statements).
10. From the guard-split lane (09:37 CST Dec 2; it has no room for lanes 2 and 4): PR 4155 is the nearest work (resolve_program("bash") returns the absolute Git Bash path); its nits file `pr4155-open-nits.md` names two more bare starts: after_merge (merge.py:2943, FileNotFoundError with no Git Bash) and merge.py:4393 (touched .sh files started with a bare "bash", TOUCHED_RUNNERS merge.py:4341). Lane 4's :199 and :244 are likely the cause named in docs/notes/lane-touched-fetch-win-bash.md. A test that fakes sys.platform=win32 must not reach shutil.which on Linux (it crashes on _winapi in Python 3.15): patch find_git_bash instead.
9. Unknown: whether the 18 route-judge reds all clear; the child env carries no SystemRoot (lint/test_prove_route_judge.py:171-173). Measure with that one named case after the fix.
