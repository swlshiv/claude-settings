# Concept: ci

CI covers the CI jobs themselves: which jobs exist and where they run, what scope they run in (draft skip, push skip, touched tests, once per batch), their time caps and hang stops, CI speed and runner cost, and the shared CI actions and templates. Merge gates, session CI waits and pin policy are on other pages. Each ruling or record that governs that work is a member below: a ruling by its id in the ruled store, a record by its slug. The list under "Rulings" is generated from those members and is never edited by hand: change the member list, then run `python3 lint/hook_catalog.py --concepts`.

## Members

- record: ci-job-caps
- record: ci-speed-no-time-targets
- record: ci-step2-bar
- record: ci-cut-in-steps
- record: ci-unknown-is-red
- record: ci-pins-newest-interpreter
- record: hang-stop
- record: lanes-run-no-full-ci-job
- record: push-skip-on-proven-tree
- record: mac-runner-try
- record: one-browser-setup-no-apt
- record: opt-in-ci-templates-composite
- record: private-repos-no-ci
- record: test-strategy-reset
- record: draft-until-reviewed
- record: windows-prs-run-marked-tests
- record: mutation-ci-report-and-replay
- record: same-check-kinds
- record: swift-tests-at-milestones
- ruling: r3
- ruling: r4
- ruling: r17
- ruling: r26
- ruling: r58
- ruling: ow-31-q-max-past-rates-a
- ruling: r61
- ruling: r62
- ruling: r63
- ruling: r64
- ruling: tiny-job-floor-is-median
- ruling: hung-job-twice
- ruling: drop-nightly-schedule
- ruling: push-skip-proven-tree
- ruling: qmax-skips-push-suite
- ruling: degen-skips-push-suite
- ruling: own-769-a-narrowed-pr-push
- ruling: own-830-c-ci-scope-green-before-head
- ruling: own-880-free-slots
- ruling: own-main-push-skip-none
- ruling: own-852-1
- ruling: own-2932-scope-pick
- ruling: own-724-a-qmax-test-beside-checks
- ruling: own-838-a-accept-pr-head-script
- ruling: mac-runner-token-scope
- ruling: one-playwright-install-script
- ruling: lane-lint-checks-job-only
- ruling: mutation-harness-lane-run
- ruling: billing-drop-private-jobs
- ruling: coordinator-mailaudit-cites-gates-a
- ruling: coordinator-mailaudit-suite-fan-in-a
- ruling: mailaudit-322-not-worth-it
- ruling: own-732-b-keep-322
- record: ci-checkout-cut
- record: ci-container-earns-its-pull
- record: dispatch-not-on-pr-head
- record: run-cancel

## Rulings

<!-- concept-rulings:begin -->
Built from store commit aa62ce2f10f944b09a891dbf10ae270a8e48c346

Built from records commit 84fbe74ddb6d13e6fba229d9ec16e436489fc44b

