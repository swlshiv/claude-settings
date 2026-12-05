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

## Slice C CI pick (15:34 CST Dec 5): .gitignore and docs/catalog.md in the guard-inputs check
Problem: lint/test_guard_inputs.py `test_every_repo_file_the_guard_suite_names_matches_a_glob` fails on PR 4366 for `.gitignore` and `docs/catalog.md`.
Builder (a1631b12c4691ec76) says: every hit is a fixture (tests/guard/s16689-records-page.py writes both into temp repos); listing them would start Windows guard shards on every .gitignore edit and catalog regeneration for no gain; add them to FIXTURE_NAMES (lint/test_guard_inputs.py:272).
Test author (afadf82fd4e621f3f) says: the premise fails; lint/hook_catalog.py:154 `page_listed_off_tree` reads ROOT/.gitignore, :1427-1429 `--check` reads ROOT/docs/catalog.md; hooks/guard_merge.py:1176 opens the commit repo's real .gitignore; recommends globs in .github/guard-inputs.txt.
Options: (a) globs in .github/guard-inputs.txt. Gain: a diff to either file runs the guard shards, matching "files the guard suite reads". Lose: more guard shard runs on .gitignore and catalog edits (frequency unmeasured). (b) FIXTURE_NAMES entries. Gain: no extra runs. Lose: if the suite's verdict can depend on the real files, a change to them skips the guard suite.
Sim Manager's lean: (a), the safe direction.
Refuter verdict: (below)
Refuter verdict (aa7a56e5e887d18f0, 15:38 CST): KEEP (b). The suite reads only temp-lane copies (guard_merge.py:1176 opens the command's repo, a temp lane per s16689:32-36; hook_catalog --check never runs against the real repo in the suite); FIXTURE_NAMES already lists docs/records.md for the same case; decision guard-reads-turn-guard-on (owner 22:48 CST Nov 24): "Only files the guard suite truly reads turn on guard". Frequency: 21 of 200 merges changed docs/catalog.md, all also touched a guard input; 0 changed .gitignore.
Taken 15:38: (b), the Sim Manager's pick, not an owner ruling.
