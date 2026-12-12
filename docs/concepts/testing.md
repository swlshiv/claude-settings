# Concept: testing

Testing covers test practices, red runs, and mutants. A record or ruling belongs here when it governs how a test is written, how it is isolated, how it is proven red, how mutants score it, how it is timed, or how its cases are kept from being lost in a merge. Where suites run, how browsers install, and how CI steps stop belong on other pages. Each ruling or record that governs these things is a member below: a ruling by its id in the ruled store, a record by its slug. The list under "Rulings" is generated from those members and is never edited by hand: change the member list, then run `python3 lint/hook_catalog.py --concepts`.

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
- record: list-form-subprocess-ignores-a-path-shim-on-windows
- ruling: timed-tests-hang-guard-ok
- ruling: time-limit-is-a-hang-guard
- ruling: own-red-run-keep-refuse-a
- ruling: builder-test-comments
- ruling: r31
- ruling: mutation-harness-lane-run
- record: verified-trailer

## Rulings

<!-- concept-rulings:begin -->
Built from store commit aa62ce2f10f944b09a891dbf10ae270a8e48c346

Built from records commit ea72d8918d929bd9cdce2b7030f3010376650fc7

- 2026-11-15T11:33:40-06:00, store text: `Owner, page item 875 (pick-red-run-warn-vs-refuse), option a, "Keep refuse, as built (recommended by the coordinator)", saved on the page at 11:33 CST Nov 15 (2…` — store own-red-run-keep-refuse-a, step red-run-warn-before-commit
- 2026-11-12T21:59:00-06:00, store text: `Owner 21:59 CST Nov 12: A builder may change a test file when the diff changes comments only, proven by the language's own parser or tokenizer.` — store builder-test-comments, step builder-test-comment-edit
- 2026-11-11T11:02:00-06:00, store text: `**R31.` — store r31, step merge-conflict-mixed-roles
- 2026-11-09T13:09:33-06:00, store text: `Owner page answer to item 463 (mutate-harness-lane-run), 2026-11-09 13:09 CST, pick a: ruling lanes-run-no-full-ci-job gains one exception: a harness change's o…` — store mutation-harness-lane-run, step mutate-harness-change-timed-run
- 2026-11-07T13:32:00-06:00, store text: `Coordinator pick, 13:32 CST (date inferred as Nov 7, the day of the owner 13:00 ruling; PR 1958 was created 06:28 CST Nov 8):…` — store time-limit-is-a-hang-guard, step timing-tests
- 2026-11-07T13:00:00-06:00, store text: `Owner chat answer, 2026-11-07 13:00 CST, to page item 345 (time-pinned-hang-guards), with none of the options:…` — store timed-tests-hang-guard-ok, step timing-tests
- record, 2026-11-07: Tests earn their keep by catching a real defect first, ruling text: `A test must catch a real defect before the person meets it; a test that misses it, or fails with no defect, costs time and trust and catches nothing.` — test-practices, no step
- record, no date: Tests prove outcomes, run where their subject lives, and never fail on runner speed, ruling text: `A test must not fail on runner speed.` — test-strategy-reset, no step
- record, 2026-11-01: Builders cannot edit tests, ruling text: `A builder that cannot pass a test must not delete, skip or rewrite it.` — builders-cannot-edit-tests, no step
- record, 2026-11-08: A commit that adds test lines carries the red run of those lines, ruling text: `` `lint/check_red_run.py` is the one home. `` — red-run-trailer-on-test-commits, no step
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
- record, no date: A list-form subprocess call ignores a PATH shim on Windows, ruling text: `A blind-command fixture cannot shadow a real executable for a list-form subprocess call on Windows.` — list-form-subprocess-ignores-a-path-shim-on-windows, no step
- record, no date: A commit says how it was verified, in a Verified line, ruling text: `Each non-merge, non-revert commit on a lane carries a Verified line in its message.` — verified-trailer, no step
<!-- concept-rulings:end -->
