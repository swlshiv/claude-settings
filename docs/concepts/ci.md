# Concept: ci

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
<!-- concept-rulings:end -->
