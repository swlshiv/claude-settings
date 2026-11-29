# Shared savings: the owner's words and what exists (Explore, Sonnet, 17:07 CST Nov 28)

Source brief for the R2 record. Build the record from the quotes here, not from a paraphrase.

The mandate has not landed as a record on main. Only restart-plan R29 (`/Users/shivinate/Developer/claude-settings/docs/plans/restart-plan.md:573-583`) and one narrow tool (the where-else judge) are on main. "Least shared cost" is not the owner's phrase. The Sim Manager session wrote it at 00:56 CST Nov 26 (transcript 3381d499, L12512), after his 00:50 message. His own words are "golden mandate of shared outcomes/savings" and "fastest to get me the outcome". Two other id traps:
- "R1" and "R2" are the option labels in Sim Manager's Q48 (asked 19:22:59 CST Nov 25). They are not restart-plan ids.
- "R29" is the Nov 11 ruling.

**1. His words, in time order (CST)**
Sources: `3381d499` is `/Users/shivinate/.claude/projects/-Users-shivinate-Developer-claude-settings/3381d499-67ec-4368-ba49-d386599ed3cf.jsonl`. `9cabc97c` is the same name under `-Users-shivinate-Developer/`. L is the jsonl line.
1. Nov 11 10:22 (restart-plan.md:573-575): "it would be optimal if something identified shared savings opportunities like this in a sense across my repos retroactively and proactively". 10:24: "A" (file it after R28's deeper audit).
2. Nov 11 11:12 (restart-plan.md:625): "dollar savings shouldn't come at the cost of speed -- speed is more important (but it's all relative and not absolute)".
3. Nov 13 23:26, relayed by the consultant (`origin/roadmap:roadmap/rulings/own-shared-savings-widened.json`): "dont we have some judge that identifies opportunities like these as shared savings?" At 23:31:35: "A yes". That is a print-only judge, by triage's unchecked reading.
4. Nov 14 20:17 (`origin/roadmap:roadmap/rulings/own-goal-max-efficiency-accurate-fast.json`): "I want max efficiency with no waste and remaining accurate at the fastest outcome possible that's it."
5. Nov 20 10:23 (`docs/decisions/session-tiers.md:123`): "it's situational every time, whatever's faster". Nov 20 13:02 (`docs/decisions/draft-until-reviewed.md:7`): "I want whatever's fastest".
6. Nov 24 17:48:57 (9cabc97c L16202), on combine train and tournament: "they shd probably live as one concept?"
7. Nov 24 20:30:42 (9cabc97c L18292), on leases: "despite me saying it hsould kinda be more of a conceptual?"
8. Nov 25 19:06:12 (3381d499 L6206): "should be mechanizable rather than just a one time thing (also prob deduplication of guards?)". Also "this is so important conceptually here and all places".
9. Nov 25 19:13:33 (3381d499 L6411): "remember that the concept is broader than this though please. like it doesn't just apply to guard.py ... ensure that's enshrined in this repo as part of like my "shared learnings" mandate".
10. Nov 25 19:32:22 (3381d499 L7127): "approved", answering Q48's R2 (record the mandate now).
11. Nov 26 00:34:53 (3381d499 L12275): "I thought in general we prioritize the fastest results outcomes?"
12. Nov 26 00:50:37 (3381d499 L12466): "how you decided to read my ruling so narrowly when i have the golden mandate of shared outcomes/savings ? and it's not just "whatever's fastest" is it? it's fastest to get me the ouTCOME / result ... sounds reckless"
13. Nov 26 14:42:01 (3381d499 L16270): "Pretty sure we have shared savings on how we're supposed to always label lists etc so that way we never run into that kinda problem"
14. Nov 26 14:43:52 (3381d499 L16368): "too narrow of a check - it shudda just been conceptually known i feel"
15. Nov 26 15:55:40 (3381d499 L16533): "just ur handoff isn't enough, it shd be in ur list of open work for us to brain storm and evneutally land a mechanizable purpose of a concept -- basically, the "culture" my claude ought to operate with"
16. Nov 26 about 16:44-16:59, secondhand via Degen Coordinator (gripes.md:521, open-work.md:13): "EXTREMELY frustrating". It is the case for one shared venv per lockfile hash. The raw quote is UNKNOWN.
17. Nov 28 16:46:52 (832d4fa2 L1589): "my real "ruling" is the outcome -- isn't it? Which is just cheap, fast, efficient, accurate, effective merging?" Same message: "did my ask of ever mandating stuff like concepts like "shared savings" ever land?"

**2. What he wants**
- **Definition (his words):** one shared home for each job and capability across his repos, found looking back and looking ahead. A lesson learned in one place reaches every place it applies. Speed means fastest to the right outcome. Items 1, 3, 9, 12, 17 above.
- **Scope:** all repos. Beyond guard.py (#9). He gave CI order, batching and merges as cases (#11, #12).
- **Examples he or his sessions gave:**
  - Claim-at-merge for records, which also covers test section numbers.
  - A guard.py split that must stay a standing structure.
  - Cite lists by title, not line number.
  - Combine train and tournament as one concept.
  - One lease family.
  - A shared venv across worktrees.
  - One retry home for Degen uploads and downloads (open-work.md:13).
- **What it is NOT:**
  - Not a bare "whatever's fastest" (#12).
  - Not dollars over speed (#2).
  - Not a size budget or growth check. Owner Q44, Nov 25 19:09 (`gripes-owner-decisions.md:580`): "if we're principled then we should just never see this kind of bloat".
  - Not a narrow pattern check. The sweep.py list 4 check is only a backstop (#14).
  - Not only a line in a handoff (#15).
  - His Nov 13 words were a question, not a build order (own-shared-savings-widened.json).
- **Mechanize:** #8, #14, #15, and "how is that gonna be mechanized" (3381d499 L12466, 00:50). A mechanizable form of the concept is the goal, not a one-off patch.

**3. What exists**
- **On main:**
  - R29 plan text, `restart-plan.md:573-583`. Parts: look back at each compliance check, look ahead at the plan refuter, one job list. It starts after R28 step 3.
  - Decision `where-else-judge-prints-places` (PR 3382, merged Nov 14). It is a print-only judge that says where else a landed ruling applies, in one repo. Its prompt says other repos are unread.
- **On `origin/roadmap`, not main:**
  - Step `shared-job-finder`: status "doing", blocked by `prose-tending-move-stores`, last updated Nov 17.
  - Ruling `own-shared-savings-widened`: status "open".
  - Waiting item 814, closed on "A yes".
- **Plan and refuter:** `/Users/shivinate/Developer/claude-settings-group-plans/structure-is-standing-rule-plan.md`. It is about "a structure is a standing rule" (E2). Refuter verdict, Opus, 19:22 Nov 25: ACCEPT WITH CHANGES. It says R29 parts 1-2 are unbuilt, and the where-else judge is the look-back half. No plan or refuter read exists for R1 (parts 1-2) itself: UNKNOWN beyond the queue entry P1.
- **Approvals:**
  - R2 approved, 19:32:22 Nov 25.
  - R1 (parts 1-2) not granted (`gripes-owner-decisions.md:588`; `open-work.md:28`).
- **Queue:** R2 sits in the Roles queue as "queued, raise" (`open-work.md:113`). The note in it paraphrases the 00:50 message. Culture-as-concepts is "needs brainstorm" (`open-work.md:13`).
- **Check on main:** `origin/main` 2ee8928caa (Nov 28 16:51) has no record naming it. `docs/decisions` has no hit for "shared sav", "R29" or "one shared home". A separate `fewest-words-mandate` (d922141722) exists. I did not read it.

**4. Still undecided**
1. R1: build parts 1-2 (cross-repo look-back and refuter "does this job exist?"). He approved only R2.
2. Is the record a decision, a principle, or a rule? Q48 R2 said "decision record".
3. Do the speed terms in #2, #4 and #5 and the outcome terms in #12 and #17 become one sentence? Where does "cheap" (#17) rank against "fast"?
4. Does "culture as concepts" (cite by title, one concept for one thing) fall under this record or get its own?
5. His 16:46 Nov 28 question is unanswered in the files I read. Does he want the record written now?
6. What is the mechanized form? Candidates: the where-else judge widened across repos, the refuter read, or both.
7. Whether item 814's "A yes" covers only the print-only judge: UNKNOWN. It is triage's own unchecked reading.

**5. Proposed outline**
Title: "Shared savings: the fastest route to the right outcome, one home for each job"
1. A job built in one place has one home that every repo calls. Extend that home before you build a second.
2. A lesson learned in one repo reaches every repo it applies to, found looking back and looking ahead.
3. The goal is the fastest route to the right outcome, accurate, with no waste (owner Nov 14 20:17). Not a bare "whatever's fastest".
4. Dollar savings never cost speed. Speed is relative, not absolute (Nov 11 11:12).
5. It applies everywhere: CI order, batching, merges, review, labels, leases, environments.
6. It is a concept, not a pattern. Narrow checks are backstops only.
7. No size budget or growth check. Fix it where new rules are written (Q44).
8. Each part is mechanized in a hook, check or judge, not only a handoff line.
9. Parts 1-2 (look-back, refuter read) wait for his R1 grant. Part 4 is on main (where-else judge).
10. Rulings cited: Nov 11 10:22, Nov 13 23:26, Nov 25 19:32, Nov 26 00:50.

**Not read, or unknown**
- The Nov 11 original transcript (R29, 10:22 and 10:24): UNKNOWN. I used the restart-plan quote.
- The owner's literal answer to Q48 ("Thoughts on both?") is from `gripes-owner-decisions.md:583`. I did not find it in a transcript.
- The all-projects grep list for the terms was cut at 40 lines. Other repos' transcripts (Degen and the rest) were not checked.
- I did not read the Nov 20 session export beyond two matching lines.
- Script scratch files are in `/private/tmp/claude-501/-Users-shivinate-Developer-claude-settings/832d4fa2-05ac-4d6f-94e9-28140861f7e3/scratchpad/aud-shsav-r29/`.
