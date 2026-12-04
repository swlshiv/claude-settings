# Generated pages off PR branches: brief and plan (Plan opus, Dec 4, 2026)

## Brief, word for word

Your brief is this file; read it whole and follow it: C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\generated-pages-off-pr-branches-brief.md
Repo: C:\Users\ShivamSemwal\Clones\claude-settings (read origin/main and origin/roadmap; the checkout may be behind). Read only. Do not run `cheap-lints` or any heavy suite.

## Plan, word for word

Recommendation: move none of the three pages. Moving all three would touch about 110 files, and the branch they would move to has no working writer today. Two small fixes fit the measured clashes better, about 10 files in all.

**Premises**
- P1 [read] All three pages are generated. **Fails in part.** Only the block between the markers on a concept page is generated. The title, purpose and `## Members` list are written by hand (`lint/hook_catalog.py` `render_concept`, about :1088). The silent-undo check reads that hand-written text as a home (`lint/check_silent_undo.py:883-891`).
- P2 [measured] A branch that regenerates the catalog or concept pages clashes with other ready PRs that did the same. **Holds.** A read-only `git merge-tree` of PR 4257 against PR 4262 conflicts on `docs/catalog.md` alone; settings.json and the tests merge clean. PR 4264's concept diff is 13 one-line `Built from records commit` changes.
- P3 [notes] PR 4264 lost two ready passes and PR 4257 one, at 244 to 855 s a pass. I did not measure this.
- P4 [read] The roadmap branch can take the pages. **Fails today.**
  - Its tip is 38366d1a5f, from Nov 26.
  - Guard `roadmap-one-writer` lets only triage push there (`hooks/guard.py:202`, `:3246-3252`).
  - Open-work line 566 says no triage session runs for this repo.
  - CI on main has `contents: read` (`checks.yml:19-20`). The one CI job that can push is `impeccable-sync.yml:12-13,58`, so there is a precedent.
- P5 [notes] PR 2 of step `ready-rebuilds-generated-pages` (the ready pass rebuilds the pages, approved as 89a) would fix the clash. **Fails.**
  - `clash_verdict` reads the head before any rebuild (`merge/merge.py:5979`).
  - `cross_measure` counts a conflict on any path, with no exception for generated pages (`merge.py:3928`).
  - So PR 2 saves passes lost to a stale page, not passes lost to a clash.
