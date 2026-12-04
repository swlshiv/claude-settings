# cheap-lints exits 2 on a docs-only diff, and verdict prints that as FAIL

**What.** On a docs-only diff, CI's scope skips six ready checks. `bin/cheap-lints` counts a skipped check as not pass, so it exits 2, which its header documents as "unknown". `verdict cheap-lints main` prints that exit as FAIL rc=2. No check fails. Whether a skipped check should count as pass is not decided. Earlier sightings: the notes batch 1 report (PR 4258) and a decision-doc lane's report.

**Where.** `bin/cheap-lints`, the exit rule at the end of `main`, which returns 2 for any row that is not pass. Its test file is `lint/test_cheap_lints.py`. The FAIL label is the verdict wrapper's, outside this repo.

**Decision.** `lanes-run-no-full-ci-job` (the decision that lists the ready checks cheap-lints runs).

**Retire.** A case in `lint/test_cheap_lints.py` runs a docs-only diff and expects the exit that the owner's rule on skipped checks gives. The verdict label then matches cheap-lints' documented exit.

Seen: 2026-12-03 x3
