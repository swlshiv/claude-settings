# Brief: PR 2 of step ready-rebuilds-generated-pages: the ready pass rebuilds all three generated pages

Repo swlshiv/claude-settings, from origin/main AFTER PR 4275 (concept pages written only on change, `lint/hook_catalog.py` `concept_write_needed`) has merged. Branch `ready-rebuilds-pages`, draft PR. Read first, whole: the plan `ready-rebuilds-generated-pages-plan.md` (its "PR 2" part) and the refuter verdict `ready-rebuilds-generated-pages-plan-refuter.md`, both in this folder. PR 1 (cheap checks first) merged as PR 4269.

## The owner's words (by Mac mail)

23:38 CST Dec 3, 2026: "for sure approved ..." and 23:40: "agreed" (the tool rebuilds; not a manual check). 01:38 CST Dec 4, 2026, on question 88 (Mac key 89e): approved "do both, in order. 89a lands now: the tool rebuilds all three pages during the ready pass, each proven, so misses stop this week." 89a is the option put to him as: "the tool rebuilds catalog and concept pages and their commit counts as page-only, each page proven: the catalog byte for byte, a concept page by its generated block plus unchanged text outside it. ... Lose: the merge checks accept one more commit shape, guarded by a proof per page; each carried page commit adds up to about 29 s of proof on a merge."

Build nothing beyond these words and this brief without a question first.

## What to build

1. `merge/merge.py`, next to `rebuild_records` and built on `run_records`: one function that, in the merge worktree, runs the records generator, the catalog generator, then the concept write (which since PR 4275 writes only pages that changed). The result is ONE tool-made commit, made only when a page changed. Called from `draft_step` where `rebuild_records` is called today (so `--ready`, and `--confirm` on a draft, as the records rebuild behaves today: say in the record that this keeps main's call site, read at `draft_step`). Not from `heal_page` or the ready confirm.
2. `page_only` accepts a commit whose files all sit in a generated-page set that `lint/hook_catalog.py` exports as a constant (rule building-allow-list-is-the-constant: point at the constant, no copy): `docs/records.md`, `docs/catalog.md`, `docs/concepts/*.md`.
3. `page_is_generated` proves ONLY the pages the commit touches (a records-only commit keeps today's cost): records and catalog byte for byte against the generator at that commit; a concept page through the existing home `concept_regenerated` in `lint/check_silent_undo.py` (text outside the block equals the parent's, recorded commits descend, the render matches). Do NOT prove a concept page with `--concepts --check` alone: it passes a hand edit outside the block. A page that fails its proof is not page-only (the commit then owes a fix verifier, as any commit).
4. Silent undo: the tool's commit must pass "Silent undo check" as made. Concept and records pages are already excused; for the catalog add what the plan names (a `Drops-lines: docs/catalog.md` trailer) only if the check needs it; accept no new commit shape in that check.
5. The open-PR clash is still read before any rebuild (`clash_verdict` reads the head before the rebuild); do not change it.
6. Out: the Map check page; moving pages off PR branches (the Mac lane's 91a pick: move none); `ready_page_state` and guard `records-page-ready` (leave; name them in the record as still judging only the records page).

## Records

- Decision `records-index-at-merge`: widen its `--ready` line and its page-only definition to the three generated pages, with the owner's 01:38 words, the proof per page, and the cost sentence (measured, one timing each on the PC, Dec 3: catalog about 15 s, concepts about 14 s per pass; proof up to about 29 s per carried page commit that touches both; a records-only commit unchanged).
- Decision `merge-practices` M3: the "page-only commits" wording.
- The relayed-yes grant in `.claude/CLAUDE.md` says "a page-only commit": do NOT edit that file. Say in the PR body that the meaning of page-only widens under the owner's 89a, so the Sim Manager can ask him whether the grant line needs a word.
- PR body: `Rules checked:` lines for each record changed.

## Tests (decision test-practices: extend before add; red through `bin/red-run`, for the named cause; counts, no wall clock)

- Extend `test_the_generator_runs_in_the_merge_worktree_in_records_only_mode` (merge/test_merge.py; the cost test that pins generator runs).
- Stale-catalog and stale-concept rows in class `DraftReady`: the tool rebuilds, commits once, and the catalog check then passes in the worktree; a page still stale after the rebuild still fails "Hook catalog check".
- Rows in `PageOnlyRecordCarry` and `test_a_relayed_yes_survives_a_page_only_rebuild_commit_on_the_claim_head`: a tool-made catalog commit and a tool-made concept commit carry; CONTROLS that must refuse: a hand edit to the catalog; a hand edit to a concept page's prose outside its block; a commit that mixes a generated page with any other file.
- A cost row: a records-only commit runs no catalog or concept proof.
- The concept suite is `lint/test_hook_catalog.py`.

## Done when

Each new row is red on main and green on the branch. Each alone through `verdict`: the named classes or cases (never a whole heavy file, never the whole `cheap-lints`, do not wait on the scope detector suite); `python3 lint/hook_catalog.py --check`; `python3 lint/hook_catalog.py --concepts --check`; `python3 lint/check_cost_pins.py`; `python lint/check_comment_narration.py --base origin/main`; `python3 lint/check_red_run.py --base origin/main`; `python lint/find_time_pinned.py --check --base origin/main .`; `python3 lint/check_mutant_anchors.py`; `python bin/ci-job checks --step "<name>" --base origin/main` for "Rules and records move together", "Windows split guard", "No-window spawn check", "Silent undo check", "Cost line pins". The mutation shards and the scope detector suite are CI's.
