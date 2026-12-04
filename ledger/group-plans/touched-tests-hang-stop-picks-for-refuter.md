# Three picks for a refuter: step:touched-tests-under-hang-stop

Repo: swlshiv/claude-settings (checkout C:\Users\ShivamSemwal\Clones\claude-settings, read origin/main; write nothing; run no suite, no cheap-lints: the owner's rule for every agent).

## The question

The owner ruled (14:11 CST Dec 4, 2026, on option 99a: "split to 3 shards now, and add this job to the hang stop as a second step"): "approved". Earlier, 11:46 CST, on the job's 60-minute cap: "who allowed this cap ? i thought we lifted all caps on loads we know how to determine have hung?". The split merged as PR 4298. The lane that builds the second step measured first and needs three picks before it builds. Records: docs/decisions/hang-stop.md (the ruling "no arbitrary time limits, only hangs", 2026-11-23 10:49 CST; N 600 s; line 17 sizes N at 2 x the longest silent gap that does not end on a dot row; line 26 bars the stop on mutation steps and says Windows stops the same way through a Job Object; "Job caps stay as the last net"), docs/decisions/ci-job-caps.md, docs/decisions/outsider-fixed-numbers.md (which numbers may stop a run).

## The lane's message, word for word

step:touched-tests-under-hang-stop: measured, not built. Three picks are needed first.
Measured (Explore agent, run 47372062971 logs; notes in my scratchpad shard1.log and shard2.log):
- The job does not run through bin/verdict and sets no VERDICT_HANG_SECONDS. Each file runs `"${cmd[@]}" "$1"` at lane-touched-tests.yml:167-174 (Windows), :214-219 (macOS) and :259-266 (Linux). The only cap is the job's 60 min at :121.
- Longest output silences inside one file:
  - hooks/test_mutate_ci.py: 1053 s (prints nothing until it ends; it passed).
  - lint/test_report_guard.py: 290 s.
  - skills/roadmap/test_build.py: 236 s.
- Between files: 455 s before test_checks_never_raise.py, cause unknown.
- CPU during those silences: unmeasured.
- So run 47372062971 had no hang. Its shard was cut while working, and a hang stop would not have saved it; the 3-shard split (PR 4298) is what fixes that.
Picks (record lines cited):
Q1 N for this job. hang-stop.md:17 sizes N at 2x the longest non-dot silence. Here that is 2 x 1053 = 2106 s, or 911 s if test_mutate_ci counts as a mutation step and is left out (Q2).
  - (a) recommended: VERDICT_HANG_SECONDS 2100 for this job. Gain: no busy file is cut, by the record's own rule. Lose: a real hang takes 35 min to stop.
  - (b) 600, leaning on the CPU read. Gain: fast stop. Lose: it rests on CPU staying active in a silent test, which is unmeasured, and departs from hang-stop.md:17.
Q2 Mutation bar. hang-stop.md:26 bars the stop on mutation steps.
  - (a) recommended: test_mutate_ci.py is a test of the mutation tooling, not a mutation run, so the bar does not apply. N then follows Q1.
  - (b) it counts, so the job keeps its cap and no stop.
Q3 Windows leg. lint/test_checks_step_scope.py:1692-1698 keeps Windows CI steps on their job caps.
  - (a) recommended: wrap the Linux and macOS legs only, and leave Windows on its cap.
  - (b) wrap all three, which needs a ruling on that pin.
The job cap number stays unbuilt until you name one, as you said.

## The Sim Manager's lean (not an owner ruling; refute it)

- Q1: neither as written. A hang by the record is no output byte AND no CPU advance. A file that is silent for 1053 s while it computes is not a hang at N = 600 if its CPU advances, so 600 may already be safe; but that is unmeasured. Lean: keep N at the record's 600 (one number, no new fixed number that stops a run), and make the build's first act a measure that test_mutate_ci.py's process tree shows CPU advance through its silence under bin/verdict (a local run with VERDICT_HANG_SECONDS=600). If it does not, fall back to (a) with the number derived in the record from the measure, not typed as a new constant in two places.
- Q2: (a). It is a test file about the tooling; say whether it starts real mutation runs as children (if it does, the bar's reason, long silent busy children, applies and Q1's measure decides).
- Q3: the owner's words are "all caps on loads we know how to determine have hung"; the record says Windows stops the same way. The pin at test_checks_step_scope.py:1692-1698 may be a stale consultant-era limit. Lean: (a) for this PR, and bring the Windows leg to the owner as one question with the pin named, unless you find the pin's reason is gone and a ruling already covers it.
- The job cap: stays at 60 minutes as the last net in this PR (no new number); with 3 shards the measured shard time is the lane's to state.

## What to answer

For each of Q1, Q2, Q3 and the job cap: does the lean hold against the records and the code, is there a simpler route, and which part truly needs the owner's word (a rule, money, or an act that cannot be undone) and which is a reversible constant the Sim Manager may pick. 25 lines or fewer.
