# The Microsoft 365 allow entries have no per-tool pins

- **What.** No test pins the Microsoft 365 entries in `autoMode.allow` one by one. The only refused tool a test checks is the delete tool. A read or search entry can change with no test failing.
- **Where.** `settings.json`, `autoMode.allow`, the Microsoft 365 entries at lines 14 to 27. `tests/guard/s43811-agent-no-mcp-tools.py`, the comment at line 52 and the delete case at lines 58 to 59.
- **Decision.** `auto-mode-owner-acts` (the allow table).
- **Retire.** Closes when a test pins each Microsoft 365 entry in `autoMode.allow`, and a case refuses a tool the list does not allow.
