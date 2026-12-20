# A lane can take its step lease and never give it back

- **What.** The `bin/lane-start` prompt takes the step lease, but only the brief template asks for the give back. A hand-written brief has no such line, and a lane that ends with its step unfinished keeps the lease. The next lane on that step reads `held` and stops until the owner lifts it.
- **Where.** `bin/lane-start`, the lane prompt.
- **Decision.** `lease` (the one lease family).
- **Retire.** `lint/test_lane_start.py`, with a case that pins the give back in the prompt.

Seen: 2026-12-20 x1
