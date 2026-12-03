# A slow ready-page read refuses a ready mark

- **What.** The `records-page-ready` rule refused a ready mark as unknown after a read timed out at 39 s. It did this five times on Dec 1, 2026.
- **Where.** `hooks/guard_merge.py`, `READY_PAGE_TIMEOUT` (line 478), and the read budget (line 553).
- **Decision.** `ready-mcp-mark-guard` (a ready mark by MCP needs a ready pass on the head).
- **Related.** `broken-pr-read-fix-no-recovery`.
- **Retire.** Closes when a test shows a slow ready-page read does not refuse a ready mark.
