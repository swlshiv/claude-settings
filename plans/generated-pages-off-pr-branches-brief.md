# Brief: price moving the generated pages off PR branches (plan only, read only)

Repo swlshiv/claude-settings, read at origin/main (`git fetch -q origin main roadmap`; `MSYS_NO_PATHCONV=1 git show origin/main:<path>`). Step `step:generated-pages-off-pr-branches`. Write no file. Nothing is built from this plan until the owner says yes.

## The owner's words and history (by Mac mail aa971c5b4c50)

- 01:38 CST Dec 4, 2026: he approved "89e" on question 88. Its second half: a Plan agent plus a refuter price moving all three generated pages (docs/records.md, docs/catalog.md, docs/concepts/) off PR branches to the roadmap branch, with a file count each, and bring it back as a yes/no.
- 08:59 CST Dec 1, 2026: he asked the same for the records page. A refuter then priced that move at about 49 files. Ruling 22e (11:02 CST Dec 1) chose the repair instead.
- 00:59 CST Dec 4, 2026: he reopened it for all generated prose.
- 23:35 CST Dec 3: "why is that not just mechanically done timely?" (on a generated page going stale and failing a ready pass).

## Why it matters (measured this week on this PC)

A branch that regenerates docs/concepts pages or docs/catalog.md clashes with every other ready PR that also regenerated them (the merge tool's open-PR clash row): PR 4264 failed two ready passes on it on Dec 3 and 4, PR 4257 one. Each costs a merge of main, a regenerate, a fix check and a new pass (a pass is 244 to 855 s alone).

## Answer in the plan

1. For each of the three pages: its generator, every reader (checks, the merge tool, hooks, skills, the map, CI steps, tests and fixtures), and every writer. Give the file count that a move touches, per page, as a list of paths. Search exhaustively; a missed reader is the main risk.
2. What "on the roadmap branch" means in practice for each: who writes it and when (at merge, by the merge tool's own commit, by CI on main, or on demand), and what a reader on a PR branch or in a session then reads.
3. What a PR no longer carries, and what check still proves a record or hook change is reflected in its page (or why that check can go).
4. What breaks: decisions that require the page on main (search "records page", "hook catalog check", "concept pages"); sessions that read `docs/` offline; the plain-English map; child repos that copy or point at these pages.
5. The price as three options with a file count and a risk each: move all three; move the two that clash (catalog, concepts) and keep records as 22e ruled; move none and rely on PR 2 of step ready-rebuilds-generated-pages (merge --ready rebuilds the catalog and concept pages, page-only commit with a proof per page, already approved as 89a).
6. One recommendation, and the yes/no question for the owner in his question form (Goal, Problem with its stake, Based on, `Departs from: <main> — <change>`, options with Gain and Lose).

Report: 60 lines or fewer, big rocks only. Premises in the form `P1 [read|measured|notes] ... Source. Holds or fails.`
Prior work in this folder: `ready-rebuilds-generated-pages-plan.md` and its refuter file; search the folder for "records page" for the Dec 1 pricing.
