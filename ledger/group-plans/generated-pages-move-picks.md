# Generated pages off PR branches (111c): rulings and the Sim Manager's picks after the refuter (23:51 CST Dec 4, 2026)

Read with `generated-pages-move-build-plan.md` and `generated-pages-move-refuter.md` (verdict: revise). Where this file and the plan differ, this file wins.

## Owner ruling that governs
- 111c, owner about 23:16 CST Dec 4, 2026, by Mac mail fd0bcf96acfe, quoting option c ("c: move all three now (about 110 files). Gain: no page ever clashes. Lose: the largest build, and it reaches child repos."): "approved, ask the windows session which i think i also spoke to about this also (ideally it lands it not us)". Home: decision records-index-at-merge, rewritten in slice E.

## Open with the owner (one at a time, by Mac mail)
- Question 108 (the plan's Q1): where the pages live. Blocks slices D and E.
- Then the plan's Q2 (what child repos do; blocks G and F) and Q3 (the concept split: hand text stays on main, only the generated block moves; a departure from "move all three", so it blocks E2).
- Last, the plan's Q4 (grant wording after F).

## The Sim Manager's picks (not owner rulings)
1. Slice A is the refuter's narrow form: a stale page that is present is still refused; only a missing page passes, and an ignored local copy counts as missing. merge/test_lane_lint.py is not touched. The concept source-page pass is cut out of A and waits on Q3.
2. Slice C is the refuter's narrow form: the records-page guard allows a commit that deletes the page only when the same commit's `.gitignore` lists the page. C starts after hats part 2 merges, since both edit hooks/guard_merge.py.
3. E's start condition is "C on stable, A on main" (the refuter showed the stable-readers trap is not real).
4. E splits into E1 (records page and catalog) and E2 (concept pages); Q3 gates only E2.
5. E1 also carries: lint/layout.json kind `records-index`, lint/test_layout.py, lint/test_compliance_probes.py if red, and skills/project-ops/templates/operating-model.md line 69.
6. D must set the pages branch shape (an orphan branch with links made absolute to main is the default; it goes into question 108's option text).
7. F's start condition reads one REST listing of the repos the tool serves, and counts only a page commit that sits above a relayed or reviewed head.
8. Until F, a ready pass still starts the concept write once per pass and writes nothing (about 14 s): stated as a cost, no code now.
9. A read-only agent's scratch copies overwrote nothing I held; the refuter's `step:refuter-scratch-subfolder` goes on the sheet.
