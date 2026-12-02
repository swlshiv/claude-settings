# Shared savings, part two, reuse of code: brief and plan (Plan opus, 10:42 CST Dec 2, 2026)

Part one and its brief: shared-savings-routes-plan.md. Part one's refuter verdict is at the end of this file.

## Brief, word for word

Follow-up, plan only, no edits. The owner on your table (10:38 CST Dec 2): "thats one part of mechanizing it, but that doesn't mechanize the recycling of code? i guess that's why it's kind of a culture proclamation / mandate too?" Add the second part: how to mechanize REUSE of code, so a builder extends the existing home instead of writing a second one. A fresh incident to test against: the ready-mark guard reads a PR's head a second time (hooks/guard_merge.py about line 2852, PR 3756, Nov 21) though the page rule already reads it in the same hook process (commit 7591a28fca, Nov 10); each rule builds its own Host object and the read memo lives per Host (merge/merge.py:1389, :1801); no reason was recorded. Also the two homes of past-ruling you found.
Weigh: (a) the where-else judge (merge/merge.py where_else_landed) made to force a line in the PR record: reused <home>, or new home because <reason>; (b) a builder brief field "Existing home:" checked like the `Prior work:` line, filled from a search the spawner must run (as guard search-claim-matches-search does for the sheet); (c) a duplicate finder at review: round 1 reviewer's checklist names "second home" as a finding class, with docs/map as the index of homes; (d) a static check for a second definition of a known capability (how would it know; false alarms); (e) what cannot be mechanized and stays the mandate's culture clause, said plainly. For the pick: home, cost, the red test, and whether it would have caught the double head read and the second past-ruling home. Rule building-one-home-per-capability; decision shared-savings-mandate; the where-else judge's record.
Report at most 25 lines.

## Plan, word for word

**Part two: mechanizing reuse of code** (plan only; nothing edited)

**What exists, and why it missed both incidents**
- `agents/builder.md` already says to search for the home and that "A copy needs a stated reason in your commit message". Nothing reads that reason.
- `docs/map/homes.md` is the index of homes, and `map-check.mjs` checks that each cited symbol exists. It lists 10 homes, neither "a PR read in a hook process" nor "the past-ruling read", and nothing fails when new code goes around a listed home.
- `lint/find_copies.py` finds near-equal files (12+ shared lines) between a child repo and this one. Both incidents are a second way of doing the same job with different text, so text likeness cannot see them.
- The `Prior work:` line proves a search was named, not that it ran (its own record says so), and it is about PRs and branches, not helpers.

**The options**
- **(a) Where-else judge forces a PR line: loses.** It fires only when a ruling, rule or guard lands, runs after the lock is released, and its record says it "refuses nothing". A forced line on every such PR turns into `n/a`, the hole `Prior work:` already has.
- **(b) "Existing home:" brief field: second, not first.** The spawner writes the brief before the code exists and cannot know the builder will need a head read. It would likely have caught the second past-ruling home, but not the double head read.
- **(c) Reviewer class "second home": needed, but culture if left alone.** The reviewer is the first reader with the code in hand, but needs a candidate list to check against.
- **(d) Static check: the pick, in two narrow forms that feed (c).**

**The pick: (d) feeds (c), in three changes**
- **R1, candidate finder.** Give `lint/find_copies.py` an in-repo mode. For each function a diff adds, it lists existing functions that share two or more distinctive callee names or path-shaped string literals, where distinctive means the name sits in few files.
  - It prints at most 10 lines, each marked "candidate, not a finding", and never refuses.
  - Cost: one AST pass of the changed files and one grep per review round; nothing per tool call.
  - Red test: a fixture diff adds a second function calling `Host(`, `pr_number(` and `pr(` beside an existing one, and the finder names the pair. A function sharing only `print` or `len` yields nothing.
- **R2, reviewer class.** Add a `second home:` bullet under "Check for" in `agents/reviewer.md`. The reviewer answers each candidate as reused, or as a new home whose reason is written as a line in `docs/map/homes.md`. An unanswered candidate is an Important finding.
  - Red test: a text check that the bullet and its class name exist, the same way the builder text is pinned today.
