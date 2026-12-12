# The page's copy in git: what exists, landed and is missing (audit)

## Brief, word for word

Audit: what exists, what landed and what is missing of a build that keeps the repo's one page (the artifact that holds the owner's waiting items) in sync with git. Read only; repo swlshiv/claude-settings, checkout C:\Users\ShivamSemwal\Clones\claude-settings (read the default branch and the record branch by `git fetch -q origin main roadmap` then `MSYS_NO_PATHCONV=1 git show origin/<branch>:<path>`; switch no branch; write scratch only under your own subfolder of the scratchpad; in Git Bash write `gh api` endpoints with no leading slash).
The owner's words, 01:27 CST Dec 5, 2026: "i thought part of the work on this was to develop a synchronzied system -- i'd tell windows to check open/draft/closed/draft prs + plans/prose on this". Context: the page's items and his answers live in the artifact's own database; the record branch holds a backup under `waiting/`, written only by an export, last commit there 2026-11-19.
Search all of these and report what each says about a page-to-git sync (an export on a schedule or on each answer, a two-way sync, a check that the copy is fresh, a restore from the copy):
1. Pull requests: `gh pr list --repo swlshiv/claude-settings --state all --search "<terms>" --limit 50 --json number,title,state,isDraft,mergedAt,headRefName` for terms such as waiting page export, export_page, waiting-data-in-repo, page sync, page copy, page backup, waiting items repo, receipts; then confirm each candidate's state by REST (`gh api repos/swlshiv/claude-settings/pulls/<n> --jq '{state,draft,merged,merged_at}'`): a search only finds candidates.
2. Decisions and debts on the default branch: docs/decisions/ (waiting-data-in-repo, anything naming the page copy, the page writer, export), docs/debts/, docs/notes/.
3. The skill: skills/waiting-page/SKILL.md and its reference/ files (copies-and-accounts.md, repo-pages.md), and the scripts it names (export_page.py and any restore or check script): what runs the export, when, under which session role, and whether anything checks the copy's age.
4. The record branch: `waiting/` (its newest commits and what wrote them), roadmap steps that name the sync (grep roadmap/data for waiting, export, page copy), plans/ and briefs/ on that branch.
5. The ledger plans: C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\ and the two sheets ledger/claude-settings-open-work.md and ledger/claude-settings-done-work.md (grep only; do not load them whole).
Report in 30 lines or fewer, three lists: LANDED (what is built and on the default branch, with PR numbers and the file and symbol), PLANNED OR OPEN (PRs, steps, plan files, with state and date), MISSING (what a synchronized system would need that nothing found provides: for example an export after each answer, a freshness check, a writer session that is named for this repo). Then one line: why the copy is 16 days old, as far as the evidence shows (a cause you measured or read, or "unknown"). Counts and states from REST, never from the search.

## Plan, word for word

The sync is half built. The export, the scan, the delete rules and the rebuild and merge guards are on main. Every trigger for the export is manual or tied to one session's own turn. No schedule, no per-answer trigger, no two-way sync and no freshness check is on main. The one unmerged PR that adds a per-answer trigger is open and idle.