- P6 [read] The ruling 22e repair (take main's records page, merge main, rebuild) is built. **Holds.** See `page_conflict_only` (`merge.py:2783-2791`) and `heal_page` (`:6597`).
- P7 [read] The Dec 1 price for moving the records page was about 49 files. **Holds roughly.** Today 41 files name `docs/records.md` or `RECORDS_PAGE` (13 code, 17 tests, 11 records). 80 files do if prose mentions of "records page" count.
- P8 [read] Child repos are affected differently per page.
  - The records page is in every repo: `lint/layout.json:51`, and the merge tool carries the generator (`merge.py:319`).
  - The catalog is only in repos with a `hooks/`, `skills/` or `mods/` folder (`has_catalog_parts`).
  - Concept pages are in this repo only (`.claude/layout-extras.json:28`).
  - Whether each child repo has a record branch is unknown. Where to look: `skills/project-ops`.
- P9 [read] The plain-English map reads these pages. **Fails.** `map.config.json` tracks code only. The only pointer is one prose line, `docs/map/hooks.md:3`.

**What the facts show (simpler routes)**
- S1, concept clashes are self-made churn. Since Nov 27, 22 of 51 non-merge commits to `docs/concepts` changed only the two stamp lines.
  - Write mode re-stamps every page (`_run_concepts`: `commit = tip`, records commit = last commit that touched a member record).
  - `--check` passes a page whose stamp lags and prints only a note.
  - Fix: write a page only when its rulings lines change. This is the prior plan's B1. It needs no answer to question 88, so it can leave PR 2 and land now.
- S2, the catalog clash is a real clash on a page that is a pure function of the tree. Practice M7 says to rebuild a generated table and never merge it.
  - Extend `page_conflict_only` and `heal_page` to `docs/catalog.md`.
  - Make a clash in which only the catalog conflicts a report line, not a counted clash.
  - Concept pages cannot be healed by taking main's side, because that would drop the head's hand-written member edits. So a concept clash keeps counting.

**1. Generator, readers and writers, per page (files a move touches)**
- **Records page.** Generator: `hook_catalog.py --records-only`. Writer: the merge tool (`rebuild_records` :2669, `heal_page`).
  - Readers that change: `merge/merge.py`, `hooks/{guard,guard_merge}.py`, `.github/scripts/ci-scope.sh`, `.github/workflows/checks.yml`, `bin/{ci-job,verdict}`, `lint/{stale_cites,check_glossary,check_silent_undo,check_stable_readers,hook_catalog}.py`, `lint/layout.json`, `agents/reviewer.md`.
  - Tests: 17, for example `merge/test_{merge,lane_lint,ready_pass}.py`, `tests/guard/s16449-*.py`, `tests/guard/s16689-*.py`, `lint/test_{ci_scope,ci_job,layout,stale_cites}.py`.
  - Records: 11, for example `records-index-at-merge`, `merge-practices`, `one-layout-every-repo`, `push-skip-on-proven-tree`.
  - Count: 41, or 80 with prose mentions.
- **Catalog page.** Generator: plain `hook_catalog.py`. Writer: lanes, by hand.
  - Files: `docs/catalog.md`, `lint/{hook_catalog,test_hook_catalog,test_notes_union_merge,test_checks_step_scope}.py`, `merge/test_lane_lint.py` (:5166, :5192), `.github/workflows/checks.yml` (:570-572), `.gitattributes`, `.gitignore` (so a generator run cannot add the page back), `README.md:33`, `docs/map/hooks.md`, `docs/concepts/hook-plumbing.md`.
  - Decisions: `hook-catalog-page`, `catalog-cells-never-cut`, `agent-model-cap`, `notes-merge-union`, `outsider-fixed-numbers`.
  - Count: about 17, plus the writer.
- **Concept pages.** Generator: `hook_catalog.py --concepts`. Writer: lanes, by hand, for both members and block.
  - Files: 28 pages, `lint/{hook_catalog,test_hook_catalog,check_glossary,test_check_glossary,check_silent_undo,test_check_silent_undo,test_retired_names}.py`, `lint/test_ruled_store.py` (maybe), `.claude/layout-extras.json`, `checks.yml:569`.
  - Decisions: `silent-undo-check-design`, `ci-container-earns-its-pull`.
  - Count: about 40, plus the writer.
- **Writer, needed by any move:** a new workflow with write access, its test and its decision record (3 files). Or a change to `roadmap-one-writer` (about 3 files), which loosens a guard and needs your word.

**2. What "on the roadmap branch" means.** Today nobody writes that branch (P4). The workable route is a CI job on each push to main: it runs the generator on a full clone, with the roadmap ref fetched, and pushes to `roadmap`. Its cost is one runner job per merge, which its record must state (rule `outcomes-mechanize-rules`). A PR branch or a session then reads `git show origin/roadmap:&lt;page&gt;`, which is as fresh as its last fetch. An offline session reads a stale copy.

**3. What a PR stops carrying.** It no longer carries the page, and reviewers lose the catalog diff. "Hook catalog check" can then only render and report source problems. It can no longer prove that a hook change's row is current. A check on concept members must stay on PRs: it catches an unknown member, or a member record that was deleted.

**4. What breaks.** Ten or more decisions say the page is on main (counted in 1). Concept members move out of lane PRs and into triage's hands. Sessions reading `docs/` offline lose the pages. The map loses one pointer. Child repos lose their records page unless each has a record branch (unknown).

**5. Price**
- **(a) Move all three:** about 110 files. Risk: records reaches every child repo, a new writer is needed, pages lag main, and hand-written members leave PRs.
- **(b) Move catalog and concepts, keep records as 22e ruled:** about 60 files. Risk: the same writer gap and member split, and the lost catalog diff.
- **(c) Move none:** about 10 files.
  - S1: `lint/{hook_catalog,test_hook_catalog}.py`.
  - S2: `merge/{merge,test_merge,test_ready_pass}.py`, the page constant in `hook_catalog.py`, decisions `records-index-at-merge` and `merge-practices`, and the page-only wording in `.claude/CLAUDE.md`.
  - Risk: the clash row and `page_only` accept more, and a real concept-member clash still counts.
- **Proof for (c):**
  - S1: a row in `lint/test_hook_catalog.py`. A moved store tip with unchanged rulings lines writes no file. Control: an added member writes the page with new stamps.
  - S2: rows in `test_merge.py`. A clash on the catalog alone is a report line, which is the case the rule allows. A clash on the catalog plus another file still counts. A conflict with main on the catalog alone heals in three commits and keeps the proof.
  - Each row is shown red on main through `bin/red-run`.
  - Practices used: P12 (extend before add), P2 (red first on a named old commit), P11 (test the rule's allowed cases), M3 (heal commits ride a proven head), M7 (rebuild a generated table).

**Input Needed: question 88, second half (yes/no)**
- **Goal:** stop ready passes that are lost to generated pages.
- **Problem:** two PRs that both regenerate the catalog or concept pages clash, and each lost pass costs 244 to 855 s, plus a merge of main and a new pass.
- **Based on:** the 4257 and 4262 merge-tree read; 22 of 51 concept commits this week are stamp-only; the roadmap branch has had no writer since Nov 26.
- **Departs from:** main counts every clash, and `page_only` accepts the records page only. Under (c) a clash on the catalog alone is healed at merge, and concept writes stop re-stamping pages they did not change.
- **Yes (recommended):** move none and build (c).
  - Gain: about 10 files, no new writer, no change for child repos.
  - Lose: the clash row and the page-only commit accept more, and the relayed-yes grant's "page-only commit" covers the catalog too. A real clash on concept members still costs a pass.
- **No:** price (b) as a build.
  - Gain: no generated page clash on PRs at all.
  - Lose: about 60 files, a new writer with write access, pages that lag main, and concept members that move off PRs.

**Next.** A refuter gets the brief and this plan, word for word. No files were written.

Files: `C:\Users\ShivamSemwal\Clones\claude-settings\merge\merge.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\lint\hook_catalog.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\guard.py`, `C:\Users\ShivamSemwal\Clones\claude-settings\lint\check_silent_undo.py`, `C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\ready-rebuilds-generated-pages-plan.md`
