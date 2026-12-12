# Test plan for PR 2 of step ready-rebuilds-generated-pages (from the first test author, stopped by the load brake before writing; with the Sim Manager's picks)

Brief: `ready-rebuilds-pages-pr2-brief.md` in this folder. This file adds the test shape only.

## Picks

- One predicate, `is_generated_page(rel)`, in `lint/hook_catalog.py`, is what merge.py calls; beside it a constant `GENERATED_PAGES` that lists the exact fully generated paths (`docs/records.md`, `docs/catalog.md`). Concept pages come from the existing `is_concept_page`, which already leaves out `docs/concepts/README.md`. No bare `*.md` glob.
- The fake generator in `merge/test_merge.py` becomes a module function shared by `RecordsEnv` and `DraftReady`: it writes `docs/catalog.md` on a plain run when `hooks/` exists, compares on `--check`, and does nothing on `--concepts`. Concept rows run the real generator with a pushed `origin/roadmap` store. The ready-check answer runs `--check` in the worktree.
- Controls and the cost row may be green on main; only rows that pin new behaviour must be red. The report says which is which.

## Rows red on main

- The extended draft-generator test (`test_the_generator_runs_in_the_merge_worktree_in_records_only_mode`): records, catalog, concepts run in that order.
- `DraftReady`: a stale catalog and a stale concept page are rebuilt in one commit.
- `PageOnlyRecordCarry`: a tool-made catalog commit and a tool-made concept commit carry.
- `test_a_relayed_yes_survives_a_page_only_rebuild_commit_on_the_claim_head`: a catalog subcase.
- `lint/test_hook_catalog.py`: `GENERATED_PAGES` and `is_generated_page` exist (red by an assert, not a crash).

## Controls and cost, green on main by design

- `DraftReady`: no page changed means no commit; a page still stale after the rebuild (`RECORDS_MODE=silent`) still fails "Hook catalog check".
- Not page-only: a hand-edited catalog; concept prose edited outside its block; a generated page mixed with another file; a commit touching only `docs/concepts/README.md`.
- Cost pin in `test_q`: a records-only commit runs one `--records-only` generator and no catalog or concept proof.
