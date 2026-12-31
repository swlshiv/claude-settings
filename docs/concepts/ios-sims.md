# Concept: ios-sims

Built from commit 76923e10a54e9e95dcd692ac47bd878e100c688c

iOS apps, phone simulators, and Xcode builds. A ruling or record belongs here when its subject is an iOS app's build, test, ship or install, or the iPhone Duo and the phone simulators: boot, lease, fold, sweep, and the crash-loop stop. CI runner choice, web screenshots, and who merges a child repo are on other pages. Each ruling or record that governs these is a member below: a ruling by its id in the ruled store, a record by its slug. The rulings list is on the branch `pages`, not on main; see the GLOSSARY row "generated index".

## Members

- record: duo-fold-tool
- record: shared-screen-check
- record: ios-ship-is-one-shared-tool
- record: ios-mac-install-first
- record: sim-test-is-the-one-boot-path
- record: iphone-runs-in-two-places
- record: sim-lease-tool
- record: sim-boot-is-verified
- record: sim-test-stops-a-crash-loop
- record: sweep-shuts-down-idle-simulators
- record: swift-tests-at-milestones
- record: blind-briefs-use-a-template
- ruling: sims-load-brake-only
- ruling: sim-drive-needs-lease
- ruling: sim-reuse-lease-336a
- ruling: sim-lease-pid-expiry
- ruling: ios-27-2-duo
- ruling: load-def-memory-disk-309a
- record: gone-workspace-derived-data

## Rulings

<!-- concept-rulings:begin -->
Built from store commit 4285b28689e82a76c8e2179ea1d408845f4ce958

Built from records commit 76923e10a54e9e95dcd692ac47bd878e100c688c

- owner, 2026-11-12T21:59:00-06:00: `"q1 d22 - there shud be as many sims there needs to be it shudnt be hard coded to a certain sim just load related brake"` — store sims-load-brake-only, step sim-lease-load-brake
- owner, 2026-11-12T21:59:00-06:00: `"Q5 A"` — store ios-27-2-duo, step sim-lease-gaps
- owner, 2026-11-12T08:38:00-06:00: `"a lease expires only when its holder's pid is gone (coordinator design pick, 08:38 CST Nov 12)"` — store sim-lease-pid-expiry, step sim-lease-gaps
- owner, 2026-11-07T16:13:00-06:00: `` "A run that reuses an already booted simulator takes no lease. `sim-test` takes a lease only on its own boot (decision `sim-lease-tool`, ruling 4)." `` — store sim-drive-needs-lease, step sim-lease-gaps
- owner, 2026-11-07T12:31:00-06:00: `"a"` — store sim-reuse-lease-336a, step sim-lease-gaps
- owner, 2026-11-06T15:45:00-06:00: `"a"` — store load-def-memory-disk-309a, step one-load-definition
- record, 2026-10-25: One shared tool ships every iOS app, and the API key is documented here, ruling text: `` Owner, 2026-10-25: one tool, `bin/ios-ship`, builds and ships the owner's iOS apps from the Mac. `` — ios-ship-is-one-shared-tool, no step
- record, 2026-11-09: Degen installs over the tailnet; the other apps install from the Mac first; TestFlight is the fallback, ruling text: `` Degen: a CI build reaches the phone by a direct network install from a CI job on the tailnet (owner, 2026-11-09 19:50 CST; Degen spec `cloud-move`, item 157). `` — ios-mac-install-first, no step
- record, 2026-12-30: An iPhone build or test runs on the Mac or on a GitHub Mac, ruling text: `Owner, 2026-12-30 17:11 CST:…` — iphone-runs-in-two-places, no step
- record, no date: A simulator boot is verified, ruling text: `` The record hook of `sweep-shuts-down-idle-simulators` (ruling 1) checks each device that an MCP `launch` or `attach` took from `Shutdown` to `Booted`, and each … `` — sim-boot-is-verified, no step
- record, 2026-10-27: iPhone and Mac app tests run in full at milestones, ruling text: `` Owner, 2026-10-27 12:07 CDT, roadmap step c95 (decision `ci-cut-in-steps`, step 3, milestone runs): full-scale test runs happen at milestones, not on every merg… `` — swift-tests-at-milestones, no step
- record, 2026-10-26: A blind design brief is built from a template, ruling text: `Owner, 2026-10-26 22:58 CDT, on the mailaudit Duo mockups: "not a single one of them tried to break the mold".` — blind-briefs-use-a-template, no step
- record, no date: A DerivedData folder whose workspace is gone is reaped after an hour, ruling text: `` The machine-wide sweep (`janitor-one-machine-wide-sweep`) removes an Xcode DerivedData folder whose project no longer exists. `` — gone-workspace-derived-data, no step
- unknown: record duo-fold-tool has no ruling section
- unknown: record shared-screen-check has no ruling section
- unknown: record sim-test-is-the-one-boot-path has no ruling section
- unknown: record sim-lease-tool has no ruling section
- unknown: record sim-test-stops-a-crash-loop has no ruling section
- unknown: record sweep-shuts-down-idle-simulators has no ruling section
<!-- concept-rulings:end -->
