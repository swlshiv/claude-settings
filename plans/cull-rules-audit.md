# cull-rules.md line audit (Sonnet Explore, 12:26 CST Nov 29, origin/main)

Most of the record still holds. Three lines clash with later rulings and six are stale. The worst is the delete clause on line 11: guard-split-by-family (owner 19:09 CST Nov 25, file `docs/decisions/guard-split-by-family.md`) shows it caused harm. I read `docs/decisions/cull-rules.md` on origin/main (29 lines).

Two later rulings I could not find: pick 14a (21:29 CST Nov 28) and the 12:20 CST Nov 29 reading. The ruled store's newest row is r43, Nov 26 13:57, and neither is on origin/main. I took both from your brief. Every row below that cites either one rests on your words, unchecked against a record.

Rows are `line N | verdict | later ruling and date | why`.

- L1 title | holds | none | the title matches the question
- L3-5 question | holds | cull-guard-wrong-refusals, Nov 10 15:04 CST | it sits beside this record, adds the guard cull, and says it changes nothing here
- L9 pointer | stale | hold-unsafe-after-round-3:28; `roles-review-cap-three` since Nov 4 | the delete-only fast path now lives in the decision, not in the rule; the notes-tier pointer is still right
- L11 and L19 "decision holds only a ruling plus a one-line reason", "trimmed to" the same | clashes in practice | guard-split-by-family, Nov 25; `building-guard-needs-incident` | that decision has five sections, and the rule wants the mistake and harm recorded; I found no ruling that orders the longer form
- L11 Evidence exception | holds | agent-powershell-tool.md:13 | its Evidence section is 6 lines and deleted with the record
- L11 "delete a decision a later one replaced" | stale | `git-one-record-per-question` (anchor first on main Oct 26); 12:20 Nov 29 reading | a changed ruling rewrites its record in place, so no replacing decision should exist
- L11 "delete a decision a guard or check fully enforces" | clashes | guard-split-by-family, 19:09 CST Nov 25 | commit 706f1bc175 (Oct 17) deleted that decision "as done" and no growth check enforced it; guard.py grew from 1,852 to 8,977 lines
- L11 "no history section, no 'previously' note" | holds | `speak-rewrite-superseded-in-place`; 12:20 Nov 29 | `lint/hook_catalog.py:516` catches the marker words only; guard-split-by-family:28 is a history paragraph that passes
- L12 prose leaves with proof (row, test, mutant) | holds | rule_mechanisms.json; hooks/mutate_guard.py; pick 14a | rows name tests and mutants must name a case; 14a adds a concept page before the prose leaves
- L12 "3-word reminder plus reason" | holds in part | none | five of the six named rules read 10-22 words with the reason; `roles-third-round-steps-up` is 60 words
- L12 "check these first" six rules | stale | none | it is a work list from the cull window; all six rows name a test
- L13 four-word exception | holds | none | `git-never-discard-output` reads "Keep git write output." (4 words)
- L14 "the cull runs first" | clashes | pick 14a, Nov 28 | 14a orders concept pages, then the cull, then splits per concept
- L14 no moves or renames; only briefed additions | holds | pick 14a | the order still puts the splits after the cull
- L14 time box Oct 19 | stale | cull-guard-wrong-refusals (cull lane ran Nov 12); pick 14a | the date passed 41 days ago and the cull is scheduled again
- L16-18 "stop after two batches under 5%" | stale | R19, owner approved 17:11 CST Nov 10 | triage now tends debts and notes at every batch merge; `meta/cull.json` is not on origin/main, so the 5% measure is unmeasured now (note cull-reading-stale)
- L18 "hook Python lines need only go down" | stale, near-clash | owner 19:09 CST Nov 25 | refusing a size budget and a growth check is not a clash, because this is a cull stop rule and not a guard
- L19 one-line Kind | holds | none | `lint/check_ruling_kind.py` exists and this record has its own Kind line
- L20 test rename, update mutants in the same commit | holds | none | hooks/mutate_guard.py makes the case name mandatory and fails stale mutants
- L22 "reword if fewer lines and words" | holds, one flag | hold-unsafe-after-round-3:28; 12:20 Nov 29 | a reword adds words, so it is not delete-only and takes the normal review path; the line does not say so
- L24-26 Why | holds | pick 14a | the outcome still stands; origin/main has 282 decision files and 265 debt files
- L28-29 Kind and Home | holds in part | none | Home is `speak-rewrite-superseded-in-place`, which covers only the no-history bullet

Counts: 22 rows. 11 hold, 2 hold in part, 6 stale, 3 clash.

Other rulings that name the cull:
- cull-guard-wrong-refusals, Nov 10 15:04 and 15:23 CST: it keeps the `building-guard-needs-incident` delete gate and leaves this record unchanged.
- R19: triage's standing per-batch tending, which makes the cull's batch-count stop rule obsolete.
- The 904 a ruling: it freezes the old notes file to deletes only, consistent with L9.

I found no ruling, on origin/main or in the store, that withdraws the Oct 21 Evidence exception.