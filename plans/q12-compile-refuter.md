**Verdict: STANDS WITH CHANGES** (refuter scale: `revise`). Pick (a) still reaches the outcome. One premise fails and one is overstated, and the plan needs five changes.

Extra parts in the brief: reasons 1–5 (the planner's case for the pick), and the owner's 11:08 "whatever is the pick" line. I judged the pick alone and tested the reasons below as its premises.

**Premises** (origin/main 1300887c70; fdad36824b is an ancestor)
- P1, a wrong refusal leaves "no recourse": **overstated.** `docs/decisions/lease.md:13` names an owner override as the recourse, though it is not built yet. That override needs the owner present, so the case for (a) still holds. The owner quote is real: gripes-owner-decisions.md:356.
- P2, the brake counts a read error as normal: **holds.** See `docs/decisions/machine-load-brake.md:12` and `docs/debts/build-disk-guard.md:12`.
- P3, the brake reads 1-min and 5-min load and caps a granted take: **fails.** The brake reads only memory and disk, never the load average (machine-load-brake.md:5-7, :23). It stops an agent only when the machine is full (:14, :17). It never stops a coordinator's own shell (:19) or a cloud agent (:21). So while offline, the compile count has no limit until memory passes 95% or disk drops under 5 GB.
- P4, the rule `git-red-main-reverts` (the red-main rule) governs only main's CI: **holds** (CLAUDE.md:53). But the pick never cites the rule that does govern leases. `lease.md:13` says: "Unknown reads refuse. A lease read that fails ... A guard that needs the lease then refuses." `hooks/lease.py:25` says a failed read is "never free". That ruling covers the whole lease family, not just the triage lock, so (a) departs from it.
- P5, the triage lock refuses (role plan :44): **holds**, but it is the narrower citation. lease.md:13 is the one to cite.

**Changes**
1. Rewrite lease.md:13 in place with a carve-out for the compile kind, citing the owner's 11:08 grant. Without it, the record and the code contradict each other.
2. Replace "the load brake still applied" with the take's own disk-floor read (group-6-plan.md:27). Keep that read on the grant path. State in the record that the count has no limit while offline.
3. Grant only when a read fails: `_tip`, fetch or log failing, or running out of time (lease.py:98-145). Keep refusing on these:
   - no holder id (lease.py:235);
   - a push the remote refused (:247);
   - "kept changing" (:248). That one is contention, not offline, and granting there removes the cap exactly when it matters.
4. Grant on the first failed read. Do not walk the other n-1 slots: a hanging remote costs up to 10 s per slot (`READ_BUDGET_S`, lease.py:49).
5. The A4 guard must refuse by command form, as the simulator route rule does (sim-test-is-the-one-boot-path.md:16). It must not call `holds()`. A guard that reads the lease, as the held-lease allow does (:18, :23), refuses when the read fails, and that makes the grant useless.

**Simpler route:** none that keeps the outcome. (a) is already the route with the fewest steps. A local-file lease would need no git, but the owner ruled it out (lease.md:7, "no local-file carve-out"). If the owner wants a cap while offline, the one existing local reader is `mutate_load_per_cpu` (merge/merge.py:3765). It would be an added check, and it is not needed for the outcome.

I wrote no files and started no background tasks.