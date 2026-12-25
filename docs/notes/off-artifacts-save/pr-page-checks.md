**What changes for the owner**

Once a repo's waiting page has moved to the hosted page, its cards and answers live only in git. The session that keeps the page can then run one command on that copy and see every answer it has not read, every reply it owes and every card it left open by mistake. Until a repo moves, nothing changes.

**What it adds**

- `skills/waiting-page/stale_pages.py --store <waiting folder>`: the lines of today's `--items` with `--answers`, `--unread` and `--parked`, from the folder `waiting/` of the record branch, then the next free item number. The same judges print them.
- `skills/roadmap/build.py --items-from <waiting folder>`: the roadmap build reads its items from the same folder. It needs `--live`, and says so when `--live` is missing.
- `export_page.store_docs`: the one loader of that folder. A folder without `meta/page.json`, a doc that is not one JSON object and an item whose number is not whole all read as unknown, exit 2, never as "nothing waits".

**Proof**

- `test_stale_pages.py` whole and the class `ItemsFromStore` pass. Each new case was red first.
- On the live copy of this repo's page, the new command and today's three commands print the same lines.
- Review: round 1 failed on a wrong folder that read as empty; the fix check passed.

Plan: docs/plans/switch-this-repo-page.md. Decision: page-moves-off-claude-artifacts.

Session: session_01MVD32Mzvq3Vxr3hmJF6ibV

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32Mzvq3Vxr3hmJF6ibV
