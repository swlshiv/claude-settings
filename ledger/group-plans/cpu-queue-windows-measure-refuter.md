# Refuter verdict on the Windows measure pick for the CPU queue (returned 21:59 CST, word for word)

**REVISE.** Take (b) once, on the logging path that already exists. Then do Step 2. Keep Steps 4 and 6 in the plan's own order (F6).

Extra parts of the brief: the "Check against main" questions steer toward (b) ("is it then the simpler route"). I judged without that steer. I read the ruling's wording as a list of acts, not an order, so it does not favour (a).

**Premises**
- **Windows already has a logging-only path: holds.** In hooks/compile_queue.py `cmd_run` (around :894-913), `noop = queue_off() or on_windows()` sends every Windows run to `skip`. It runs CMD at once and logs `work=`, `cpu_s=` and `wall_s=`. The exit code is CMD's own: 127 if it cannot start, 128+N on a stop (`run_cmd`, around :783-826). bin/verdict also uses 127 (bin/verdict:279). The disk check comes after the skip. The sim-boot refusal comes before it, but needs the words `simctl` or `xcodebuild`.
- **(a)'s "log only, never hold" mode is new: fails as stated.** It is new code in ci-job and verdict, with its own tests, and it is rebuilt once Step G's store lands. Two builds of one feature.
- **Step 4 "in process" can use the Step 1 meter: fails.** `CpuMeter` sees processes that escape the job only through `look()`, and only `run_cmd`'s 0.25 s wait loop calls it. An in-process ci-job has no such loop, so an escape would log as `cpu_src=job`, an undercount that reads as exact. A fix needs a tick thread, or ci-job re-running itself under compile-queue (one more Python start). Either way the cost is a process-list snapshot every 0.25 s, about 2,200 per ~550 s lint run (merge/merge.py:207). That cost is unmeasured.
- **Step 6 can pick its heavy kinds first: fails.** F5 says Step 1's log decides the heavy list. Building Step 6 to get that log is circular. ci-job also runs every step through verdict (bin/ci-job:1209). On the skip path no `COMPILE_SLOT_HELD` is set, so a nested run is not seen as nested. Each suite inside a ci-job run would add one Python start and its own log line. That cost is unmeasured.

**Simpler route: (b)**
- It needs no edit to ci-job or verdict, and the data lands in the same log that `waits` reads.
- It is about 1 hour: `merge --ready` and `merge --lane-lint` both just run ci-job, so they are one work type. 5 serial ci-job runs at ~550 s each take about 46 min, plus the suite types.
- Run them serially at idle. Under contention, cores per run drop, C reads low, and N comes out too high. So (b) gives a cleaner C than (a)'s traffic.
- It gives up a measure of real traffic. Steps 4 and 6 still get that later, in plan order.

**Merge-verdict risk (exit 3)**
- (b): none, since no code changes.
- (a) with no count never waits, so no exit 3.
- But under (a), any queue fault inside ci-job exits 1. merge.py `ci_job_run` (:3980-3988) reads 1 as `fail` "(no FAIL line read)", a false FAIL. Under Step 6, compile-queue's own exit 1 (fault) or exit 2 (refusal) would become the step's verdict.
- Gap, for either route: add the rule "a queue fault never changes ci-job's or verdict's exit code" to Steps 4 and 6.

**Blocking unknown, under (a) or (b)**
- On this PC the WindowsApps `python3` alias is first on PATH in Git Bash (`which -a python3`).
- A program started through it runs outside the job, so the run logs `cpu_src=floor`. `waits` leaves `floor` runs out of CPU and cores (compile_queue.py docstring :50-53).
- ci-job's suite steps are bare `python3 <folder>/test_*.py` lines (bin/ci-job:24), and I found no PATH fix in ci-job. Every suite run could log `floor`, and Step 2 would get no data either way.
- Whether this happens is unknown. Precondition for (b): run each command with an explicit interpreter (for example `C:/Python314/python`), then confirm that `waits` counts the runs and does not list them as `floor runs N`.

**Simplest route:** run the alias check first. Then do (b): 5 or more idle, serial runs per work type, through `compile-queue run --work <label>`, using the labels Steps 4 and 6 will log later. Then Step 2. Then G, 3, 4 and 6, with the exit rule above.

Files: C:\Users\ShivamSemwal\Clones\claude-settings\hooks\compile_queue.py, \bin\ci-job, \bin\verdict, \merge\merge.py (all read on origin/main).
