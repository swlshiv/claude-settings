# Child repo CI run states are unmeasured

**What.** No one has read whether the latest CI runs of the child repos are green. The handoff asks this, and no reading exists. Whether `checks.yml` and cheap-lints run the full audit is also unmeasured (see note `p4-audit-run-unconfirmed`).

**Where.** The CI runs of each child repo.

**Decision.** `none`.

**Retire.** Closed when a read records the green or red state of the latest run in each child repo. No test file yet.