**LANDED** (all merged, confirmed by REST)
- PR 1107, 2026-11-02: the export. File `skills/waiting-page/export_page.py`; decision `docs/decisions/waiting-data-in-repo.md`. It copies the six collections to `waiting/` on the record branch, commits only on change, and has "no timer, no watcher".
- PR 1154 (page HTML and files), PR 2360 (`--account`, `--rebuild`), PR 2424 (`--merge` of another account's copy), PR 3468 and PR 3530 (receipts, all six collections append-only), PR 3547 (links per account), PR 3794 (deletes closed items, verified by key, 2026-11-23).
- PR 1287 plus PR 3529: Stop check `export_check` in `hooks/feedback_guard.py`. It refuses to end a turn that wrote the page with no later copy commit. It fires only in the page writer's own session. PR 3529 (2026-11-16) matches a cloud-label writer.
- PR 4185 (2026-12-03): `--rebuild` and `--merge` refuse a copy outside a git checkout (`export_page.py:1021-1045`). `reference/republish.md` has the restore from the copy.
- `skills/waiting-page/stale_pages.py` checks whether the live page matches `page.html`, not whether the copy is fresh. The skill says the export runs "at each writer wake" (`SKILL.md:27`; `reference/copies-and-accounts.md:11`).

**PLANNED OR OPEN**
- PR 3270 (open draft, idle since 2026-11-14): each owner Send wakes the writer, which exports. It is the build of ruling `own-757-a-send-exports` (owner, 14:24 CST Nov 13). It adds a wake-counts-as-a-write case to `export_check`. It was stacked on PR 3212. The owner said on Nov 23 "yes it's still wanted with more work attached" (ledger `claude-settings-gripes-owner-decisions.md:102-109`). Open-work sheet lines 130, 241, 386 and 464 name it, and line 464 lists it among the stale drafts to revive, re-port or close.
- Closed unmerged on 2026-11-19 in the stale-draft close run (`plans/stale-drafts-2026-11-19.md`; each row is owner-cited). PR 3212 and PR 2829 are the decision `page-one-store` ("git is home, the database is the live view, export timely"). PR 2907 is the check that only recovery modes read the copy. PR 2879 is `stale_pages.py --lag`. On main `docs/decisions/page-one-store.md` does not exist, and `--lag` and `--copy-age` are not in `skills/`, `lint/` or `hooks/`.
- Steps on the record branch (`roadmap/data/steps/`). `waiting-copy-age-read` is todo, tied to PR 3212. `waiting-lag-read` and `waiting-copy-backup-only` are marked doing, tied to closed PRs 2879 and 2907. `page-data-one-store` is marked doing, tied to closed PR 3212. `page-writer-commits-same-turn` is todo. `degen-page-export` is todo (owner at 12:12 CST Nov 13: wait on a confirmed last step before the universal git plan). `writer-writes-git`, `retire-page-copy` and `site-wakes-writer` are parked behind `page-data-one-store`. A claude.ai page cannot call an outside host (probe step `waiting-site-probe`), so a page-side push to git is ruled out.
- Open-work sheet: `step:page-copy-outside-git` is in build. Line 373 (K11) and `group-9-plan.md:13`: `--merge` still drops live docs.
- Gripe `mac-gripes-dec2.md:36` (2026-12-02): a rebuild loaded a copy 6 days behind the record tip and showed 20 closed items open. PR 4185 is the fix.

**MISSING**
- Nothing exports on a schedule, on each answer, or on a hook. Only the writer's own turn triggers it. PR 3270 would add the Send wake.
- No freshness check on main compares the copy's newest commit with the page's last write. `--copy-age` was never built.
- No two-way sync. Answers go from the page to git only, and git goes to the page only by rebuild or merge.
- No named writer for claude-settings. The extras key `page-writer` is stale (`docs/debts/layout-writer-key-stale.md`). The gmail account has no exporting writer.
- Nothing reads PRs, plans or prose into the page. I found no plan for it, and the owner's 01:27 request is not recorded anywhere I searched. Also no `ArtifactData` access to the live page's database, so the live page's last write time is unknown.

**Why the copy is 16 days old:** The evidence shows no writer session has run since Nov 19. The last `waiting/` commit is 2026-11-19T02:39Z. Triage 12 wrote its wind-down handoff at 06:17Z that day. Only three commits have landed on the record branch since, and none touch `waiting/`. The role-definitions plan records that the owner said claude-settings's own triage page was "turned off for now" (`claude-settings-role-definitions-plan.md:12`, drafted 11:12 CST Nov 24). With no writer, `export_check` never fires and nothing else exports. What the page's database holds since then is unknown.

**Done:** audit read-only, nothing written.

Key paths: `C:\Users\ShivamSemwal\Clones\claude-settings\skills\waiting-page\export_page.py`, `...\hooks\feedback_guard.py`, `...\docs\decisions\waiting-data-in-repo.md`, `C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\claude-settings-role-definitions-plan.md`.