- 2026-11-16T11:20:00-06:00, store text: `Owner ruling, 11:20 CST Nov 16, relayed by the consultant (not read by triage): drop any and all private runner jobs that could cost money and merge without it.` — store billing-drop-private-jobs, step github-billing-blocks-ci
- 2026-11-16T00:37:00-06:00, store text: `` Coordinator pick a, 00:37 CST Nov 16, for lane mailaudit-add-cites-check (push-skip-main-run): the shared push-skip.py matches the job name `suite` exactly, but… `` — store coordinator-mailaudit-suite-fan-in-a, step push-skip-main-run
- 2026-11-16T00:07:00-06:00, store text: `Lane mailaudit-add-cites-check (session_013NEJL2gg1Dfj5LaFt2TAVh) asked a = step-level gates, or b = exempt push-skip gates, from its assertions 2 and 5.` — store coordinator-mailaudit-cites-gates-a
- 2026-11-15T11:57:48-06:00, store text: `Owner, page item 724 (pick-qmax-test-beside-checks), option a "Start both together on the batch run", saved 11:57:48 CST Nov 15, with his note verbatim:…` — store own-724-a-qmax-test-beside-checks, step tci-11-qmax-shards
- 2026-11-15T11:52:54-06:00, store text: `Owner, page item 880 (main-push-what-they-test), "none of these", saved on the page at 11:52 CST Nov 15 (2026-11-15T17:52:54Z).` — store own-880-free-slots, step push-skip-measure
- 2026-11-15T11:36:01-06:00, store text: `Owner, page item 878 (main-push-skip-how, posted 11:34 CST by triage from lane push-skip-measure), answered at 11:36 CST Nov 15 (2026-11-15T17:36:01Z): choice…` — store own-main-push-skip-none, step push-skip-measure
- 2026-11-15T00:53:00-06:00, store text: `Coordinator's pick, not the owner's, undoable, relayed 00:53 CST Nov 15.` — store own-2932-scope-pick, step pick-ack-past-ruling
- 2026-11-15T00:16:00-06:00, store text: `Consultant's pick under the owner's 20:18 CST Nov 14 words (own-consultant-speaks-for-owner), not owner-typed.` — store own-852-1, step ci-debt-step-duplicates-guard-suite
- 2026-11-14T15:02:55-06:00, store text: `Owner, page item 830 (pick-records-page-merge-stale), option c, saved on the page at 15:02 CST Nov 14 with no note: let CI scope skip every job on a push that c…` — store own-830-c-ci-scope-green-before-head, step ci-scope-skip-every-job-830c
- 2026-11-14T15:01:47-06:00, store text: `Owner, page item 838 (pick-mac-runner-script-trust), option a, saved on the page at 15:01 CST Nov 14 with no note: accept.` — store own-838-a-accept-pr-head-script, step ci-batch-mac-runner
- 2026-11-13T16:00:35-06:00, store text: `Owner 16:03 CST Nov 13, to the consultant, page item 769 pick a, reading 1 of his own two-way text ("a1 (recommended)"):…` — store own-769-a-narrowed-pr-push, step push-skip-proven-tree
- 2026-11-13T13:20:00-06:00, store text: `Owner 13:20 CST Nov 13, page item 732 b (against the coordinator pick a): keep mailaudit #322 (test shards and a doc-path push trim) open; a lane reworks the sh…` — store own-732-b-keep-322, step backlog-drain
- 2026-11-13T12:18:00-06:00, store text: `Owner 2026-11-13 12:18 CST, page item 729 (pick-joyous-tree-equal-skip), pick a, typed in the coordinator's session: the shared CI form skips the push re-run in…` — store push-skip-proven-tree, step push-skip-proven-tree
- 2026-11-13T12:11:00-06:00, store text: `Owner 2026-11-13 12:11 CST, page item 722 (pick-qmax-skip-push-suite), pick a: q_max skips the full suite on a push to main when the batch PR run already proved…` — store qmax-skips-push-suite, step child-ci-once-per-batch
- 2026-11-13T12:11:00-06:00, store text: `Owner 2026-11-13 12:11 CST, page item 723 (pick-degen-skip-push-suite), pick a: degen skips the push suite on a tree its batch PR run proved, like home, after d…` — store degen-skips-push-suite, step child-ci-once-per-batch
- 2026-11-13T12:10:00-06:00, store text: `Coordinator pick 2026-11-13 12:10 CST (stood, page item 732, for owner veto): mailaudit PR #322 (test shards and a doc-path push trim) is closed as not worth it…` — store mailaudit-322-not-worth-it, step child-ci-once-per-batch
- 2026-11-12T22:19:00-06:00, store text: `Owner 22:19 CST Nov 12, in chat with the retrospective, picked a on page item 683 ("Should the nightly CI run be dropped?"): drop the nightly schedule in claude…` — store drop-nightly-schedule, step drop-nightly-schedule — newer ruling: own-880-free-slots
- 2026-11-12T21:09:00-06:00, store text: `Owner 21:09 CST Nov 12, answering the retrospective's 21:09 question (a: narrow the token to claude-settings; b: keep it as is):…` — store mac-runner-token-scope, step ci-batch-mac-runner
- 2026-11-12T16:01:00-06:00, store text: `**R64.` — store r64, step ci-hygiene-once-per-batch
- 2026-11-12T15:55:00-06:00, store text: `**R62.` — store r62, step ci-linux-windows-once
- 2026-11-12T15:55:00-06:00, store text: `**R63.` — store r63, step ci-linux-windows-once
- 2026-11-12T15:29:00-06:00, store text: `**R61. macOS CI runs once per batch, and only where the OS differs.** Measured: an Explore Sonnet audit read 19 push runs at bcbeaa26a.` — store r61, step ci-mac-once-per-batch
- 2026-11-12T15:26:23-06:00, store text: `Owner page save, 15:26 CST Nov 12, item 587 (pick-tiny-job-floor), pick a: the floor on a tiny job's time limit is the median of all computed limits, not a fixe…` — store tiny-job-floor-is-median, step time-limits-end-hangs-only
- 2026-11-12T14:19:00-06:00, store text: `**R58.` — store r58, step ci-batch-mac-runner
- 2026-11-12T14:19:00-06:00, store text: `R58, 14:19 CST (plan 0a36899): batch macOS jobs on his MacBook (label claude-settings-mac, GitHub fallback, no fork PR); drafts skip macOS while a batch runs.` — store ow-31-q-max-past-rates-a
- 2026-11-12T11:51:00-06:00, store text: `Owner 11:51 CST Nov 12, page item 557 a (hung-job-twice): a second hang turns all-jobs-passed red, labelled "hung".` — store hung-job-twice, step time-limits-end-hangs-only
- 2026-11-11T09:20:00-06:00, store text: `**R26.` — store r26, steps lane-lint-windows-guard-slice, two-drop-leaves-queue, busy-file-stacked-batches, test-guard-split-per-rule
- 2026-11-10T16:25:00-06:00, store text: `**R17.` — store r17, step no-ci-starter
- 2026-11-10T14:54:00-06:00, store text: `**R4.** Owner 14:54 CST Nov 10: "is there no truly fast way that retains accuracy?"; 14:56 CST: "yes D is approved".` — store r4, step lane-lint-once-fail-fast
- 2026-11-10T14:09:00-06:00, store text: `**R3.** Owner 14:09 CST Nov 10:…` — store r3, step time-limits-end-hangs-only
- 2026-11-09T13:09:33-06:00, store text: `Owner page answer to item 463 (mutate-harness-lane-run), 2026-11-09 13:09 CST, pick a: ruling lanes-run-no-full-ci-job gains one exception: a harness change's o…` — store mutation-harness-lane-run, step mutate-harness-change-timed-run
- 2026-11-08T06:18:00-06:00, store text: `Coordinator, 06:18 CST Nov 8, option a: one install script shared by the playwright-setup action and ci-job.` — store one-playwright-install-script, step lane-lint-guard-suite-install
- 2026-11-08T02:57:00-06:00, store text: `` Coordinator ruling, 02:57 CST Nov 8: "lane lint covers the `checks` job only." A picked suite whose CI step is in another job prints one `not run` line naming t… `` — store lane-lint-checks-job-only, step lane-lint-hook-suites
- record, 2026-11-01: Each CI job's cap leaves its slowest run under 80%, ruling text: `Owner, 2026-11-01 18:44 CST: each owner repo raises its job caps generously, as a stopgap, until its time-pinned tests are gone.` — ci-job-caps, no step
- record, 2026-11-13: CI speed is express: the suites bend, not the wait, ruling text: `Owner, 2026-11-13 11:34 CST and 11:36 CST, relayed by runner 10, the session that audited the merge path ("the suites bend, not the wait"; finding 2 of its blin…` — ci-speed-no-time-targets, no step
- record, 2026-10-28: Step 2 is judged by the real bugs it lets through, ruling text: `Owner, 2026-10-28 13:40 CDT (waiting page item 34, pick b), roadmap step c95, step 2: count the real Windows or Mac bugs that reach main, and weigh that count a…` — ci-step2-bar, no step
- record, 2026-10-27: CI cuts in steps, checks steps keep running, Windows base jobs follow scope, ruling text: `Owner, 2026-10-27 12:07 CDT (waiting page item 31, pick e), roadmap step c95: trust first, then cut CI in steps.` — ci-cut-in-steps, no step
- record, no date: In CI, an unknown read is red, ruling text: `A lint that cannot read its input prints UNKNOWN.` — ci-unknown-is-red, no step
- record, 2026-11-24: CI pins the newest Python that passes its checks, ruling text: `Owner, 2026-11-24 20:38 CST, typed in the consultant's chat, agreeing to the pick "CI pins the newest Python that passes its checks":` — ci-pins-newest-interpreter, no step
- record, 2026-11-23: A CI or lane lint step stops only on a hang, ruling text: `Owner ruling R2, 2026-11-23 10:49 CST, typed in the consultant's chat, as the consultant recorded it: "no arbitrary time limits, only hangs". "In CI or lint" is…` — hang-stop, no step
- record, 2026-10-27: A lane never runs a full CI job, ruling text: `Owner, 2026-10-27 (waiting page item 27, option a): a lane runs only the suites its change touches.` — lanes-run-no-full-ci-job, no step
- record, 2026-11-23: A push to main skips its checks when a passing PR run already covered its tree, ruling text: `` Which Windows tests a ready pull request runs is decided in decision `windows-prs-run-marked-tests`, not here. `` — push-skip-on-proven-tree, no step
- record, no date: The macOS leg may run on the owner's self-hosted Mac, as a try, ruling text: `Owner, 13:18 CST Nov 25 2026, typed in the consultant's chat.` — mac-runner-try, no step
- record, 2026-10-26: One shared action installs Playwright, with no apt step for Chromium, ruling text: `Roadmap step c78 (one shared browser-test setup), 2026-10-26: one composite action installs the browser-test setup for every repo, so a CI fix lands once.` — one-browser-setup-no-apt, no step
- record, 2026-08-29: Opt-in CI templates are composite actions, ruling text: `` Eight templates any repo can adopt live in one home and one shape: a composite action under `actions/<name>/`, or a plain file where the template is no CI step. `` — opt-in-ci-templates-composite, no step
- record, 2026-12-03: How CI works in a private (paid) repo, ruling text: `This record says how CI works in a private (paid) repo, under the owner's 2026-12-03 ruling, which replaces the Nov 16 and Nov 28 rulings on hosted CI.` — private-repos-no-ci, no step
- record, no date: Tests prove outcomes, run where their subject lives, and never fail on runner speed, ruling text: `A test must not fail on runner speed.` — test-strategy-reset, no step
- record, 2026-10-10: Every PR opens as a draft, and CI skips drafts, except the touched tests, ruling text: `Owner, 2026-10-10 and 2026-10-13: every PR opens as a draft, and CI skips draft PRs.` — draft-until-reviewed, no step
- record, 2026-11-24: A ready pull request runs marked Windows tests in its guard and merge slices, ruling text: `Question: which Windows tests does a ready pull request run?` — windows-prs-run-marked-tests, no step
- record, 2026-11-10: "Report." — mutation-ci-report-and-replay, no step
- record, no date: "Known-defect replay." — mutation-ci-report-and-replay, no step
- record, 2026-10-30: Every repo runs the same kinds of checks, ruling text: `Owner, 2026-10-30 15:03 CDT, waiting item 87: every owner repo runs the same kinds of checks, judged by the same outcomes.` — same-check-kinds, no step
- record, 2026-10-27: iPhone and Mac app tests run in full at milestones, ruling text: `` Owner, 2026-10-27 12:07 CDT, roadmap step c95 (decision `ci-cut-in-steps`, step 3, milestone runs): full-scale test runs happen at milestones, not on every merg… `` — swift-tests-at-milestones, no step
- record, no date: A CI job fetches full history only when a step reads it, ruling text: `` Owner, 17:47 CST Dec 3, 2026 (id `fb-1747-1`), typed in the Mac lane's chat:… `` — ci-checkout-cut, no step
- record, 2026-12-03: A container earns its pull only where it pays, ruling text: `73c was typed by the owner in the Mac lane's chat at 17:04 CST, 2026-12-03 ("agreed"), answering the Windows Sim Manager's question 73, which the Mac lane relay…` — ci-container-earns-its-pull, no step
- record, 2026-12-01: A manual run stays off an open PR's head, ruling text: `Sim Manager pick 1, 2026-12-01 02:44 CST: the guard refuses a manual run when its ref's commit is the head of an open pull request (PR) that shows any run: queu…` — dispatch-not-on-pr-head, no step
- record, no date: A cancel of a moving CI run is refused, ruling text: `Question: may a session cancel a CI run?` — run-cancel, no step
<!-- concept-rulings:end -->
