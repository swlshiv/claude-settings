# The page copy lags the page

- **What.** A waiting-page item or answer that a lane or the owner writes lands in the page's database at once. It reaches the git copy under `waiting/` only when the page writer runs its export, so a session that reads git can miss a live answer or question.
- **Where.**
  - `skills/waiting-page/reference/copies-and-accounts.md`, "Keep a copy in the repo", steps 2 and 3 (the export run), and the line "A lane never runs it".
  - `skills/waiting-page/SKILL.md`, the "Keep a copy in the repo" row, which points to that reference.
  - `skills/waiting-page/export_page.py`, the export that writes the copy.
  - `hooks/feedback_guard.py`, `export_check` (the Stop check). It holds only the page writer's own session to an export after its page write. Any other session passes with no note, so a lane's write has no check.
  - Related open work: roadmap step `page-one-store-fixes` (`roadmap/data/steps/page-one-store-fixes.json` on the `roadmap` branch). It names a copy-age reader to sit beside `waiting-lag-read`, which is not on main. It waits on waiting-page item 730 (whether git is the truth).
  - Lag reads so far. Each is a one-time read, and none is a standing measure. An incident on Nov 5: the copy was stale from 06:41 to 19:04 CST while the page took items 261 to 271 (the comment on `export_check`). A count at 12:40 CST on Nov 12: the live page held 577 items and the git copy 519 (a retro note on the `roadmap` branch).
  - The owner suspects that a session already lands the git copy. Reads so far found no session other than the writer that runs the export. That suspicion is unmeasured.
- **Decision.**
  - `waiting-data-in-repo` (git is each artifact's home). The page writer copies the page at each wake. It sets no freshness limit.
  - `relayed-grant-read-from-page` (a relayed grant counts only when the receiver reads it from the page). A record-branch copy of an answer or of `lastAnswer` never counts.
  - The two read differently on freshness. The first makes git the home of the data. The second makes the page the only source for a grant. Neither says how stale the copy may be.
- **Retire.** No test is named yet. The owner picks one of these closes:
  - (a) every write to the page reaches the git copy without the writer's export; or
  - (b) the page is declared the one home, and the git copy is a lagging view.

  Notes on the `roadmap` branch record two owner picks that read two ways. Waiting-page item 593 a (Nov 12, 12:40 CST): the page database is the one store, with a timely export to git. Waiting-page item 730 a (Nov 13, 12:11 CST): git is home and the database is the live view.
