# Brief: PR B of the second staleness work: a ledger ref is no home

Repo swlshiv/claude-settings, from origin/main. Step `step:open-sheet-stays-current`. Branch `ledger-refs-no-home`, draft PR. Plan `ledger-check-second-pr-plan.md` (its "PR B") and refuter verdict `ledger-check-second-pr-plan-refuter.md` (revise; taken here), both in this folder: read both whole first.

## The owner's words (by Mac mail)

18:21 CST Dec 3, 2026, on question 42: 42a "approved" (the checked push with its five rules); on 42d (the holes review of 42a) "approved for now but i lean towards c at some point soon since the page/branch ought to be the place for it i feel it's just the page has been down for so long" (42c is the later route: the record branch or the page as the place for this).

His words do not name this change. Its basis is the record on main: decision `gripe-loop` says "`ledger/sim-manager` is the named exception to decision `memory-is-never-a-rulings-only-home` ... A ledger path still counts as a ruling home, because the ruling-home hook resolves a home on any branch's tree. The planned change to that hook is a second PR, not this one." This PR is that planned change. Write it in the record as "the Sim Manager's reading of decisions gripe-loop and memory-is-never-a-rulings-only-home, not an owner ruling". Build nothing beyond this brief without a question first.

## What to build (files: `hooks/ruling_home.py`, the docstring of `hooks/feedback_guard.py` where it describes homes, `hooks/test_ruling_home.py`, `hooks/test_feedback_inbox.py`, item 6 of decision `memory-is-never-a-rulings-only-home`, the "Old script" section of decision `gripe-loop`)

1. `ruling_home._list_refs` (the slow path of `resolve_values`) drops every ledger ref, so a file that exists only on a ledger branch no longer resolves as a home. The three readers that go through `resolve_values` then agree: a closed note's file home (`feedback_guard` `closed_problem` and `_held`), a memory `home:` line (`ruling_home.run`), and the step homes in `hooks/guard_handoff.py`.
2. One constant `LEDGER_REF_PREFIX` lives in `hooks/ruling_home.py`. `bin/push-ledger` builds its `BRANCH` from that constant (it already puts `hooks/` on its path), so the name has one home. Match a ledger ref by path segment, not by a fixed prefix glob, so `refs/heads/ledger/x`, `refs/remotes/origin/ledger/x` and an archived copy such as `refs/remotes/origin/archive/ledger/x` are all dropped. An unpushed or pushed non-ledger branch still resolves, as today.
3. The remedy text a refused home prints says a ledger sheet is not a home and names the kinds that are (it must not name a forbidden target as a remedy: rule git-remedy-never-names-target).
4. Nothing else changes: `Homes._form_reason` and `HOME_KINDS` already refuse a ledger path for a ruling or a task; do not touch them.

## Not in this PR

`hooks/question_form.py` `past_rulings` reads `## Open gripes` bullets on the ledger sheets as past rulings: leave it; it is named for the owner as a separate question. The push reminder (PR C). The proof rule for done lines (PR 4274).

## Measured before the change (the planner, Dec 4)

The Sim Manager's inbox holds 280 items, none `[closed]`, none with a home word under `ledger/`; no memory `home:` line names a ledger path. So the change refuses none of today's items. Two open notes, fb-1010-1 and fb-1036-8, name the ledger as a home only in their text: no guard reads that, and they need a hand rehome (not part of this PR; say so in the record).

## Tests (decision test-practices: extend before add; red through `bin/red-run`, for the named cause; count git starts, no wall clock)

- Extend `case_deleted_path_and_unpushed_branch` in `hooks/test_ruling_home.py`: a file that exists only on `ledger/x` refuses; beside it an unpushed non-ledger branch still resolves; an archived ledger ref refuses.
- Extend `case_closed_note_with_a_home_passes` in `hooks/test_feedback_inbox.py`: a home that exists only on the ledger branch blocks.
- A case that `bin/push-ledger`'s branch name is built from the constant (the allow list is the constant, never a copy).
- The cost cases of PR 4252 (git starts per Stop) must stay green: this change adds no git start.

## Done when

Each new row is red on main and green on the branch; each alone through `verdict`: the two test files (single classes or cases if a file is heavy); `python3 lint/hook_catalog.py --check`; `python3 lint/check_cost_pins.py`; `python lint/check_comment_narration.py --base origin/main`; `python3 lint/check_red_run.py --base origin/main`; `python3 lint/check_mutant_anchors.py`; `python bin/ci-job checks --step "<name>" --base origin/main` for "Rules and records move together", "Windows split guard", "No-window spawn check", "Silent undo check". Never the whole `cheap-lints`. The guard mutation shards apply if the diff touches hooks/guard*.py (it should not).
