# A hand merge can stop a test case from running, and no check says so

**What.** On Dec 24, 2026 a session resolved a conflict in `hooks/test_stall_watch_stop.py` by a script that joined both sides (merge commit e5cdadc445, PR 5787). Two lines were lost. Case GU06 lost its last line, `return problems`, so it passed whatever it found. Case BZ3 of main lost its `@case` line, so it ran no more. Every check stayed green. A test-author found the first one, because the mutant rows of GU06 survived. A reviewer found the second one by comparing the parsed file with main.

**Where.** `lint/check_silent_undo.py`, the check that a merge undoes no line of main: it passed both. It counts the copies of a line, and the other side's new cases brought more copies of these lines than the merge lost. It also skips a line that the branch alone added.

**Decision.** `silent-undo-check-design` (which undone lines the check reports).

**Retire.** A check goes red when a merge commit leaves a function of a test file with no decorator, or with no last `return`, that the same function has on a parent of the merge. `lint/test_check_silent_undo.py` holds a red case for each of the two lines and a green one for a clean merge.

Seen: 2026-12-24 x2
