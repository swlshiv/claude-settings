# Pass load plan (Plan agent, 10:05 CST Dec 1, 2026)

## Task brief (word for word)
Task: plan where the load of a ready pass (`merge <n> --ready`) is limited on a session's machine, in swlshiv/claude-settings. Read only. No build.

Outcome the owner wants: several lanes can run ready passes and lint runs without stalling the machine, limited by one shared mechanism he already has, never by a guessed count. His words, 09:05 CST Dec 1, on a per-machine pass lock file a lane built on the Sim Manager's word: "we've never done this scenario before and things hvae moved fine in the past, there's plenty of other repos doing work as well, wans't that a bad read? and wouldn't it just be load brake related stuff and/or part of the git lease scenarios? this file lock doesn't seem like something i opted in for". 09:56 CST Dec 1, on "have the brake check at a pass's start": "i'd just need a more thought out plan to consider first". Earlier: "one shared sort of system"; "Agents wait in queue" (10:33 Nov 24); "i'm fine with counting from cpus" (14:30 Nov 23).

Read first (do not paste them back):
- C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\load-no-brake-refusal.md, cpu-queue-plan.md, cpu-queue-refuter.md (same folder)
- Lane notes in C:\Users\ShivamSemwal\AppData\Local\Claude-Data\claude_pzs8sxrjxfjjc\side-session-notes\local_cb618494-6d72-432c-b078-37e33b67a146\ : lane-worker-brake-and-queue-reads.md, two-pass-measure.md, cpu-queue-v2-plan.md (if present)
- In C:\Users\ShivamSemwal\Clones\claude-settings (main; read, never switch branches): hooks/guard_load_brake.py, hooks/guard_stream.py (the lint-start matcher near line 250), hooks/compile_queue.py (the Windows no-op near line 903), merge/merge.py `run_ready_checks` and `ci_job_run`, bin/ci-job, decisions machine-load-brake, lease, lanes-run-no-full-ci-job, hang-stop. PR 4111 (CPU queue step 1, merged 919446a99f) logs CPU per run. PR 4130 (parked draft) holds the unwanted lock.

Measures so far: four passes at once on this Windows PC stalled (3 of 17 rows started, none finished after 44 to 51 min; cause unmeasured); one pass alone 987 to 1,500 s, holding memory at 82 to 88% and CPU at 100%; two at once: one finished in 2,408.9 s. The brake reads memory and free disk only and never gates `merge --ready`.

Rulings as arguments (flag any that looks stale): a plan never caps lanes by a guessed number, the load brake decides (rule parallelism-no-guessed-lane-cap); watching must cost less than what it watches, with the cost stated; local and cloud sessions behave alike; a repo changes to fit a shared tool, never the tool to fit a repo; one home per capability; sessions install from the `stable` branch.

