# The arbiter cannot prove the merge role

**What.** Owner pick c (waiting-page item 867, 2026-11-15 11:37 CST) lets the arbiter merge under the standing merge role. A session proves that role by a hat lease, and no hat lease names the arbiter. The guard reads no session tag. So its merge is refused, which is the safe side, and the pick does not take effect.

**Where.** `STANDING_HATS` in `hooks/lease.py`, read as `STANDING_HOLDERS` by `_lease_names_for` in `hooks/guard_merge.py`, for the confirm arm (`_unproved_confirm`). `merge/merge.py` reads `STANDING_HATS` too.

**Decision.** `session-tiers` (session roles), its standing merge role sub-bullets, the Arbiter follow-up bullet.

**Retire.** Add a hat lease for the arbiter to `STANDING_HATS`, and rewrite the Arbiter follow-up bullet in place. The case that closes it is in `hooks/test_guard.py`: a `merge N --confirm` from a session that holds the arbiter's lease passes, and one from a session with no lease and no lane branch is refused.
