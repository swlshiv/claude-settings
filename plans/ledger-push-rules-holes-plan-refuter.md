# Refuter verdict on the holes plan for the five ledger push rules (42a) (returned 11:09 CST, word for word)

**Verdict: revise.** The plan answers the brief and most of its premises hold against the sheet and main. Two things fail. The claim that the simpler design "covers the idle lane" does not hold. And the shape rule plus L4 leave the owner's logged words with no home. Two of the plan's proposed additions also need changes.

**Extra parts:** none. The file holds the brief and the plan, nothing else.

**1. Premises**
- **Holds:** the MERGED lines. 40 lines carry the word: 35 are indented sub-bullets (:228 to :481) and 5 are top-level bullets (:486, :487, :488, :490, :622). One small mismatch: the plan's split adds to 41 lines, not 40.
- **Holds:** the longest line is 3,997 B, at :87.
- **Holds:** handoff/ holds 6 files again.
- **Holds:** 101 plan files are named somewhere in the sheet. The total is now 196, not 194; the extra files are mostly in group-plans/restart/.
- **Holds:** claude-settings #1167 is merged on main (7b49661814), so the banchi PR named at :450 would set off a false alarm.
- **Holds:** 3354, 3942 and 4016 have no merge commit on main. The sheet itself says they were closed unmerged (:564, :666, :106).
- **Holds:** PRs 4108, 4052, 4057, 4150, 4154 and 4157 are all merged on main.
- **Holds:** merge/merge.py:113-118 is the `--reviewed --json` usage text. No guard on main limits how ledger/sim-manager is pushed; a search of hooks/, lint/, bin/ and merge/ finds only the sheet-search checks.
- **Holds, but the numbers are off:** the growth figure. The branch history shows the sheet grew 99 of the last 100 pushes. The start point is wrong, though. A one-time cleanup already ran at Dec 2 10:15 and took the sheet to 309,778 B. It grew back to 435,870 B by Dec 3 10:56, about 5.1 KB an hour. handoff/ came back too. This is the strongest measured case for a shape rule, and the plan does not use it.
- **Fails:** the simpler design's claim that "that covers the idle lane". The one idle-lane case I found is the guard split lane. It was left idle with "no open work" (:265, 11:54), and the owner asked why it was "sitting idle" at 14:05 (:336). A lane with no open PR has no row in `merge --reviewed --json`. Which lane sat idle 12 hours: unknown.
- **Not new:** the done-sheet contradiction in hole 2 is already 42a's own open question 1. The plan's reading of it is right.

**2. Simpler route**
- **For addition (b):** the "not open" check needs GitHub reads, but 42a priced only git reads, so the plan leaves this cost unstated. One fix: reuse the existing home. Take the open-PR set from `merge --reviewed --json`, and refuse any PR field (for this repo) that is not in that set. This gives one home and a stated cost: the gh calls of one `--reviewed` per push. What it gives up: it adds a network read to every push. It also needs a decision on what happens when that read fails.
- **For addition (e):** deleting the old untracked push-ledger.py removes the route around the check. The new guard line has no recorded incident behind it (rule `building-guard-needs-incident`). Drop the guard part of (e).

**3. Gaps**
- **No home for the owner's words.** The "In the works" block holds his rulings by time (:160, :185, :206). The shape rule would refuse those lines in the open sheet. The gripes file, where his words belong, is 117,505 B, so it is already over the 87,500 B cap and L4 refuses any growth there. The shape rule plus L4 would push the session to delete his rulings, which is the brief's deleting-true-content failure class. The plan must name a home for owner words, or exempt one, before the shape rule ships. Settle it together with 42a's open question 1.
- **Easy path around the shape rule.** The session can pack event narrative into item bodies, up to the 2,000 B line limit, or invent ids for events. That only moves the stale text inside item lines. The plan should name this hole and say what stays unguarded.
- **The plan omits the failed cleanup as evidence.** The Dec 2 cleanup is already undone. A cleanup with no shape rule will regrow within a day.
- **No extra acts** beyond the guard line in (e).

Files:
- C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\ledger-push-rules-holes-plan.md
- C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\claude-settings-open-work.md
- C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\claude-settings-gripes-owner-decisions.md
- C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\push-ledger.py
