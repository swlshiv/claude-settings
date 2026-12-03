# A handoff write with many bare step lines lets those past the cap pass

- **What.** `handoff-item-desc` looks up at most `ITEM_DESC_RESOLVES` distinct `step:` slugs per write with git. A bare `step:` line whose slug falls past the cap passes with no log line, so a handoff with more than that many bare step lines is judged only on the first slugs.
- **Where.** `handoff_item_desc_lines` in `hooks/guard_handoff.py`.
- **Decision.** `precompact-handoff`, rule 4 (the item description rule).
- **Retire.** Replace the cap with one batched git read of every slug, or log the slugs past the cap, and add a case in family `handoff-item-desc` that shows a bare line past the cap refused. `hooks/test_guard.py` passes.

Seen: 2026-12-02 x1
