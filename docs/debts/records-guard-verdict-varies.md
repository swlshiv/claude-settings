# The records-page guard's verdict varies, and a refusal can break the fix-check chain

- **What.** The records-page commit guard (`records-page`) refuses a commit whose `docs/records.md` differs from the base's page. On Nov 13, three test-author runs differed. Run 1 was refused with the remedy "drop the page"; the agent's rules forbade git checkout or restore on a path, and the permission classifier denied an index-level drop. Run 2 was not refused, and its page blob differed from main's. Run 3 was refused, and the agent followed the remedy. The lane then ran update-index --cacheinfo and an amend, and no hook refused. So the guard's verdict varies. The checkout and restore ban comes from `agents/test-author.md` and rule `shared-trees-no-destructive-git`, not a hook. On Nov 28 (PR 3920) the guard refused git's merged page again. Taking main's copy instead breaks the fix-check chain, because the merge then edits beyond its conflicted paths, so a full round is owed. Fix: a builder reproduces run 1 against a fresh main, then fixes the guard or the agent text.
- **Where.** `hooks/guard.py`, the `records-page` rule (its check near line 6090).
- **Decision.** `records-index-at-merge` (a base merge may bring the base's page).
- **Retire.** The guard passes a base merge that brings the base's page, and the fix-check chain still holds after it. The case lives in `hooks/test_guard.py`.
- **Reported.** 2026-11-13, lane fan-code-handoffs (first sighting). 2026-11-28, PR 3920 (second sighting).

Seen: 2026-11-28 x2
