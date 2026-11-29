# reversals() misses a dropped line in a multi-line hunk

- **What.** `reversals()` does not count dropping one line of a multi-line main hunk as a reversal, so the check passes that edit. Found in PR 4070 (concept silent-undo), round 1 finding F3. Pre-existing.
- **Where.** `lint/check_silent_undo.py`, `reversals()` (lines 636-665 at PR 4070's head).
- **Decision.** `silent-undo-check-design` (the design of the silent-undo check).
- **Retire.** A case in the check's test file flags a dropped line of a multi-line hunk as a reversal. Check: `lint/test_check_silent_undo.py`.
