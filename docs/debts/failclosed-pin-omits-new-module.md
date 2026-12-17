# The fail-closed pin misses a loop module placed ahead of guard_write

**What.** The fail-closed pin `FAMILY_MOVE_MODULES` now names every later family move, `guard_agent_spawn` and `guard_brief` included (commit f50f3a20b0). A loop module the pin omits trips a case when it sits anywhere after `guard_write` in `_FAMILY_MODULES`: `_moved_modules_load_in_list_order` requires the early block to sit directly before `guard_mask_script` and the last nine entries to match exactly. Only a module placed ahead of `guard_write` passes every case. `_loader_imports_moved_modules` reads the pin against the loop only, and `_list_names_every_sibling` reads the loop against `FAILCLOSED_MODULES`, which also holds every `guard_*.py` on disk. `guard_agent_tree_scratch` is omitted from the pin and sits ahead of `guard_write` on the head, so it passes every case today. The per-sibling fail-closed case (line 129) still runs over every `guard_*.py` on disk. Earlier family moves had the same gap. Found by PR 4539's round 1 review (claude-haiku-5-5, 2026-12-08). PR 4543's round 1 review (the brief guard move, 2026-12-08) found the same gap for `guard_brief`.

**Where.** `tests/guard/s35642-fail-closed.py`, `FAMILY_MOVE_MODULES` at lines 16-23 (built from `EARLY_MOVE_MODULES` and `LATE_MOVE_MODULES`), read by `_loader_imports_moved_modules`.

**Decision.** `guard-split-by-family` (the family move that adds these modules).

**Retire.** A case in `hooks/test_guard.py` reads each module the loop imports against the pin, so a module placed ahead of `guard_write` is caught too, and that case passes. No such case exists yet. Adding `guard_agent_spawn` and `guard_brief` to the pin is done (commit f50f3a20b0).

Seen: 2026-12-08 x2
