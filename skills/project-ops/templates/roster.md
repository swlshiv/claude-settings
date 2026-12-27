## Standing sessions

The roster is derived, not written. A standing session appears in it when it takes its hat lease with `lease take <hat>` (coordinator, triage or consultant): the lease record names the session id, and the session-start roster print reads the lease refs. A session that has not taken its lease is not on the roster. Any other role has no row: a resource manager's `resource-manager` lease is read by the load brake only. Only a give back or the owner's lift ends a lease.

No row is written by hand here. A lane brief names a role or a slug, never a session id; the lane reads the id from the roster print or from its own list_sessions read. Lanes are not on the roster. The coordinator holds lane state.
