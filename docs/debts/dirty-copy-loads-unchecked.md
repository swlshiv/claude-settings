# A dirty copy in a checkout loads unchecked

- **What.** `skills/waiting-page/export_page.py` reads commits, not the working tree. A page copy with uncommitted edits, such as a checkout the session has just edited and rebuilt from, loads unchecked. So the goal that the copy can never drift is not fully met. Claude is likely to hit this in normal work. Found in the round 1 review of PR #4209 (PASS).
- **Where.** `skills/waiting-page/export_page.py`, which reads commits, not the working tree.
- **Decision.** `waiting-data-in-repo`, each export saves the page HTML, its files and its database to git.
- **Retire.** A rebuild from a checkout with an uncommitted page edit is refused, or checked against the working tree, before it loads. A new case in `skills/waiting-page/test_export_page.py` shows it closed. No such case exists yet.
