# Pick for a refuter: which generator the ready pass uses for the catalog and concept pages

Repo: swlshiv/claude-settings. Draft PR 4285, branch `ready-rebuilds-pages`, head f61ce213c0. Read the code on that branch (`git fetch origin ready-rebuilds-pages`, then `git show origin/ready-rebuilds-pages:<path>`); do not check it out.

## The question

Round 2 review finding F13 (by code reading, no fixture ran it):

- `rebuild_pages` in merge/merge.py writes the hook catalog and the concept pages with the merge tool's own copy of lint/hook_catalog.py (`RECORDS`, merge/merge.py:319, 2796-2819). The tool runs from `stable`.
- The ready check "Hook catalog check" (.github/workflows/checks.yml:570) runs the HEAD's own lint/hook_catalog.py. Only the records page is waived there.
- So a lane that changes catalog or concept rendering and its page together (commit 3602e1b1a6 did) gets its page overwritten with stable's render, then fails that check. Nothing is pushed, the PR stays a draft, and a rerun overwrites again.
- The same tool copy proves a carried page commit at confirm (`page_is_generated`, `concepts_generated`).

## Options

- a. The ready pass and the proof run the HEAD's generator for the catalog and concept pages.
- b. Keep the tool's copy. When the head's diff against its merge-base touches lint/hook_catalog.py (the generator), the ready pass does not rebuild the catalog or concept pages and says so in one line; the lane's own commit holds those pages and is reviewed as a normal diff. The proof is unchanged.
- c. Change nothing; file a debt.

## The session's lean

b. Reasons: a makes the tool's proof of a carried commit run code from the PR it is proving, so a lane could change the generator to make its own hand edit "prove"; b keeps the proof on trusted code and costs one diff read. c leaves a PR that can never go ready by the tool.

## What governs

- Owner, 23:38 to 23:40 CST Dec 3 and 01:38 CST Dec 4 (89e): the ready pass rebuilds all three generated pages; a tool-made, proven page commit carries a relayed yes.
- Rule building-one-home-per-capability; rule guard-guards-mistakes-only (a guard stops Claude's mistakes, not an attacker).
- The pick is the Sim Manager's, reversible by a later PR, not an owner ruling.

Give one verdict: a, b, c or a simpler route, with the premise you refute if any.
