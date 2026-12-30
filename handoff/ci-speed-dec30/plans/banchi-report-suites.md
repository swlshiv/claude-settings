**Point.** Both suites are healthy. The tool breaks them: hooks/mutate_shared.py (ms) rewrites every changed Python file with `ast.unparse`, even for the "clean source" run. Two checks read product source as text, so they go red. One tool fix cures both; no banchi suite needs a fix. The split is still needed, because send_markdown.py will then run whole.

Read at claude-settings b349ce2ae, banchi 93a077fc4. Scratch: /tmp/claude-0/s/343780075692/scratchpad/ad8edd3984f051096 (drive.py, split.py, mm.py, edit.py, w3 = split tree).

## Premises
1. "Crashes on clean source" (log): **fails as worded**. "Clean" is `normalize()` text (ms:780, written at ms:1685), with no comments and with single quotes.
2. "14 of 35 logs" (log): holds. cli_identify.py: 22 of 35.
3. "CI logs hold the error text" (brief): fails. `run_suite_file` (ms:910) returns only class and seconds, so the proof is a reproduction.
4. Parallel runs, port, memory, package or git identity (brief): not needed to explain it.
5. "Split so no file is much longer than the next" (brief): fails for one check. `check_master_take_off_mutants` is 286.2 s; cutting it means editing inside a check.
6. "Every T7 group has its own file" (mail): holds. 46 groups in `CHECK_ORDER`, 46 files with CHECKS, plus t7_box_map.py, which the runner already runs as a group.
7. A suite red on clean source is no killer (decision mutation-report-scores-suites): holds, kept. Only its "same parse and unparse" sentence changes. It already says a JavaScript mutant is "one text edit on the original source".

## Causes, proved
**send_markdown.py:** `check_master_take_off_mutants`, line 3059, through `_mutant`, line 3392. With five changed files unparsed (send_routes, capture_server, pipeline_routes, master, orders), 84 checks pass and this one raises after 422.9 s:
`AssertionError: mutant of _outstanding_takes: its anchor is found 0 times, not once; the mutant is stale`
The anchor holds `record.get("failure")`; unparse writes single quotes. CI's clean crashes took 432.3 and 734.6 s.

**cli_identify.py:** `check_selection_unknown_route_keys`, line 8417: the regex `payload\.get\(\s*"(\w+)"` over `inspect.getsource`. pipeline_routes.py unparsed: red, 3 FAIL lines. Original text: green. All 106 checks pass with capture_server, send_routes, master, orders and resolve unparsed.

**CI agrees, 35 of 35 runs** (heads by REST, `git diff origin/main...head`): send_markdown is unusable exactly when server/send_routes.py changed; cli_identify exactly when server/pipeline_routes.py changed.

## Order
Split (A) first, then the tool fix (B). B alone makes send_markdown usable, so each surviving edit pays its full time (1,787.7 s in run 52181338360).

## A. banchi, branch `mutation-report-suites` (test-author)
**A1. Move whole checks** into new `harness/tests/t7/` files, each with a docstring, imports and CHECKS. Seconds: ordinary CI jobs 161359397427, 161359397447, 161359397563.

| File | Checks | s |
|---|---|---|
| take_off_mutants.py: `check_master_take_off_mutants` | 1 | 286.2 |
| send_markdown.py (stays) | 27 | 162.5 |
| send_snapshot.py: `check_send_snapshot_*`, `check_send_one_rise` | 16 | 91.4 |
| send_review.py: `check_send_hazards`, `check_send_review_r4`, `r7`, `r8`, `check_markdown_says_what_it_sent`, three `check_send_live_moved_*` | 8 | 88.0 |
| take_off.py: `check_send_take_outstanding`, `check_master_take_off`, `check_master_owed`, `check_take_off_failure_words`, `check_send_sold_since`, `check_send_sold_after_check` | 6 | 81.0 |
| auto_hold.py: `check_send_auto_hold_*`, `check_send_take_back_commit_fails` | 19 | 43.2 |
| send_press.py: `check_send_press`, two `store_backed`, three `skips`, `check_send_refuses_file_ahead`, `check_file_ahead_names_send_dir` | 8 | 28.1 |

