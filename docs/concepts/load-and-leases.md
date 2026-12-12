# Concept: load-and-leases

Load and leases covers the caps on how much machine, usage or API budget a session may take, and the leases and locks that one session holds at a time. The caps are load, disk, usage percent, GitHub budget, and the load of a shared box. The leases include the lease on a shared simulator. Each ruling or record that governs one of these is a member below: a ruling by its id in the ruled store, a record by its slug. The list under "Rulings" is generated from those members and is never edited by hand: change the member list, then run `python3 lint/hook_catalog.py --concepts`.

## Members

- record: machine-load-brake
- record: usage-brake
- record: lease
- record: gh-api-budget
- record: start-checks-after-call
- record: sim-lease-tool
- record: shared-resource-owner
- record: merge-lock
- ruling: load-def-memory-disk-309a
- ruling: load-def-shared-304a
- ruling: sims-load-brake-only
- ruling: sim-reuse-lease-336a
- ruling: sim-drive-needs-lease
- ruling: sim-lease-pid-expiry
- ruling: own-3381-a
- ruling: merge-lock-gitlock-on-mac
- record: resource-manager

## Rulings

<!-- concept-rulings:begin -->
Built from store commit aa62ce2f10f944b09a891dbf10ae270a8e48c346

Built from records commit e202f0cbf46ae383034b9ad84788556ceba2dc1e

