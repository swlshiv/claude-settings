# Lane `lane/hand-reading-fresh`: a hand reading goes stale only when what it judged changed

Read briefs/common.md first (its first two paragraphs name another job; its rules bind here too). Base: the head of lane/child-reads-2 when that is not on main yet (it edits `strict_hand` too), else today's origin/main.

**Why.** docs/debts/hand-reading-goes-stale.md on main. In lint/compliance_probes.py `strict_hand`, one changed file in a child repo, any file but the scorecard, makes all its hand readings stale, so `strict` says unknown after nearly every merge. A changed row text in claude-settings does the same to every repo's reading of that row, even when the question did not change: five of q_max's 39 rows went stale in about a day. The compliance session (mail c0bf02bc4690, 16:26 CST Dec 26, 2026) asks for this change: each of its four repos owes a fresh reading for one changed line.

**The wish.**
1. In the child: a reading goes stale only when a file that its row reads changed since the commit that the scorecard names. The other readings stay fresh.
2. In the parent: a reading goes stale only when the row's question changed, not its wording.
3. The scorecard's group line keeps the head that was read, so a reader sees it.

**What the plan must settle.**
- How does a row say which files it reads? Look at each row's own text: many hold a `git grep` with its paths. Weigh: a scope in the row's marker, by path patterns; the grep's own paths, read from the row; the file set derived by code. A new file can matter as much as a changed one: a row such as "no script polls" is broken by a file that did not exist. A row that gives no scope keeps today's rule (any change makes it stale). No row may become fresh by default.
- How does the parent say that a question changed? Weigh: a small number in the marker that a writer raises; a check that refuses a changed row text without either a raised number or a "words only" mark. The other session edits hand rows soon and owns their text: the plan names what it asks of that session, and the form must be easy for it.
- How do old scorecards read, which name one child commit and one parent commit for all rows? They must not turn unknown when this lands.
- The false pass is the danger. For each row on main (skills/compliance-check/probes.md, skill ci-hygiene's audit list), say which files can break its answer, and judge five real merges in two child clones: which readings go stale under the new rule, and would each of those that stay fresh still be true?

**Files.** lint/compliance_probes.py (`strict_hand`, `hand_rows` and helpers of their own), its tests in their own class, and markers of the rows only where the plan gives them a scope. Hands off every other probe function.

**Records.** decision strict-run, section "Hand readings (lane 3)", its bullet on stale readings, in place; the skill's text on the form of a reading; the debt retired by its retire line.

**Done when:** red first: an unrelated file change keeps a scoped reading fresh; a wording-only change keeps it fresh; controls stay stale: a changed file inside the scope, a new file inside the scope, a deleted one, a changed question, a row with no scope and any change, an unreadable commit.