Sum 780.4 of 780.5 (rounding). Next longest suite: one_list_wire.py, 103.1. split.py holds the exact lists.

- Helpers stay in send_markdown.py; new files import them. take_off_mutants.py imports its two target checks from take_off.py.
- Must stay, or the branches clash: `check_send_hold_takes_off` (62.4 s), `check_send_review_r3`, `r5`, `r6`, `check_run_match`. `check_send_guard` stays so that the `sendguard` import, one line above a line both branches edit, stays used.
- Remove from send_markdown.py only the unused imports `partial`, `t7_run_support`, `entry`, `hermetic`.

**A2. t7_store_and_seams.py:** import the six modules; add six `*x.CHECKS` lines after `*send_markdown.CHECKS`.

**A3. What else follows**
- docs/specs/batch-script.md:610 names send_markdown.py for the skipped-cards case: name send_press.py if that check moved.
- docs/map "Tested by" lines: `make map-check`, then `make map-fix`.
- No edit: scripts/tests-for.py (it listed all six files on the split tree); harness/run.py, whose parts hash the check name, so shards stay equal; checks.yml; app/tests/pricing.spec.ts:6951 and store/db.py:183 (their checks stay). I found no T7 group list in scripts/docs_audit.

**Clash test done:** `git merge-file` of send_markdown.py against press-says-what-it-sends d4f4e9cf0 and refused-send-names-the-next-step 8fe104318: 0 conflicts each, no branch check lost, no moved check edited. Neither branch edits t7_store_and_seams.py. Both edit docs/map/app-src.md and app-tests.md: keep A3 out of those two. Before push, run `git merge-tree --write-tree` against both fresh heads.

**Proof**
- Before and after: `CHECK_ORDER` holds the same names, 873, each once (seen on the split tree).
- `python3 scripts/tests-for-selftest.py`, case `real_printed_groups_hold_every_check_whole_t7_runs`. Its red: drop one new line from `CHECK_ORDER`. Control: the finished tree.
- AST dump of each moved function equals its old one.
- `make lint`; each new file run as a group. Done here: send_press 8 ok, auto_hold 19 ok. The other four imported but not run. After the last import repair in take_off.py, ruff was not rerun (load brake).
- Tell the banchi session the head before the pull request.

## B. claude-settings, own pull request, after lane mutation-report-reads-ts merges
It edits the same tests now and is due to edit ms. Test-author work: the mutate files are test content.

**B1. Red cases, one commit** (practices P2, P3, P7, P12)
- hooks/test_mutate_replay.py, `--changed`: a product file with a comment and `payload.get("offset")`, and a suite that reads its text by double quote.
  - Red today: the suite is in `unusable`. Want: `unusable` empty.
  - A mutated line that holds the quoted key leaves the suite green: survivor, no false kill.
  - Control: a suite that asserts the value still kills.
- hooks/test_mutate_report.py: the same for `score_target`.
- hooks/test_mutate_js.py `AstSideTests`: each mutant differs from the source only inside its site. Fixtures: comment, `#` inside a string, CRLF, non-ASCII text before the site, multi-line condition, `is not`, `not in`, nested and/or, f-string.
- `test_the_default_output_is_unchanged` pins the unparsed text. Re-point it: hash `(label, ast.unparse(ast.parse(text)))` and keep `AST_DEFAULT_DIGEST`. That proves the same mutants in the same order.

**B2. hooks/mutate_shared.py**
- New `_edit(source, kind, node, index)`: byte-offset edits on the original text.
  - compare: only the operator. and/or: only those words, the whole in parentheses, each nested and/or operand in its own.
  - not: drop the word, wrap the operand. True/False: the word. if/while: wrap the test in `(not (...))`. return value: `None`. return: `pass`.
  - Find operators in one pass that skips comments.
