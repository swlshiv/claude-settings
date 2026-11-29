# Decision records by concept: plan (Opus, 20:47 CST Nov 28)

## Task brief (word for word)
Plan how to reorganize the decision records of swlshiv/claude-settings so that rulings are found and held by concept and purpose, not by the moment they were made. Checkout /Users/shivinate/Developer/claude-settings; read origin/main; no writes. The owner calls this "a large priority" (20:29 CST Nov 28).
Outcome: a session that plans or builds in an area (merging, guards, CI time, roles, the waiting page, and so on) meets every ruling that governs it in one read, each ruling keeps its weight, and the store stops growing by accretion.
The incident: twice today an Opus plan missed owner rulings that ruled its topic. Case 1: a merge-queue plan never met his "tournament batching" ruling, because it lives in docs/decisions/session-tiers.md (the session-roles record, where the conversation happened) and not with the merge records; docs/decisions/merge-practices.md does not name it; docs/map/merge.md does. Case 2: a split plan recommended a growth check his 19:09 CST Nov 25 words had ruled out.
Measured on main at 20:27 CST Nov 28: 280 files in docs/decisions; 16 have "merge" in the name; 74 hold merge or batching text.
The owner's words, 20:29 CST Nov 28 (arguments to serve; quote them in the plan):
- "Is this a gap of our fresh-prose skill ? Hoenstly -- I swear long ago we a huge cull on the way decision records are kept and it seems its only continued to creep upward maybe rulings are losing their "purpose/stature" in a sense ? This sounds liek a much larger over arching problem that we ought to rectify"
- "This just feels so so os so so wrong -- I imagine we need. a full sonnet workflow to rearrange these after first an opus agent lays out what the decisions category/items are (like sonnet fills the text after opus merges the categories ?? I'll trust you to make a plan agent to resolve how to do this most efficiently"
- On an option "generated concept pages, one per concept, listing every record that rules on it; nothing moved or retyped": "extremely alluring", and "kind of like records are one thing but "concepts" are a whole other?"
- On an option "move rulings into one record per concept": "Earlier in my message here my brain was kinda thinking this way".
- Standing words of his that bear on it: rules in root CLAUDE.md `git-one-record-per-question` (one record per question; rewrite in place), `git-record-own-file-per-kind`, `speak-rewrite-superseded-in-place` (keep only what is true now, git keeps history), `git-cite-by-id` (ids, not paths), `outcomes-decision-is-argument`, `building-one-home-per-capability`, `verification-checked-reader-for-numbers`; his 17:30 CST Nov 28 words on staleness: point at a home, never restate.
Prior work to find and read first (he remembers "a huge cull" long ago): `git log` on docs/decisions and docs/records.md for mass deletes or merges of records; any decision about how records are kept (search docs/decisions for record-keeping, cull, one-record-per-question, kinds, catalog); skills/fresh-prose/SKILL.md and what it checks; docs/catalog.md, docs/records.md (generated), docs/map/; lint that reads records (stale_cites, records checks, `lint/ruled_store.py` and the "rulings not on main" store, which a session-start line today reports as 428 open); the count of records by month since the cull. Say whether the cull's rule was kept, dropped or never mechanized.
The plan must give:
1. Premises, each marked read / measured / notes with its source: how many records, by kind and by age; how many hold more than one question; how many are superseded, duplicated or "built, done" history; how many rulings live only in the roadmap store or in chat and never reached a record.
2. A clear statement of the two things: what a RECORD is for and what a CONCEPT is for, in the owner's terms, and which one a session reads first. Argue it, do not assume it.
3. Three routes compared on his outcome, with cost in agent runs and files touched: (a) generated concept pages over the existing records, each record naming its concepts, with a check; (b) one record per concept, rulings moved in; (c) a mix (a human-written purpose statement per concept of a few sentences, the rulings under it generated from records, and a cull of dead records in the same pass). Include what each does to the 300-odd cites of record ids across hooks, lints, skills and other repos (measure the cites), to staleness, and to the "stature" of a ruling.
4. The concept list itself, first cut: derive it from the records and from the code's own areas (docs/map), 15 to 30 concepts, each with one line of purpose and a count of records that would fall under it; name the records that fit none, and those that fit several.
5. The work as he sketched it: an Opus pass that fixes the concepts and merges or splits categories, then a Sonnet workflow that fills each concept from its records (one agent per concept, read-only on records it does not own, own worktree where it writes), then a verification pass. Give the workflow's shape, the brief template per stage (fields only), the proof that no ruling and no owner quote was lost or changed (a mechanical check, not a read), and how it lands: how many PRs, in what order, with what review.
6. What stops the creep afterwards, as practice and placement, not as a size limit (he ruled out budgets and growth checks, 19:09 CST Nov 25: "you're proposing a bandaid"): where a new ruling goes, who files it, what a session reads before it plans. Say what fresh-prose should own and what it should not.
7. How the brief-template work uses it (briefs point at concepts by id) and how child repos' own records are affected.
8. Departures from main as owner questions in the form Goal / Problem / Based on / Departs from / options with Gain and Lose / recommendation; none blocking; the lanes that do not depend on an answer are named.
9. Proof of done per stage as one `verdict` command.
Report cap: 110 lines.

