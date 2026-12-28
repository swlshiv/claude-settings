# Concept: testing

Built from commit 567c11b02e23a623e0e69213f329dbcc1a0431b4

Testing covers test practices, red runs, and mutants. A record or ruling belongs here when it governs how a test is written, how it is isolated, how it is proven red, how mutants score it, how it is timed, or how its cases are kept from being lost in a merge. Where suites run, how browsers install, and how CI steps stop belong on other pages. Each ruling or record that governs these things is a member below: a ruling by its id in the ruled store, a record by its slug. The rulings list is on the branch `pages`, not on main; see the GLOSSARY row "generated index".

## Members

- record: test-practices
- record: test-strategy-reset
- record: builders-cannot-edit-tests
- record: red-run-trailer-on-test-commits
- record: red-run-copies-in-temp
- record: mutation-report-scores-suites
- record: mutation-ci-report-and-replay
- record: mutant-anchor-census
- record: mutants-one-file-per-rule
- record: zero-cases-fail
- record: standins-accept-callers-keywords
- record: tests-set-config
- record: test-temp-standard
- record: per-case-times
- record: reuse-needs-checkout-proof
- record: merge-union-reads-lost
- record: windows-list-argv-skips-shim
- ruling: timed-tests-hang-guard-ok
- ruling: time-limit-is-a-hang-guard
- ruling: own-red-run-keep-refuse-a
- ruling: builder-test-comments
- ruling: r31
- ruling: mutation-harness-lane-run
- record: verified-trailer
- record: test-spot-check
- record: fixture-copies-by-import

## Rulings

<!-- concept-rulings:begin -->
Built from store commit 7abfbdec1b54a7e488befe9dc47286ed29007a6b

Built from records commit 567c11b02e23a623e0e69213f329dbcc1a0431b4

