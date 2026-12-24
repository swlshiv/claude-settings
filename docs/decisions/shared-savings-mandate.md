# Shared savings: the owner's mandate in his words

## Why

Record's own summary, not the owner's words: one shared home for each job and capability across his repos, and a lesson learned on one kind of thing reaching every other kind it fits, inside one repo and across repos. Every session that decides what to build should work from the owner's shared-savings idea. The owner's words are under The owner's words. Briefs cite this record by its id, the slug `shared-savings-mandate`. The record has no number; the number is claimed at merge.

## The ruling

1. The owner approved recording this mandate. Relayed owner ruling: owner chat, Nov 25 19:32 CST, "approved". It answered R2, the record option of owner question 48 (asked Nov 25 19:22 CST).
2. The owner approved the record and a short pointer to it. Relayed owner ruling: owner chat, Nov 28 20:08 CST, pick 11a on the owner's waiting page, "approved": "The record, plus that short pointer". Relayed by the Sim Manager session. The pointer is one sentence in root `CLAUDE.md`, under rule `building-one-home-per-capability`.
3. The owner typed "yes" in the Roles lane session at Nov 28 20:11 CST. It confirmed pick 11a for the pointer in this change. Relayed by the coordinator, which checked it in that session.
4. The owner confirmed the summary this outline comes from. Relayed owner ruling: Nov 28 17:22 CST, via the Sim Manager session.
5. Parts 1-2 of step R29 are granted (outline item 9). Owner, Dec 5 18:16 and 18:17 CST, in The owner's words. The grant covers both parts. Our reading, not the owner's words: the refuter asks "does this job already exist, here or in another repo?", and a builder's "none" searches other repos too.

The record's outline, drawn from the summary the owner confirmed (Nov 28 17:22 CST), with item 2 as he corrected it (Dec 12 14:21 CST). Its wording is the record's own:

1. Rule `building-one-home-per-capability` holds it.
2. A lesson learned on one kind of thing (a decision record, a test, a guard) reaches every other kind it fits, inside one repo and across repos. Find those places by looking back and by looking ahead.
3. The goal is the fastest route to the owner's outcome: accurate, with no waste. It is not a bare "whatever's fastest".
4. Dollar savings never cost speed. Speed is relative, not absolute.
5. It applies everywhere: CI order, batching, merges, review, labels, leases, environments.
6. It is a concept, not a pattern. Narrow checks are backstops only.
7. No size budget and no growth check. Fix it where new rules are written.
8. Each part is mechanized in a hook, a check or a judge. A handoff line alone does not count.
9. Parts 1-2 of step R29 (`docs/plans/restart-plan.md`) are granted (owner, 18:16 and 18:17 CST, Dec 5, 2026; The ruling, item 5). Part 1 looks back across repos for the same job built twice. Part 2 has the plan refuter ask "does this job already exist, here or in another repo?" before a build starts. A builder's "none" also searches other repos, so the search covers both inside claude-settings and across repos. In a cloud session that other-repo search is unknown. A child repo proposes building a shared job in claude-settings and names the savings. Step `shared-job-finder` (on `origin/roadmap`) follows `item-search-reads-code` (PR 4383: item-search reads every text file in a searched folder). The where-else judge is the in-repo part only: it reads one repo's landed rulings. The concept of prior work has one home: decision `check-before-add`.
10. The rulings behind these clauses are listed under The owner's words.

## The owner's words

Times are CST. Each quote is the owner's text as written, typos included, except the secondhand quote on Nov 26, which is marked below.

