# Concept: ios-sims

iOS apps, phone simulators, and Xcode builds. A ruling or record belongs here when its subject is an iOS app's build, test, ship or install, or the iPhone Duo and the phone simulators: boot, lease, fold, sweep, and the crash-loop stop. CI runner choice, web screenshots, and who merges a child repo are on other pages. Each ruling or record that governs these is a member below: a ruling by its id in the ruled store, a record by its slug. The list under "Rulings" is generated from those members and is never edited by hand: change the member list, then run `python3 lint/hook_catalog.py --concepts`.

## Members

- record: duo-fold-tool
- record: ios-ship-is-one-shared-tool
- record: ios-mac-install-first
- record: sim-test-is-the-one-boot-path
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
Built from store commit aa62ce2f10f944b09a891dbf10ae270a8e48c346

Built from records commit 03cafaa233a136063e540d011341e064eb98d98a

- 2026-11-12T21:59:00-06:00, store text: `Owner 21:59 CST Nov 12: No hard-coded simulator limit or pairing.` — store sims-load-brake-only, step sim-lease-load-brake
- 2026-11-12T21:59:00-06:00, store text: `Owner 21:59 CST Nov 12: Install the iOS 27.2 simulator runtime on the owner's Mac and make a new Duo beside the old one.` — store ios-27-2-duo, step sim-lease-gaps
- 2026-11-12T08:38:00-06:00, store text: `Coordinator design pick, 08:38 CST Nov 12 (not an owner ruling): a lease expires only when its holder's pid is gone, so a live silent run never loses its phone.` — store sim-lease-pid-expiry, step sim-lease-gaps
- 2026-11-07T16:13:00-06:00, store text: `Rewritten 2026-11-18 20:56 CST by triage to match main, on the consultant's ruling of 20:52 CST Nov 18 on page item 737 (option a, main's rules win; the consult…` — store sim-drive-needs-lease, step sim-lease-gaps
- 2026-11-07T12:31:00-06:00, store text: `Owner, page item 336 (sim-reuse-takes-lease), pick a at 12:31 CST Nov 7: rewrite ruling 4 of sim-lease-tool so a reuse takes the lease.` — store sim-reuse-lease-336a, step sim-lease-gaps
- 2026-11-06T15:45:00-06:00, store text: `Owner, page item 309 (load-definition-which), pick a at 15:45 CST Nov 6: "Memory and disk only".` — store load-def-memory-disk-309a, step one-load-definition
- record, 2026-10-25: One shared tool ships every iOS app, and the API key is documented here, ruling text: `` Owner, 2026-10-25: one tool, `bin/ios-ship`, builds and ships the owner's iOS apps from the Mac. `` — ios-ship-is-one-shared-tool, no step
- record, 2026-11-08: Degen installs box-served first; the other apps install from the Mac first; TestFlight is the fallback, ruling text: `Owner, 2026-11-08 17:09 CST (Degen page item 157, pick b), confirmed 2026-11-09 03:35 CST (item 164, pick a): a Degen build reaches the phone by a box-served in…` — ios-mac-install-first, no step
- record, no date: A simulator boot is verified, ruling text: `` The record hook of `sweep-shuts-down-idle-simulators` (ruling 1) checks each device that an MCP `launch` took from `Shutdown` to `Booted`, and each device that … `` — sim-boot-is-verified, no step
- record, 2026-10-27: iPhone and Mac app tests run in full at milestones, ruling text: `` Owner, 2026-10-27 12:07 CDT, roadmap step c95 (decision `ci-cut-in-steps`, step 3, milestone runs): full-scale test runs happen at milestones, not on every merg… `` — swift-tests-at-milestones, no step
- record, 2026-10-26: A blind design brief is built from a template, ruling text: `Owner, 2026-10-26 22:58 CDT, on the mailaudit Duo mockups: "not a single one of them tried to break the mold".` — blind-briefs-use-a-template, no step
- record, no date: A DerivedData folder whose workspace is gone is reaped after an hour, ruling text: `` The machine-wide sweep (`the-janitor-is-one-machine-wide-sweep`) removes an Xcode DerivedData folder whose project no longer exists. `` — gone-workspace-derived-data, no step
- unknown: record duo-fold-tool has no ruling section
- unknown: record sim-test-is-the-one-boot-path has no ruling section
- unknown: record sim-lease-tool has no ruling section
- unknown: record sim-test-stops-a-crash-loop has no ruling section
- unknown: record sweep-shuts-down-idle-simulators has no ruling section
<!-- concept-rulings:end -->
