# A guard gap was reported from one function, not the guard

- **What.** A session reported a guard gap to the owner after it measured one function, `frozen_write_hit`, alone. The whole guard refused the same writes. The owner ruled on the report on 2026-12-28. No guard stops this yet.
- **Where.** `hooks/guard_frozen.py`: `frozen_write_hit` (measured alone) and `pin_hit` (the whole rule, which refused the writes).
- **Decision.** `frozen-path-resolves-shell-vars` (the owner's ruling of 2026-12-28 on a write after a `cd` into the live pin).
- **Retire.** Close it when `hooks/test_guard_protected.py` holds a case that sends a shell write through the whole guard, and a report of a guard gap names that case. The fix direction is to measure through the guard's own test cases, not one function.