- Nov 11 10:22, as recorded in step R29 of `docs/plans/restart-plan.md`: "it would be optimal if something identified shared savings opportunities like this in a sense across my repos retroactively and proactively". At 10:24 he answered "A" (file it after the deeper audit in step R28).
- Nov 11 11:12, as recorded in step R29: "dollar savings shouldn't come at the cost of speed -- speed is more important (but it's all relative and not absolute)"
- Nov 13 23:26, relayed by the consultant (`origin/roadmap:roadmap/rulings/own-shared-savings-widened.json`): "dont we have some judge that identifies opportunities like these as shared savings?" At 23:31:35 he wrote "A yes" (waiting-page item 814; see Undecided).
- Nov 14 20:17 (`origin/roadmap:roadmap/rulings/own-goal-max-efficiency-accurate-fast.json`): "I want max efficiency with no waste and remaining accurate at the fastest outcome possible that's it."
- Nov 20 10:23 (`docs/decisions/session-tiers.md`): "it's situational every time, whatever's faster"
- Nov 20 13:02 (`docs/decisions/draft-until-reviewed.md`): "I want whatever's fastest"
- Nov 24 17:48:57, on the combine train and the tournament: "they shd probably live as one concept?"
- Nov 24 20:30:42, on leases: "despite me saying it hsould kinda be more of a conceptual?"
- Nov 25 19:06:12: "should be mechanizable rather than just a one time thing (also prob deduplication of guards?)" Also, same day: "this is so important conceptually here and all places"
- Nov 25 19:13:33: "remember that the concept is broader than this though please. like it doesn't just apply to guard.py ... ensure that's enshrined in this repo as part of like my "shared learnings" mandate"
- Nov 25 19:32:22: "approved" (R2; see The ruling)
- Nov 26 00:34:53: "I thought in general we prioritize the fastest results outcomes?"
- Nov 26 00:50:37: "how you decided to read my ruling so narrowly when i have the golden mandate of shared outcomes/savings ? and it's not just "whatever's fastest" is it? it's fastest to get me the ouTCOME / result ... sounds reckless". The same message asks "how is that gonna be mechanized"
- Nov 26 14:42:01: "Pretty sure we have shared savings on how we're supposed to always label lists etc so that way we never run into that kinda problem"
- Nov 26 14:43:52: "too narrow of a check - it shudda just been conceptually known i feel"
- Nov 26 15:55:40: "just ur handoff isn't enough, it shd be in ur list of open work for us to brain storm and evneutally land a mechanizable purpose of a concept -- basically, the "culture" my claude ought to operate with"
- Nov 26, about 16:44 to 16:59, secondhand, relayed by the Degen coordinator session. The raw quote is UNKNOWN. As relayed: "EXTREMELY frustrating". It concerns the case for one shared venv per lockfile hash.
- Nov 28 16:46:52: "my real "ruling" is the outcome -- isn't it? Which is just cheap, fast, efficient, accurate, effective merging?" The same message asks "did my ask of ever mandating stuff like concepts like "shared savings" ever land?"
- Dec 5 18:16 and 18:17, two messages: "oh great idea, yes it should be if we're in a child repo it should see shared benefits and even suggest that the creation of the concept be in claude-settings itself with the shared savings identified" and "agreed, even claude-settings itself may have built silos that are to be broken down yanno so it should be both internal+external"
- Dec 12 14:21 CST: "I thought it's build something once, and not only let every repo benefit, but every sort of other concept / module benefit, like when we learned that decision records ought to be split by files rather than just one markdown, we applied that same logic to tests/guards etc, etc, are you understanding the concept more now? is that not made clear?"
- Dec 12 14:28 CST, on the rewrite of this record: "Yes it's extremely importnat"
- Dec 23 23:56, in the CI-speed lane's chat: "Note all the imrpovements u find ought to be distilled into our /ci-hygiene that we give our child repos". So a lane that finds a CI improvement writes it into skill `ci-hygiene` in the same work.

## What exists

- On main: step R29 in `docs/plans/restart-plan.md`. Its text covers three things: look back at each compliance check, look ahead at the plan refuter, and keep one job list. It starts after step R28, step 3.
- On main: decision `where-else-judge-prints-places` (merged Nov 14). It prints where else a landed ruling applies, in one repo. Its prompt says other repos are unread. A plan review outside this repo (Nov 25 19:22 CST, verdict ACCEPT WITH CHANGES) named it the look-back half of step R29. It reads one repo only, so only its in-repo part exists.
- On `origin/roadmap`, not main: roadmap step `shared-job-finder` (status "doing", blocked by `prose-tending-move-stores`, last updated Nov 17). Ruling `own-shared-savings-widened` (status open).
- No plan or refuter read exists for R1, parts 1-2, themselves.

## Open

### What it is not (the record's reading, with the owner's words)

- Not a bare "whatever's fastest". Owner, Nov 26 00:50 CST: "it's not just "whatever's fastest" is it?"
- Not dollars over speed. Owner, Nov 11 11:12 CST: "dollar savings shouldn't come at the cost of speed".
- Not a size budget or growth check. Owner question 44, Nov 25 19:09 CST: "if we're principled then we should just never see this kind of bloat".
- Not a narrow pattern check. The list-4 check of the janitor sweep script (`sweep.py`, outside this repo) is a backstop only. Owner, Nov 26 14:43:52 CST: "too narrow of a check - it shudda just been conceptually known i feel".
- Not only a line in a handoff. Owner, Nov 26 15:55:40 CST: "just ur handoff isn't enough".
- Record's reading, not the owner's words: the Nov 13 ask was a question, not a build order (`origin/roadmap:roadmap/rulings/own-shared-savings-widened.json`).

### Undecided (the record's open questions)

1. Is the record a decision, a principle, or a rule? Question 48's R2 asked for a decision record. It is filed as one, with `Kind: process`. The owner has not ruled on the kind.
2. Do the speed terms (Nov 11 11:12, Nov 14 20:17, Nov 20 10:23 and 13:02 CST) and the outcome terms (Nov 26 00:50 and Nov 28 16:46 CST) become one sentence? Where does "cheap" (Nov 28 16:46 CST) rank against "fast"?
3. Does the owner's "culture" item (Nov 26 15:55 CST: "the "culture" my claude ought to operate with") fall under this record, or get its own?
4. What is the mechanized form? Candidates: the where-else judge widened across repos, the refuter read, or both. Parts 1-2 are granted (outline item 9), so both are in scope. The lane's design for it, not yet an owner ruling in full, is in decision `shared-savings-every-surface`: three reads (prior work by depth, a ruling with a home, the concept index) that every check surface calls.
5. Does waiting-page item 814's "A yes" (Nov 13 23:31:35 CST) cover only the print-only judge? UNKNOWN. Triage read it that way without checking.

### Unknown

- The original Nov 11 messages were not read. The Nov 11 quotes come from the text of step R29.
- Other repos' transcripts were not checked. Decision `fewest-words-mandate` is a separate record on main and is not read here.

## The cost

This record adds Markdown only. It starts no process, writes no file besides itself, and runs no check on any tool call. Sessions read it on demand, when they decide what to build.

Kind: process
Home: rule:building-one-home-per-capability
