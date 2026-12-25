# The page warning names a page this account cannot write

- **What.** The turn-start line "waiting page ... is behind main's page.html" says that the page was last published from another version. On Dec 24, 2026 the page it named belonged to another account, so no session of this account could write it or clear the line (triage, 16:18 CST). On Dec 20 at 02:27 CST a session limited to messaging met the line and could not act on it either. Harm: a line that nobody can clear teaches sessions to skip it.
- **Where.** `skills/waiting-page/stale_pages.py`, the text that starts "waiting page %s is behind main's page.html".
- **Decision.** none
- **Retire.** Not built. A case in `skills/waiting-page/test_stale_pages.py` shows that the line is silent for a page of another account.

Seen: 2026-12-24 x2
