# Brief: a concept page is rewritten only when its rulings lines change

Repo swlshiv/claude-settings, from origin/main. Step `step:concept-write-only-on-change`, part of step `ready-rebuilds-generated-pages` (owner 23:40 CST Dec 3, 2026: "agreed"; 23:35: "why is that not just mechanically done timely?"). Branch `concept-write-only-on-change`, draft PR. Source: plan `generated-pages-off-pr-branches-plan.md` (its S1) and refuter verdict `generated-pages-off-pr-branches-plan-refuter.md`, both in this folder; read both whole first.

## The problem (measured)

`python3 lint/hook_catalog.py --concepts` rewrites every concept page: `_run_concepts` re-stamps each page's "Built from records commit" line with the newest commit, even when the page's generated rulings lines did not change. PR 4264 changed 13 concept pages by that one line each, and so clashed twice in its ready pass with another ready PR that had done the same. Each clash cost a merge of main, a regenerate, a fix check and a new pass.

## What to build (files: `lint/hook_catalog.py`, `lint/test_hook_catalog.py`; the decision record that states how concept pages are stamped, if one does)

1. In write mode, a concept page's file is written only when the text of its generated block, other than the stamp lines, differs from what is on disk. A page whose rulings lines are unchanged keeps its bytes, old stamps included.
2. A page whose rulings lines changed is written with new stamps, as today.
3. `--check` stays as it is: it must still pass a page whose stamp lags and whose rulings lines are current, and still fail a page whose rulings lines are stale. Read `--check` first (the refuter notes it renders from the commits a page records) and say in your report whether a page with unchanged rulings and an old stamp passes `--check` on the branch; if it does not, stop and report, do not loosen `--check`.
4. Nothing outside the generated block is touched (the title, purpose and members list are written by hand; `lint/check_silent_undo.py` reads them as a home).
5. The catalog and the records page are out of scope.

## Tests (decision test-practices: extend before add; red through `bin/red-run`, for the named cause)

- A row in `lint/test_hook_catalog.py`: the store tip moved, a page's rulings lines unchanged: the write leaves the file's bytes as they were. Red on main (the stamp line changes).
- Control, green on both: a member record's ruling changed: the page is written with new stamps.
- Control: `--check` verdicts for a lagging stamp with current rulings, and for stale rulings, are what main gives.

## Done when

The red row is red on main and green on the branch; each alone through `verdict`: `python3 lint/test_hook_catalog.py` (or only the touched class if the file is heavy); `python3 lint/hook_catalog.py --check`; `python3 lint/hook_catalog.py --concepts --check`; `python lint/check_comment_narration.py --base origin/main`; `python3 lint/check_red_run.py --base origin/main`; `python bin/ci-job checks --step "Rules and records move together" --base origin/main`; `python bin/ci-job checks --step "Windows split guard" --base origin/main`. Never the whole `cheap-lints`. The branch itself must change no concept page.
