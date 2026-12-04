# A slow ready-page read refuses a ready mark with no transcript

- **What.** With no readable transcript, the `records-page-ready` rule reads the page live. It refuses a ready mark as unknown when that read runs past its budget: the budget left less 10 s, 40 s at most. It refused after a read timed out at 39 s, five times on Dec 1, 2026, under the old 40 s cap. The cap is gone, but the budget still bounds the read. A call the mark rule judges reads no page, so this gap does not reach it.
- **Where.** `hooks/guard_merge.py`, `READY_PAGE_CLEANUP_SECONDS` (line 481), `READY_HOOK_BUDGET` (line 482), and `ready_page_read` (line 573).
- **Decision.** `ready-mcp-mark-guard` (a ready mark by MCP needs a ready pass on the head).
- **Related.** `broken-pr-read-fix-no-recovery`.
- **Retire.** Closes when move 2 of step 58b lands (the budget derived from the 600 s kill, ruling 59a), and a case in `hooks/test_guard.py` shows a slow no-transcript page read does not refuse a ready mark.
