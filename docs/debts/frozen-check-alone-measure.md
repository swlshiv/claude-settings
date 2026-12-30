# A guard gap was reported from one function, not the guard

- **What.** A session reported a guard gap to the owner after it measured one function, `frozen_write_hit`, alone. The whole guard refuses the redirects, `sed -i` and `rm` into the pin after a `cd` that the function alone had passed. No guard stops this yet.
- **Where.** `hooks/guard_frozen.py`: `frozen_write_hit` (measured alone) and `pin_hit` (one check of the frozen-path rule, not all of it).
- **Decision.** `frozen-path-resolves-shell-vars` (owner, 2026-12-30 16:52 CST, waiting page card 1446: the guard stays as it is, so the write after a `cd` into the live pin stays open).
- **Retire.** Close it when `hooks/test_guard_gap_measure.py` exists and passes. Its cases run each reported guard gap through the guard's whole decision, not one check function. No such file exists yet.
