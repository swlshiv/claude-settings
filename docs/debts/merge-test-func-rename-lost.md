# A builder merge reads a parent's test rename as lost

- **What.** A parent's rename of a `test_*` function still reads `lost` in a builder merge. `_def_renames` pairs only module statements that are not cases, so a correct merge that takes the rename goes to a test-author. Seen again on PR 3920 (Nov 28): a main merge into a lane branch read a main-side test rename as a lost case. Fix if wanted: pair a lost case with a fresh result case by case key, as `fresh_shapes` does for `renamed`.
- **Where.** `hooks/guard.py`, `_def_renames`.
- **Decision.** `merge-union-reads-lost` (a merge that renames a registered case loses none).
- **Retire.** A builder merge takes a parent's test rename with no test-author. The case lives in `hooks/test_guard.py`.
- **Reported.** 2026-11-22, PR 3790 review round 1 (first sighting). 2026-11-28, PR 3920 (second sighting).

Seen: 2026-11-28 x2
