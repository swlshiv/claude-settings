# Plan: a structure is a standing rule (owner 19:09, 19:13 CST Nov 25)

Opus Plan agent, 19:18 CST Nov 25. Refuter verdict below when it lands.

Shared-learnings explorer (Haiku, 19:17): the mandate reached main only as plan text, docs/plans/restart-plan.md:574 (R29, one job one shared home). Owner words: 10:22 CST Nov 11 "it would be optimal if something identified shared savings opportunities like this in a sense across my repos retroactively and proactively"; 23:26 CST Nov 13 (relayed) "dont we have some judge that identifies opportunities like these as shared savings?" (origin/roadmap roadmap/rulings/own-shared-savings-widened.json:5). On main only PR 3382 (print where else a landed ruling, rule or guard applies; merged 2026-11-14), R29 part 4. Not on main: step shared-job-finder, the R29 and widening rulings, R29 parts 1-2 (look-back check, refuter read). The pass-2 pick was withdrawn by the Consultant, not the owner (review-index.md:14172).

## Plan (word for word)

**The principle.** A split or a one-home choice makes a rule: "the next piece of this kind goes here." That rule lasts as long as the code keeps that structure. Finishing the build that made the structure does not end it. Keep the rule in the files the writer reads before writing: the entry file's header, `docs/map/homes.md` and the builder prompt. Answer growth by putting new code in its place, never with a cap, a shard or a budget.

Evidence:
1. guard.py: split Oct 12-13 (6491 -> 2176 lines), regrew to 8977 (62 -> 297 functions). Record guard-split-by-family deleted in 706f1bc175; its Drops-lines reason covered one bullet of seven. hooks/guard.py:22-27 tells writers to list every rule in guard.py's own index. rulings-declare-kind and cull-rules.md:11 already forbade the delete.
2. Size-triggered splits: skills/ci-hygiene/SKILL.md:42-43 ("when a job nears its cap"); ci-job-caps.md:71 (test_guard.py 16800 -> 28421 lines answered with shards and caps); debts windows-shards-outgrow-caps, mutate-guard-split.
3. No record ever: merge/merge.py 922 -> 8696 lines; merge/test_merge.py 30313 lines; owner "wants better file splitting (owner, 15:01)" only as half a line in session-tiers.md:82.
4. One-home rot: hooks/decision_watch.py:168-173 keeps "an older copy" of read_transcript though decision hooks-share-the-transcript-reader names lint/_transcript.py; docs/map/homes.md does not list it.
5. Likely cause (unproven): cull-rules.md ends a cull only when record counts stop falling 5% per batch, which rewards deletes.

Steps:
1. Root CLAUDE.md: extend building-one-home-per-capability: "A split or a home is a standing rule: it says where the next piece goes. Write that line in the entry file's header and in `docs/map/homes.md`. It stays while the structure stands; finishing a build never retires it. Answer growth by placement, never by a cap or budget."
2. Two Kind: process records: split-is-a-standing-rule (Home: rule:building-one-home-per-capability); guard-rules-live-in-families (restores deleted placement rules, Home: hooks/guard.py).
3. cull-rules.md:11 add: "A delete names a new home for each ruling it holds. A finished build retires the build, never the structure it left."
4. Where the writer reads: rewrite hooks/guard.py:22-27 (new rule and index line go in guard_<family>.py); "Where new code goes" section in docs/map/homes.md (guard rules, transcript reader, merge.py "no structure yet"); one sentence in agents/builder.md:17-21 (read header and map first; report a new concern added to a file with no stated structure); one sentence in agents/record-writer.md (never delete a record while one of its rulings has no other home).
5. Retire: rewrite ci-hygiene/SKILL.md:42-43 so a split follows the map's structure, not job time; withdraw the size-budget proposal.
6. Owner option, not default: prose_judge.py refuses a record delete whose Drops-lines names no home per ruling (checks deletes, not size); red first on 706f1bc175.

Later lanes: move 235 functions out of guard.py; give merge.py a structure (15:01 ruling needs its record first); delete the copied transcript reader.

Shared learnings tie: root CLAUDE.md, global builder prompt and map skill load in every repo; .claude/CLAUDE.md says a gap met elsewhere "belongs here".

## Refuter verdict (Opus, 19:22 CST): ACCEPT WITH CHANGES
- Wrong figures: before the split guard.py had 6,720 lines and 231 functions; its low point was 1,852 lines and 52 functions (Oct 13). The conclusion holds.
- The cause was not "cull-rules forbade it": 706f1bc175 filed the delete as an owner ruling, and the record said Kind: build, so a finished build retired it. Fix: Kind: process.
- Text alone failed twice: the deleted record, and guard.py:656, which still says rules live in guard_<family>.py. Rule order is hand-written in judge_shell (:5902) and judge (:8470), so each new rule must edit guard.py. Fix: make it structural. Each family carries its own ordered rules and index, and guard.py loops over the families.
- Too narrow: the plan covered only splits that were later forgotten. merge.py was never split. Broader reading: make the right place the easy place, and fix bloat at its cause, never with a metric. The builder must give a new concern its own file when writing it, not just report it.
- The plan missed the where-else judge (decision where-else-judge-prints-places), which is the look-back half of shared learnings. R29 parts 1-2 (cross-repo) are not built.
- Reaching every repo: skills/plain-english-map/SKILL.md:78 line format must carry placement lines.
- Step 5 needs the stale-decision protocol (owner's Oct 17 23:46 ruling; test-strategy-reset). A CI-time split is not a size budget.
- Drop step 6 (a check, which he refused, and which would have refused his own ruled delete). Drop the split-is-a-standing-rule record (it repeats the rule).
- Simpler route: rule text in step 1, the builder sentence, the structural guard.py change, and one restored process record.
