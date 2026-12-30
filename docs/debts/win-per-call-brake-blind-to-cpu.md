# The per-call brake judges no Windows CPU, even after a Windows row exists

**What.** Status: open. The CPU wait (`wait_for_cpu`) reads the Windows run queue per CPU (`read_run_queue_per_cpu`: the mean of 5 reads 0.2 s apart), so a `merge --ready` pass and a compile-queue start wait over the `load-per-cpu-win32` row (4.0 per CPU; owner, 11:08 CST Dec 28 2026, "yes go"). The per-call brake (the Agent, heavy shell and background lint refusals, the running-agent stop) still reads no Windows CPU: `read_load_per_cpu` returns None there. Whoever reads the Windows row will take it for a finished brake. The owner picked "wait only now, per-call later" (owner, 16:08 CST Dec 10, ruling `own-1093-win-cpu-wait-first`, page item 1093 option c, "1 s reading"), to avoid a sleep on every guarded call; the run-queue read now sleeps 0.8 s a poll (4 gaps of 0.2 s), still too long for each call. The pick is the owner's ruling, and the 11:08 CST Dec 28 pick changed the reading, not the wait-only scope.

**Where.** `hooks/guard_load_brake.py` (`read_load_per_cpu`, `read_load`, `load_hit`, `running_agent_hit`).

**Decision.** `machine-load-brake` (the machine-load brake), "How it reads".

**Retire.** A per-call Windows reading with a measured cost, or the owner's grant that the wait alone is enough. Closed when either is recorded in `machine-load-brake` and, for the reading, a case in `hooks/test_guard.py` (family `load-brake`) shows it.
