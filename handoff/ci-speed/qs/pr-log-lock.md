The CI wake-up suite has a case where one call merges in two folders. The hook watches both as threads of one process, and each thread asks the fake verdict, which appends a record to one log. On Windows an append seeks to the end and then writes. Two at once can write to the same place, and one record is lost. The case then read one verdict, although the hook had printed both.

This turned the job "Windows: CI wake and lease suites" red in three merge queue runs of PR 5841 on Dec 25, 2026 (51748697339, 51751472506, 51754608637). The same suite passed in the runs beside them, one of them built on PR 5841's own commit (51754609909). Each red took PR 5841 out of the queue and started the runs behind it again.

**The change:** the fake's three logs go through one append with a lock. No assert changes, and the hook does not change.

**Proof:** with the appends made as seek, wait 0.2 s, write, the old suite fails exactly that case and the new one passes it.

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
