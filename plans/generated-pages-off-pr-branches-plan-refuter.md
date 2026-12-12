# Refuter verdict: generated pages off PR branches

## Brief, word for word

C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\generated-pages-off-pr-branches-plan.md

## Plan, word for word

**Verdict: revise.** Option (c) is the right direction: move none. But one number the plan quotes to the owner is wrong. S2 also leaves the most common case unhealed, and it heals with the wrong copy of the generator.

No extra parts in the input. The brief is a pointer to `generated-pages-off-pr-branches-brief.md`, which I read. I read origin/main at 08b7b5da6f (Dec 4, 01:28). I did not fetch.

**1. Premises**
- **P1, only the block on a concept page is generated: holds.** Silent undo reads each concept page outside its block as a home (`lint/check_silent_undo.py:878-891`).
- **P2, open PRs clash on regenerated pages: unknown for the catalog half.** PR 4257's head is not in the clone, so I could not re-run the 4257-vs-4262 merge-tree. The concept half holds: PR 4264 (merged as cdd7b3497c) changed 13 concept pages, and each change is one `Built from records commit` line.
- **P3, the lost passes: unmeasured,** as the plan itself says.
- **P4, the roadmap branch has no writer: holds.** Tip 38366d1a5f is from Nov 26. The `roadmap-one-writer` guard (only triage may push there) is at `hooks/guard.py:202` and `:3246-3252`. Main's CI has `contents: read` (`checks.yml:19-20`). `impeccable-sync.yml:12-13,58` is the one workflow that can push.
- **P5, PR 2 of step `ready-rebuilds-generated-pages` would not fix the clash: holds.** `pre_ready_rows` runs `clash_verdict` before any rebuild (`merge.py:6068`). The PR-run waiver covers the records page only (`hook_catalog.py:1329-1330`), so lanes still have to commit a fresh catalog.
- **P6, the ruling 22e repair is built: holds.** `page_conflict_only` is at `merge.py:2783-2791` and `heal_page` at `:6597`.
- **P7, about 49 files to move the records page: holds roughly.** 50 files on main name `docs/records.md` or `RECORDS_PAGE`. The plan says 41.
- **S1's evidence: fails as stated.** The plan says "22 of 51 non-merge commits ... changed only the two stamp lines", and the owner question repeats it under "Based on". Of the 51 commits since Nov 27, only 4 change nothing but stamp lines: 3e98a58853, 502e67f529, 5db2cad405 and 80a7e1cf28. The churn is real, though:
  - 90b80ef2c4 re-stamped 22 pages with only 8 other changed lines.
  - 84f9f9f0a4 re-stamped 22 pages with 18 other lines.
  
  The "22" looks like a page count. Restate it before it reaches the owner.
- **"S1 is the prior plan's B1": fails.** B1 writes only pages that `--check` calls stale. But `--check` renders from the commits a page records, so a page whose member rulings moved passes with only a note (`hook_catalog.py:1235`, `:1266-1268`). So B1 would never rewrite it. S1's own test (write when the rulings lines change) is different, and it is the right one. Drop the claim that they are the same.

**2. Simpler route**
- **Land S1 alone first: 2 files, no owner question.** It covers 2 of the 3 measured lost passes (PR 4264's two). It changes no merge proof and no grant text.
- **Defer S2** until the catalog clash happens again. Today there is one measured case, and the plan's own numbers do not prove it.
- **What this gives up:** a catalog-only clash still costs a pass.
- **If S2 is wanted,** its cross-PR half can ship alone: one file in `cross_measure`, which turns a catalog-only clash into a report line. That needs no change to `page_only` and no change to the relayed-yes wording in `.claude/CLAUDE.md`.

**3. Gaps**
- **The draft step does not heal.** S2 heals only on the ready `--confirm` path (`page_repair` at `merge.py:6691`). The draft-to-ready step calls `holds_base` first and refuses a conflicting head as BEHIND (`merge.py:6375-6377`). So when PR B is still a draft at the moment PR A merges, B still needs a hand merge of main, a regenerate and a new pass. That is the case the brief measures. Either extend the draft step to heal a catalog-only conflict, or say plainly that S2 covers ready PRs only. Add a proof row for that case either way.
- **The heal uses the wrong generator copy.** The merge tool runs its own installed `hook_catalog.py` against the tree (`RECORDS` at `merge.py:319`; `run_records` at `:2679`), not the head's copy. Suppose a PR changes how the catalog renders, or stable lags main. Then the healed catalog differs from what the tree's own "Hook catalog check" writes. That check has no PR waiver for the catalog. The heal commit carries the old proof, so the mismatch lands on main and turns it red. S2 needs one of two fixes: run the head tree's generator for the catalog, or refuse the heal when the diff touches `lint/hook_catalog.py`.
- **PR 2's fate is not stated, and it overlaps S2.** PR 2 is approved as 89a, and its open question Q1 asks which commit form carries a rebuilt catalog. S2 widens `page_only` to the catalog, which answers Q1 for the catalog. The plan should say whether PR 2 is still built, and give the widened `page_only` one home both use (rule `building-one-home-per-capability`).
- **(c) departs from the brief.** The brief's option (c) is "move none and rely on PR 2". The plan swaps in S1 plus S2 without a line saying it departs from the brief.
- **S2 has no cost line.** Each heal and each proof of a page-only commit runs the catalog generator, about 15 s against the records page's 2.2 s (prior plan). Rule `outcomes-mechanize-rules` asks the record to state that cost.
- **The concept-page reader lists are short.** They do not change the recommendation. The catalog list misses `merge/test_merge.py`, `docs/plans/restart-plan.md` and two notes in `docs/notes/`. The concept list misses `docs/notes/concepts-merging-retired-ruling.md`.

Files read:
- `C:\Users\ShivamSemwal\Clones\claude-settings\merge\merge.py`
- `C:\Users\ShivamSemwal\Clones\claude-settings\lint\hook_catalog.py`
- `C:\Users\ShivamSemwal\Clones\claude-settings\lint\check_silent_undo.py`
- `C:\Users\ShivamSemwal\Clones\claude-settings\hooks\guard.py`
- `C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\ready-rebuilds-generated-pages-plan.md`
