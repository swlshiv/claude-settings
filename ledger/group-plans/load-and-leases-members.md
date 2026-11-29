# load-and-leases: members

Source: Sonnet audit, 09:03 CST Nov 29 2026, of origin/main 97240a5c and origin/roadmap 38366d1a. The review-round grants for the gh quota PR, own-780-c, own-789-a and own-794-c, are left to the review page.

Purpose: the load brake, machine load, and leases.

Test: a record or ruling belongs here when its subject is one of two things:
- A cap on how much machine, usage or API budget a session may take: load, disk, usage percent, GitHub budget, or a shared box's load.
- A lease or lock held by one session at a time, including the lease on a shared simulator.

## Members

- record: machine-load-brake
- record: usage-brake
- record: lease
- record: gh-api-budget
- record: start-checks-after-call
- record: sim-lease-tool
- record: shared-resource-owner
- record: merge-lock
- ruling: r43
- ruling: load-def-memory-disk-309a
- ruling: load-def-shared-304a
- ruling: sims-load-brake-only
- ruling: sim-reuse-lease-336a
- ruling: sim-drive-needs-lease
- ruling: sim-lease-pid-expiry
- ruling: own-3381-a
- ruling: merge-lock-gitlock-on-mac
