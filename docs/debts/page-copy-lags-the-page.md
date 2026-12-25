# The page copy lags the page

- **What.** A waiting-page item or answer that a lane or the owner writes lands in the page's database at once. It reaches the git copy under `waiting/` only when the page writer runs its export, so a session that reads git can miss a live answer or question.
- **Where.**
  - `skills/waiting-page/reference/copies-and-accounts.md`, "Keep a copy in the repo", steps 2 and 3 (the export run), and the line "A lane never runs it".
  - `skills/waiting-page/SKILL.md`, the "Keep a copy in the repo" row, which points to that reference.
  - `skills/waiting-page/export_page.py`, the export that writes the copy.
  - `hooks/feedback_guard.py`, `export_check` (the Stop check). It holds only the page writer's own session to an export after its page write. Any other session passes with no note, so a lane's write has no check.
  - Related open work: roadmap step `page-one-store-fixes` (on the `roadmap` branch). It names a copy-age reader to sit beside `waiting-lag-read`, which is not on main. It waits on waiting-page item 730 (whether git is the truth).
  - Lag reads so far. Each is a one-time read, and none is a standing measure. An incident on Nov 5: the copy was stale from 06:41 to 19:04 CST while the page took items 261 to 271 (the comment on `export_check`). A count at 12:40 CST on Nov 12: the live page held 577 items and the git copy 519 (a retro note on the `roadmap` branch).
  - The owner suspects that a session already lands the git copy. No read has shown which session, if any, does.
- **A hand-picked export.** On Dec 23, 2026 a session picked the records of an export by hand. `export_page.py --from-session` now reads them from the session's own `db_list` results, and `--fetched` is refused for that export where the transcript can be read. A session with no transcript still exports a folder, marked unproven. The lag stays.
- **An export with no page file.** On Dec 24, 2026 the git copy of the page's code was a day old, because the exports after each republish ran without `--page`. `export_page.py --from-session` now refuses that run. It also refuses a `--page` file that is not the session's newest `read_file` of the page's `index.html`, or whose read is older than a publish by the session or its agents. A publish by another session after the read is not seen.
- **Decision.**
  - `waiting-data-in-repo` (git is each artifact's home). The page writer copies the page at each wake. It sets no freshness limit.
  - `relayed-grant-read-from-page` (a relayed grant counts only when the receiver reads it from the page). A record-branch copy of an answer or of `lastAnswer` never counts.
  - The two read differently on freshness. The first makes git the home of the data. The second makes the page the only source for a grant. Neither says how stale the copy may be.
  - Ruling `own-1164-a-every-page-write-reaches-git` (owner, page item 1164, pick a, saved 19:04 CST and filed 19:10 CST, Dec 11 2026): every page write reaches git with no export step. The work sits under the off-artifacts move, not on the Claude-artifacts page.
- **Retire.** No test is named yet. The close is (a): every write to the page reaches the git copy without the writer's export. Lane off-artifacts takes the work as a requirement of its plan. It is not built on the Claude-artifacts page.
