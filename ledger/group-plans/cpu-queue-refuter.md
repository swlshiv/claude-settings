# CPU queue plan: refuter (opus, 12:43 CST Nov 29)

Plan: cpu-queue-plan.md. Brief: Sim Manager feed 12:21 CST Nov 29.

**Verdict: revise.** The plan's own pick does not stop the 09:13 overload it cites, and it picks weights before the measurement the brief puts first.

Extra parts in my brief: two sample simpler routes, a list of claims to check, and the question on wall-time weights. I checked the claims as premises and judged the plan on its own text.

**Premises, read on origin/main 8f4b11f25c**
1. Compile queue (PR 4045) is on main, max(3, cpus//4) slots: holds. `hooks/compile_queue.py:104`. Only 3 slots were ever used: `~/.claude/state/compile-queue.log`, 48 runs, all waited=0.
2. sim-test, ios-ship and the Makefile template call the queue: holds. sim-test:316, ios-ship:80, Makefile.tmpl:10,23,29.
3. Lock order "slot first, then lease" fails in the code: holds. sim-test takes the lease at :257 and the slot at :316.
4. "7 ready passes alive at 09:11–09:13": fails. The verdict logs in $TMPDIR (birth and mtime) show 9 alive from 09:12:35 to 09:12:47, and 10 started between 09:05 and 09:09.
5. A ready pass runs lint with 1 worker: holds. merge.py:5818 passes no `--lint`, and ci-job:1760 then uses 1 worker. So the load came from many ready passes at once, not from fan-out inside one pass.
6. 16-waiter cap: holds. compile_queue.py:74, docstring :19.
7. The brake reads memory and disk only: holds. guard.py:2703. guard.log has 100 load-brake lines; the last is from Nov 21.
8. `MUTATE_JOBS` defaults to all CPUs: holds. hooks/mutate_shared.py:200-206.
9. Flock costs 23 ms; a queued run costs 0.6 s: holds. compile-queue-home-refuter.md table, and the compile_queue.py docstring.

**Clashes with the plan**
- The brief says to measure CPU per kind before choosing a count or weights. The plan picks weights first and measures in Step 1. Step 1 should gate that pick.
- The weights are fitted to wall time, so they are a guessed cap in disguise. The replay counts waits under today's contention, which reached load 182. A limit with 0 waits there lets that load happen again.
- With ready at weight 1, the 9 ready passes at 09:12 use 9 of 15 units and all start. The weighted pick would not have changed the incident the brief names.
- The plan rejects count 8 because "8 compiles fill 15 CPUs". Its own budget lets 7 compiles run (its Input Needed list says so). That reason does not separate the two options.
- Budget = cpu_count suggests weight ≈ cores used, but a compile weighs 2 when a compile uses most cores. Step 1 data will likely change every replay row.
- No row of the replay measures how usable the Mac stays (load or peak cores). Each limit's load is unmeasured, so the outcome is unproven for every option.
- Step 3's test says "a slot holder never waits on the lease". But slot-first makes the slot holder wait on the lease, and the plan's own Risk line says so. The test should be "a lease holder never waits on a slot".
- Step 2 counts each live device lease against the budget, and Step 3 wraps the lease in a queue run. A plain sim-test would then count twice, once for its slot and once for its lease. A `--hold` lease that sits idle for hours would hold budget. The plan says neither.
- The plan's open unknown has an answer in the code. merge.py:3856-3862 maps exit 1 to fail, 2 to unknown that a flag can lift, and anything else to unknown that cannot be lifted. A no-slot timeout inside ci-job must exit 3 or higher. Exit 1 gives a false fail. Exit 2 lets a lint be lifted: a safety hole.
- The brief names K30 (`lane-lint-load`, README.md:72). The plan answers it as "unchecked" and points at a different record. Q5 is not answered.
- Step 5 takes a slot in `ci_job_run`, which Step 4 already covers through ci-job's own main. Its only extra cover is old heads and the mutation run, so scope Step 5 to those two.
- Moving tickets and dropping the 16-waiter cap is not needed at count 8: the replay's peak is 9 waiters. Drop it unless Step 1 data shows bursts above 16.
- The batched `ps` function is more than needed. Each waiter can keep the start time per pid in memory and use `os.kill(pid, 0)` each poll. `ps` then runs only for a new pid, with no new function in sim-lease.

**Simpler route**
- Step 1 (measure), then a count from that data, Step 3 with the test fixed, Step 4 with a no-slot exit of 3, Step 6, and Step 7.
- This drops the weight table, device leases in the budget, the waiter rework and the `slot(kind)` API, unless Step 1 data shows kinds differ in CPU use.
- It gives up separate costs per kind and FIFO in bursts above 16 waiters.
- The count-8 route also lacks a load measure. Neither route is proven to keep the Mac usable until Step 1 runs.

Files: /Users/shivinate/Developer/claude-settings-group-plans/cpu-queue-plan.md, /Users/shivinate/Developer/claude-settings-group-plans/compile-queue-design.md, /Users/shivinate/.claude/state/compile-queue.log