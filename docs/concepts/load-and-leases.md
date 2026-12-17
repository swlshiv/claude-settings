# Concept: load-and-leases

Load and leases covers the caps on how much machine, usage or API budget a session may take, and the leases and locks that one session holds at a time. The caps are load, disk, usage percent, GitHub budget, and the load of a shared box. The leases include the lease on a shared simulator. Each ruling or record that governs one of these is a member below: a ruling by its id in the ruled store, a record by its slug. The rulings list is not kept here. CI writes it to the branch `pages`: `git show origin/pages:docs/concepts/load-and-leases.md`.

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
<!-- concept-rulings:end -->
