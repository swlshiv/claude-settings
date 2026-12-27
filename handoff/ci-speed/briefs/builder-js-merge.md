# Lane `lane/builder-js-merge`: a builder may commit a merge that keeps both added tests of a JS or TS test file

Read briefs/common.md first (its first two paragraphs name another job; its rules bind here too). Base: origin/main. The evidence and the case list: briefs/guard-plan-D.md, plan and refuter. Where they differ, the refuter wins, and this brief wins over both.

Why: `builder-diff` refuses every conflicted test file that is no Python (18 refusals in 24 hours on the owner's Mac), so each such merge waits for a test-author. Owner, 2026-11-11 11:02 CST (R31, decision builders-cannot-edit-tests): "as long as it's well defined and doesn't create loop holes builder plus check definitely seems ideal no?"

**The check**, for .ts, .tsx, .mts, .js, .jsx, .mjs and .cjs. A result passes only when all three hold; anything else stays `unread`:
1. In git's diff3 text of the file, the base part of every conflict is empty: both sides only added.
2. Each side of each conflict is whole blocks: it starts at column 0 and ends on a closed top-level line. No list of allowed calls: real blocks also hold `const`, `function` and `for (...) {` lines. Of 47 real conflicted files in banchi, 13 are plain keep-both joins, and all 13 meet this rule; a list of calls passes 3.
3. The result equals git's text with each conflict replaced by both sides whole, in either order. Only blank lines between the two may differ. Line ends compare as LF.
Get the diff3 text from the merge engine that made the merge (`git -c merge.conflictStyle=diff3 merge-tree --write-tree`): prove that it honours the setting on this git, and read `unread` where it does not. Never fall back to `git merge-file`.

**Where.** `builder_merge_test_why` in hooks/guard_paths.py calls it from its one `.py` line. That file is the home of this reading, and it already holds a reader of conflict hunks (`without_conflict_hunks`): reuse it. Another session edits other functions of the file, so touch only this one and its reason text. A new module needs a line in GUARD_MODULE_FAMILIES (a test-author's edit). The `unread` reason names the way that passes: keep both added tests whole, one after the other.

**Cases.** Plan D's list, plus the must-pass case that the refuter asks for: the two sides add `const`, `function` and `for (...) { test(...) }` blocks. Re-point the pinned .mjs keep-both case in tests/guard/s23300-builder-test-merge.py by the owner's R31 words above. Also must stay refused: a side that starts inside a test body, a template literal whose lines sit at column 0 and that a side cuts in two, a second change outside the conflict.

**Records.** decision builders-cannot-edit-tests: the bullet on a file that the check cannot parse, and the Cost line. Name the limit: two added tests with one title both stay.
