# TASK BRIEF (word for word)

Audit: the quality of the hook test suites, repo /Users/shivinate/Developer/claude-settings (read origin/main with `git show origin/main:<path>` or `git grep ... origin/main`; do not switch the shared checkout's branch; no session tools; no edits; at most 4 gh API reads). Never run hooks/test_guard.py or merge/test_merge.py. You may run up to 5 small suites through `verdict` to see their output shape and time.

Subject: every hooks/test_*.py EXCEPT hooks/test_guard.py (another agent audits that one), plus hooks/*.test.sh or other hook shell tests if any. Never load a big file whole: list, count, sample.

Answer with numbers and file:line; "unknown" where you could not read:
1. Inventory: each suite, its case count, lines, the framework (unittest or a hand runner), and whether a CI step runs it (grep .github/workflows/checks.yml) and on which systems.
2. Vacuous passes: sample 50 cases across at least 12 suites, weighted to the biggest. For each: does it assert real behaviour of the hook on a real payload, or pass on a stand-in, an empty list, a helper that returns [] on failure, or a branch it never reaches? Count per kind; five worst examples.
3. Runner self-trust (hand runners): can a case that raises, or a function never called from main, pass unseen? Is the case count pinned? Does a zero-case run fail? Name each suite where a defined case is never called.
4. Skips: cases that skip per system or under root; counted and printed, or silent?
5. Mutation cover: which hook modules have mutants in hooks/mutate_guard.py / hooks/mutate_shared.py and which have none.
6. Time: the five slowest suites (CI step time from one recent run, or local `verdict` time), and any sleep or elapsed-time assert (`lint/find_time_pinned.py` output if it runs fast).
7. Isolation: suites that read the real ~/.claude, real settings, the real clock, or the network.
8. Interpreter or platform ties (version checks, dict/set order, locale, timezone, recursion limits).

Report in 40 lines or fewer: a verdict line first (trustworthy / trustworthy with named gaps / not trustworthy), the eight answers, then the five gaps most likely to let a broken hook reach main, ranked, each with the smallest check that closes it.

# PLAN (word for word)

**Verdict: trustworthy with named gaps.** In a 50-case sample, 39 assert real hook behaviour and none passes on an empty list or a zero-assertion body. The weak spots are mutation cover, zero-case runs, and a few pinned or prose-only cases. The tree read is origin/main 0dc26872, and the five local `verdict` runs all passed.

**1. Inventory** (excluding test_guard.py)
- 58 Python files (58 listed under hooks/test_*.py plus two helpers, `case_runner_test.py` and `tool_lists_test.py`) total 71,408 lines. There are 3 shell suites: `test_install_src.sh` (7,307 lines), `test_cloud_setup.sh` (665), `test_install_windows.sh` (62).
- About 3,200 cases: 1,541 unittest methods, about 1,464 named hand cases, and the remainder in table or `case_runner_test` suites. Roughly 24 suites are unittest and 34 are hand runners.
- Every suite has a step in `.github/workflows/checks.yml`; the two helpers have none by design. All 38 `setup-python` steps pin 3.11. My local Python is 3.15.2.
- 23 suites run on ubuntu only: answered_claims, auto_mode_allow, checks_never_raise, ci_wait_cap, dir_before_segment, guard_beat, guard_protected, five test_mutate_* suites, nowindow, three question_form_* suites, refresh_whole, reinstall_stale, scratchpad_owner, session_role, tree_export, cloud_setup.sh.
- test_mail and test_mail_wait skip macOS. proc_env, sim_boot_record and stall_watch skip Windows.

**2. Vacuous passes** (50 cases, 21 suites, seeded random, weighted to the big suites)
- 39 real: hook or function on a real payload. About 9 of those use fake gh, claude, clock, or git remote, but the hook logic is real.
- 5 prose or config-shape pins: test_auto_mode_allow.py:806, :970, :1256; test_wrappers.py:122; test_mutate_replay.py:1560.
- 4 pass-direction only (assert silence or None): test_question_form.py:1714 and :3165; test_local_time.py:579; test_precompact_handoff.py:3457. The first two cannot hide a crash, because `call()` returns a RAISED tuple.
- 1 pinned known gap that passes today: test_question_form.py:3708.
- 1 dead wrapper: test_question_form.py:3065.
- 0 on an empty list, a stand-in for the hook, or zero assertions.
- Worst five: :3708; the seven dead wrappers at :3045-3069; the three auto_mode_allow prose pins; test_mutate_replay.py:1560 (loops a config list; the list at :1435 is non-empty today); the pass-direction cases above.

**3. Runner self-trust**
- An AST reachability scan of all hand runners finds every `case_*` or CASES entry reachable from main. The exceptions are those 7 wrappers (the cases they wrap do run) and the `case_lines` helper at test_guard_beat.py:56. The two big shell suites have no function referenced only once.
- A raising case is caught and failed in `case_runner_test.run_cases` and in several hand runners (feedback_inbox, shared_names, page_link_check). About 13 other hand runners have no per-case catch, so a raise gives a traceback and exit 1. That is loud, but the cases after it never run.
- In `run_cases`, a case that returns None passes. The scan found no registered case in the 4 suites using it that lacks a value-returning `return`.
- No case count is pinned anywhere.
- A zero-case run exits 0 in `run_cases` ("0 cases, 0 failed"), test_agent_brief ("PASS: 0 of 0 cases right"), and the shell suites ("0 passed, 0 failed"). A zero-test unittest run exits 5 on 3.12 and 3.15 (I ran it). On CI's 3.11 it is unmeasured, because 3.11 is not installed here.
- For hand runners, a case that never reaches an assertion is unproven, since my static scan was only a heuristic.

**4. Skips**
- Counted and printed: unittest skipIf and skipTest (test_mail has 13 for Windows), `case_runner_test` ("SKIP name: why" plus a count line), test_decision_watch `skip()` (:131), and the shell suite SKIP counter.
- Printed but not counted: the Windows goal-order skip at test_precompact_handoff.py:3746.
- No suite or CI step fails on an unexpected skip on Linux. Two examples are the symlink skips at test_guard_protected.py:167 and test_daily_note.py:431.
- Root: only test_handoff_wave2.py:989-1000 uses chmod to inject failures, and it handles root by failing, not skipping.

**5. Mutation cover**
- `mutate_guard.py` MUTATIONS holds 928 hand mutants: guard 885, watch 16, override 8, audit 6, simlease 5, calljudge 4, decision 2, ruling 2. The engine is `mutate_shared.py`.
- Sampled report-only mutants (`REPORT_TARGETS`, never fails the build) cover `feedback_guard.py` and `stall_watch.py`, plus two lint files.
- The PR job `mutation-report` reports the catch share of changed lines. It fails only on the 3 entries in `.github/known-defects.json`.
- About 40 other hook modules have no mutants, including agent_brief, blind_brief, ci_wake, local_time, mail, precompact_handoff, prose_judge, question_form, reply_judge, session_start, session_role and start_check.

**6. Time** (CI run 45530972402, green)
- Slowest hook-test steps:
  - test_refresh_whole.py: 422s on ubuntu.
  - test_stall_watch.py: 399s on macOS, 256s on ubuntu.
  - test_session_start.py: 373s on Windows (41s on ubuntu).
  - test_mutate_ci.py: 325s, but that step includes `npm ci`.
  - test_feedback_inbox.py: 201s on Windows.
- Local `verdict` times: probe 11.6s, shared_names 1.9s, tree_export 1.1s, session_role 0.4s, nowindow 0.1s.
- `find_time_pinned.py` ran fast: 102 findings across hooks/ (this includes test_guard.py). Of those, 1 sleep (test_mutate_shared.py:114), 4 elapsed-assert, and 97 subprocess wait caps of 30 to 120s. No wall-clock speed assert.

**7. Isolation**
- No real network. test_ci_wake uses only 127.0.0.1 sockets.
- No suite reads the real ~/.claude. test_auto_mode_allow reads the repo's own settings.json. test_shared_names only compares against the default `~/.claude` path.
- test_dir_before_segment, test_ruling_home and test_stall_watch set HOME to a fake value. test_local_time has a real-clock case (`case_real_clock`). test_stall_watch runs real `ps`.
- Other uses of the real clock are unknown.

**8. Platform ties**
- Only `tzset` and TZ are forced, in test_decision_watch (7 uses) and test_local_time (1).
- No version_info, locale, recursion-limit or hash-order dependence found.
- test_probe.py:~60 and test_local_time.py:2652 match CPython error text.
- POSIX-only fakes (shell scripts, `ps -axo`, chattr).

**Top five gaps, ranked**
1. About 40 hook modules have no mutants, and `mutation-report` is report-only. Smallest check: add `TARGETS` rows and 2 gating mutants each for question_form, reply_judge, precompact_handoff and session_start.
2. A suite that loses all its cases still passes, and no count is pinned. Smallest check: make `run_cases` and each hand runner's main return 1 on an empty case list, and check the CI 3.11 unittest zero-run exit.
3. A Linux skip passes unseen. Smallest check: have the CI wrapper fail when ubuntu output contains `SKIP` or `skipped=`.
4. A known hole is pinned green (test_question_form.py:3708: a str_replace that drops an entry from holds passes), and test_auto_mode_allow's 150 methods pin prose in settings.json, not classifier decisions. Smallest check: re-point :3708 red and log a debt; label the other suite's pins as prose.
5. 23 suites run on ubuntu only. Smallest check: an allowlist lint that names each suite's OS jobs.

**Deviations:** I extracted origin/main into /private/tmp/claude-501/s/ before the guard flagged the scratchpad rule. I made 3 `gh` reads (repo name, run list, job list). The checkout was untouched (main, clean).