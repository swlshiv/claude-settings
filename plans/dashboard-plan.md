# One dashboard per repo: brief and plan (Plan opus, 11:24 CST Dec 2, 2026)

## Brief, word for word

Plan only, no edits. Repo: C:\Users\ShivamSemwal\Clones\claude-settings (branch main; do not switch; `git fetch -q origin main roadmap`, then `MSYS_NO_PATHCONV=1 git show origin/main:<path>`). Read docs/map/ first.

The owner's question, word for word (Dec 2, 2026). 10:38 CST, on where a "which tests run for which change, and how long suites are split" map should live: "it probably should just be part of how the \"roadmap\" portion is supposed to work in its skill no?". 10:57: "i think there was a goal/plan to integrate this all into one overwhelming artifact alike/along the open questions/todo items like it all ought to live on the pc". 11:14: "well yeah that's just what im asking is if this is the better route a *master interactive dashboard/platform* in a sense for each of my repos yanno?"

What exists (verify each): one page per repo with a roadmap block (skill roadmap), the waiting page of items for the owner (skill waiting-page), the plain-English map (skill plain-english-map, docs/map/), the hook catalog (docs/catalog.md, lint/hook_catalog.py), the PR ledger and its labels (decision pr-ledger), debts and notes folders, decision records, a record branch origin/roadmap written by the triage role under a lease (decisions session-tiers, lease). An audit today found the triage machinery unfinished: open items N14 (the lease proves roadmap and page writes), N8, N9, N28; origin/roadmap last written Nov 26; guard roadmap-one-writer still proves triage by a tag. Outside the repo, a session keeps a ledger: an open-work sheet, a done sheet and 166 plan files, with no check on currency until a one-time cleanup today.

Task:
1. Find the recorded goal: grep decisions, docs/plans, skills and the roadmap branch for the "one page" or single-dashboard plan (words: one page, single page, dashboard, cockpit, Cockpit item, platform, status tab). Quote what the owner already ruled, with dates. Say what was built and what was dropped.
2. Answer his question with a recommendation: is one interactive dashboard per repo (open questions, todo and debts, roadmap steps, lanes and PRs with status, the test map, the limits table, the hook catalog, gripes) the better route than today's separate stores? Weigh: (a) one page that reads every store at view time (stores stay where they are; the page is a reader; cost at view, not per tool call); (b) one store that everything writes into (a migration); (c) today's separate pages with links. Rules to weigh: building-one-home-per-capability; outcomes-mechanize-rules (tracking reads on demand inside a process already running; a log needs a named reader; watching must cost less than what it watches); shared-savings-mandate (every repo gets it through the shared tool; a repo changes to fit the tool); verification-checked-reader-for-numbers; the owner's fixed-numbers ruling of today (no number we impose). Say which interactions the page needs (answer a question, grant an item, start a lane) and which of those already work (how a save on the waiting page grants its item).
3. The order: what must be finished first (the triage writer items), the first block worth adding and why, and what the session ledger outside the repo becomes (does the dashboard replace the open-work sheet).
4. Cost and proof: what runs when, the red test for the first block, and what would make it a cry-wolf page (stale blocks shown as current).

Report at most 40 lines: the recorded goal with quotes, the recommendation and why the others lose, the order, costs, risks, and open questions for the owner as options with a recommendation.

## Plan, word for word

**Verified at** origin/main ec852c72db (Dec 2 10:03 CST) and origin/roadmap 38366d1a5f (Nov 26 14:51 CST). All paths are under `C:\Users\ShivamSemwal\Clones\claude-settings`.

