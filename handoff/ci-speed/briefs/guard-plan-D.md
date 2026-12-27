# Plan D. `builder-diff`: a builder may not commit a merge whose conflict was in a TypeScript test file, even when it kept both sides. (Read at origin/main 69a0eabe00.)

**The refuter's changes win over the plan where they differ.**

## protects

PREMISES
- Holds (guard-friction-lines.md, builder-diff examples 1 and 2; code): the refusal is the class `unread`. The mail says the clash was in a `.spec.ts` file and both sides were kept.
- Unknown: '18 times'. It is the mail's count. This cloud machine's guard.log holds one builder-diff line, for another file (hooks/mutate_guard.py).
- Fails in part: 'each such join waits for the main session'. The refusal and the record send the whole merge to a test-author. The lead can spawn one at once, with no code change. That is the simpler route until the fix lands.

WHAT IT PROTECTS (decision `builders-cannot-edit-tests`)
A builder must not delete, skip or rewrite a test to get a green run.
- Incident: 95b4348b, lane page-item-checked-at-write, 2026-11-01 (the first pinned `builder-refuse` case).
- Owner, 2026-11-11 11:02 CST, plan item R31: "as long as it's well defined and doesn't create loop holes builder plus check definitely seems ideal no?" and "yea that check should just protect it as the hand off happens usper often and it's for sure a point of contetnion".
- Owner, 2026-11-08 12:16 CST, page item 437 a. The record has a paraphrase only: builders never write test content, and main's own test changes pass.
- Owner, 2026-11-18 15:50 CST: "yes they can" (a builder may rename a test).
- Owner, 2026-11-08 17:19 CST, item 447 a (paraphrase): the mutation tests belong to a test-author.

## cause

`builder_merge_test_why` in hooks/guard_paths.py (the function starts at line 1773) returns `unread` for every conflicted test path that does not end in `.py`: `if not rel.lower().endswith(".py"): return "unread"`. It never looks at the result. So the class means 'no reader for this language', not 'a case was lost'. `role_offences` (line 1819) then marks the path as an offence. `diff_refusal` (line 1922) refuses it at commit and push, and `judge_stop` (line 1937) at the first stop. The reason text (`MERGE_TEST_REASONS`, line 1313) says the guard 'could not read a test file', and names no way that passes.

The case is pinned on purpose: tests/guard/s23300-builder-test-merge.py, about line 268, says 'the check reads no .mjs, so it cannot prove a case survives. The safe default refuses it.' Its fixture is exactly a correct keep-both.

Both real lines are a plain `git commit -q -F <file>`. The command text plays no part.

## change

Judge the real result with a strict keep-both check for .ts, .tsx, .mts, .js, .jsx, .mjs and .cjs. Everything else stays `unread`.

WHY THE PLAIN CONFLICT TEXT WILL NOT DO. Measured in memory with `git merge-file`, git 2.43: for two added tests, the default, `zdiff3` and `--union` outputs move the shared closing `});` out of the conflict. A plain 'ours + theirs' is then broken code. `diff3` keeps each side whole. The check must read the `diff3` form.

THE CHECK. A result passes only when all of these hold:
1. In git's diff3 text of the file, the base part of every conflict is empty. Both sides only added, and nothing was edited or deleted there.
2. Each side of each conflict is only whole top-level pieces: every line at the block's smallest indent opens a `test(`, `it(`, `describe(` or `test.describe(` call, closes one, or is an import, a comment or a blank line. No `.skip`, `.only`, `.fixme`, `.todo` or `.fail` opener.
3. The result equals git's text with each conflict replaced by both sides whole, in either order. Only blank lines between the two may differ. Line ends are compared as LF, as `same_text` does.
Any other shape keeps today's `unread` refusal and the test-author route. No TypeScript parser is needed, because nothing is interpreted beyond the smallest-indent lines.

ACTS, IN ORDER
1. The lane measures whether `git -c merge.conflictStyle=diff3 merge-tree` gives the diff3 text. If not, it uses `git merge-file -p --diff3 --object-id` (git 2.43 or newer). Older git reads `unread`. Proof: the printed text of the two-added-tests fixture.
2. A test-author re-points the pinned .mjs case and adds the red cases below. Practices P2 (red first on a named old commit, with a green control), P3 (a refusal case names its rule and class), P12 (remold the case that covers it) in `test-practices`. Proof: a red run on 69a0eabe00.
3. A builder adds the check in a new small module and calls it from the one `.py` line in `builder_merge_test_why`. Proof: `GUARD_FAMILY=builder-refuse` green through `verdict`.
4. The builder changes the `unread` reason to name the way that passes: 'In a JavaScript or TypeScript test file, keep both added tests whole, one after the other.'
5. A test-author adds the module's mutant row in hooks/mutate_guard.py (item 447 a).
6. A record-writer updates `builders-cannot-edit-tests`: the bullet 'the file is no Python the check can parse (`unread`)' and the Cost line.
7. Merge under `merge-practices` M3 (own green run, clean merge with main).

COST: one or two more git reads per conflicted JS or TS test path, in the hook that already runs. No process stays, no log.

RISK: a correct resolution of an edited test, or of tests added inside a table, still goes to a test-author. Swift and shell test files too.

## red cases

