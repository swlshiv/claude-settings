# Concept: load-and-leases

Built from commit 9af7397a5ad6bf65d5ed1523d25d70ca54d97247

Load and leases covers the caps on how much machine, usage or API budget a session may take, and the leases and locks that one session holds at a time. The caps are load, disk, usage percent, GitHub budget, and the load of a shared box. The leases include the lease on a shared simulator. Each ruling or record that governs one of these is a member below: a ruling by its id in the ruled store, a record by its slug. The rulings list is on the branch `pages`, not on main; see the GLOSSARY row "generated index".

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
Built from store commit 782f2ead449bbdd508f0561691a0d49937818521

Built from records commit 9af7397a5ad6bf65d5ed1523d25d70ca54d97247

- owner, 2026-11-15T01:43:00-06:00: `"a"` — store own-3381-a, step start-session-not-pretooluse
- owner, 2026-11-12T21:59:00-06:00: `"q1 d22 - there shud be as many sims there needs to be it shudnt be hard coded to a certain sim just load related brake"` — store sims-load-brake-only, step sim-lease-load-brake
- owner, 2026-11-12T08:38:00-06:00: `"a lease expires only when its holder's pid is gone (coordinator design pick, 08:38 CST Nov 12)"` — store sim-lease-pid-expiry, step sim-lease-gaps
- owner, 2026-11-07T19:18:00-06:00: `"The merge lock uses GhLock on the Mac. GitLock runs only when CLAUDE_CODE_REMOTE is true (decision merge-lock, Backends)."` — store merge-lock-gitlock-on-mac, step merge-lock-expired-delete-race
- owner, 2026-11-07T16:13:00-06:00: `` "A run that reuses an already booted simulator takes no lease. `sim-test` takes a lease only on its own boot (decision `sim-lease-tool`, ruling 4)." `` — store sim-drive-needs-lease, step sim-lease-gaps
- owner, 2026-11-07T12:31:00-06:00: `"a"` — store sim-reuse-lease-336a, step sim-lease-gaps
- owner, 2026-11-06T15:45:00-06:00: `"a"` — store load-def-memory-disk-309a, step one-load-definition
- owner, 2026-11-06T15:24:00-06:00: `"a"` — store load-def-shared-304a, step one-load-definition
- record, no date: "Readings." — machine-load-brake, no step
- record, 2026-12-09: "The CPU limit (one home)." — machine-load-brake, no step
- record, 2026-12-28: "Modes" — machine-load-brake, no step
- record, 2026-12-04: "Who reads the CPU today." — machine-load-brake, no step
- record, 2026-10-22: "Busy." — machine-load-brake, no step
- record, 2026-11-19: "Full." — machine-load-brake, no step
- record, no date: "A running job stops on a full disk." — machine-load-brake, no step
- record, no date: "A session start: `start_session` and `start_lane`." — machine-load-brake, no step
- record, no date: "The refusal" — machine-load-brake, no step
- record, 2026-11-19: "A read error counts as normal." — machine-load-brake, no step
- record, 2026-11-19: "Linux memory beside Mac and Windows (session pick, 2026-11-19 23:08 CST; not an owner ruling)." — machine-load-brake, no step
- record, no date: "Running agents." — machine-load-brake, no step
- record, no date: "Pause in place." — machine-load-brake, no step
- record, no date: "The last commit." — machine-load-brake, no step
- record, 2026-11-04: "Lane sessions." — machine-load-brake, no step
- record, no date: "Started sessions." — machine-load-brake, no step
- record, no date: "Not covered." — machine-load-brake, no step
- record, no date: "Full only." — machine-load-brake, no step
- record, 2026-12-24: "Critical memory (owner, 2026-12-24 16:46 CST; the ruling above; Windows, owner, 2026-12-28 11:08 CST, pick B)." — machine-load-brake, no step
- record, no date: "Compressed memory (owner, typed, 01:02 CST Dec 31 2026)." — machine-load-brake, no step
- record, 2026-12-24: "Critical memory: the accepted hole (owner, 2026-12-24 16:46 CST)." — machine-load-brake, no step
- record, no date: "Rule exception." — machine-load-brake, no step
- record, 2026-12-23: "The compile queue is required, and its wait has no cap." — machine-load-brake, no step
- record, no date: "A new build waits until the last build's load shows." — machine-load-brake, no step
- record, 2026-12-06: "A heavy shell command at a busy CPU." — machine-load-brake, no step
- record, no date: "A main session is never braked on its own shell or writes, except a background lint start, a heavy shell command at a busy CPU, and a session that another session started (Started sessions bullet)." — machine-load-brake, no step
- record, no date: "Which calls read." — machine-load-brake, no step
- record, 2026-11-18: "Cloud sessions." — machine-load-brake, no step
- record, 2026-11-17: "Lane lint at the full point, cloud too." — machine-load-brake, no step
- record, 2026-12-28: "How it reads." — machine-load-brake, no step
- record, no date: "An owner override lifts a refusal, and a CPU wait" — machine-load-brake, no step
- record, 2026-12-27: Usage brake: 82% no Workflow, 85% no new sessions, 88% wind-down, 92% saving step, 96% hardstop, ruling text: `Owner, 2026-12-27 19:06 CST, typed in the mods-work lane: "go", to "set your brake numbers once for Mac and cloud" by the session-board mod reading them from th…` — usage-brake, no step
- record, no date: "One lease family" — lease, no step
- record, no date: "Triage is a lease" — lease, no step
- record, no date: "The page writer holds the triage lease" — lease, no step
- record, no date: "The triage lease has no expiry" — lease, no step
- record, no date: "A take of a hat prints its role text and brief paths; the owner's role word prompts the take" — lease, no step
- record, no date: "Act leases release" — lease, no step
- record, no date: "The roster lists local sessions too" — lease, no step
- record, no date: "The owner lifts any lease" — lease, no step
- record, no date: "Roster removal is retired; hatless roles keep no hand row" — lease, no step
- record, 2026-12-22: "A lane holds its step by a lease, not by its title" — lease, no step
- record, no date: "Only the lane gives a step lease back" — lease, no step
- record, 2026-12-28: "A step lease tells who else edits what; it holds nothing" — lease, no step
- record, 2026-11-15: "The lease replaces the tier file" — lease, no step
- record, no date: "Unknown reads refuse, except for the compile kind" — lease, no step
- record, no date: "The lost-work list skips lease branches" — lease, no step
- record, no date: "A lane proves itself by its branch" — lease, no step
- record, no date: "The cloud lane probe passed" — lease, no step
- record, no date: "Cost." — lease, no step
- record, no date: "Measured limit." — gh-api-budget, no step
- record, no date: "The App reads." — gh-api-budget, no step
- record, no date: "The gh shim" — gh-api-budget, no step
- record, no date: "Budget from each reply." — gh-api-budget, no step
- record, no date: "Read kinds." — gh-api-budget, no step
- record, no date: "The memo and its bypass." — gh-api-budget, no step
- record, no date: "Attribution." — gh-api-budget, no step
- record, 2026-12-13: "The queue hint's cost" — gh-api-budget, no step
- record, no date: "Output stream." — gh-api-budget, no step
- record, 2026-12-04: The start checks run in the started session, ruling text: `Every started session runs two checks on itself.` — start-checks-after-call, no step
- record, 2026-10-27: A shared machine names one owning repo, ruling text: `Owner, 2026-10-27 13:22 CDT (cmsg_01DoF7thf3iq2Srr1UsfXgh2FS8R88VGL2A75ER5mnDyai), roadmap step c140: the HA Green box (4 GB) is loaded by home, degen and maila…` — shared-resource-owner, no step
- record, no date: "Holder." — merge-lock, no step
- record, no date: "Time limit." — merge-lock, no step
- record, no date: "Extend." — merge-lock, no step
- record, no date: "Take over." — merge-lock, no step
- record, no date: "Lost lock." — merge-lock, no step
- record, no date: "Backends." — merge-lock, no step
- record, 2026-12-12: "Under a merge queue (2026-12-12)." — merge-lock, no step
- record, 2026-12-12: "A pull request the queue already merged (2026-12-12)." — merge-lock, no step
- record, no date: "Release." — merge-lock, no step
- record, no date: "Unlock." — merge-lock, no step
- record, 2026-11-24: Resource manager is planned, not built, ruling text: `The resource manager is PLANNED, NOT BUILT: one per machine, owning every shared resource there (sims, database branches).` — resource-manager, no step
- unknown: record sim-lease-tool has no ruling section
<!-- concept-rulings:end -->