**1. The recorded goal: one page per repo is already ruled and partly built**
- Oct 27 12:15 CDT, step c136 on origin/roadmap (triage's record of the ruling): "one writer per page ranks every item ... the status page (o8) and the waiting page (c71) merge into one artifact." The two-page proposal was dropped. Built as #810, main 6ddcf340, Oct 29.
- Oct 26, step o7 ("One page could show a repo's whole health"): map, board and compliance scores became panels. Built as the Records/Health view; compliance and the session board still read "unknown".
- Nov 2 11:12 CST: each page is titled "<repo> Cockpit". Built as #1100.
- Nov 10 15:52 CST, G14 in `docs/plans/restart-plan.md`: "when i say triage artifact i meant both given that they've merged into one".
- Nov 10 16:00 CST, R11: the catalog grows to every hook and setting, and the Status tab links it. The catalog exists (`docs/catalog.md`); the growth and the link were not found built.
- Nov 11 11:39 CST, R34: "yes i think build it -- let me know if that should be part of the standing artifact or no", recorded as a tab on the one page. Step owner-health-tab is still "doing" (PR 2904, last touched Nov 15); no merge found on main.
- Since paused: Nov 22 (`docs/decisions/gripe-loop.md`): "There is no claude-settings page to be managed at this time on this account nor am i asking for one." Nov 25 20:32 CST: "page writer should be N/A atm"; `.claude/layout-extras.json` has `"page-writer": "none"`.
- Not found in the repo: the open items N14, N8, N9, N28 (those ids match only unrelated test cases), any "test map", any limits table, or today's fixed-numbers ruling. I took those from your brief.

**2. Recommendation: (a), the page as a reader of every store**
- Yes to one dashboard per repo; it is the Oct 27 ruling extended, not a new route. `skills/roadmap/SKILL.md` already says the tab "stores no copy: each panel prints the commit it read, or 'unknown' and why."
- One correction to "reads at view time": the published page cannot reach git or GitHub. The read happens at build (`skills/roadmap/build.py`), on demand, inside a session already running. That fits outcomes-mechanize-rules: no timer, no log, no per-tool-call cost.
- (b) loses: one store means migrating decisions, debts, notes, the PR ledger and the catalog out of homes that guards and lints read. It breaks building-one-home-per-capability and widens the unfinished single-writer problem to everything.
- (c) loses: it is what he is griping about, and the Oct 27 ruling already dropped linked separate pages.
- shared-savings-mandate: each block lands in `skills/roadmap` and `skills/waiting-page`, so every repo gets it; a repo names its paths in its extras file.
- verification-checked-reader-for-numbers and the fixed-numbers ruling: every number on a block is read from its source with a stamp, or prints "unknown". The one constant I found is `STALE_LIVE_MINUTES = 60` in build.py, which is a number we impose (open question 3).
- Interactions:
  - Answer a question: works. A save writes the answers doc, and `skills/waiting-page/page_grant.py` prints `counted` only for a fresh fetch of an open item with a matching pick.
  - Grant an item: works by the same route. Triage writes step `grants`, which the guard reads from origin/roadmap.
  - Start a lane: not built, and should not be a button. It is an item the coordinator reads, since only the coordinator starts sessions.
  - Lift a lease: the page button is listed "Not built" in `docs/decisions/lease.md`.

**3. The order**
1. **Read-only blocks need no triage writer.** build.py without `--block` writes a whole read-only page that nothing publishes. That local file is the "lives on the PC" dashboard and can ship now.
2. **First block: the test map**, in the roadmap skill as he said at 10:38. It has no home today, so there is no second copy. It is a pure read of `.github/workflows/checks.yml`, `lane-touched-tests.yml` and the scope and split lints (`lint/test_ci_scope.py`, `lint/test_windows_split.py`), so its commit stamp is exact. Suite durations come from the live file, else "unknown".
3. **Then the triage writer items** (N14 first, then N8, N9, N28, per your audit). The lease must prove roadmap and page writes before any interactive block publishes. `roadmap-one-writer` still proves triage by tag (`hooks/mutate_guard.py` 3354), and origin/roadmap is 6 days old.
4. **Then the other blocks:** debts, todo and notes; PR ledger rows (`merge --reviewed --json` already feeds Live work); the catalog link (R11); the health tab (R34); gripes last, since they live outside git.
5. **The session ledger:** the dashboard does not import the open-work sheet. Each open line is filed to a repo home (`docs/todo.md`, a debt, a step), then the sheet retires. The 166 plan files go to `docs/plans` or are dropped. Decision `memory-is-never-a-rulings-only-home` already points this way.

**4. Cost and proof**
- **What runs when:** one build per ask or per publish. No measured time was found for the build. For scale, the catalog check is 82 git starts, about 25 s on Windows (measured Dec 1). Nothing runs between builds.
- **Red test for the first block,** in `skills/roadmap/test_build.py`: a fixture checkout whose workflow runs suite X on path P must yield a testMap row (P, X, shard); red today. A second case: no live file means duration "unknown", never a number. In `skills/waiting-page/tests/page.test.mjs`: a panel with no stamp renders "not read".
- **What makes it cry wolf:**
  - A block with no commit or readAt stamp.
  - A stale record branch shown as the plan; today's would be 6 days old.
  - A republish from a saved copy (decision `page-stale-publish`).
  - A hand-kept map instead of a generated one.
  - An interactive control on a page with no writer.

**Open questions for the owner**
1. Where does the dashboard live first? (a) A local read-only file built on demand, with the published Cockpit later — recommended, since it needs no writer and matches "live on the pc". (b) Wait for the triage lease and publish only.
2. The Nov 22 "no claude-settings page" ruling: (a) stays for the published page while the local file is allowed — recommended. (b) Lift it now.
3. `STALE_LIVE_MINUTES = 60`: (a) drop the cutoff and show the read time only, per the fixed-numbers ruling — recommended. (b) Keep it as a named exception.
4. Gripes: (a) stay outside git and the page shows "not read" — recommended until he asks. (b) Move the lists into the repo.

### Critical Files for Implementation
- C:\Users\ShivamSemwal\Clones\claude-settings\skills\roadmap\build.py
- C:\Users\ShivamSemwal\Clones\claude-settings\skills\roadmap\SKILL.md
- C:\Users\ShivamSemwal\Clones\claude-settings\skills\roadmap\test_build.py
- C:\Users\ShivamSemwal\Clones\claude-settings\skills\waiting-page\page.html
- C:\Users\ShivamSemwal\Clones\claude-settings\docs\decisions\lease.md
