# Resource manager is planned, not built

## The ruling

The resource manager is PLANNED, NOT BUILT: one per machine, owning every shared resource there (sims, database branches).

Scope (the coordinator's summary; the owner's words were "approved" on option a, 15:15 CST 2026-11-24): one resource-manager per machine, owning every shared resource there (sims, database branches, etc.); one place to ask; one view of load and disk; it compacts more often. Gripes are not a resource and move out of it.

Form (the coordinator's summary; the owner's words were "approved" on 1c, 17:04 CST 2026-11-24): lease tools, a richer `sim-lease status` and the git lock everywhere; a standing resource-manager session only on a machine where the owner starts one.

Remote kinds (owner, 17:02 CST 2026-11-24, "yeah it should be in git in a sense very similar with what i have been trying to accomplish with triaging"). The option text is the coordinator's summary: option 2a, remote kinds lease through the origin-ref lock built for triage.

## Shared-machine ownership (in force now)

Owner, 20:14 CST Dec 2, 2026, word for word: "43b". The option text from the question, not the owner's words: "43b: the new record replaces the two sentences. Gain: one home. Lose: your Oct 27 wording goes."

The two sentences below came from decision `shared-resource-owner` (owner, 2026-10-27 13:22 CDT). This record holds them now, and that decision keeps a pointer here. The resource manager is not built, so they still govern:

- A user repo owns its own deploy and restart scripts.
- The owning repo of a shared machine owns only the shared health check (preflight) and the hold record.

## Queue order is judgment, not code

Owner, 22:21 CST Dec 4, 2026, word for word: "I thought we agreed the point of resource manager is it can help manage the queue as in it can use the power of AI to decide which will be closer to land its changes/is more blocking to merge hence why it's a adhoc thing not always necessary but should i want that prioritization it should be available ?"

Owner, 22:33 CST Dec 4, 2026, word for word. Asked to choose between a reservation that makes others wait and one that refuses them: "neither of these, the resource manager would be tasked verbally like it's whole gig/job will be to know which session is needing priority when/why so why would it be like a reservation system that is mechanized it would intentionally be more semantic"

- Priority is ad hoc. It is not always needed. When the owner starts a resource manager and asks for priority, it decides by judgment which session goes first: the one closer to landing its changes, or the one more blocking a merge.
- It tells each session in words when to run. It is not a mechanized reservation system.
- No reservation is built into sim-lease (`bin/sim-lease`, the Mac simulator queue and lease). It stays first come first served (decision `sim-lease-tool`) when no resource manager is directing.
- Three times a session started sim-test (`bin/sim-test`, the simulator test script) on a device promised to another session: 07:52 Nov 29, 03:41 Dec 4, ~16:26 Dec 4. Those incidents led to step `sim-test-refuses-when-queued`, now closed as no build.

## The owner's question

The owner's question on filing it now (08:52 CST Dec 2, 2026, relayed by the coordinator): "why would it be that just cuz it's not on main it may not be right if it were on the "future" plans?"

Source of the question: the coordinator's relay of the owner's words, 08:52 CST Dec 2, 2026.

Source of the November rulings: the coordinator's ledger, its owner-decisions file for gripes (claude-settings-gripes-owner-decisions.md), lines 224 and 228-233. The ledger is the coordinator's summary. This record quotes the owner only for the two "approved" answers, the 17:02 CST answer, the question above, and 43b.

Kind: process
Home: docs/decisions/resource-manager.md
