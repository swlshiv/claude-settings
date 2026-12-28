# A child with a queue can run its whole suite twice

- **What.** A child with a merge queue that runs its whole suite on the ready run and again in the queue, with no `queue-scope`, reads `queue-ready: pass`.
- **Where.** `actions/queue-scope`; item `queue-ready` of strict group `ci`.
- **Decision.** `child-ci-split` (a child repo splits its CI the way claude-settings does).
- **Retire.** Strict misses a heavy job that a queued child runs on both runs. A case in `lint/test_compliance_probes.py` shows the breach red.
