# CPU queue plan (machine lane, Plan agent opus, 12:39 CST Nov 29)

Brief: Sim Manager feed 12:21 CST Nov 29 (owner "approved" 12:20 on option a: one CPU limit for all heavy work). Refuter: cpu-queue-refuter.md.

The plan is ready: route every heavy run through the one compile queue, but change it first. As built, 3 count slots would starve lanes once lint, tests and ready passes join.

**Premises** (holds / fails / unknown)
1. [record] PR 4045 (4622ffe798, the compile queue) is on main. Cells live in leases.json under the sim-lease flock, and slots are max(3, cpus//4): **holds**. compile_queue.py:15, 36-37, 104-109.
2. [code] sim-test, ios-ship and the Makefile template call the queue: **holds**. sim-test:316, ios-ship:80, Makefile.tmpl:10,23,29.
3. [log] Bare `swift test` and `xcodebuild` skip the queue: **holds**. 56 bare runs, 263 wall-min, 06:00-12:30 today.
4. [owner, relayed] "5 ready passes drove load to 182 at 09:13": **fails in part**. The logs show 7 ready passes alive at 09:11-09:13, a lower bound. Load 182 is in no log (unmeasured).
5. [record] The brake reads memory and disk, never load: **holds**. guard.py:2703; machine-load-brake "How it reads". guard.log is `~/.claude/guard.log`, not `state/`. It has 0 load-brake lines since Nov 21.
6. [code] Nesting, takeover by pid and start time, and FIFO exist: **holds**, with one hole. Past 16 waiters a run waits with no ticket and FIFO is lost (WAITER_CELLS=16, compile_queue.py:74, 17-19).
7. [plan] "Compile slot first, then the sim lease" (compile-queue-design.md:20): **fails**. sim-test takes the lease at :257 and the slot at :316.
8. [code] Ready passes fan out into lint workers: **fails**. pre_ready_rows passes no `--lint` (merge.py:5822), so it runs with 1 worker (bin/ci-job:1760).
9. [measure] Cost: a flock takes 23 ms and bin/lease about 0.8 s: **holds** (refuter file :21-23). A queued run of `true` costs 0.6 s wall (compile_queue.py docstring, "Cost per run").
10. [owner] "One shared brake and lease" (Nov 24): **holds** as an argument. "Agents wait in queue" has no repo home (machine-load-brake, Full only).
11. [owner] Watching costs less, and no guessed cap: **at risk**. Each poll starts one `ps` per live holder or ticket (sim-lease:95-97), so 20 runs at once means about 200 `ps` per second.

**Measures** (06:00-12:20, wall time from verdict headers and mtimes; nested ci-job steps dropped)
- Runs that would queue: 277 test, 89 compile/sim, 57 ready, 2 lane lint. The log has had `waited=0` every run, 3 slots at most in use.
- CPU-seconds and peak cores per kind: **unmeasured** (logs hold wall time only).
- FIFO replay, by limit (runs waiting past 540 s / longest wait / most waiters):

| Limit | Past 540 s | Longest | Most waiters |
|---|---|---|---|
| count 3 (today's slots) | 366 | 99 min | 95 |
| count 6 | 11 | 15.5 min | 15 |
| count 8 | 0 | 8.2 min | 9 |
| 15 units; compile 2, lint 2, ready 1, test 1 | 0 | 3.5 min | 5 |
| same, with today's 3-compile cap kept | 9 | 16 min | 11 |

**Picks**
- Weighted units, with budget = cpu_count. The weights are one table; all 1 makes it a plain count. Reason: count 3 starves, and count 8 lets 8 compiles fill 15 CPUs. The starting weights fit the replay, but CPU use is unmeasured; Step 1 sets them from data.
- Strict FIFO stays. Ready and lane-lint attach once per ci-job run, never per step (397 steps ran this morning).
- A nested run never waits, so no run holds a slot while it waits for another.

**Steps** (tests red first through `bin/red-run`, test-practices P2)
1. **Measure.** Add `kind=`, `weight=` and `cpu_s=` to the queue's log line, from `os.wait4` rusage (no new process). `compile-queue waits` prints CPU-s and average cores per kind. By hand, run `/usr/bin/time -l` on one ready pass, one lane lint, one Degen `swift test` and one unittest suite.
   - Files: hooks/compile_queue.py (`run_cmd`, `write_log`, `cmd_waits`).
   - Tests: the log line holds `cpu_s` (P1).
   - Risk: does macOS rusage count grandchildren? Unmeasured; a case proves it.
2. **Weighted budget and no waiter cap.** In SimLeaseStore, a take checks under one flock that the live weights plus the live device leases fit the budget. Tickets move into leases.json with no 16 cap. One batched `ps -o pid=,lstart= -p a,b,…` per poll, as a new many-pid function in sim-lease. Add a context-manager API `slot(kind)` for in-process callers. GitStore stays count-only.
   - Files: hooks/compile_queue.py, bin/sim-lease.
   - Tests: a weight-2 run waits at 14/15; the 17th waiter keeps FIFO; a held device lease counts; a dead weight-w holder frees w; a nested run takes nothing; one `ps` per poll (red on main); an injected clock (P5).
   - Measure: rerun the replay on Step 1's data.
3. **Lock order in sim-test.** Take the slot before the lease. Wrap lease, boot and test in one queue run; the inner xcodebuild becomes nested. A `--hold` run is covered by its device lease (Step 2).
   - Files: bin/sim-test.
   - Tests: lint/test_sim_test.sh, a slot holder never waits on the lease (red on main, :257 before :316).
   - Risk: a slot is held during a boot wait. This must land before Steps 4-5, which create slot holders that call sim-test.
4. **ci-job.** Top-level `main` takes a slot around the step loop only: lint kind under `--lint`, else test kind. This covers ready passes, lane lint, merge lint and direct runs with no merge.py edit (merge.py:3845, 5812-5822).
   - Files: bin/ci-job.
   - Tests: two concurrent runs at budget 1 run in order; a nested run takes none.
   - Risk: lane_lint runs the head's own ci-job (merge.py:3838), so old heads escape until they merge main.
5. **merge.py** (after PR 4105, on a Sim Manager slot). `ci_job_run` takes the slot (safe nested). The mutation run takes weight from `MUTATE_JOBS`. The ready pass's git and GitHub reads stay outside the slot.
   - Tests: merge/test_lane_lint.py, the mutation run waits at a full budget.
6. **verdict.** Queue only what one classifier in compile_queue names: `heavy_kind(argv)`, walking `sh -c` the way `sim_commands` does. A cheap text pass comes first, so other verdict runs keep today's cost.
   - Files: bin/verdict, hooks/compile_queue.py.
   - Tests: `verdict sh -c "cd x && swift test"` queues and `verdict git status` does not (P11).
7. **Bare-compile guard** (after PR 4105, on a guard slot). Refuse bare `swift build|test` and non-sim `xcodebuild`; the remedy is `compile-queue run --`.
   - Out of reach: `make native-check` inside make. Degen's Makefile adopting the template targets is another repo, so ask first.
8. **Records**, rewritten in place with each step:
   - machine-load-brake: Full only; the queue is the CPU limit.
   - lease: the carve-out covers the queue's heavy work.
   - sim-lease-tool: lock order and device weight.
   - lanes-run-no-full-ci-job: the K30 gate, if its text says what I think (unchecked).
   - ios-apps SKILL: the one-build rule.

Merge each step on a clean head with a green run or a lane-lint PASS (merge-practices M3); a fix to a finding gets a fix check (M6). Order: 1, then 2, then 3, then 4 and 6 together, then 5 and 7 after PR 4105 and the slot.

**Answers to the brief**
- **Q1 What joins:** ci-job runs (lane lint, ready, merge lint), test suites, swift and xcodebuild, and mutation runs.
  - Stays out: git, reads, plain verdict runs, ios-ship export, and the 355 unclassified runs (376 min). Unwrapped runs escape.
  - Depends on the Sim Manager slot for merge.py and the guard files.
- **Q3 Deadlock:** no run waits while it holds a slot, plus the lock order fix in Step 3.
- **Q4 Simulators:** each live device lease counts against the budget. Sim-lease's own load bars stay (sim-lease:65-67), as today.
- **Q5 Brake:** unchanged, memory and disk only. K27 (a per-host config file): not covered, env only.
- **Q6 Platforms:** Mac is covered.
  - Windows: **not covered** (a no-op in `cmd_run`). A later slice could use `msvcrt` or git `update-ref` (229 ms, unmeasured on Windows).
  - Local Linux: **not covered** (sim-lease `is_noop`).
  - Cloud: no-op by design.
- **Q7 Cost:**
  - Measured: 0.6 s per queued run.
  - Unmeasured: an in-process take.
  - After Step 2: one `ps` per poll.
  - Files: the log line and leases.json.

**Deviations**
- The weights are fitted to the replay, not to measured CPU.
- The replay keeps run times as they were under today's contention.

**Input Needed** (none blocking)
- Departs from: ci-job lint workers, min(cpus, 4) on main. The plan sets them from the slot weight (2).
- Departs from: `MUTATE_JOBS` uses all CPUs on main. The plan sets it from the weight.
- Departs from: main caps compiles at 3. Under the budget, up to 7 can run, or 3 if the cap is kept, which gives 9 waits past 540 s in the replay.
- Unknown: does a no-slot timeout from ci-job read as an unknown the lint can lift (`ci_job_run`, exit 2)? It must not; a refuter or the reviewer should check.
- Should "compile queue" keep its name now that it covers all heavy work? A rename would be a new glossary term.

**Next:** the plan goes to its refuter. I stopped nothing and started nothing.

Files read: /Users/shivinate/Developer/claude-settings-group-plans/load-no-brake-refusal.md, /Users/shivinate/Developer/claude-settings-group-plans/compile-queue-design.md, /Users/shivinate/Developer/claude-settings-group-plans/compile-queue-home-refuter.md, /Users/shivinate/.claude/state/compile-queue.log, /Users/shivinate/.claude/guard.log