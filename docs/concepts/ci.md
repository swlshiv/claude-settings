# Concept: ci

Built from commit 25fac6502a87231c9d14d8cf21f3ac97df5c9b62

CI covers the CI jobs themselves: which jobs exist and where they run, what scope they run in (draft skip, push skip, touched tests, once per batch), their time caps and hang stops, CI speed and runner cost, and the shared CI actions and templates. Merge gates, session CI waits and pin policy are on other pages. Each ruling or record that governs that work is a member below: a ruling by its id in the ruled store, a record by its slug. The rulings list is on the branch `pages`, not on main; see the GLOSSARY row "generated index".

## Members

- record: ci-job-caps
- record: child-ci-split
- record: ci-job-names
- record: ci-speed-no-time-targets
- record: ci-step2-bar
- record: ci-cut-in-steps
- record: ci-unknown-is-red
- record: ci-pins-newest-interpreter
- record: cloud-lint-goes-to-ci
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
- record: copied-lists-fail
- record: full-run-once

## Rulings

<!-- concept-rulings:begin -->
Built from store commit 99c194d92f56300122255a5acb4f803838ed2fdc

Built from records commit 25fac6502a87231c9d14d8cf21f3ac97df5c9b62

- owner, 2026-11-16T11:20:00-06:00: `"was billing working for a bit and then it stopped? im convinced billing is just bugged ongithub. literally just drop any and all private runner jobs that could cost money and merge without it - see that change through to the end and land it. mandatory."` — store billing-drop-private-jobs, step github-billing-blocks-ci
- owner, 2026-11-15T11:57:48-06:00: `"note that while both can run in parallel is what immapproving im not saying to do these runs that often anywyas remember how i say tjese checks need to ofcur more effectively its aprt of our larger ci plans"` — store own-724-a-qmax-test-beside-checks, step tci-11-qmax-shards
- owner, 2026-11-15T11:52:54-06:00: `"go further than this free as many slots as u can if stuff can be ran later that works for me"` — store own-880-free-slots, step push-skip-measure
- owner, 2026-11-15T11:36:01-06:00: `"i think merge needs current base may be the wrong itself like that ruling message consultant ask it to review how degens been merging so effectively snd to look through our discussions and then reevaluste this questions options"` — store own-main-push-skip-none, step push-skip-measure
- owner, 2026-11-15T00:53:00-06:00: `"takes the Call judge fixture suite off the code-only scope"` — store own-2932-scope-pick, step pick-ack-past-ruling
- owner, 2026-11-15T00:16:00-06:00: `"2 (B or A are good since botj avoid repeat run, ask consultant)"` — store own-852-1, step ci-debt-step-duplicates-guard-suite
- owner, 2026-11-14T15:02:55-06:00: `"c"` — store own-830-c-ci-scope-green-before-head, step ci-scope-skip-every-job-830c
- owner, 2026-11-14T15:01:47-06:00: `"a"` — store own-838-a-accept-pr-head-script, step ci-batch-mac-runner
- owner, 2026-11-13T16:00:35-06:00: `"a1 (recommended): main skips the whole run after a passing PR run."` — store own-769-a-narrowed-pr-push, step push-skip-proven-tree
- owner, 2026-11-13T13:20:00-06:00: `"732 b"` — store own-732-b-keep-322, step backlog-drain
- owner, 2026-11-13T12:18:00-06:00: `"a) Skip that re-run in every repo when the pushed code is identical to what the PR tested."` — store push-skip-proven-tree, step push-skip-proven-tree
- owner, 2026-11-13T12:11:00-06:00: `"A: Skip it, like home (recommended)"` — store qmax-skips-push-suite, step child-ci-once-per-batch
- owner, 2026-11-13T12:11:00-06:00: `"A: Skip it, like home (recommended)"` — store degen-skips-push-suite, step child-ci-once-per-batch
- owner, 2026-11-13T12:10:00-06:00: `"not worth it"` — store mailaudit-322-not-worth-it, step child-ci-once-per-batch
- owner, 2026-11-12T22:19:00-06:00: `"a"` — store drop-nightly-schedule, step drop-nightly-schedule — newer ruling: own-880-free-slots
- owner, 2026-11-12T21:09:00-06:00: `"yes it's done and all repos and i alr told u the runner is ready too"` — store mac-runner-token-scope, step ci-batch-mac-runner
- owner, 2026-11-12T16:01:00-06:00: `"just update the ci-hygiene skill for now, ill bring other repos in compliance only if there's free time on the runners"` — store r64, step ci-hygiene-once-per-batch
- owner, 2026-11-12T15:55:00-06:00: `"for q1: c seems best but im worried a lot of tests may have been windows but never knew to tag that way? A for sure, B seems good too."` — store r62, step ci-linux-windows-once
- owner, 2026-11-12T15:55:00-06:00: `"q2: A"` — store r63, step ci-linux-windows-once
- owner, 2026-11-12T15:29:00-06:00: `"b: a, plus two more cuts. Skip the nightly run when main's latest commit is already green. Run the draft Mac test only when the files touch Mac code."` — store r61, step ci-mac-once-per-batch
- owner, 2026-11-12T14:19:00-06:00: `"agreed on e, my mac isn't available all the time but imjust saying it shd be available rn and it can help"` — store r58, step ci-batch-mac-runner
- owner, 2026-11-12T11:51:00-06:00: `"a"` — store hung-job-twice, step time-limits-end-hangs-only
- owner, 2026-11-11T09:20:00-06:00: `"i need a review and then a strategy that makes me parallelize as much as possible, without losing time when things start merging into main; batch merges themselves were made to avoid CI waits and to have things go faster"` — store r26, steps lane-lint-windows-guard-slice, two-drop-leaves-queue, busy-file-stacked-batches, test-guard-split-per-rule
- owner, 2026-11-10T16:25:00-06:00: `"repos that have no CI need to get an easy exemption so that they can still call claude-settings but basically things that need CI don't pertain to them -- how can that become a thing?; this is approved and sounds better than allowing no ci"` — store r17, step no-ci-starter
- owner, 2026-11-10T14:54:00-06:00: `"is there no truly fast way that retains accuracy?; yes D is approved"` — store r4, step lane-lint-once-fail-fast
- owner, 2026-11-10T14:09:00-06:00: `"time limits as a rule make little to no sense when they feel arbitrary and are not outcomes related ... I understand keeping time limits at some point for letting hung tests end; yes, that three-part form matches what I meant; , never ; : never red, never a merge refusal; retried once, then reported. 3. A total-time limit that must stay (CI billing) comes from measured green runs each time, never a number stored in code. Details, owner 14:24 CST Nov 10 (answers to triage's four points): - A check that gives a verdict (lint, tests, Retire) stops on silence, reads ; , retries once. Any other bac"` — store r3, step time-limits-end-hangs-only
- owner, 2026-11-09T13:09:33-06:00: `"a"` — store mutation-harness-lane-run, step mutate-harness-change-timed-run
- owner, 2026-11-08T06:18:00-06:00: `` "Coordinator ruling, 06:18 CST Nov 8, option a: one install script, shared by the action and ci-job. Lane lint never downloads a browser (decision `playwright-install-once`, one Playwright install, never from an agent). When the pinned browser cannot launch, the suite runs anyway, and one line names the skipped browser cases." `` — store one-playwright-install-script, step lane-lint-guard-suite-install
- owner, 2026-11-08T02:57:00-06:00: `` "Coordinator ruling, 02:57 CST Nov 8: lane lint covers the `checks` job only." `` — store lane-lint-checks-job-only, step lane-lint-hook-suites
- Coordinator message to triage 8, 00:37 CST Nov 16; filed by triage 8, 2026-11-16T00:37:00-06:00, store text: Coordinator pick a, 00:37 CST Nov 16, for lane mailaudit-add-cites-check (push-skip-main-run): the shared push-skip.py matches the job name `suite` exactly, but mailaudit's `suite` is a 3-shard matrix whose rows read `suite (1..3)` (REST on run 43810021861), so the skip never fires (fail-closed). Option a: mailaudit adds a fan-in job named `suite`. Option b, the shared tool accepts `suite (N)`, was refused because it widens a shared tool to fit one repo, which the owner's rule rules out (a repo changes to fit the shared tool). Note for the shared tool: a matrix job name breaks push-skip.py in any repo with shards; the single-quoted 'push' miss in p9 is a note. Not owner-typed; undoable: the lane's branch is unpushed. — store coordinator-mailaudit-suite-fan-in-a, step push-skip-main-run
- Coordinator message to triage 8, 00:07 CST Nov 16; filed by triage 8, 2026-11-16T00:07:00-06:00, store text: Lane mailaudit-add-cites-check (session_013NEJL2gg1Dfj5LaFt2TAVh) asked a = step-level gates, or b = exempt push-skip gates, from its assertions 2 and 5. The coordinator picked a at 00:07 CST Nov 16: it keeps the guards and widens nothing. Skipping milestone-due and mutation-report on a skipped push follows ruling own-769-a-narrowed-pr-push. The macOS-on-direct-push line stays with the consultant's open gap. Not owner-typed; undoable: the lane's PR is unmerged, and a pick b would need the owner. CLOSED by the Dec 6 back-date sweep (own-ruled-entries-close-when-record-lands-a part 3): a coordinator lane pick, not an owner ruling (its text says not owner-typed). — store coordinator-mailaudit-cites-gates-a
- waiting/answers/pick-tiny-job-floor.json; outbox old line 954, 2026-11-12T15:26:23-06:00, store text: Owner page save, 15:26 CST Nov 12, item 587 (pick-tiny-job-floor), pick a: the floor on a tiny job's time limit is the median of all computed limits, not a fixed number. — store tiny-job-floor-is-median, step time-limits-end-hangs-only
- plans/owner-rulings-2026-11-12.md@roadmap, bullet 31, 2026-11-12T14:19:00-06:00, store text: R58, 14:19 CST (plan 0a36899): batch macOS jobs on his MacBook (label claude-settings-mac, GitHub fallback, no fork PR); drafts skip macOS while a batch runs. Home: decision no-merge-during-batch-ci; step ci-batch-mac-runner. — store ow-31-q-max-past-rates-a
- record, 2026-11-01: Each CI job's cap leaves its slowest run under 80%, ruling text: `Owner, 2026-11-01 18:44 CST: each owner repo raises its job caps generously, as a stopgap, until its time-pinned tests are gone.` — ci-job-caps, no step
- record, 2026-12-23: A child repo splits its CI the way claude-settings does, ruling text: `Owner, 2026-12-23 01:56 CST, relayed: he typed it in the test-map lane, quoting that lane's line "changing what draft runs run,":…` — child-ci-split, no step
- record, no date: A CI job carries a name that says what it tests, ruling text: `` Owner, 23:53 CST Dec 13, 2026, relayed in the brief of lane `clear-job-names`:… `` — ci-job-names, no step
- record, 2026-11-13: CI speed is express: the suites bend, not the wait, ruling text: `Owner, 2026-11-13 11:34 CST and 11:36 CST, relayed by runner 10, the session that audited the merge path ("the suites bend, not the wait"; finding 2 of its blin…` — ci-speed-no-time-targets, no step
- record, 2026-10-28: Step 2 is judged by the real bugs it lets through, ruling text: `Owner, 2026-10-28 13:40 CDT (waiting page item 34, pick b), roadmap step c95, step 2: count the real Windows or Mac bugs that reach main, and weigh that count a…` — ci-step2-bar, no step
- record, 2026-10-27: CI cuts in steps, checks steps keep running, Windows base jobs follow scope, ruling text: `Owner, 2026-10-27 12:07 CDT (waiting page item 31, pick e), roadmap step c95: trust first, then cut CI in steps.` — ci-cut-in-steps, no step
- record, no date: In CI, an unknown read is red, ruling text: `A lint that cannot read its input prints UNKNOWN.` — ci-unknown-is-red, no step
- record, 2026-11-24: CI pins the newest Python that passes its checks, ruling text: `Owner, 2026-11-24 20:38 CST, typed in the consultant's chat, agreeing to the pick "CI pins the newest Python that passes its checks":` — ci-pins-newest-interpreter, no step
- record, no date: A cloud session reads CI, not a lane lint, ruling text: `` Owner, 01:04 CST Dec 23, 2026 (ruling `own-cloud-lint-goes-to-ci`), typed in the cloud parity lane's chat "1000% agreed" to… `` — cloud-lint-goes-to-ci, no step
- record, 2026-11-23: A CI or lane lint step never stops on time, only on a hang or a full disk outside CI, ruling text: `Owner ruling R2, 2026-11-23 10:49 CST, typed in the consultant's chat, as the consultant recorded it: "no arbitrary time limits, only hangs". "In CI or lint" is…` — hang-stop, no step
- record, 2026-10-27: A lane never runs a full CI job, ruling text: `Owner, 2026-10-27 (waiting page item 27, option a): a lane runs only the suites its change touches.` — lanes-run-no-full-ci-job, no step
- record, 2026-11-23: A push to main skips its checks when a passing PR run already covered its tree, ruling text: `` Which Windows tests a ready pull request runs is decided in decision `windows-prs-run-marked-tests`, not here. `` — push-skip-on-proven-tree, no step
- record, no date: The macOS leg may run on the owner's self-hosted Mac, as a try, ruling text: `Owner, 13:18 CST Nov 25 2026, typed in the consultant's chat.` — mac-runner-try, no step
- record, 2026-10-26: One shared action installs Playwright, with no apt step for Chromium, ruling text: `Roadmap step c78 (one shared browser-test setup), 2026-10-26: one composite action installs the browser-test setup for every repo, so a CI fix lands once.` — one-browser-setup-no-apt, no step
- record, 2026-08-29: Opt-in CI templates are composite actions, ruling text: `` Ten templates any repo can adopt live in one home and one shape: a composite action under `actions/<name>/`, or a plain file where the template is no CI step. `` — opt-in-ci-templates-composite, no step
- record, 2026-11-28: How CI works in a private (paid) repo, ruling text: `This record says how CI works in a private (paid) repo.` — private-repos-no-ci, no step
- record, no date: Tests prove outcomes, run where their subject lives, and never fail on runner speed, ruling text: `A test must not fail on runner speed.` — test-strategy-reset, no step
- record, 2026-10-10: Every PR opens as a draft, and a draft runs the lint jobs and the touched tests, ruling text: `Owner, 2026-10-10 and 2026-10-13: every PR opens as a draft.` — draft-until-reviewed, no step
- record, 2026-11-24: A ready pull request runs marked Windows tests in its guard and merge slices, ruling text: `Question: which Windows tests do a ready pull request and a merge queue run?` — windows-prs-run-marked-tests, no step
- record, 2026-11-10: "Report." — mutation-ci-report-and-replay, no step
- record, no date: "Known-defect replay." — mutation-ci-report-and-replay, no step
- record, 2026-10-30: Every repo runs the same kinds of checks, ruling text: `Owner, 2026-10-30 15:03 CDT, waiting item 87: every owner repo runs the same kinds of checks, judged by the same outcomes.` — same-check-kinds, no step
- record, 2026-10-27: iPhone and Mac app tests run in full at milestones, ruling text: `` Owner, 2026-10-27 12:07 CDT, roadmap step c95 (decision `ci-cut-in-steps`, step 3, milestone runs): full-scale test runs happen at milestones, not on every merg… `` — swift-tests-at-milestones, no step
- record, no date: A CI job fetches full history only when a step reads it, ruling text: `` Owner, 17:47 CST Dec 3, 2026 (id `fb-1747-1`), typed in the Mac lane's chat:… `` — ci-checkout-cut, no step
- record, 2026-12-03: A container earns its pull only where it pays, ruling text: `73c was typed by the owner in the Mac lane's chat at 17:04 CST, 2026-12-03 ("agreed"), answering the Windows Sim Manager's question 73, which the Mac lane relay…` — ci-container-earns-its-pull, no step
- record, 2026-12-01: A manual run stays off an open PR's head, ruling text: `Sim Manager pick 1, 2026-12-01 02:44 CST: the guard refuses a manual run when its ref's commit is the head of an open pull request (PR) that shows any run: queu…` — dispatch-not-on-pr-head, no step
- record, no date: A session's cancel of a moving CI run is refused, ruling text: `Question: who may cancel a CI run?` — run-cancel, no step
- record, 2026-12-21: A copied list fails the check, ruling text: `Dec 12, 2026, 14:12 CST: the owner bans a retyped list.` — copied-lists-fail, no step
- record, 2026-12-30: A full run by hand is not repeated on proven work, ruling text: `Owner, 2026-12-30 23:30 CST, typed in the banchi lead session and relayed by mail:…` — full-run-once, no step
<!-- concept-rulings:end -->
