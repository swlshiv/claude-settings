# The per-call brake judges no Windows CPU, even after a Windows row exists

**What.** Status: open. The CPU wait (`wait_for_cpu`) reads a Windows busy share, so a `merge --ready` pass and a compile-queue start wait once the owner sets a `load-per-cpu-win32` row. The per-call brake (the Agent, heavy shell and background lint refusals, the running-agent and lane-session stops) still reads no Windows CPU: `read_load_per_cpu` returns None there. Whoever adds the Windows row will read it as a finished brake. The owner picked "wait only now, per-call later" (owner, 16:08 CST Dec 10, ruling `own-1093-win-cpu-wait-first`, page item 1093 option c, "1 s reading"), to avoid a sleep of the 1 s window (`CPU_WINDOW_S`) on every guarded call. The pick is the owner's ruling.

**Where.** `hooks/guard_load_brake.py` (`read_load_per_cpu`, `read_load`, `load_hit`, `running_agent_hit`, `lane_session_hit`).

**Decision.** `machine-load-brake` (the machine-load brake), "How it reads".

**Retire.** A per-call Windows reading with a measured cost, or the owner's grant that the wait alone is enough. Closed when either is recorded in `machine-load-brake` and, for the reading, a case in `hooks/test_guard.py` (family `load-brake`) shows it.