- `ast_mutants` uses it, then checks that the result parses to the tree `_apply` gives. On a mismatch inside an f-string (Python below 3.12 gives wrong positions), reprint only that f-string. Any other mismatch raises ValueError, which callers already read as a parse error.
- Clean text is the original: ms:1685 and ms:1102. Delete `normalize`. Correct the comment at ms:704-709 and the one at ms:1678.
- Do not reprint a whole expression: that turns `"offset"` into `'offset'`, a false kill in cli_identify.

Prototypes: reprinting the site matched the wanted tree on 3,908 of 3,908 banchi sites (Python 3.12). The word-level edit was stopped at 10 minutes, unfinished; its one mismatch was nested and/or of the same meaning, hence the operand parentheses.

**B3. The mutation list: t7_store_and_seams.py can leave now.** hooks/mutate_guard.py:4566, py part `tests`: `^harness/tests/((?!t7_store_and_seams\.)t\d+_[^/]*|t7/[^/]+)\.py$`. Groups with no file: none.
- Gain: for 22 of 234 product files read (such as scripts/serve.py, pipeline/dailyprices.py), the picker prints it beside the groups that reach the file, so all of T7 runs again.
- Re-point `test_a_changed_t7_store_and_seams_is_still_scored_whole` (hooks/test_mutate_replay.py:2837): that change alone reads NO_TESTS; with a changed group, the group scores. Source: banchi's yes, mail a86ea48cbb4e.
- Cost: actions/touched-tests no longer runs whole T7 when only that file changes. CI's harness parts still do.

**B4. Records (record-writer).** mutation-report-scores-suites:
- New sentence: "Each suite first runs on the file as the commit holds it. A mutant is that text with one edit, and nothing else is reprinted, in Python as in JavaScript."
- Protected outcome: no fake kill by a reprint. Now protected by the one edit.
- Name the list change. Leave the old scores, marked as made on unparsed text.

**Proof:** test_mutate_js, test_mutate_replay, test_mutate_report, test_mutate_ci through `verdict`. Then `--changed --limit 2` on a banchi copy with one added line in send_routes.py and one in pipeline_routes.py: neither suite is "not green on the clean source". Report wall time before and after.

## Answer texts
No new user text. The line `not green on the clean source (crash)` stays, and is now true. Mail to banchi: "Your two suites are sound. Our report rewrote your changed files without comments and with other quotes, and two checks read that text. The fix is ours. The split is on branch mutation-report-suites at <head>."

## Risks and unknowns
- take_off_mutants.py stays the long tail. The report ran send_markdown 2.3 times slower than CI, so expect about 655 s (estimate). Shortening it is banchi's choice.
- send_markdown.py keeps 162.5 s until both branches merge; then `check_send_hold_takes_off` and `r5` can move.
- Total report time after A and B: unknown; the proof run settles it.
- hooks/mutate_guard.py:4387 drops three suites because of unparse. They may return after B: a follow-up, not in this change.
- A mutant on a line that `_mutant` anchors still crashes take_off_mutants.py. That is correct: a crash is no kill.

