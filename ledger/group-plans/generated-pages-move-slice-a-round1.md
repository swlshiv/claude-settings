# Pages move slice A (PR 4339): round 1 review report

## Brief, word for word

Round 1 of 3
Review draft PR 4339 in swlshiv/claude-settings (branch pages-check-missing-passes, head 513b1c4017; confirm the full head sha by REST). Guard or check: yes (the Hook catalog check's verdict changes for a missing generated page). Fetch the branch and read by `git diff origin/main...FETCH_HEAD`; switch no branch; edit nothing; write scratch only under your own subfolder of the scratchpad.
Context files, read whole (the third wins where they differ; they are the Sim Manager's working files, not rulings, except the quoted owner words): C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\generated-pages-move-build-plan.md (slice A), generated-pages-move-refuter.md, generated-pages-move-picks.md (pick 1). Governing decisions: records-index-at-merge, hook-catalog-page.
Owner ruling: about 23:16 CST Dec 4, 2026, by Mac mail, quoting option c ("c: move all three now (about 110 files). Gain: no page ever clashes. Lose: the largest build, and it reaches child repos."): "approved, ask the windows session which i think i also spoke to about this also (ideally it lands it not us)". This PR is the first slice toward it.
What the PR claims: `lint/hook_catalog.py --check` passes when docs/records.md or docs/catalog.md is missing from the tree, on every kind of run, `--records-only` included; a page that exists only as an ignored or untracked local file counts as missing for the page check only (`has_file(rel, tracked=True)`, `tracked_files()` caching `git ls-files`); a page that is present and stale is refused as before, and the existing pull-request waiver for a stale records page stays; a new `--out DIR` writes the records page and the catalog under DIR and touches no tracked file; concept pages are untouched; merge/ and hooks/ are untouched.
Hunt bypasses and false alarms; do not replay passing runs (the red runs are in the test commits' trailers; both suites passed on the head: 232 of 232 and 21 of 21). Judge:
1. Holes, counting only what Claude could do by mistake: before the pages are deleted from the default branch (a later slice), can a lane now delete or untrack docs/records.md or docs/catalog.md and pass the Hook catalog check, where it was refused before? Is anything else still stopping that (the records-page guard, the ready pass's rebuild, lane lint, the stable-readers check)? Weigh the harm. Can a stale page be made to pass by making it untracked or ignored while it still sits on disk?
2. False alarms: any run that passed before and is now refused (a fresh clone, a tree outside git, a worktree, a sparse or partial checkout, `git ls-files` failing or slow: what does `tracked_files()` do on error, and is an error "unknown", never "missing"?).
3. `--out`: can it write inside the tree (DIR given as a relative path inside the repo, a symlink into it, `.`)? Is that refused or documented? Does it combine wrongly with other flags?
4. Cost: how many git starts does `tracked_files()` add per run, and is it once per run as claimed?
5. Tests: can each new or re-pointed case go red for its named cause; is any assert unable to fail? Commit 63a378b has no `Case:` trailer and removed the "missing page" tails of cases b8 and b13: is anything they pinned now unpinned? Is the empty commit that records g1's mutant an accepted form?
6. Records: which records, skills, agent files or docs on the default branch now state something this PR makes false (for example that a missing page fails the check)? The PR edits no record: list each sentence that must change, with file and line, and say whether it blocks.
7. Scope: anything beyond pick 1.
You may run single cases through `verdict` where a point needs it. Do not run whole hooks/test_guard.py, hooks/test_feedback_inbox.py, hooks/test_handoff_wave2.py, the scope detector suite, merge/test_merge.py, merge/test_lane_lint.py, or the full cheap-lints run in any form: the owner's rule for every agent; it wins over a general contract line and over your own definition's line.
Report in 25 lines or fewer: PASS or FAIL first; the full head sha; each numbered point in one or two lines with file and line; then findings F1.. each marked blocking or nit, each as a debt or a note with a slug of 32 characters or fewer.

## Plan, word for word

FAIL, round 1 of 3, claude-haiku-5-5
Head: 513b1c401794282a683aa8487fcd7c84e3b1b2e7 (REST: draft, base main). Read from FETCH_HEAD; nothing switched or written in a repo.

1. Holes: a records-page delete is still refused by the guard (`hooks/guard_merge.py:1142-1182`), and `rebuild_records` restores the page. The catalog has no guard. Silent undo flags a catalog delete only when a main commit in its window touched the page (`lint/check_silent_undo.py:745-746`), and a `Drops-lines:` trailer excuses it. A stale page made to pass by untracking or ignoring: yes (`lint/test_hook_catalog.py:1443-1460`, case 3). See F1.
2. False alarms: none. A git error or timeout returns None, which reads as present, so the stale check still runs (`hook_catalog.py:111-134`; `ruled_store._git` returns None on failure). Outside git: stale records refused, missing records passes (probe). The only new refusals are the `--out` combinations (`:1367-1368`).
3. `--out`: writes into the tree for `.`, `""`, a DIR inside the repo, or a symlink into it. A probe overwrote `docs/records.md`. Not refused; the help at `:1365` says it changes no file under the root. See F2.
4. Cost: at most two git starts (`rev-parse --show-prefix`, `ls-files -z`), once per run through `_reads.tracked`. None when no page is on disk. No test pins the two: the start-count tests (`test_hook_catalog.py:3366-3372`) only bound the total.
5. Tests: b17 goes red on its named case under a mutant (exit 1, want 0). g1's mutant red in 513b1c4017 matches its named assert. Correction: 63a378b669 changes two comments only. The b8 and b13 tails went in 1710304625, which has a Case trailer. Nothing is unpinned: b7's ANY_RUN (`:1323-1335`) pins the reverse. 513b1c4017 adds no test lines, so check_red_run does not judge it, and no rule names an empty commit as a form.
6. Records: no record says a missing page fails. `docs/decisions/hook-catalog-page.md:12` now omits the two new starts (F4, does not block). `merge/test_lane_lint.py:5210` cites the renamed b10 (F3). `records-index-at-merge.md:101-102` stays true.
7. Scope: pick 1, plus plan A's `--out`. No guard, workflow or record change.

F1 [blocking] other: `lint/hook_catalog.py:1390-1394`, `:127-134`; `merge/merge.py:2838-2844`, `:2869-2907`. A head that deletes `docs/catalog.md`, or gitignores and untracks it, passes the Hook catalog check. The same head was refused as missing before. No guard covers the catalog (`guard_merge.py:982`). The ready pass does not recreate it: `tracked_pages` reads HEAD and `rebuild_pages` writes the catalog only when HEAD tracks it. Main then has no catalog and no red. Debt: catalog-deletion-unrestored.

F2 [nit] other: `lint/hook_catalog.py:1365`, `:1401`. `--out .` or `--out ""` rewrites tracked pages in the tree. Generator output only, so no data loss. Untested. Note: out-dir-in-tree.

F3 [nit] other: `merge/test_lane_lint.py:5210` names `test_b10_the_catalog_page_stays_strict_on_a_pull_request`, renamed at `lint/test_hook_catalog.py:1366`. Note: b10-cite-stale-name.

F4 [nit] other: `docs/decisions/hook-catalog-page.md:12` cost line. Does not block. Note: hook-cost-line-two-starts.

Checks run: REST head read; diff from FETCH_HEAD; red-run mutant of b17 (red); red-run probes of `--out .` and of records-only outside git; reads of `merge.py`, `check_silent_undo.py`, `guard_merge.py`, `checks.yml:390`. No suite replayed.

Input Needed: owner or builder picks a fix for F1. I recommend restoring the catalog in `rebuild_pages` when main tracks it. That keeps the ruled pass and stops the silent loss.
