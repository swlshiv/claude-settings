# The copied-state flag names a next act or a done line that copies no state

- **What.** `handoff-state-copied` flags a line whose state word belongs to an act or a condition, such as `#12 merge it on green` or `#12 next: open the follow-up lane`. It also flags a URL or file anchor near `open` or `draft`, such as `open https://example.com/a#12`. The flag refuses nothing; it costs one reading of the line.
- **Where.** `_copies_state` in `hooks/guard_handoff.py`.
- **Decision.** `precompact-handoff`, rule 6 (the copied-state flag).
- **Retire.** Tell a state from an act or condition, add silent cases for those two lines in family `handoff-state-copied`, and keep its flagged cases. `hooks/test_guard.py` passes.

Seen: 2026-12-30 x1
