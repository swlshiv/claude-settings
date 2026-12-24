# Generated pages off PR branches (111c): build brief and plan

## Brief, word for word

Plan the build of step:generated-pages-off-pr-branches in swlshiv/claude-settings (checkout C:\Users\ShivamSemwal\Clones\claude-settings; read origin/main by `git fetch -q origin main` then `MSYS_NO_PATHCONV=1 git show origin/main:<path>`; switch no branch; edit nothing).
Owner ruling (by Mac mail, about 23:16 CST Dec 4, 2026), quoting option c ("c: move all three now (about 110 files). Gain: no page ever clashes. Lose: the largest build, and it reaches child repos."): "approved, ask the windows session which i think i also spoke to about this also (ideally it lands it not us)". So: move all three generated pages (docs/records.md, docs/catalog.md, docs/concepts/) off PR branches. Add nothing beyond those words.
Read whole first: C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\generated-pages-off-pr-branches-brief.md, generated-pages-off-pr-branches-plan.md and generated-pages-off-pr-branches-plan-refuter.md (the priced options 91a, 91b, 91c and the refuter's objections). Then re-check their claims against main today: decision records-index-at-merge, the merge tool's page-only commits and `relayed_head_holds` in merge/merge.py, the ready pass's page rebuild (PRs 4285 and 4315 merged today), and every reader of the three pages (lints, hooks, the map, skills, child-repo templates).
Deliver a build plan for option c only:
- Where the pages live after the move and who writes them, with the premise each choice rests on (file and symbol).
- Slices that can each merge alone and leave main green, in order, each with its files (count them), the tests that must be re-pointed (red then green), the records to rewrite, and the check that proves the slice done. Mark which slices can run in parallel.
- Which slices touch a repo other than claude-settings, naming each repo's role only as "child repo N" with what changes there (the ledger is public: no private repo names).
- What the merge tool, the ready pass and the review-record rules no longer need once the pages are off PR branches (deletes), and what must not be deleted yet.
- Every stale or wrong claim you found in the three plan files.
- Risks: an act that cannot be undone, a guard verdict that changes, a window where a page is missing or stale.
- Open questions that are the owner's (a rule, money, an act that cannot be undone), each with options; and picks the builder session may take.
Keep the plan under 250 lines.

## Plan, word for word

**Plan: step generated-pages-off-pr-branches, option c (move all three pages)**

The move can be done in seven slices. Each can merge alone and leave main green. The real edit list is about 90 files. The "about 110" figure also counted prose mentions in notes and plans. Two answers from the owner gate the build:
- **Q1:** where the pages live. It blocks slice D (the pages job) and slice E (the cutover).
- **Q2:** what child repos do. It blocks slice G (child repos), and through it slice F (the deletes).

Slices A and C can start now, in parallel.

Order matters because `stable` lags main. Three things that run from `stable` would break a cutover made too early:
- the `records-page` guard;
- `check_stable_readers.py:137`, which runs stable's generator with `--records-only --check`;
- the merge tool's records step.

Read at origin/main 5a47ca99a4. Nothing was written.

## Premises

- P1 [owner, relayed] The owner approved moving `docs/records.md`, `docs/catalog.md` and `docs/concepts/` off PR branches. **Holds as relayed.** I cannot read the mail.
- P2 [read] The three ledger files price options 91a, 91b and 91c. **Fails on the labels.** The files say (a), (b) and (c), and their (c) is "move none". The owner's "c" is "move all three". His quoted words govern.
- P3 [read] PR 4285 (the ready pass rebuilds all three pages) and PR 4315 (page-only grant wording) merged today. **Holds:** 56324d4155 and a2430259ea.
- P4 [read] The ready pass writes all three pages, and the page-only walks carry its commits. **Holds:**
  - `rebuild_pages` writes them (`merge/merge.py:2869-2907`).
  - `page_only` (:2603) feeds `proven_head` (:6790), `relayed_head_holds` (:6861), `claim_only` (:2550) and `clean_merges_after` (:7644).
- P5 [read] The move reaches child repos. **Holds.**
  - Child repos 1 and 2 (clones on this PC) both track `docs/records.md`.
  - The shared merge tool writes the page in every repo (`merge.py:319`, `RECORDS`).
  - Neither child repo had a record branch in its origin refs at its last fetch. Other child repos are unknown, because the brief named no gh call.
- P6 [read] `git add -A` skips ignored files. So once a repo's `.gitignore` lists the records page and the catalog, even an old tool at `stable` adds no page commit. **Holds:** `rebuild_records` (:2828-2836) and `rebuild_pages` (:2879-2881) judge by `add -A` plus `write-tree`.
- P7 [read] The live `records-page` guard refuses a commit that deletes the page. **Holds.** A deletion reads as page id "", which is not one of the HEAD, base or origin ids (`hooks/guard_merge.py:1179-1182`).
- P8 [read] A missing page fails `--check` (`lint/hook_catalog.py:1361-1364`). `check_stable_readers.py:137` runs stable's copy against the head. **Holds.**
- P9 [read] Silent undo reads a concept page's hand text, outside its block, as a home (`lint/check_silent_undo.py:973-982`, `shared_places`). Glossary scans those pages too (`check_glossary.py:530`). **Holds.** So moving whole concept pages would remove homes and cause false alarms.
- P10 [read] Child repos call claude-settings actions. **Holds.** Child repo 1 pins them to a main sha. Child repo 2 uses `@stable`.
- P11 [read] The roadmap branch has been idle since Nov 26 (38366d1a5f). Decision `runner-state-on-record` gives it one writer, triage. **Holds.**
  - The guard `roadmap-one-writer` judges only a session's `git push` (`guard_merge.py:3023-3034`). A CI push is outside it.
- P12 [read] `stable.yml` (`move` job, `contents: write`, one move at a time) is a working template for a job that pushes a branch. **Holds.**

## Where the pages live, and who writes them

- **Records page and catalog.** Deleted from main and listed in `.gitignore`.
  - The pages job writes them at the same paths on the branch Q1 picks. The default, pending Q1, is a dedicated branch (option ii).
  - Readers use `git show origin/&lt;branch&gt;:docs/records.md`.
  - A session offline runs the generator. The local copy it writes is ignored, so it cannot be committed (P6).
- **Concept pages.** Split, and not moved whole (P9).
  - The hand text stays on main: title, purpose and `## Members`, with the block markers left empty. This is a "source page".
  - Only the generated block moves. The pages job writes full pages, blocks filled, to the branch.
  - Departs from: the whole-folder move that was priced, which would take hand-written members out of PRs. Not blocking.
- **The pages job.** A new workflow file, `pages.yml`. It runs one shared action, `actions/pages` (the one home for this repo and the child repos, the same way they already use `stable-mover`, `stamp` and `zizmor`).
  - It runs main's generator at the pushed sha with `--out`, on a full clone (the concept store needs `origin/roadmap`).
  - It commits only the pages, pushes, and retries on a non-fast-forward.
  - The name "page writer" is not used: GLOSSARY.md gives that term to the waiting-page session.

## Slices, in order

**A. The generator learns an output root, and the check stops comparing pages.** Claude-settings. Runs in parallel with C. About 4 files:
- `lint/hook_catalog.py`, `lint/test_hook_catalog.py`, `merge/test_lane_lint.py`, `lint/test_check_stable_readers.py`.
- **Changes:**
  - `--check` compares no whole page. It renders and reports source problems only, and a missing page passes.
  - On concept pages, `--check` passes a source page whose members resolve. An unknown member or a deleted member record still fails. A filled block is checked as today.
  - `--out DIR` writes every page under DIR.
  - Without `--out`, the concept write leaves a source page alone.
- **Tests to re-point, red then green** (P2, red on a named old commit, through `bin/red-run` on 5a47ca99a4; P12, extend before add; P11, test the rule's allowed cases):
  - `test_hook_catalog` b10 and f18.
  - `test_lane_lint` :5183 and :5207 (a stale catalog no longer refuses the draft).
  - New rows on existing cases: a missing page passes; a source page passes; a source page with an unknown member fails; `--out` changes no tracked file.
- **Check:** `verdict python3 lint/test_hook_catalog.py` and `verdict python3 merge/test_lane_lint.py` pass.
- **Note:** "Hook catalog check" stops refusing a stale catalog. That is a change to a check's verdict, so it needs a fresh reviewer.

**C. The records-page guard allows deleting the page.** Claude-settings. Runs in parallel with A. 2 files:
- `hooks/guard_merge.py` (`records_page_hit`), `tests/guard/s16689-records-page.py`.
- **Test, red then green:** add rows to the s16689 table. Deleting the page is allowed. Changing it is still refused.
- **Check:** `verdict python3 tests/guard/s16689-records-page.py` passes.
- **Note:** this turns a refusal into an allow, so it is a guard verdict change. The harm is low: before the cutover, the ready pass restores a page a lane deleted (P6 does not apply yet). It needs a fresh reviewer, and the net-value test if it reaches round 3.

**D. The pages job, with no reader switched yet.** Claude-settings. Needs A on main, and Q1. About 5 files:
- `.github/workflows/pages.yml`; `actions/pages/action.yml` and its script; a test that extends the existing action-test pattern (P12); `.github/scripts/ci-scope.sh` plus `lint/test_checks_step_scope.py`, if the path table demands it (unknown).
- **Record:** add the job's section to decision `records-index-at-merge`, with its cost line (rule `outcomes-mechanize-rules`): one runner job and at most one push per main push. The run time is unmeasured.
- **Check:** after one push to main, the target branch gains a commit that touches only `docs/`.
  - While main still tracks them, its `docs/records.md` and `docs/catalog.md` equal main's copies at that sha, byte for byte.
  - Its concept blocks equal main's blocks once the `Built from` lines are removed.

**E. Cutover in claude-settings.** Needs A and C on `stable` (check with `git merge-base --is-ancestor &lt;merge&gt; origin/stable`), D green on at least one push, and Q1. About 40 files:
- **Page and config edits:**
  - Delete `docs/records.md` and `docs/catalog.md`, and add both to `.gitignore`.
  - Empty the block in 28 concept pages.
  - Update `docs/concepts/README.md`, the `.gitattributes` comment, the `checks.yml` comment at :569, `README.md:33`, and the pointer at `docs/map/hooks.md:3`.
- **Records rewritten in place:**
  - `records-index-at-merge`: new title, and the ruling becomes the owner's Dec 4 words. It files an owner ruling, so it needs a fresh reviewer.
  - `hook-catalog-page`, M7 in `merge-practices`, `one-layout-every-repo:21`, `notes-merge-union`, `agent-model-cap:341`, `outsider-fixed-numbers:74`.
- **The commit must carry `Drops-lines:` lines** for both pages and for each concept page. Otherwise silent undo flags every dropped row. A `Drops-lines:` line is the excuse it already reads, so this is no new commit shape.
- **Test to re-point:** `lint/test_notes_union_merge.py:183`, only if it goes red.
- **Check:** the PR's cheap lints, "Hook catalog check" and silent undo pass. Then a ready pass on one PR opened after the cutover pushes no page commit.

**G. Child repos, one lane each.** Needs C on `stable`, D, and Q2. Each lane can run in parallel with E. About 3 files per repo:
- **Child repo 1:** a caller workflow for `actions/pages` (under Q2 option a), a `.gitignore` line, and deletion of `docs/records.md` with a `Drops-lines:` line. Its pages branch is created by the job's first run.
- **Child repo 2:** the same three edits. It calls actions at `@stable`, so it needs D on `stable`. It also has a stamp workflow: the claim commit stops carrying a page once the page is ignored.
- **Check:** each child's next merge gives a pages-branch commit, and its next ready pass pushes no page commit.

**F. Deletes.** Claude-settings. It splits into four lanes that run in parallel.
- **Done:** claude-settings#5466 merged 22:53 CST Dec 23 (65c898e780c). The start condition and the not-deleted list below are met and done (lane report, Dec 24).
- **Start condition:**
  - A GitHub REST read shows that no open PR head, in any repo the tool serves, holds a `Rebuild the records page` commit or a change to a tracked page.
  - Every child repo has finished its slice G.
- **Why it waits:** the tool is shared. Deleting `rebuild_pages` earlier would stop a child repo's page with no replacement.
- **Lanes and their files:**
  - F1, merge tool: `merge/merge.py`, `merge/test_merge.py`, `merge/test_lane_lint.py`.
  - F2, guards: `hooks/guard.py` (dispatcher lines), `hooks/guard_merge.py`, the s16449 and s16689 guard tests (retired), and `tests/guard/s43727-ready-hook-budget.py` (re-pointed).
  - F3, CI scope: `ci-scope.sh` (only the `docs/records.md` entry near :327), `lint/test_ci_scope.py`, `bin/ci-job` (`CARRY_RECORDS`, :843), `lint/test_ci_job.py`.
  - F4, lints: `lint/check_silent_undo.py` (the generated-page oracle, about :1092-1190; keep `shared_places`), its test, and `check_stable_readers.py` (records row) with its test.
- **Records to rewrite:** `pr-review-record`, `verified-trailer`, `push-skip-on-proven-tree`, `lanes-run-no-full-ci-job`, `merge-needs-current-base`, `stable-branch`, `github-apps-keep-access`, `stale-cites-at-merge`, and M3 in `merge-practices`.
- **Notes and debts to retire:** `hand-edited-records-page-carries`, `confirm-repeats-page-proofs`, `records-guard-verdict-varies`, and the page lines in the old notes file (deletes only).
- **Check:** `verdict` on each suite touched, plus one ready pass and one relayed-yes confirm on a live PR.

**What runs in parallel:** A with C. G1 with G2, and both with E. F1 to F4 with each other. D runs after A. E runs after A, C and D. F runs last.

## Deletes, and what stays

- **Deleted in F, once off PR branches:**
  - Rebuilds and heals: `rebuild_pages`, `tracked_pages`, `head_generator`, `head_render_differs`, `fetch_store`, `page_lines`, and the records step in the draft step, the claim and the ready confirm. Also `heal_page`, `take_base_page`, `page_conflict_only`, `page_repair`, `records_proof`, `merged_page_stale`, `stale_merge_text`, `ready_page_state`, and `REPAIR_UNCHANGED`.
  - Proofs and shapes: `pages_generated`, `concepts_generated`, `page_is_generated`, `page_only` with every use of it, the `repair_shape` check in `proven_head`, the page `Drops-lines:` lines in `commit_claim`, `PAGE_SUBJECT`, `VERIFIED_PAGE`, `VERIFIED_PAGES`, `VERIFIED_BASE_PAGE`, and `beyond_records`.
  - Guards `records-page` and `records-page-ready`, and the page path in the records-only CI skip.
- **Not deleted before F's start condition:** `page_only` and the page carries in `proven_head`, `relayed_head_holds`, `claim_only` and `clean_merges_after`. Open PRs that carry old page commits still need relayed yeses and review-record carries.
- **Never deleted:**
  - `records_only_skip`. It also serves comment-only changes (`ci-scope.sh:6`, `:388`; 326 uses in `checks.yml`).
  - `base_merge_commit`, and the `heals_stale_page` gate on clean merges of the base. The relayed-yes grant names "clean merges of main".
  - `shared_places`, and the concept member check.

## Stale or wrong claims in the three ledger files

1. Option letters: the plan's (c) is "move none". The owner's "c" is "move all three".
2. "`impeccable-sync` is the one workflow that can push" (plan P4, refuter P4). `stable.yml:33-35` can push too.
3. The plan says "write mode re-stamps every page" (S1). Fixed since: `concept_write_needed` (`hook_catalog.py:1123-1131`).
4. Plan §1 says lanes write the catalog and concept blocks by hand. Since PR 4285 the ready pass writes them (`rebuild_pages`).
5. The plan says a writer for the roadmap branch means "loosening a guard". Wrong: the guard does not judge a CI push. What changes is the one-writer premise in decision `runner-state-on-record`.
6. Cites that moved:
   - `page_conflict_only` 2783 → 3015; `heal_page` 6597 → 6910; `rebuild_records` 2669 → 2828.
   - `clash_verdict` 5979 → 6213; `cross_measure` 3928 → 4162.
   - The guard 3246 → 3273; the PR waiver 1329-1330 → 1362-1363.
7. Records-page file counts: 41 (plan) and 50 (refuter). Today it is 52, prose mentions included.
8. "Whether each child repo has a record branch is unknown." Two child repos on this PC have none.
9. The refuter's wrong-generator point is fixed for the ready pass (`head_generator`, :2846). It is still open for the proofs (`pages_generated`, the tool's copy) and for the records heal.
10. P5 still holds in substance: `clash_verdict` reads `info["head"]`, the head before the rebuild (`merge.py:6708`). The sentence "run after the rebuild" in `records-index-at-merge` misleads, because the timing is true but the head read is not the rebuilt one. Rewrite it in E.
11. Not checked by me: "Open-work line 566, no triage session runs". Unknown.

## Risks

- **Open PRs at the cutover (window).** A PR that already carries a page commit hits a modify/delete conflict with main. The old heal reads the base's page and stops (`take_base_page`, :6900-6902). Each such PR costs one hand merge. Builder pick: drain ready PRs first.
- **Pages lag main (window).** The lag is one job run, or one CI run under a trigger on green. Concept blocks also lag the ruled store until the next push. A reader offline sees a stale copy, or runs the generator.
- **Verdicts that change:** "Hook catalog check" (slice A) and `records-page` (slice C), as allows; and in F, two guards retired and the page carries removed.
- **Acts that cannot be undone:** none. The deletes revert with git, and new branches can be deleted.
  - Live-system changes: a workflow gains `contents: write` (slice D), and work lands in child repos (slice G). Both are covered only once the owner answers Q1 and Q2.
- **Order traps:** making slice E before A and C reach `stable` turns a stable-copy lint red (P8), and the guard refuses the delete commit (P7).

## Input Needed

- **Q1, where the pages live.** Blocks D and E.
  - (i) The roadmap branch, written by CI. Gain: it matches the 89e wording. Lose: two writers on that branch, push races with triage, and decision `runner-state-on-record` must change.
  - (ii) A dedicated branch, written by `pages.yml`. **Recommended.** Gain: one writer, built from the `stable.yml` template. Lose: one more branch name.
  - (iii) No stored copy: each reader runs the generator. Gain: no write token. Lose: no shared page to point at.
- **Q2, child repos.** Blocks G, and so F. Work in another repo needs asking first.
  - (a) Each child repo calls `actions/pages`. **Recommended:** one home.
  - (b) Child repos keep no stored page, and run the generator on demand.
- **Q3, concept split.** Departs from: moving the whole folder. Not blocking. The default is to keep the hand text on main (P9).
- **Q4, grant wording.** Last in order, not blocking. After F, drop the page-only clause from three places: the relayed-yes grant, the Lane draft PR grant (both in `.claude/CLAUDE.md`), and rule `git-integration-branch-merge`. Options: drop at F (recommended), or keep.

**Picks the builder session may take:**
- the trigger: on push (fresher pages), or on green main (the `stable.yml` pattern);
- the retry count;
- whether to tidy the dead exclusions in `stale_cites.py` and `check_glossary.py`;
- when to cut over;
- whether to split F further.

## Next

A refuter gets the brief and this plan, word for word. Slices A and C can start now. No background task was started.

Key files:
- `C:\Users\ShivamSemwal\Clones\claude-settings\lint\hook_catalog.py`
- `C:\Users\ShivamSemwal\Clones\claude-settings\merge\merge.py`
- `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\guard_merge.py`
- `C:\Users\ShivamSemwal\Clones\claude-settings\lint\check_stable_readers.py`
- `C:\Users\ShivamSemwal\Clones\claude-settings\.github\workflows\stable.yml`
- `C:\Users\ShivamSemwal\Clones\claude-settings\docs\decisions\records-index-at-merge.md`
