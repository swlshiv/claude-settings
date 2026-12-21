# A lane can take its step lease and never give it back

- **What.** The `bin/lane-start` prompt takes the step lease (`lane_lease_line`, `hooks/shared_names.py`), but only the brief template (`skills/project-ops/templates/brief.md`, the `[lane]` give-back line) and the operating model's Lane bullet (`skills/project-ops/templates/operating-model.md`) ask for the give back. A hand-written brief has no such line, and a lane that ends with its step unfinished keeps the lease. The next lane on that step reads `held` (`hooks/lease.py` `take`) and stops until the owner lifts it (`hooks/lease.py` `lift`).
- **Where.** `bin/lane-start`, the lane prompt (`bin/lane-start` line that calls `lane_lease_line`).
- **Decision.** `lease` (the one lease family).
- **Retire.** `lint/test_lane_start.py`, with a case that pins the give back in the prompt (its present case on the lease line is `test_the_prompt_is_the_grant_then_the_lane_brief_line_then_the_switch_line_then_the_lease_line_then_the_brief`, which pins the take only).

Seen: 2026-12-20 x1
