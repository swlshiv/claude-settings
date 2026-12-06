# Hats PR 3b-1: the test author's three questions, and the Sim Manager's lean

The plan is `hats-pr3b-plan.md` in this folder (read it whole). The red tests are on branch
hats-pr3b1 at f10734a273 (base 2bf23539f9, PR 3a).

## The test author's words (af5b0e8d28b66f7b4, 00:43 CST Dec 6), word for word

Input Needed
(a) Deleting the confirm lease arm leaves a lease-only cloud batch runner with no cs-repo tag unable to confirm until 3b-2, which conflicts with 992a. Confirm this pick.
(b) Plan line 48 says a given-back standing lease refuses, but line 46 keeps the roster standing file. Contradiction, not tested.
(c) Whether a later tag voids a lease proof: left as is.

## Owner rulings that govern

- Item 992 = 992a (22:16 CST Dec 5): "ya exactly -- and i mean we can test that in a cloud session and/or add the permission for it, nbd". Earlier on the same item (22:06): "why is cloud so unique that they cant use the same git lease structure we're developing for local?"
- Item 993 = a (22:05): "Coordinator and consultant leases are standing too, with no expiry."
- Item 994 (22:05): "this was intentional, anyone should be able to grab the leases that's the hwole point of hats was to get rid of the rigidity right"
- Item 997 (22:28): "a: one lease"
- Item 999 = a (23:10): go on 3b-1.

## The Sim Manager's lean (a pick, not an owner ruling)

- (a) Do not leave the gap. merge.py is the one lease reader, so the confirm path in merge.py reads the
  lease in 3b-1 too: a lease-only cloud batch runner can confirm in 3b-1. If that needs 3b-2 code, move
  only that read into 3b-1.
- (b) A given-back standing lease refuses. The roster standing file names who may hold a standing
  lease; it is not proof that one holds it. Fix the plan wording at line 46, and have a test pin it.
- (c) Leave as is. A later tag does not void a lease proof (994: anyone grabs; the lease is the proof).

## Ask

Try to refute each lean against the plan and the rulings. Find a simpler route if one exists.
Give one verdict per question: AGREE, or REVISE with the change.

## Refuter a360585664e616065 (opus), 00:52 CST Dec 6: REVISE on all three (summary of its verdicts)

- (a) REVISE: the refusal is in the guard, `_unproved_confirm` (hooks/guard_merge.py:2404-2452), before merge.py runs. Keep the confirm lease arm in 3b-1, widen `(LEASE_BATCH,)` to `_lease_names_for(STANDING_ROLE)` (:2277-2279), plan line 53; delete it in 3b-2 with the cs-repo arm. Flip s13410:391-394 to allow; add the coordinator-lease confirm allow case (plan:95).
- (b) REVISE: the roster does not name who may hold (994: anyone grabs). `read_merge_record` accepts the file for `lane` only; the roster file stops being merge proof; departs from ruling 942. Simpler route: `sync_standing_merge_role` (hooks/own_session.py:423) takes the hat lease instead of writing the file (a second take by the same holder returns `own`, hooks/lease.py:351-363); gives up 942's "no network" at start; cloud lease push unmeasured.
- (c) REVISE: today a later tag voids a lease proof (guard_merge.py:2310, :2446, :2972; s13410:318-322, :420-427, :445). Under 992a a tag must not veto a lease. Drop `not tagged_after` from every lease arm; re-point those cases to allow; guard change, review round.

## Taken (00:53 CST Dec 6)

- (a) and (c): taken as written. The Sim Manager's pick, not an owner ruling.
- (b): goes to the owner (it departs from ruling 942). Until he answers, the tests for (b) stay as they are.