- owner, 2026-11-15T11:33:40-06:00: `"a"` — store own-red-run-keep-refuse-a, step red-run-warn-before-commit
- owner, 2026-11-12T21:59:00-06:00: `"q4 A"` — store builder-test-comments, step builder-test-comment-edit
- owner, 2026-11-11T11:02:00-06:00: `"as long as it's well defined and doesn't create loop holes builder plus check definitely seems ideal no?; yea that check should just protect it as the hand off happens usper often and it's for sure a point of contetnion"` — store r31, step merge-conflict-mixed-roles
- owner, 2026-11-09T13:09:33-06:00: `"a"` — store mutation-harness-lane-run, step mutate-harness-change-timed-run
- owner, 2026-11-07T13:32:00-06:00: `"A per-test or per-suite time limit is a hang guard too (coordinator pick, 13:32 CST)."` — store time-limit-is-a-hang-guard, step timing-tests
- owner, 2026-11-07T13:00:00-06:00: `"P5 never meant to ban timed waits. A timed test is allowed, and catching a hung test is a good reason for one. A test whose verdict depends on speed uses a synthetic clock, so machine load cannot change it."` — store timed-tests-hang-guard-ok, step timing-tests
- record, 2026-11-07: Tests earn their keep by catching a real defect first, ruling text: `A test must catch a real defect before the person meets it; a test that misses it, or fails with no defect, costs time and trust and catches nothing.` — test-practices, no step
- record, no date: Tests prove outcomes, run where their subject lives, and never fail on runner speed, ruling text: `A test must not fail on runner speed.` — test-strategy-reset, no step
- record, 2026-11-01: Builders cannot edit tests, ruling text: `A builder that cannot pass a test must not delete, skip or rewrite it.` — builders-cannot-edit-tests, no step
- record, no date: "The line." — red-run-trailer-on-test-commits, no step
- record, no date: "The proof." — red-run-trailer-on-test-commits, no step
- record, no date: "The parent run." — red-run-trailer-on-test-commits, no step
- record, no date: "The control." — red-run-trailer-on-test-commits, no step
- record, no date: "A line with no case name runs the whole file." — red-run-trailer-on-test-commits, no step
- record, no date: "What Linux can run." — red-run-trailer-on-test-commits, no step
- record, no date: "The two-commit form." — red-run-trailer-on-test-commits, no step
- record, no date: "A repo without the script" — red-run-trailer-on-test-commits, no step
- record, no date: "The queue." — red-run-trailer-on-test-commits, no step
- record, no date: "What stays local." — red-run-trailer-on-test-commits, no step
- record, no date: "When CI says not red." — red-run-trailer-on-test-commits, no step
- record, 2026-11-20: A red run or mutant copies an old commit to the test temp root, and the copy goes when its run ends, ruling text: `Owner, 2026-11-20 13:26 CST: a red-run or mutant copy of an old commit is made where the guards allow and the sweep knows, and is removed when its run ends.` — red-run-copies-in-temp, no step
- record, no date: The mutation report scores suites, on demand, ruling text: `` `hooks/mutate_guard.py --report` scores the suites of other verdict-deciding files with mechanical mutants, on demand. `` — mutation-report-scores-suites, no step
- record, 2026-11-10: "Report." — mutation-ci-report-and-replay, no step
- record, no date: "Known-defect replay." — mutation-ci-report-and-replay, no step
- record, no date: Each mutant anchor sits exactly once, and CI reads the tables, ruling text: `A mutant names an anchor: the exact text it replaces.` — mutant-anchor-census, no step
- record, 2026-11-25: New mutant rows go in one file per rule, ruling text: `` A new mutant row goes in `hooks/mutants/<rule-slug>.py`, one file per rule. `` — mutants-one-file-per-rule, no step
- record, no date: A run of zero cases is a failure, ruling text: `A suite run directly must exit 1 when it runs no case.` — zero-cases-fail, no step
- record, 2026-11-24: A test stand-in must accept the calls the product makes, ruling text: `Owner, 19:33 CST Nov 24 2026, typed in the consultant's chat: land now the guards for this mistake.` — standins-accept-callers-keywords, no step
- record, 2026-11-24: A test file must not remove `CLAUDE_CONFIG_DIR` at import and leave it unset, ruling text: `` A test file must not pop, delete or `os.environ.clear()` `CLAUDE_CONFIG_DIR` at import and leave it unset. `` — tests-set-config, no step
- record, 2026-10-22: Test temp files live in one run folder per test run, ruling text: `Each test run writes temp files only in its own run folder, under one temp root per repo, and removes that folder at teardown.` — test-temp-standard, no step
- record, 2026-11-24: Each test case's time is kept, and a far-slow case is flagged, ruling text: `Question: how does the repo know what each test case costs?` — per-case-times, no step
- record, no date: A test server is reused only with proof of its checkout, ruling text: `Lanes run in separate worktrees of one clone.` — reuse-needs-checkout-proof, no step
- record, 2026-11-17: A merge that unions entries, or renames or flips a registered case, loses none, ruling text: `Mistake: the builder merge check refused a correct merge.` — merge-union-reads-lost, no step
- record, no date: A list-form subprocess call ignores a PATH shim on Windows, ruling text: `A blind-command fixture cannot shadow a real executable for a list-form subprocess call on Windows.` — windows-list-argv-skips-shim, no step
- record, 2026-12-27: A commit says how it was verified, in a Verified line, ruling text: `Each non-merge, non-revert commit on a lane carries a Verified line in its message.` — verified-trailer, no step
- record, no date: Once a week, an agent reads every new test for repeats, ruling text: `Owner, 14:18 and 14:53 CST Dec 12, 2026.` — test-spot-check, no step
- record, 2026-12-16: A fixture copies a tool by its imports, never by a typed list, ruling text: `A test that copies a tool into a scratch tree copies the tool and every repo module it imports, found by the import walk.` — fixture-copies-by-import, no step
<!-- concept-rulings:end -->
