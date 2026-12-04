# PR 4252 round 1 review: FAIL (head 3dc61fc851, read against main a19dd11466)

Must fix:
- F1 (safety hole): hooks/feedback_guard.py about :616. `Homes.prefetch` calls `self._repos()` outside the try at about :626. A rev-parse timeout or a missing git escapes `problems()` (about :1839) into `inbox_stop`'s `except` (about :1866), which passes the whole inbox check. Main still returns the malformed-item block; the head passes it. Fix: catch `_GitFailure` around `_repos()` in `prefetch` and return. Test: rev-parse raises and a malformed item still blocks.
- F2 (cost): hooks/ruling_home.py about :486-487 sends missed paths times all refs in one cat-file under GIT_TIMEOUT 10 s (:84). Idle: 1 path 1.3 s, 3 paths 4.5 s; under load about 3 s per path. At a 2.5 s timeout, 3 misses gave 13 git starts (main needs 7): the batch is swallowed at feedback_guard.py about :626 and each item re-reads. Fix: a timeout per missed path, or chunk the slow batch so each cat-file fits. Test: a start-count case with misses.
- F3 (false record claim): docs/decisions/owner-feedback-inbox.md about :85-91 and feedback_guard.py about :585-586 say "at most 3 git starts beyond the root read, however many items". False for absolute homes (skipped at feedback_guard.py about :613; 5 absolute homes gave 10 starts), for two roots (`_repos()` returns up to 2), and for a timed-out batch. Fix with F2: state the true bound, or prefetch absolute homes. Tests: an absolute-home case and a two-root case.

Nits (fix in the same pass, they are small):
- N1: ruling_home.py about :431: step paths read only STEP_REF; use `(STEP_REF,) + MAIN_REFS`.
- N2: ruling_home.py about :528 and guard_handoff.py about :347 call `value_resolves` per value (a miss costs 3 starts, main 2); the docstring at ruling_home.py about :38 is false for that loop. Fix: one `resolve_values` call per run.
- N3: ruling_home.py about :405 `_resolve_value` has one caller, test_ruling_home.py about :636. Re-point the test and delete it.
- N4: feedback_guard.py about :24-25 and :108-110 still say each closed note or step costs git reads per item; :607 has a condition joined onto one line with about 30 spaces.

Record: the decision must say that the verdict differs from main on a failed fast read (it falls to the slow path; main read False). The reviewer judged that not a safety hole.