## Plan (word for word)
**Plan: find owner rulings by concept, not by the moment they were made (Opus plan agent, read-only, origin/main 912077f)**

The point: take route (c). Each concept gets a short page with a purpose statement written by hand. The list of rulings under it is generated from the records. Each ruling gets its own anchor. Records that hold many questions are split, and dead ones are culled. Route (b) would rebuild one huge record per concept, which is the shape session-tiers is in now.

**1. Premises**
- P1 [measured] 280 records, 1.87MB, median 3.9KB. The cull took the store from 123 files (521KB, Oct 16) to 97 (198KB, Oct 19). It has grown since: 111 (Oct 25), 153, 194, 234, 255, 280. Bytes grew 9.4x and files 2.9x, so rulings pile up inside existing records. Source: `git ls-tree` at dated commits, 20:40 CST. Checked today.
- P2 [measured] Records that hold more than one question: 24 hold 10 or more dated owner moments, 52 hold 5 or more, and 20 have 5 or more bold ruling bullets. session-tiers is 103KB with 92 moments and 43 bullets. Source: census over `docs/decisions`. Checked today.
- P3 [measured] Superseded or history text: 43 records use history words and 41 say "not built". express-batch-per-act is the record of one finished act. plan-needs-refuter and plan-refuter overlap. Exact dead count is unknown until the Opus pass reads them. Checked today.
- P4 [measured] "428 rulings not on main" fails as a count of missing rulings. 427 of the 428 have no `lands_in`, so the store cannot tell whether they landed (`lint/ruled_store.py:214` `open_entries`). On the first 50 characters of each quote, 113 appear on main and 289 do not. 289 is an upper bound; paraphrases were not checked. Checked today.
- P5 [measured] "300-odd cites" fails as stated. There are 649 cites in the form decision `slug` and 706 cites by record path, 423 of them in code. The raw slug hit count of 8482 is inflated by common words (`lease` alone has 875). Code that reads records by filename: `hooks/guard.py:4465`, `lint/check_agent_models.py:48`, `lint/check_skill_model_rows.py:23`, `lint/hook_catalog.py:72`, `lint/check_project_ops_roles.py:28`, `merge/combine_train.py:29`, plus the `ReplacedDocs` text pin in `merge/test_lane_lint.py` and 64 test files. Checked today.
- P6 [measured] "74 records hold merge text": 76 at 912077f. Checked today.
- P7 [read] "docs/map/merge.md names tournament batching" fails. The page is 13 lines and names only `merge/combine_train.py`. "Tournament" appears only in session-tiers.md:124-137 and skills/ci-hygiene/SKILL.md:61. The map covers 8 files (map.config.json), so it gives few concept areas.
- P8 [read] Case 2 holds and has the same cause as case 1. The 19:09 CST Nov 25 words live in guard-split-by-family.md:13, where the talk happened. Their subject was the bloat of guard.py: "if we're principled then we should just never see this kind of bloat". Applying them to records is a reading of those words.
- P9 [read] The cull's rule was kept as words and never mechanized. cull-rules.md says "A decision holds only a ruling in force, plus a one-line reason". In `lint/rule_mechanisms.json`, one-record-per-question is a judgment, own-file-per-kind is unmechanized, and rewrite-superseded-in-place is only partly checked. `hooks/prose_judge.py:47-49` (a model judge) refuses only an Edit that adds a second ruling section. Adding a dated bullet passes. The cull's stop rule was a one-time time box.
- P10 [read] Prior work on this idea is open. Roadmap step `craft-book` (shivpedia, PR 1034) is blocked. Its topic list (testing, CI, merging, guards, UI, records, orchestration) is close to the concepts below. Step `shivpedia-count` is still `doing`, due Nov 20. Owner item 150 a ruled "Build the small proof": test-practices and merge-practices are its two chapters.
- P11 [read] fresh-prose (skills/fresh-prose/SKILL.md) checks whether a claim is stale. It says nothing about where a ruling goes, so it is not the gap. Placement has no owner and no check.
- P12 [read] Three readers already exist. `docs/records.md` (140KB, flat by kind) comes from `lint/hook_catalog.py` `collect_records`. `hooks/question_form.py:2584` `past_rulings` searches rulings by shared words, but only for owner questions. The plan agent reads two records by name (agents/plan.md:21).
- P13 [read] "concept" has no row in GLOSSARY.md. "topic" is taken (a lane's one subject, GLOSSARY.md:67).
- P14 [read] Child repos keep their own stores: q_max 583 records, banchi 263, mailaudit 231, degen 73, home 14, joyous 12, ios-adblock 8. They hold 96 cites of this repo's decisions. Source: local refs, not fetched, so these may be stale.

**2. Record and concept.** A record answers one question: the owner's words, the reason, the kind and the home. It is the unit people change and cite by id. A concept is a purpose, an area of work, together with every ruling that governs it. It is the unit a session reads. In the owner's words: "records are one thing but 'concepts' are a whole other". A session reads the concept first, because a planner knows its area but not which questions were asked. Both failures today come from that: the ruling sat in the record where the talk happened, under a question the planner never thought to look up. A ruling keeps its stature through what the concept page shows for it: who ruled, when, the quote's anchor, and built or not built. Owner rulings come first, then picks and readings.

**3. Routes**
- (a) Generated pages only, record-level tags. About 30 agent runs (1 Opus, 26 Sonnet taggers, about 3 builders and reviewers); 280 records and about 6 code files touched. Cites: none change. Staleness: low, since the pages are generated. Stature: not served. A concept page sends the planner to a 103KB record, which breaks `tokens-never-load-whole-doc`.
- (b) One record per concept, rulings moved in. More than 40 runs. All 280 records rewritten into about 26 files; about 1350 cite sites, the 6 code readers, 64 tests and the child cites all re-pointed. It breaks `git-one-record-per-question`, and every concept grows into a session-tiers. Owner quotes are retyped, which is the highest risk of loss.
- (c) Recommended: hand-written purpose statement, generated ruling list, anchors on each ruling, splits and a cull in the same effort. About 55 runs; about 280 records, about 60 new records from splits, and 26 concept pages. Ids survive. A split keeps the old slug for its main question, and a new slug takes each other question. Splitting is not a departure, because one-record-per-question already requires it.

**4. Concepts, first cut** (count = records sorted by slug name alone; the Opus pass fixes them; ids follow CLAUDE.md rule prefixes where one fits)

| Concept | Purpose | Records |
|---|---|---|
| guards | what a guard refuses and why | 37 |
| records-prose | records, cites, staleness, plain words | 31 |
| merging | merge tool, readiness, batches, combine train | 28 |
| owner-questions-page | questions and the page | 20 |
| ci | jobs, scope, CI time | 20 |
| git-shared-trees | branches, worktrees, deletes | 19 |
| background-waits | background jobs, monitors, stalls | 19 |
| testing | the test practices, red runs, mutants | 18 |
| install-stable | install, stable branch, pins | 16 |
| hook-plumbing | hook-level tooling | 12 |
| child-repos | what child repos inherit and adopt | 11 |
| design-ui | screens and design | 11 |
| ios-sims | iPhone apps and simulators | 9 |
| janitor | sweeps and reaping | 9 |
| windows | Windows and WSL | 9 |
| reports | report shape and claims | 8 |
| briefs | brief contents | 8 |
| roles | session roles (7 by name; session-tiers alone spans 6 concepts by content) | 7 |
| review | review rounds, refuters | 7 |
| mods | mods | 7 |
| owner-grants | grants and overrides | 6 |
| load-and-leases | load and usage brakes, leases | 7 |
| agent-models | model and effort per role | 4 |
| map | the plain-English map | 4 |
| handoff-compaction | handoffs and compaction | 4 |
| messaging | messages between sessions | 4 |

- Fit no concept: agent-no-remote-tools, cost-line-pinned, debt-close-runs-retire, recovery-independent-of-state, runner-state-on-record, trust-error-docs-silent.
- Fit two: 47. Fit three or more: 7, among them ci-wait-cap-guard, install-sh-stays-off-windows and playwright-install-once.

**5. The work**
- **Stage 1, one Opus pass.** It fixes the concept list and merges or splits concepts. For each record it names the main concept and any others, the questions the record holds, and whether the record is dead (superseded, a finished act, or fully enforced by code: cull-rules). It writes the concept list record, the GLOSSARY row for concept, and a purpose statement of about 3 sentences per concept.
- **Stage 2, builder plus test-author, Sonnet.** Extend `hook_catalog.py` `collect_records`; build no second script (`building-one-home-per-capability`). It writes `docs/concepts/<id>.md`, using fresh-prose rung 3: a marked block is regenerated, and the merge tool rebuilds the pages. Per M7, the pages are rebuilt and never merged by union. Ruling anchors take the form `<!-- ruling:<slug> -->`, read through the existing `ANCHOR_RE` home in `lint/rule_audit.py:95`. `past_rulings` also reads concepts. Each new check is shown red first on a named old commit (P2), and each check enforces its rule's outcome (P11).
- **Stage 3, Sonnet workflow, one agent per concept.** Each agent works in its own worktree and writes only the records whose main concept is its own; it reads every other record. It splits multi-question records, adds anchors and a `Concepts:` line, and files the stage-1 dead list as a cull.
- **Stage 4, verification, one Sonnet agent.** It runs the proof below and samples 3 concept pages against the planner incidents. On each page, the tournament ruling and the 19:09 words must be found in one read.
- **Brief fields.** Stage 1: Task, the slug list, Owner words (20:29 CST Nov 28), Rules, Output schema (concept, records, splits, dead list), Cap. Stage 3: Concept id, Records owned, Records read-only, Split list, Cull list, Proof command, Cap. Stage 4: Heads, Proof command, Probe questions, Cap.
- **Proof that nothing was lost or changed.** Every deleted line in `docs/decisions` or `docs/debts` that holds an owner quote, a dated moment or an anchor must reappear verbatim in the same diff. The check uses `lint/diff_moves.py` `take_move`, the existing home of "a moved line is not an added line". A cull deletes only whole records. For each culled record, the superseding record holds its quote, or a check's code is its Home. That is the delete-with-coverage proof (P9 analogue).
- **Landing.** PR 1 is stage 1, and it gets a fresh reviewer because it files an owner ruling. PR 2 is stage 2, also reviewed, because it is program logic. Then one PR per concept wave, combined as the batch runner judges (session-tiers.md:124). These change no ruling text, so they merge on green under the move proof (`docs-only-prs-skip-review`). The cull PR goes last and gets one round (delete-only).

**6. Stopping the creep**
- Where a new ruling goes: to its question's record, never to the record where the talk happened. The session that heard the ruling files it (`output-answer-has-a-home`); for a relayed one, triage files it.
- What a session reads before it plans: the concept pages for its area. agents/plan.md:21 becomes "read the concept pages your task names".
- The one check is for completeness, not size: every ruling anchor and every record names a concept. It caps nothing, so it is not the size budget or growth check refused at 19:09. Q4 below asks to confirm that reading.
- fresh-prose should own the claims in purpose statements and the rung-3 regenerate. It should not own placement, which belongs to `git-one-record-per-question`.

**7. Briefs and child repos.** The brief template gains a `Concepts: <id>…` field, and `hooks/agent_brief.py` standing lines cite concept ids (decision `restated-text-follows-home`). Child repos keep their own stores and adopt the generator later through an opt-in action. Their 96 cites still resolve, because no id moves. The child stores (q_max 583 records) are a second slice.

**Input Needed** (none blocks the work)
- **Q1, route.**
  - Goal: a planner meets every ruling on its area in one read.
  - Problem: rulings sit where the talk happened.
  - Based on: P2, P5, P7 and P8.
  - Departs from: main, which has records by question and no concept index.
  - (a) Gain: cheapest. Lose: still sends planners to a 103KB file.
  - (b) Gain: one file per concept. Lose: about 1350 cites re-pointed, quotes retyped, and it breaks one-record-per-question.
  - (c) Gain: concept-first reads, ids kept. Lose: about 55 runs.
  - Recommend: (c).
- **Q2, supersede item 150 a?** shivpedia: step `craft-book` is blocked and step `shivpedia-count` is past due.
  - Departs from: item 150 a, "Build the small proof".
  - (a) Fold: test-practices and merge-practices become the practice part of their concepts, and both steps close. Gain: one home for lessons. Lose: the practice count is never taken.
  - (b) Keep both. Gain: none. Lose: two homes for lessons.
  - Recommend: (a).
- **Q3, the term "concept".**
  - Problem: "topic" is taken (a lane's one subject).
  - Departs from: GLOSSARY.md, which has no such row.
  - Options: concept (his own word) or chapter.
  - Recommend: concept.
- **Q4, the completeness check against the 19:09 words.**
  - Departs from: the 19:09 CST Nov 25 words, read as "no new check".
  - (a) Build the check. Gain: a ruling with no concept cannot land. Lose: one more check.
  - (b) Rely on practice only. Gain: no check. Lose: the store drifts back, as it did after the cull.
  - Recommend: (a).
- Independent of any answer: stage 1's census and dead list, the session-tiers split, and the `past_rulings` reuse.

**Next.** Proof of done per stage (flags marked new do not exist yet):
- Stage 1: `verdict python3 lint/check_glossary.py`
- Stage 2: `verdict python3 lint/hook_catalog.py --check`
- Stage 3: `verdict python3 lint/diff_moves.py --records origin/main...HEAD` (new flag)
- Stage 4: `verdict python3 lint/hook_catalog.py --concepts-check` (new flag: every anchor and record has a concept)

Files read: /Users/shivinate/Developer/claude-settings/docs/decisions/session-tiers.md, cull-rules.md, guard-split-by-family.md, /Users/shivinate/Developer/claude-settings/lint/hook_catalog.py, /Users/shivinate/Developer/claude-settings/hooks/question_form.py. All background tasks are stopped.

## Refuter verdict (Opus, 20:50 CST Nov 28): revise
Route (c) reaches the outcome but costs more than it needs (about 55 runs). Both back the core: a hand-written purpose per concept, a generated ruling list, nothing retyped.
Premises that fail:
- `lint/rule_audit.py:95` ANCHOR_RE reads only `rule:` anchors in CLAUDE.md and the output style; `ruling:` anchors need new code.
- New ruling anchors would be a second id set: the ruled store already keys each ruling by id (`lint/ruled_store.py:70`); session-tiers.md:124 cites four `own-*` ids. Reuse the store ids.
- "Ids survive" holds for file names only: 34 cites on main read "decision `session-tiers`, <which ruling>"; a split strands them and `lint/stale_cites.py` would not see it.
- `hooks/guard.py:4465` reads agent-model-cap.md at every spawn; splitting a record code reads changes guard behaviour, so such a wave is not docs-only.
- cull-rules.md says "The cull runs first. No file moves or renames during it."; the plan runs splits first, with no Departs-from line.
- The brief's quote "you're proposing a bandaid" is in no record on main (it is in a transcript, owner 19:09 CST Nov 25).
No-loss proof holes: line-verbatim matching cannot pass a real split of a line that holds a quote and four ids; a quote deleted in one wave and added in another breaks "same diff"; "owner quote" is undefined; the cull's "a check's code is its Home" lets a quote vanish.
Changes:
1. Generated pages tagged per ruling by the ruled store's ids; no new anchor scheme.
2. A merging pilot first (about 5 to 8 runs). Proof: the tournament ruling and the 19:09 words appear in one read. It measures whether a page over about 76 merge records is still one read.
3. Splits later, one lane per concept, each re-pointing its cites and pinning records code reads by name.
4. The cull moves out, after the concept pages, under cull-rules or with a Departs-from line.
5. Proof: against a frozen baseline commit, every owner quote is still in the store as a whitespace-normalised substring (the match `lint/ruled_store.py:17` already does).
6. The check fails on an owner-quote line under no concept-tagged ruling; it caps nothing.
7. Add an act that files the store rulings not on main (up to 289) into their concept's records, using `lands_in`.

## Sim Manager, 20:52 CST Nov 28
Plan and refuter agree on the mix's core and on a merging pilot; they differ on the cull (owner 20:34 "Agreed" to the same pass; refuter: later) and on splits. Started under the owner's 20:34 grant: the merging pilot only (changes 1, 2, 5). The cull timing and splits go back to the owner.

## Owner ruling, 21:29 CST Nov 28 (pick 14)
To "14a) Pages first for every concept, then the cull, then splits per concept (my pick). Gain: planners get one-read pages soonest, and no cite or guard read breaks. Lose: dead records stay listed on the pages until the cull runs." he answered: "approved". This replaces his 20:34 "Agreed" to the cull in the same pass.
Pilot measure (PR 4038, 21:23): the full merging page was 145,537 bytes, not one read; the page becomes an index, one line per ruling, target under 40 KB.
