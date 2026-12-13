# A redirect on a push is read as the remote's name

**What.** In `git push 2>&1` the push checks read `2>&1` as the remote. Rule `drops-lines-trailer` then judges every commit reachable from HEAD and refuses falsely. In `git push origin HEAD 2>&1` it is read as a second refspec. Claude writes this form in normal work. Reproduced 2026-12-13; other callers of the same reader are untested.

**Where.** `hooks/guard_merge.py`, `git_call_of`: it splits a segment without removing redirections. `git_calls` in `hooks/guard_core.py` does remove them.

**Decision.** `silent-undo-check-design` (the check that a push drops no lines without saying so).

**Retire.** `git_call_of` returns no redirect in a push's arguments, and a bare `git push 2>&1` is judged as `git push`. A case in `tests/guard/s17975-drops-lines-push.py` shows it closed.

Seen: 2026-12-13 x1
