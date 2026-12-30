# The new page's repo list shows the default repo before it switches

Owner, on page card 1434, 19:02 CST Dec 27, 2026: "Can't we first have the other page built in full in parallel? So wiht the status/deisgns tabs live and i guess a way to keep it locked in sync with the main page till the switchovers apporved?"

Why: his Home Screen icon reopens the last repo he picked (Degen). The repo list comes from GET /repos, which lists switched repos only. So the icon has no way back to claude-settings until it switches. A link from chat opens a browser that does not hold the icon's device key.

Behaviour, in skills/waiting-page/page.html only (no host/core.mjs change, so no deploy):
- The default repo is the address the host writes into a link that names none (`#hostConfig` on a visit with no `?addr=`). On such a visit the page keeps it in localStorage, beside the last repo. With `?addr=` in the link, `HOST.byDefault` is that link's own address, not the default, so read the kept one. With none kept, nothing below happens.
- After a good read of GET /repos with no entry at the default address, the list has one more row for it, in its sorted place. Its text is the repo's name (the address less `repo/<owner>-`, the owner being the one GET /repos entries share; `repo/swlshiv-claude-settings` -> `claude-settings`) and then ", look only". Text only: the row's present look, its default mark, no new style.
- When the default repo is in the list already (it has switched), nothing changes: one row, its own name.
- The "No other repo has a page yet." and "No repo has a page yet." states count that row as a repo.
- A failed or refused read adds nothing.
- Tapping the row opens `?addr=<default>`. Send is off there already (`takesSends: false`).

# Settled after the red tests (80ae901b88). These win over the text above.

- With no entries in GET /repos, add no row: the "No repo has a page yet." state stays as it is.
- `moveUnkeyed` renames each `waiting.*` localStorage key that has no "/", but for the device key and the last repo. Leave the kept default out there too, with the other two names.

Records in the same pull request:
- decision page-moves-off-claude-artifacts, "Order of the switches": one bullet with his words from page card 1434 (above), and what answers them. The hosted page already serves claude-settings' git copy, with Send off (`takesSends`), from the same page.html. Each export of triage's reaches it at its next 30-second read. `waiting/status.json` is written at each Status build. The repo list shows it as "look only".
- docs/plans/switch-this-repo-page.md, near line 24: "The switch still needs one more deploy" is false since 16:12 CST Dec 27, 2026 (the second deploy, his paste).
- docs/plans/one-step-page-setup.md, line 3: it still says that only commit cfa6f660 is deployed. The live program is the deploy of 16:12 CST Dec 27, 2026, commit 5c46078c.
- docs/notes/status-session-list-partial.md: "live only from the `sessions` list" is too wide; `lane_live` in skills/roadmap/build.py also counts an open pull request on the step's branch.
