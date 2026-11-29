**HOLDS WITH FIXES** (in refuter terms: revise). The check design reaches the brief's outcome. Four acts need to change.

**Premises.** I checked them against origin/main 8dc2126d70 and the ruled store 38366d1a5f.
- These hold: P1 (`take_move` matches whole lines exactly, lint/diff_moves.py:49), P2 (the store matches with whitespace collapsed, lint/ruled_store.py:17, `_norm` :293), P6 (owner refused a growth check, docs/decisions/guard-split-by-family.md:12), P7 (the store's only `lands_in` paths are two CLAUDE.md entries), the deleted-member refusal (lint/hook_catalog.py:1136-1139), and P5 (pick 14a has no home).
- P8 is unknown. I did not replay the 23 past deletes.
- The two owner-date regexes live in hooks/, not lint/: hooks/question_form.py:2725 and hooks/answered_claims.py:50. lint/check_silent_undo.py already puts hooks/ on its import path (near line 76), so the import works.

**Finding 1: one proof line fails on the plan's own acts.** "`git diff --name-status -M` shows only D rows" cannot pass. 117 records cite other records as decision `slug`, so re-pointing them makes M rows. The cull-rules rewrite is an M row too.
- Fix: no R or A rows under docs/decisions (`--diff-filter=AR` prints nothing).

**Finding 2: cites in code are missed, and the keep list misses most guard records.**
- Re-pointing greps "tracked Markdown" only (plan line 67). But 147 of 282 records are cited as "decision <slug>" in non-test Python, mostly in refusal remedies. Example: hooks/guard_ci_wait.py:24 and :36 cite `ci-wait-cap-guard`.
- The keep list counts path cites only (38 paths). Rule `git-cite-by-id` (cite by id, not path) means code cites by slug.
- Fix, and the simpler route: keep any record whose slug or path is named in non-test code. The draft then stays deletes-only and changes no refusal text. Re-pointing the code cites instead would change guard output, so the draft would need a reviewer.

**Finding 3: the cull-rules rewrite is an extra act.**
- The brief's draft only deletes, regenerates the concept pages and re-points cites (brief line 5).
- cull-rules.md:14 allows only "the prose-proof tests and text a brief names" as additions.
- The rewrite also files an owner ruling (14a), so it needs a reviewer.
- Fix: move it to its own PR, or leave 14a for triage to file. Then name the clash in the cull PR body only.

**Finding 4: hole 3 has a small edge.** A `Home:` line can name a rule anchor, not a file. cull-rules.md:29 reads `Home: rule:speak-rewrite-superseded-in-place`. The read must treat that as "no code file" and not as an unknown read.

**Finding 5: the proof covers less than it claims.** It covers only quoted spans: about 550 of 1902 owner-marked units (plan line 84). For unquoted rulings, the claim "no ruling in force is lost" rests on the audit. The plan names this risk. The PR body should name it too, and not call the cull proven lossless.

**Open question: does the check keep a guard record whose mistake and harm live only in the record? No.**
- docs/decisions/ci-wait-cap-guard.md has the line "Mistake: ... Harm: ...", `Home: hooks/guard.py`, and full enforcement by hooks/guard_ci_wait.py. That line sits in no owner-dated unit, so a delete passes the read.
- 31 records on main carry `Mistake:` or `Harm:` lines. 28 are not named by path in code, so the path keep list does not save them. 12 are not named even by slug.
- lint/rule_mechanisms.json:799-803 marks rule `building-guard-needs-incident` (a guard's record names the mistake and harm) as a human judgment. The mistake and harm count as "something left to say" under cull-rules.md:11, and the next cull needs them to weigh the guard.
- Smallest fix: in the same read, treat any unit that starts `Mistake:` or holds `Harm:` as protected, under the same rule a quote must meet to survive. That is one more pattern, plus one red case (the guard record is deleted and its Home file lacks the line) and one green case (the line moved into the Home file's docstring). Records that phrase the mistake another way are not counted.

**Gaps.** The `superseded by <slug>` excuse is new syntax, but superseded records need it. I found no simpler route that keeps a standing check.

Files read:
- /Users/shivinate/Developer/claude-settings-group-plans/cull-proof-brief.md
- /private/tmp/claude-501/-Users-shivinate-Developer-claude-settings--claude-worktrees-roles-resume-ab44b4/872f0f38-47c9-4187-9e6d-2ec348d4f52c/scratchpad/cull-plan.md