- **R3, hard check for declared homes.** A homes line may add `only: <call or literal>`. The existing map check fails when that call appears outside the home symbol.
  - This is deterministic and fires only on homes someone declared, so the false-alarm risk is near zero.
  - Red test: a fixture with `only: Host(` and a second call site fails and names the line.

**Would it have caught them?**
- **Double head read: yes at R1, as a candidate.** The ready-mark code and `ready_page_read` (line 546) both call `module.Host(repo=..., cwd=where)` and `host.pr_number(selector)` in one file. R3 catches it for certain only once one accessor is declared; today `guard_merge.py` has 8 `module.Host(` sites.
- **Second past-ruling home: yes at R1.** `sendmessage_state.py` and `lint/ruled_store.py` both hold the literal `roadmap/rulings`. I have not run the finder, so both answers are read from the code, not measured.

**(e) What stays culture**
- Seeing that a job is the same job before any code exists, and across repos (your R1 grant on question 48 is still open).
- Choosing to extend a home whose shape fits badly over writing a new one.
- Whether a stated reason is a good one. A check can require the line, not judge it.

**Open questions**
1. Should R1's candidates block or only print? (A, recommended) print, and the reviewer must answer; (B) block the merge.
2. Fix the double head read now with one Host accessor per hook process and an `only:` line? (A, recommended) yes, as R3's first use; (B) file it as a debt.
3. Add (b)'s brief field as well? (A, recommended) not until R1 has run for a week; (B) now.

## Refuter verdict on PART ONE (opus, 10:45 CST Dec 2, 2026): HOLDS WITH CHANGES

- The table (C1) survives. Two premises fail: TEXT_FIELDS is not the only route table (lint/_transcript.py:14 SEND_TOOLS and hooks/decision_watch.py:123 PEER_MESSAGE_TOOLS also list the send tools); .github/stamp.json stamps no records here.
1. "Route" is already a glossary term (hooks/route_rows.json; GLOSSARY.md:108): rename the table and its columns.
2. Fold the three send-tool lists into the table, or C1 adds a fourth route home.
3. C2 cannot see a gap-1-shaped check: guard_paths reads only hooks/guard*.py and guard_rule_names skips a rule id passed as a constant or variable (past-ruling comes from hooks/question_form.py:2240 PAST_RULING_RULE and sendmessage_state.refuse).
4. Simpler C2: CI checks that every emitted rule id has a table row or sits in a pinned list (an equality like UNMECHANIZED_EXPECTED); no base-ref diff (merge.py where_else_landed already holds that diff).
5. C3: the wording judge returns one `ok`, so joined candidates cannot start as record-only: add a separate verdict field or a second call.
6. C3: question_form.past_rulings never reads CLAUDE.md rule text; gap 1 was a false claim about what a rule does, so feed the named rule's sentence from rule_audit.rule_text.
7. C3 needs its own labelled set (lint/prove_route_judge.py measures the merge prose judge only).
8. C4 judges nothing on real sheets as written: written_time_hit parses only ISO instants; sheets carry prose stamps. Use the _STAMP_HEADER form, judge only stamps the edit adds, keep the 60-minute quote window; red tests: a kept old stamp passes, an ETA passes.
9. SHEET_FILE_RE matches only ledger/*open-work*.md; the done sheet, gripes sheet, group-plans/ and handoff/ sit beside it.
10. merge/merge.py prose_judge_lines already checks a Markdown line against what it cites: name it as the home to extend for gap 3.
- Missing owner question: decision shared-savings-mandate, Undecided 5, lists the candidate mechanized forms (the where-else judge widened, or the refuter read); clause 6 says narrow checks are backstops only. The plan picks a table without citing either.
- Unasked act: C3 folds the refusing check past_ruling_hit into a judge that starts record-only, which drops a live refusal while it is measured. Drop the fold, or ask the owner first.
- Unknown: whether question_form.past_rulings fits RULINGS_TIMEOUT (the SendMessage judge already uses 47 s of its 50 s).
