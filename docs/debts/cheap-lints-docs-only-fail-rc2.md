# cheap-lints FAILs a docs-only diff with no step failing

**What.** `verdict cheap-lints main` prints FAIL with rc=2 on a docs-only diff, and no step fails. The run shows 12 or 13 passes and 5 or 6 steps skipped by CI scope. It is unclear whether a skipped step counts as a pass. Earlier sightings: the notes batch 1 report (PR 4258) and a decision-doc lane's report.

**Where.** `bin/cheap-lints` and the verdict it prints. Its test file is `lint/test_cheap_lints.py`.

**Decision.** `lanes-run-no-full-ci-job` (lanes run the lint steps through cheap-lints).

**Retire.** A case in `lint/test_cheap_lints.py` runs a docs-only diff whose steps all pass or skip, and expects PASS. The fix makes the verdict read PASS there.

Seen: 2026-12-03 x2
