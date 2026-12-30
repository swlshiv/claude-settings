# A lane can take its step lease and never give it back

- **What.** The lane prompt and the lane brief ask for the give back (`lane_lease_line`, `hooks/shared_names.py`), and a merge gives back only a lease that code took (decision `lease`, "A merge updates the step lease"). A lane that ends with its step unfinished keeps the lease. The next lane on that step reads `held` (`hooks/lease.py` `take`) and stops until the owner lifts it (`hooks/lease.py` `lift`).
- **Where.** `hooks/lease.py`, a step lease with no `by: code` line.
- **Decision.** `lease` (the one lease family).
- **Retire.** `hooks/test_lease.py`, with a case where the step lease of a lane that ended with its step unfinished no longer holds the step.

Seen: 2026-12-20 x1
