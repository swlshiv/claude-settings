# A compile queue slot wait prints no push-and-let-CI offer

**What.** A run that waits for a compile slot prints only its `waiting:` line. It does not print "Push and let GitHub CI run it, or wait." The offer comes only from the CPU wait, which the queue also runs first. On 2026-12-23 two agents sat waiting on local lints and tests. Which wait each one hit is unmeasured.

**Where.** `hooks/compile_queue.py`, the `waiting:` print in `acquire`. The CPU wait it calls first, `wait_for_cpu` in `hooks/guard_load_brake.py`, adds the offer through `CPU_PUSH_OFFER`.

**Decision.** `machine-load-brake` (the wait line and its offer; the owner's 2026-12-23 01:52 CST ruling that sessions offload local lints to CI when the Mac is busy).

**Retire.** The slot wait's `waiting:` line also gives the push-and-let-CI offer when the Mac is busy. The case that shows it is in `hooks/test_compile_queue_cpu.py`.
