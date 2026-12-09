# The fail-closed pin's module list omits two moved guard modules

**What.** The fail-closed pin `FAMILY_MOVE_MODULES` names the family move modules but not `guard_agent_spawn` or `guard_brief`. The loop in `hooks/guard.py` imports `guard_brief` by name, so no pin reads that the loop imports the module. Only the per-sibling fail-closed case (line 123) covers it, because that case runs over every `guard_*.py` on disk. Earlier family moves have the same gap. Found by PR 4539's round 1 review (claude-haiku-5-5, 2026-12-08). PR 4543's round 1 review (the brief guard move, 2026-12-08) found the same gap for `guard_brief`.

**Where.** `tests/guard/s35642-fail-closed.py`, `FAMILY_MOVE_MODULES` at lines 15-17, read by `_loader_imports_moved_modules`.

**Decision.** `guard-split-by-family` (the family move that adds these modules).

**Retire.** Add `guard_agent_spawn` and `guard_brief` to `FAMILY_MOVE_MODULES`, or derive the tuple from `_FAMILY_MODULES` in `hooks/guard.py`, which already names both. Closed when a case in `hooks/test_guard.py` reads each module the loop imports against the pin, and that case passes. No such case exists yet.

Seen: 2026-12-08 x2
