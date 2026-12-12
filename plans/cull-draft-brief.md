# Brief: the cull draft (Roles lane, 12:30 CST Nov 29 2026)

Goal: the decision store holds only rulings in force. A planner reading a concept page meets no dead record, and no ruling in force is lost.

Branch slug: cull-dead-records, from origin/main. Open nothing; the lane opens the draft PR.

Commits, in this order:
1. Delete docs/decisions/express-batch-per-act.md (superseded: store r65 replaces r55 part 1; record express-batch holds the live ruling). Remove its `- record:` member line from every docs/concepts/*.md that lists it. Hold hook-catalog-page and stable-fallback-warn: they rest on cull-rules L11's "fully enforced" clause, which clashes with decision guard-split-by-family (owner 19:09 CST Nov 25). The owner has not ruled.
2. Regenerate: `python3 lint/hook_catalog.py --concepts`, then `--concepts --check`.
3. Re-point each cite of the deleted slug (`git grep -n -w -F express-batch-per-act`; expect none outside the deleted file and pages). Leave docs/records.md to the merge tool.
4. docs/decisions/cull-rules.md, one commit:
   - Delete the one sentence "Time box: Monday 2026-10-19". Owner, 12:20 CST Nov 29, typed in Sim Manager's chat, "approved", on the option: "(a) Delete the sentence (recommended). Gain: no past deadline in a live rule. Lose: nothing I can name; git keeps it."
   - Rewrite the "The cull runs first" sentence in place to pick 14a: owner, 21:29 CST Nov 28, "approved", for "Pages first for every concept, then the cull, then splits per concept". Keep "No file moves or renames during it." Quote his words with their times.
   - Change nothing else in the record.

Rules: deletes only, except commit 4. No splits, no moves or renames. No growth check and no size budget. Rewrite in place; no history notes. No write to the record branch or the ruled store.

Proof, each through `verdict`:
- the lost-quote check from branch cull-lost-quote-check (PR 4106): run its `lint/check_silent_undo.py --upstream origin/main --head HEAD --strict` from a checkout of that branch, against this branch's tree. Report how you ran it.
- `python3 lint/hook_catalog.py --concepts --check` PASS;
- `git diff --name-status --diff-filter=AR origin/main...HEAD -- docs/decisions` prints nothing;
- `git grep -n -w -F express-batch-per-act` prints nothing;
- `bin/cheap-lints main` PASS.

Report: 15 lines at most.