- 2026-11-15T01:43:00-06:00, store text: `Owner's word "a", 01:43 CST Nov 15, relayed by the consultant at 01:43 CST (relayed, not owner-typed here).` — store own-3381-a, step start-session-not-pretooluse
- 2026-11-12T21:59:00-06:00, store text: `Owner 21:59 CST Nov 12: No hard-coded simulator limit or pairing.` — store sims-load-brake-only, step sim-lease-load-brake
- 2026-11-12T08:38:00-06:00, store text: `Coordinator design pick, 08:38 CST Nov 12 (not an owner ruling): a lease expires only when its holder's pid is gone, so a live silent run never loses its phone.` — store sim-lease-pid-expiry, step sim-lease-gaps
- 2026-11-07T19:18:00-06:00, store text: `Rewritten 2026-11-18 20:56 CST by triage to match main, on the consultant's ruling of 20:52 CST Nov 18 on page item 737 (option a, main's rules win; the consult…` — store merge-lock-gitlock-on-mac, step merge-lock-expired-delete-race
- 2026-11-07T16:13:00-06:00, store text: `Rewritten 2026-11-18 20:56 CST by triage to match main, on the consultant's ruling of 20:52 CST Nov 18 on page item 737 (option a, main's rules win; the consult…` — store sim-drive-needs-lease, step sim-lease-gaps
- 2026-11-07T12:31:00-06:00, store text: `Owner, page item 336 (sim-reuse-takes-lease), pick a at 12:31 CST Nov 7: rewrite ruling 4 of sim-lease-tool so a reuse takes the lease.` — store sim-reuse-lease-336a, step sim-lease-gaps
- 2026-11-06T15:45:00-06:00, store text: `Owner, page item 309 (load-definition-which), pick a at 15:45 CST Nov 6: "Memory and disk only".` — store load-def-memory-disk-309a, step one-load-definition
- 2026-11-06T15:24:00-06:00, store text: `Owner, page item 304 (watchers-load-definition), pick a at 15:24 CST Nov 6: "One shared definition" (the coordinator recommended b, keep two).` — store load-def-shared-304a, step one-load-definition
- record, no date: "Readings." — machine-load-brake, no step
- record, 2026-12-09: "The CPU limit (one home)." — machine-load-brake, no step
- record, no date: "Modes" — machine-load-brake, no step
- record, 2026-12-04: "Who reads the CPU today." — machine-load-brake, no step
- record, 2026-10-22: "Busy." — machine-load-brake, no step
- record, 2026-11-19: "Full." — machine-load-brake, no step
- record, no date: "Not covered: `start_session`." — machine-load-brake, no step
- record, no date: "The refusal" — machine-load-brake, no step
- record, 2026-11-19: "A read error counts as normal." — machine-load-brake, no step
- record, 2026-11-19: "Linux memory beside Mac and Windows (session pick, 2026-11-19 23:08 CST; not an owner ruling)." — machine-load-brake, no step
- record, no date: "Running agents." — machine-load-brake, no step
- record, 2026-11-04: "Lane sessions." — machine-load-brake, no step
- record, no date: "Not covered for lane sessions." — machine-load-brake, no step
- record, no date: "Full only." — machine-load-brake, no step
- record, no date: "Rule exception." — machine-load-brake, no step
- record, 2026-12-06: "A heavy shell command at a busy CPU." — machine-load-brake, no step
- record, no date: "The orchestrator is never braked on its own shell or writes, except a background lint start and a heavy shell command at a busy CPU." — machine-load-brake, no step
- record, no date: "Which calls read." — machine-load-brake, no step
- record, 2026-11-18: "Cloud sessions." — machine-load-brake, no step
- record, 2026-11-17: "Lane lint at the full point, cloud too." — machine-load-brake, no step
- record, no date: "How it reads." — machine-load-brake, no step
- record, no date: "An owner override lifts a refusal, and a CPU wait" — machine-load-brake, no step
- record, 2026-12-06: Usage brake: 88% no big work, 90% no new sessions, 92% wind-down, 95% hard stop, ruling text: `Owner, 2026-12-06 14:51 CST, typed in the usage-brake lane: "thresholds lik 85%, 88%, 90%, 92%, and 95%".` — usage-brake, no step
- record, no date: "One lease family" — lease, no step
- record, no date: "Triage is a lease" — lease, no step
- record, no date: "The page writer holds the triage lease" — lease, no step
- record, no date: "The triage lease has no expiry" — lease, no step
- record, no date: "A take of a hat prints its role text and brief paths; the owner's role word prompts the take" — lease, no step
- record, no date: "Act leases release" — lease, no step
- record, no date: "The roster lists local sessions too" — lease, no step
- record, no date: "The owner lifts any lease" — lease, no step
- record, 2026-11-15: "The lease replaces the tier file" — lease, no step
- record, no date: "Unknown reads refuse, except for the compile kind" — lease, no step
- record, no date: "The lost-work list skips lease branches" — lease, no step
- record, no date: "Cost." — lease, no step
- record, no date: "Measured limit." — gh-api-budget, no step
- record, no date: "Budget from each reply." — gh-api-budget, no step
- record, no date: "Read kinds." — gh-api-budget, no step
- record, no date: "The memo and its bypass." — gh-api-budget, no step
- record, no date: "Attribution." — gh-api-budget, no step
- record, no date: "Output stream." — gh-api-budget, no step
- record, 2026-11-15: The start checks run in the started session, ruling text: `Every started session runs two checks on itself.` — start-checks-after-call, no step
- record, 2026-10-27: A shared machine names one owning repo, ruling text: `Owner, 2026-10-27 13:22 CDT (cmsg_01DoF7thf3iq2Srr1UsfXgh2FS8R88VGL2A75ER5mnDyai), roadmap step c140: the HA Green box (4 GB) is loaded by home, degen and maila…` — shared-resource-owner, no step
- record, no date: "Holder." — merge-lock, no step
- record, no date: "Time limit." — merge-lock, no step
- record, no date: "Extend." — merge-lock, no step
- record, no date: "Take over." — merge-lock, no step
- record, no date: "Backends." — merge-lock, no step
- record, no date: "Release." — merge-lock, no step
- record, no date: "Unlock." — merge-lock, no step
- record, 2026-11-24: Resource manager is planned, not built, ruling text: `The resource manager is PLANNED, NOT BUILT: one per machine, owning every shared resource there (sims, database branches).` — resource-manager, no step
- unknown: record sim-lease-tool has no ruling section
<!-- concept-rulings:end -->
