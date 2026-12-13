# A failed self-read of the process start makes the queue read a live holder as dead

**What.** When the run's read of its own process start fails (a Mac `ps` that times out), `start_time` returns an empty string and the take writes it as the record's `start`. `alive` reads an empty `start` as dead, so a second command takes the same slot while the first still runs. That breaks the rule in the `alive` comment: a read that could not tell counts as live.

**Where.** `hooks/compile_queue.py`: `start_time`, the take's record (`"start": start`), and `alive` (the `if not entry.get("start")` line).

**Decision.** `lease` (the lease family: an unreadable read counts live, unknown reads).

**Retire.** A take whose self-read of its process start fails writes no empty `start`, or `alive` reads such a record as live, so a second command waits. A case in `hooks/test_lease.py` shows it closed: a run whose start read fails holds its slot against a second run.

Seen: 2026-12-03 x1
