# Pick: order of the rest of step:pre-slot-checks-on-final-head (10:30 CST Dec 5, 2026)

Question (from lane guard-split, after PR 4363 merged): which comes first among the four gaps the draft run still misses?
Gaps, in the lane's words:
1. Guard mutants (the checks-mutate-guard job): the draft run never runs them; the ready run does. Fits the 6th incident (PR 4359's red mutate job; not read, so "fits", not proven).
2. A guard change that touches only another hook file (guard_push_delete.py, guard_stream.py and so on, not guard_core.py, guard.py or override.py) gets today's touched-files run, not the whole guard suite or its scoped family.
3. Slice 2: the reach rows move into hooks/mutate_guard.py (debt pre-slot-reach-map-in-prose; debt merge-only-no-class-units names the other gap).
4. The guard-family part of slice (a): the scoped family run (GUARD_FAMILY) as a pre-mark check; step:agent-whole-heavy-suite-barred needs the same env read.
Lane's proposal: a design note first (which mutant rows a draft push can afford, measured: guard shards took about 12 min on one sample), then slice 2.

Options:
a) Design note first, then slice 2 (lane's proposal). Gain: the cost of mutants on draft is measured before building. Lose: no defect fixed until the note lands.
b) Gap 2 + gap 4 first as one small slice (draft push touching any guard_*.py runs that file's GUARD_FAMILY), then the note for gap 1. Gain: closes the hole behind the 6 incidents' common shape cheaply (family runs are minutes); mutants decided after with measure. Lose: two steps instead of one note.
Sim Manager's lean: b — the 6 incidents are guard-file edits a ready pass caught late; a scoped family run on draft is cheap and measurable; mutants (gap 1) need the cost note first.
Refuter verdict (aed7091376370ca18, 10:32 CST): ANOTHER ROUTE. Lean b's premise fails: of the 6 incidents only PRs 4263 and 4359 touched guard files, both trigger files already (touched-tests.py:96); b closes zero recorded incidents. Incident 6 was a stale required-case name (fix ff89ff3f96); lint/check_mutant_anchors.py:15 does not check it. Route: 1) extend check_mutant_anchors.py to check each row's required-case name (substring match; "unknown" when unresolvable; ~1 s, no child), and run it on the draft run if it is ready-only today (checks.yml:594; unknown); 2) cost note for real mutant kills on draft (gap 1); 3) gap 2 + gap 4 deferred until an incident fits (GUARD_MODULE_FAMILIES mutate_guard.py:4166 makes it cheap later; needs workflow GUARD_FAMILY export).
Taken: the refuter's route, as the Sim Manager's pick, not an owner ruling (10:32 CST Dec 5).
