# PR 4285 round 2 fixes (branch `ready-rebuilds-pages`, head 17f20fdda7 or later)

Repo swlshiv/claude-settings, draft PR 4285 (the ready pass rebuilds all three generated pages; owner 89e, 01:38 CST Dec 4, 2026). The first brief: `ready-rebuilds-pages-pr2-brief.md` beside this file. Round 2 (sonnet) FAILED on F13 to F16; F14 is fixed by 17f20fdda7 (an extended case in `PageOnlyRecordCarry`). Work on the branch in your worktree; plain push; no force push, no rebase.

## F13, the generator the ready pass writes with (Important)

Finding: `rebuild_pages` (merge/merge.py, about 2796-2819, `RECORDS` at 319) writes the hook catalog and the concept pages with the merge tool's own copy of lint/hook_catalog.py (the tool runs from `stable`). The ready check "Hook catalog check" runs the HEAD's own generator, and it is on the pass's own `readyChecks` list. So a head whose render differs from stable's (it changed render code, or main is ahead of stable) gets its page overwritten with stable's render and then fails that check, on every rerun.

The pick (the Sim Manager's after a refuter, opus; not an owner ruling; file `ready-rebuild-generator-pick-for-refuter.md`):
- The ready pass WRITES the catalog and concept pages with the head's own lint/hook_catalog.py when the head has one, else with the tool's copy.
- The PROOF of a carried page commit is unchanged: the tool's copy for the catalog (`page_is_generated`), `origin/main`'s generator for concept pages (`concepts_generated`). When the two renders differ, the tool's page commit is simply not proven, so it carries no relayed yes; say so in the decision.
- Gap to close: when the head's concept render drops lines against the old page, the pass's own "Silent undo check" must not go red on the tool's commit. `commit_claim` (about 2755-2758) writes `Drops-lines` lines for whole pages only today; extend it as the check needs.
- The records page is untouched by this pick.

Test first (test author): a `DraftReady` fixture where the head's generator renders the catalog differently from the tool's copy, with the page matching the head's render. Red on 17f20fdda7 (the pass overwrites the page and the head's own check fails), green after the builder. One sibling case for a concept page. Extend existing `DraftReady` cases where one covers it (decision test-practices P12); the class uses one fake generator for write and check today, so the fixture needs two.

## F15, the cost sentence (Important)

"Up to three proofs in one confirm" in docs/decisions/records-index-at-merge.md (Cost paragraph) and the docstrings is wrong: a relayed-yes confirm proves the same top commit at least four times (`main`, `relayed_head_holds` twice in `confirm`, `head_under_claims`, `proven_head`), and `clean_merges_after` adds a fifth; the "about 14 s" figure is a concept WRITE time, not a proof time. Fix the words to what the code does, mark the total "unmeasured", keep `lint/check_cost_pins.py` passing. Add no cache in this PR; file the repeat proofs as a note.

## F16, a stale roadmap ref (Important, by reading only)

The ready pass fetches no `origin/roadmap`. If the host's ref is older than the store commit a concept page records and the ruling lines differ, the write puts older lines back, and the proof and the "Silent undo check" then refuse the tool's own commit. Fix: fetch that ref before the rebuild, or skip the concept rebuild with one printed line when the local ref does not descend from the page's recorded store commit. Pick the smaller one and say which. One case.

## Nits (fix the cheap ones, file the rest as one note)

- F17: the `len(parents) != 1` guard (about 2687-2691) is unreachable; delete it or pin it.
- F18: the "Picks" paragraph labels the mixed-commit rule the Sim Manager's pick; it is the builder's.
- F19: "as on main" / "as origin/main does" in docstrings, the decision, M3 and the note go stale at merge; say what the code does.
- F20: the open-PR clash is read after the rebuild; the decision says "read first". Move the read or fix the sentence.
- F21: docs/decisions/verified-trailer.md:19 still names `VERIFIED_PAGE` and only the records generator.

## Rules for every agent on this

- Never run `cheap-lints` in any form, the whole merge/test_merge.py, or any whole heavy suite: the owner's rule for every agent; it wins over a general contract line. Run only the classes you touch, through `verdict`.
- If the load brake refuses a call, wait and retry that one call.
- Comments say what and why only. No history, no review-round narration, no finding ids in code or records.
- Not yours: the `.claude/CLAUDE.md` grant line (the Sim Manager adds it under the owner's 09:26 CST Dec 4 "yes").

Done when: the F13 and F16 cases are green, `PageOnlyRecordCarry`, `DraftReady` and `GeneratedPageSet` pass, `hook_catalog.py --check` and `--concepts --check`, `check_cost_pins`, `check_red_run`, `check_comment_narration`, `check_record_slugs` and "Rules and records move together" pass, and the PR body's `Rules checked:` lines are current.