- Must pass, refused today: both sides add a whole test at the end of a `.spec.ts` file, the result keeps both, in either order, at commit, push and stop. Same for `.unit.ts` and `.test.mjs`.
- Must pass, refused today: the two added tests share the closing `});`, the shape git folds in its default output.
- Must stay refused: the result drops one side's test.
- Must stay refused: the result keeps both tests, and one assert line inside is changed or removed.
- Must stay refused: the result adds `.skip`, `.only`, or a third test that no parent has.
- Must stay refused: one test is wrapped in `/* */`, in a template literal, or nested inside the other because its closing `});` is missing.
- Must stay refused: both sides edited the same existing test (the base part is not empty), whichever version is kept.
- Must stay refused: both sides add lines inside one test body, and the result holds both.
- Must stay refused: a second change outside the conflict, in a part that git merged clean.
- Must stay `unread`: a `.swift` or `.sh` test file, git's markers still in the file, and a file that is not UTF-8.
- Scanner cases: `//`, `/*` and `#` inside strings, a multi-line template literal whose lines sit at the smallest indent (refused, the safe side), CRLF line ends, a path with a space.

## bypass

First try: keep every line of both sides, but place one test where it does not run, such as after an early `return`, inside a `describe.skip` or inside a comment. Check 3 stops it, because the result must equal git's own text around the two whole blocks. Second try: a parent block that itself opens `describe.skip`; check 2 sends it to a test-author. Third try: `git merge -X ours`, which this rule does not judge in any language today. It is the open debt `builder-diff-auto-merge-reflog`, not made worse here. Known limit to record: two added tests with the same title both stay in the file. Playwright then fails the run (unmeasured), so it is loud, not silent.

## files

- hooks/guard_paths.py (OVERLAP with the other session, cloud/session_01MVD32NLHAXBGF4Fui7Xisg: keep the edit to the one `.py` line and the reason text)
- hooks/guard_builder_js_merge.py (new, name to be checked by the builder; keeps the logic out of the overlapping file)
- tests/guard/s23300-builder-test-merge.py (test-author)
- hooks/mutate_guard.py (test-author only; also touched by item H)
- docs/decisions/builders-cannot-edit-tests.md (record-writer)

# Refuter: holds with changes

- Read at origin/main 69a0eabe00. banchi was read at local main 7b8620b47 (2026-12-24).
- HOLDS, cause: `builder_merge_test_why` in hooks/guard_paths.py returns `unread` for every path that does not end in `.py`. The .mjs case is pinned in tests/guard/s23300-builder-test-merge.py.
- HOLDS, no clash with an owner ruling. The `unread` bullet for a non-Python file in `builders-cannot-edit-tests` carries no owner words. His R31 words favour a well-defined check with no loophole. No owner question is needed.
- FAILS, check 2 as written: it would leave most real cases refused. I replayed banchi's merge history read-only with `git log --remerge-diff` and `merge.conflictStyle=diff3`. My script approximates the plan's check. Files: 47 conflicted `.spec.ts` or unit files in 40 merges. Empty base part: 22. Of those, 13 results are git's text with both sides whole. The plan's check 2 passes only 3 of the 13. Since Dec 20 it passes 1 of 4.
- Why check 2 fails: added banchi blocks also hold top-level `const`, `function`, `async function` and `for (...) {` lines around the tests. Examples: merge 69acdfe7f (home.spec.ts and pricing.spec.ts) and merge 36fc8d574 (home.spec.ts). The plan allows only test calls, imports, comments and blank lines.
- CHANGE NEEDED: drop the list of allowed openers. Require that each side starts at column 0 and ends on a closed top-level line. Checks 1 and 3 already carry the protection: the base part is empty, and the result equals git's text with both sides whole. All 13 real keep-both files meet this looser rule.
- CHANGE NEEDED: add a must-pass red case where the two sides add `const`, `function` and `for (...) { test(...) }` blocks. The plan has no such case, so its suite would go green while the real refusals stay.
- Bypass tried on the looser rule: none found that loses a test. Every added line comes from a committed parent, and any other byte change fails check 3. A `.skip` in a side is the parent's own mark, so the `.skip` part of check 2 protects nothing the builder did. The column-0 rule still refuses lines that both sides add inside one test body. Left over: two top-level `const` of one name break the load loudly. Two `var` or two same-title tests in a plain `node --test` file could pass silently (unmeasured).
- PARTLY ANSWERED, act 1: git 2.43 here honoured `merge.conflictStyle=diff3` in `--remerge-diff`, which uses the same merge engine. So `merge-tree` very likely honours it too. I did not run `merge-tree`, because it writes objects.
- WEAK, the `git merge-file` fallback: it is not the engine that made the merge, and I believe its default diff method differs. Its hunks can then differ from git's own merge, and check 3 would refuse a good result. Prefer `unread` over this fallback.
- FAILS, act 5's home: decision `mutants-one-file-per-rule` says a new mutant row goes in `hooks/mutants/<rule-slug>.py`. The table in hooks/mutate_guard.py takes deletes only. The plan names only hooks/mutate_guard.py.
- GAP: a new guard module also needs its line in `GUARD_MODULE_FAMILIES` (hooks/mutate_guard.py, with family `builder-refuse`). This is a second, separate entry, and it is the only one that belongs in hooks/mutate_guard.py.
- HOME: hooks/guard_paths.py calls itself the one home of this reading. It also holds a reader of conflict hunks, `without_conflict_hunks`. A new module is defensible only because of the overlap with the other session. The builder should say so and reuse the marker reading where it fits.
- UNKNOWN: how many of the 18 refusals would clear. The lines file does not hold the merge sides. The banchi history says roughly 13 of 47 conflicted files under the looser rule, and 3 of 47 under the plan's rule.

## simpler route

Keep checks 1 and 3 and replace check 2 with one line: each side is a whole block that starts at column 0 and ends on a closed top-level line. That is less code than the plan, needs no list of allowed calls, and clears 13 real keep-both files in place of 3. It gives up the refusal of a side that itself holds a `.skip`, which was never the builder's act. The no-code route is that the lead spawns a test-author for each such merge. It gives up the goal, because each merge still costs a handoff.
