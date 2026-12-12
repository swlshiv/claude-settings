# Refuter's report on the three picks for step:touched-tests-under-hang-stop

## Brief, word for word

C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\touched-tests-hang-stop-picks-for-refuter.md

## Plan, word for word

**Verdict: revise.** Two premises fail, and both change the acts. Q2's lean is wrong. Q1's lean is close, but there is a simpler route.

Extra parts in the brief: the lane's "Measured" notes, its "recommended" tags, and the "What to answer" framing. I judged the options and the lean on their own and treated the measurements as claims to check.

**Q2 (mutation bar): the lean fails.** `hooks/test_mutate_ci.py` is the "Mutation CI report fixture suite" (checks.yml:1409-1413). It is the suite whose 462-615 s quiet gaps are the stated reason for the bar (hang-stop.md:26). The 600 s default in `bin/ci-job` also skips any step whose command contains "mutate", for that same reason (`bin/ci-job`:199). The file also starts real `mutate_guard.py --changed` and `--known-defects` runs as child processes, on small fixture repos (test_mutate_ci.py:403-405). So by the record, the bar applies to this file. Pick (b) for that one file only, not for the whole job. Q2(b) as written ("the job keeps its cap and no stop") is too broad.

**Q1 (N): the lane misreads hang-stop.md:17.** All three silent files end in `unittest.main()`. Unittest prints a dot per test with no newline, and GitHub stamps log lines only at a newline. So the 1053 s, 290 s and 236 s gaps very likely end on a dot row. The record's rule leaves those gaps out (hang-stop.md:17, :37), and `bin/verdict` counts the dots as output. So the 2 x 1053 figure, 2106 s, has no basis.

Simpler route than the lean:
- Wrap each file in `bin/verdict`, with the existing 600 s (`HANG_SECONDS_DEFAULT`, `hooks/_nowindow.py`:35).
- Skip the wrap for any file whose path contains "mutate", reading `HANG_DEFAULT_SKIP` from `bin/ci-job`, not a copy of it.

This adds no new number and needs no measure before the build. The CPU measure the lean wants first becomes optional: it would only matter later, to lift the bar on `test_mutate_ci.py`. That measure is also a local suite run, and the brief says agents run no suite. I could not find that rule in the repo, so whether an agent may run it is unknown. The 600 s value is a constant the Sim Manager may pick. 2100 would be a new number that no outsider imposed and the owner did not pick, so it fails `outsider-fixed-numbers`.

**Q3 (Windows): the premise fails.** The pin reads only checks.yml (test_checks_step_scope.py:59, :1692-1698). It does not reach `lane-touched-tests.yml`. hang-stop.md:26 says Windows stops the same way. Lane lint already uses the stop on Windows. Nothing in hang-stop.md bars it on Windows; only the pin's error text says Windows steps keep their job cap. If the Windows runner refuses the Job Object, the record says that never causes a stop, so the stop simply stays off. The owner's 14:11 approval was to add this job to the hang stop, which covers all three legs. So wrap all three legs (b). No ruling on the pin is needed. That makes the lean's planned question to the owner unnecessary. Deciding whether the pin itself is stale is separate work.

**Job cap: this is the one item that needs the owner.** Keeping 60 min matches hang-stop.md:27. But that line is the consultant's reading, and the owner's 11:46 words challenge exactly this cap. A simpler route: drop the job's `timeout-minutes`. GitHub's own 360-minute limit would then be the net. It is already an outsider row in `hooks/limits.json` (`github-job-minutes`), and no test pins a job cap in this workflow. The cost: a busy loop that never stops could burn up to 6 hours of runner time. That stakes a rule (hang-stop.md:27) and possibly money, so it is the owner's pick. Until he picks, 60 stays as the lean says.

**Gaps in the plan:**
- Set `VERDICT_FULL_LOG=1`, as the six wrapped checks.yml steps do (hang-stop.md:23). Without it, a passing file's output disappears from the CI log.
- The loop turns exit 124 (HANG) into a plain "FAIL" (lane-touched-tests.yml:183). It should print HANG.
- The edit lands three times, once per leg (:165, :212, :257).

Files:
- C:\Users\ShivamSemwal\Clones\claude-settings\docs\decisions\hang-stop.md
- C:\Users\ShivamSemwal\Clones\claude-settings\.github\workflows\lane-touched-tests.yml
- C:\Users\ShivamSemwal\Clones\claude-settings\.github\workflows\checks.yml
- C:\Users\ShivamSemwal\Clones\claude-settings\lint\test_checks_step_scope.py
- C:\Users\ShivamSemwal\Clones\claude-settings\bin\ci-job
- C:\Users\ShivamSemwal\Clones\claude-settings\hooks\test_mutate_ci.py

One mistake of mine: I put a stray `/tmp` redirect in a read command. The guard `readonly-shell-write` refused it, which is the guard working as built.
