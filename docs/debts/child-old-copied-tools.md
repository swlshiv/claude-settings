# Child repos carry shared tools copied at old versions

**What.** The compliance list of 2026-12-21 19:57 CST shows 4 repos that carry copies of shared tools, and the copies are at old versions. The row had no next step. The list does not name the files.

**Where.** The copied tool files in each child repo that carries one.

**Decision.** `copied-lists-fail` (a copy of a shared list fails a check when it drifts from its home).

**Retire.** Closed when a check fails a child copy that drifts from its home, and no child copy is at an old version. No test file yet.
