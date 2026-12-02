# Resource manager is planned, not built

## The ruling

The resource manager is PLANNED, NOT BUILT: one per machine, owning every shared resource there (sims, database branches).

Scope (the coordinator's summary; the owner's words were "approved" on option a, 15:15 CST 2026-11-24): one resource-manager per machine, owning every shared resource there (sims, database branches, etc.); one place to ask; one view of load and disk; it compacts more often. Gripes are not a resource and move out of it.

Form (the coordinator's summary; the owner's words were "approved" on 1c, 17:04 CST 2026-11-24): lease tools, a richer `sim-lease status` and the git lock everywhere; a standing resource-manager session only on a machine where the owner starts one.

Remote kinds (owner, 17:02 CST 2026-11-24, "yeah it should be in git in a sense very similar with what i have been trying to accomplish with triaging"). The option text is the coordinator's summary: option 2a, remote kinds lease through the origin-ref lock built for triage.

## Existing decision on shared machines

Decision `shared-resource-owner` (owner, 2026-10-27 13:22 CDT) says, word for word:

- "Each user repo owns its own deploy and restart scripts."
- "The owning repo owns only the shared health check (preflight) and the hold record."

Whether the resource-manager replaces these sentences or sits beside them is not ruled; asked of the owner Dec 2, 2026.

## The owner's question

The owner's question on filing it now (08:52 CST Dec 2, 2026, relayed by the coordinator): "why would it be that just cuz it's not on main it may not be right if it were on the "future" plans?"

Source of the question: the coordinator's relay of the owner's words, 08:52 CST Dec 2, 2026.

Source of the November rulings: the coordinator's ledger, its owner-decisions file for gripes (claude-settings-gripes-owner-decisions.md), lines 224 and 228-233. The ledger is the coordinator's summary. This record quotes the owner only for the two "approved" answers, the 17:02 CST answer and the question above.

Kind: process
Home: docs/decisions/resource-manager.md