The plan states: premises (each marked measured, read, ruling or assumed, with source); two or three routes (at least: the brake gates a pass's start; the CPU queue carries pass rows, with what Windows support needs; do nothing but shrink the pass), each with what it costs per call, what it would have done in the four-pass stall, and what it departs from on main; the lanes to build the recommended route, red tests first, with the one bounded proof command each; what must be measured before any build; owner questions in his form (Goal, Problem with its stake, Based on, Departs from, options each with Gain and Lose, a recommendation), only where a ruling changes.

Report cap: 70 lines.

## Plan (word for word)
# Plan: where a ready pass's load is limited (read only, 10:05 CST Dec 1)

**Done.** Read the three group plans, the lane notes, the brake, the lint matcher, the queue, `ci_job_run`, `pre_ready_rows` and two decisions on main 919446a99f. Nothing was built or changed.

## Premises
1. **Measured** (two-pass-measure.md): the second pass sat at 3 rows for 35 min with memory at 75 to 82% and CPU at 99 to 100%. Memory never reached the 95% full point.
2. **Measured** (brief): four at once stalled at 3 of 17 rows; one alone takes 987 to 1,500 s at 82 to 88% memory and 100% CPU; of two, one finished in 2,408.9 s.
3. **Read**: the brake reads memory and disk only (guard_load_brake.py:108). CPU was dropped by ruling on 2026-10-25, and "No other call reads load" (machine-load-brake.md:20).
4. **Read**: the lint-start matcher counts background starts of `--lane-lint` and `ci-job --lint` only. `merge --ready` is exempt from the foreground refusal (guard_stream.py:1600) and is never read.
5. **Read**: a ready pass runs its ci-job steps one at a time (bin/ci-job:1807, workers are 1 without `--lint`). So 100% CPU on 24 CPUs comes from inside the suites. This conflicts with the lane note "14 rows started".
6. **Read**: the queue is a no-op on Windows (compile_queue.py:904). Its byte lock exists (:243-268); its store does not. Slots are max(3, cpus//4), which is 6 on this PC.
7. **Read**: nothing in bin/ci-job, merge.py, cheap-lints or verdict calls the queue, so PR 4111 logs no CPU for any pass yet.
8. **Read**: `stable` is 7988da71fe and lacks 919446a99f, so no session has PR 4111 installed.
9. **Read**: the 4-per-CPU lint gate reads `os.getloadavg` (merge.py:4125), which Windows lacks. "No check holds this rule yet" (lanes-run-no-full-ci-job.md:29).
10. **Ruling**: no guessed lane cap (CLAUDE.md:42); "one shared sort of system"; "Agents wait in queue"; "i'm fine with counting from cpus".
11. **Ruling, relayed** (cpu-queue-plan.md:3): owner "approved" one CPU limit for all heavy work on Nov 29. I did not see his own words.
12. **Assumed**: the stall is CPU contention. Both stalls stopped at row 3, which could instead be one row hanging on a shared cache or lock.

## Routes
| | A: brake gates a pass's start | B: CPU queue carries passes | C: shrink the pass only |
|---|---|---|---|
| Where | In `pre_ready_rows`, next to `refuse_full_disk`, so foreground, cloud and cheap-lints are covered | `ci_job_run` wraps ci-job in `compile-queue run --work ready --` | Clash-first PR, agent-file text, scoped rows (15a) |
| Cost per call | One memory read and one `statfs`, no process | 0.6 s per queued run on the Mac, a 1 s poll while waiting; Windows unmeasured | None |
| In the four-pass stall | No stop: memory was under 95%, and four starts seconds apart all read low | No stop at 6 count slots; one at a time only if a pass's measured weight fills the budget | Four still run at once; effect unmeasured |
| Departs from main | "merge itself reads the disk floor only, never memory"; it refuses, it does not queue | "The queue holds compiles only" (machine-load-brake.md:17); Windows no-op; needs Windows store and CI step | Nothing |

Route A at the busy point (85%) would flap, because one pass alone holds 82 to 88%. That is a one-pass cap by accident.

## Recommendation
Do C now, measure, then build B. Do not build A: the measures say it would not have fired.

## Measure before any build
- **M1.** Which row is row 3 or 4, and does it hang alone under a second pass? Read both stalled verdict logs. This decides premise 12.
- **M2.** CPU-seconds, average cores and peak memory of one pass on this PC, with main's queue: `python hooks/compile_queue.py run --work ready -- python merge/merge.py <n> --fast-checks`, then `compile-queue waits`. Watch for `cpu_src=floor`, which is only a lower bound.
- **M3.** The same for two at once, with a 5-minute memory and CPU sample, to see whether time doubles or worse.
- **M4.** The cost of a queued run of `true` on Windows, once the store exists.

## Lanes for B (red tests first through `bin/red-run`; exact test names to confirm)
1. **Windows store.** Step G of cpu-queue-v2-plan.md; remove the no-op at :904; add the Windows CI step (needs a Sim Manager slot).
   - Red: a second run waits at a full budget on Windows.
   - Proof: `python bin/ci-job checks-windows-rest --step "<compile queue step>" --base origin/main`.
2. **Weight from measured CPU.** Budget is the CPU count; a kind's weight is its logged average cores, with no table of guessed values.
   - Red: a weight-w run waits at budget minus w plus 1; a dead holder frees w.
   - Proof: `python -m unittest hooks.test_lease -k weight`.
3. **`ci_job_run` takes the slot.** The wait sits outside `LINT_SECONDS`; a no-slot timeout exits 3 or higher, so it is never a liftable unknown (refuter, merge.py:3856-3862). A nested run takes nothing.
   - Red: two passes at budget 1 run in order.
   - Proof: `python -m unittest merge.test_lane_lint -k slot`.
4. **Records.** machine-load-brake.md:17, lanes-run-no-full-ci-job.md:29 and the ready-checks cost, and lease.md.
   - Proof: `python bin/ci-job checks --step "Rules and records move together" --base origin/main`.
5. **C, text only, any time.** Replace "in seconds" in agents/builder.md:66 and agents/test-author.md:24; land the clash-first PR.

## Rulings that look stale
- "The load brake decides" names a brake that cannot see CPU. After Nov 29 the queue is the CPU decider, and no record says so.
- "Counting from cpus" as built gives 6 slots here and would have admitted all four passes.
- The 4-per-CPU gate cannot hold "local and cloud alike": Windows has no load average.
- "Every ready lint at once ... no count cap" (Nov 18) names `--lane-lint`; whether it reaches ready passes is unruled.

## Owner question (one; the only ruling that changes)
- **Goal:** several lanes run ready passes and lints without stalling the PC, limited by one mechanism you already have.
- **Problem:** nothing limits passes today. Stake: four at once lost 44 to 51 min each, and a second pass more than doubles the first.
- **Based on:** your Nov 29 "approved" on one CPU limit (relayed), "Agents wait in queue", "counting from cpus", and the two-pass measure.
- **Departs from:** "the queue holds compiles only", and the Nov 18 "run every ready lint at once".
- **a. Passes wait in the CPU queue, weighted by measured CPU (recommended).** Gain: one home, waits instead of refusals, same on Mac and Windows. Lose: three lanes of build, and a pass may wait 16 to 40 min behind another.
- **b. The brake reads memory at a pass's start.** Gain: one small change. Lose: it would not have stopped either measured stall.
- **c. Shrink only.** Gain: no build. Lose: the stall can repeat.

**Deviations.** I did not open PR 4111 or PR 4130 on GitHub (no gh call was briefed); I read their notes and main. hang-stop.md and lease.md were only skimmed.

**Next.** Run M1 first: if one row hangs, the fix is that row, and B drops in priority.

### Critical Files for Implementation
- C:\Users\ShivamSemwal\Clones\claude-settings\hooks\compile_queue.py
- C:\Users\ShivamSemwal\Clones\claude-settings\merge\merge.py
- C:\Users\ShivamSemwal\Clones\claude-settings\bin\ci-job
- C:\Users\ShivamSemwal\Clones\claude-settings\docs\decisions\machine-load-brake.md
- C:\Users\ShivamSemwal\Clones\claude-settings\docs\decisions\lanes-run-no-full-ci-job.md

Note (added after the plan; the plan text above is unchanged): Premise 9 line 35 is false. See decision lanes-run-no-full-ci-job: every ready lint runs at once; `mutate_load_per_cpu` in merge/merge.py sizes mutation caps only, there is no lint gate that reads `os.getloadavg`.

## Refuter verdict (10:09 CST Dec 1): revise (Sim Manager's summary; the full text is in the session transcript)
- P1 and P12 fail: the "second pass sat at 3 rows" was the sampler reading the dead first run's log; the retry passed in 2343.2 s; two at once did not stall (two-pass-measure.md:18, :35). Only the four-pass stall is real, cause unknown.
- The stake "a second pass more than doubles the first" fails: 1500.9 s alone, 2408.9 s with a 16-minute overlap, 1.6 times.
- P5 unknown: CPU was 99 to 100% with one pass alone; process counts are machine-wide.
- Route A: "memory was under 95%" has no source (the brake denied 3 calls at 08:07 Dec 1 at 95.3 to 95.5%); `refuse_full_disk` is called only from `lane_lint` (merge.py:4473), so a ready pass has no disk floor either.
- P11 understated: route 6a (owner, 11:01 CST Nov 30) already routes heavy work through the queue with a Windows lock (cpu-queue-windows-plan.md:3); lane 1 re-plans cpu-queue-v2-plan.md step G; lane 2's weights were dropped earlier unless step-1 data shows kinds differ, and a pass weight near 24 of 24 CPUs is a one-pass cap again.
- Simpler route: do C (text fixes, clash-first PR) and M1 now; M2 and M3 through the existing queue log on Windows; bring the owner question only after M1 to M3, on route 6a's open picks (9a, 9b, 8c). If B is still needed it is the lanes already planned plus one wrap in `ci_job_run`.