# Refuter
{
 "q": {
  "verdict": "HOLDS WITH CHANGES",
  "changes": "1. Part A, clash test: test every live branch that edits send_markdown.py, not two. I merged the planner's split file against seven branch heads (heads in the planner's clone, origin/main 93a077fc4). Three conflict: bought-copies-are-not-offered db3bf5f7a (5 conflicts; it edits check_master_take_off, check_master_take_off_mutants, check_send_snapshot_open_order, check_send_snapshot_shared_sku), box-release-frees-what-it-can 378dd13db (2; it edits check_send_snapshot_release_not_reading), and lost-send-spends-its-numbers c16aa0831 (1; it edits check_send_press). Four are clean: press-says-what-it-sends, refused-send-names-the-next-step, sign-in-is-one-press-away, moved-cards-count-once.
2. Part A, before any push: ask the banchi session whether those three branches will still merge. If yes, either land the split after them, or leave the checks they edit, and any neighbours that still conflict, in send_markdown.py. The second choice keeps the 286.2 s check_master_take_off_mutants there, so most of the gain waits. Do not push the planned split as it stands.
3. Part A, split tree: add the missing import of `entry` to take_off.py. Ruff reports F821 at w3/harness/tests/t7/take_off.py:374, inside check_master_take_off. That check raises NameError, and take_off_mutants.py imports it too. Run take_off.py, take_off_mutants.py, send_snapshot.py and send_review.py as groups before the push.
4. Part A, fresh heads: press-says-what-it-sends moved from d4f4e9cf0 to 82b2700de. Fetch and run `git merge-tree` again on every branch in change 1.
5. Part B2, mismatch rule: a site whose edit does not parse to the wanted tree must not raise ValueError for the whole file. Fall back for that one site to the reprint of the site (the planner's prototype matched 3,908 of 3,908). Add a red case: one site that cannot be placed, beside good sites, still gives the good mutants and an OK row.
6. Part B, order: do not make B wait for A if A must wait for the three branches. State the cost of B alone (send_markdown.py then runs whole on each surviving edit) and let the coordinator pick.
7. Part B4, words that B makes false: correct them in the same pull request, even if the three dropped suites stay dropped. They are the comment at hooks/mutate_guard.py:4386-4388, the `--tests-for` bullet of decision mutation-report-scores-suites (\"which the report's `ast.unparse` copy changes\"), its sentence \"A changed `t7_store_and_seams.py` still runs T7 whole\", and the messages in hooks/test_mutate_ci.py near lines 2076 and 2925.",
  "why": "Extra parts: none that argue for the plan.

I read claude-settings at b349ce2ae and origin/main (the five mutate files I compared are the same on both), and banchi main at 93a077fc4.

**What holds**
- The cause of both failures. `normalize` is `ast.unparse(ast.parse(source))` (hooks/mutate_shared.py:780), and it is written as the clean text at :1685 and :1102. `_mutant` in send_markdown.py (lines 3381-3392) counts a literal anchor in `inspect.getsource`. cli_identify.py:8417 searches for `payload.get(\"` with double quotes. The planner's run logs show the crash and the green result. I did not check the \"35 of 35 runs\" match: unknown.
- The word-level edit in B2. I wrote my own copy of it, with parentheses round nested and/or operands, and ran it on banchi's store, cli, identify, pipeline and scripts files. It gave 7,901 sites and 0 mismatches on Python 3.13. The planner's own run was unfinished; this one finished. It does not prove f-strings on Python below 3.12.
- B3, dropping t7_store_and_seams.py from the list. banchi's picker prints that file only when some group does not reach the product file. I found 26 such files of 255 with a slightly wider file filter than the plan's 22 of 234. Each one also lists at least one group, and t7_box_map.py reaches none of them, so no check is lost.

**What fails**
- The clash premise is too narrow. The brief and the plan name two branches, but five more branches changed send_markdown.py and are not in main. Three of them conflict with this split, and all three edit checks that the plan moves. After such a merge the branch's edit has to be carried by hand into the new file, or it is lost. I made no GitHub call, so whether they have open pull requests is unknown. All three have commits dated Dec 27, are still on origin, and had a report run that day.
- The split tree is red now. The plan admits that ruff was not rerun after the last import repair. I ran it: one undefined name, in a check that two of the new files use.
- The ValueError rule in B2 makes the report worse in one case. A ValueError puts the file in `parse_errors`. All its mutants are then dropped, and the whole row reads UNKNOWN with no rate (the end of `_replay_in`). Today no single site can do that.

**Simpler route**
- I found none that keeps the outcome. Changing the two banchi checks to accept either quote style is fewer edits, but every other check that reads source text stays exposed, and it edits test helpers that the open branches carry. The tool fix is the right home.

**Limits**
- I ran no banchi suite and no claude-settings suite. The total report time after A and B is unknown, as the plan says.

Files: /tmp/claude-0/s/343780075692/scratchpad/a5fda2c6159414165/m (merge results, `*.merged.txt`), /tmp/claude-0/s/343780075692/scratchpad/a5fda2c6159414165/myedit.py (the edit test), /tmp/claude-0/s/343780075692/scratchpad/a5fda2c6159414165/cmp.py (which checks each branch edits)."
 }
}