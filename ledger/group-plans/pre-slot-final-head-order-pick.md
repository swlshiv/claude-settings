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

## Pick 2 (11:59 CST Dec 5): step 1 measured, its premise fails
Lane guard-split built step 1 (branch mutant-required-names, head 78d7c791e9) and measured: replaying PR 4359's stale name "agent: one-act override, an agent's call leaves the deny" gives FOUND, because the label is a table row and "leaves the deny" a template; they pair only for rows whose flag is false, which a static scan cannot see. It does catch template wording changes and table swaps. Cost: census 25.7-28.6 s (5 runs; ~10 s new scan); fixture suite ~30 s to ~153 s; one fixture still red.
Step 2 data (one sample, PR 4355 ready run 47532789264): checks-mutate-guard shards 2245, 1887, 1604 s; guard family shards 581-884 s; a scoped run (only mutant rows whose target file the diff touches) unmeasured.
Options (lane's words):
(a) Finish step 1 as built. Gain: wording and table-swap drift caught. Lose: misses incident 6; +10 s per census, +120 s fixture suite; ~3 more agent runs.
(b) Drop step 1: archive the branch (archive/mutant-required-names), go to step 2, a scoped mutant run on draft, which would catch incident 6's class. Gain: aims at the recorded incident. Lose: scoped-run cost unmeasured until built.
(c) Keep only census in readyDiffChecks plus the field-count FAIL (~13 s). Gain: small and real. Lose: no recorded incident of that class.
Lane's lean and the Sim Manager's lean: (b), (c) deferred until an incident fits; step 2 first measures the scoped run's cost on a sample diff before wiring it into the draft run.
Refuter verdict 2: (below)
Refuter verdict 2 (a1b9378681cdcf39d, 12:01 CST): ANOTHER ROUTE (d). Lean (b) fails: PR 4359 did not touch hooks/call_judge.py; the stale row targets "calljudge" (mutate_guard.py:99, :3215-3218), so a target-file-scoped run skips it. (d): on the draft run, for each MUTATIONS row whose suite the touched-tests run ran, its required name must be a substring of some case line the clean run printed (names come out expanded, e.g. test_call_judge.py:622; case lines start PASS/FAIL/ok, mutate_guard.py:5520); else FAIL, or "unknown" when the suite did not run or the row is platform-only. No new suite runs. Gives up: no mutant-kill proof (gap 1 stays for the cost note); heavy-suite renames missed unless the guard trigger run's output is read too. Unknown: whether lane-touched-tests.yml keeps each suite's output for a later step.
Taken 12:01: route (d) as the Sim Manager's pick, not an owner ruling; branch mutant-required-names archived; (a) (c) deferred; cost note for gap 1 after (d).
