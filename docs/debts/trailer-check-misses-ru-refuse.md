# The trailer check cannot see cases registered through a helper

**What.** The CI trailer check reads only the cases written in the usual form. It cannot see a case registered through the helper `ru_refuse(`, so a case of that kind passes the check unseen.

**Where.** `lint/rule_audit.py`, `citation_problem`, and the trailer check that reads test cases.

**Decision.** `red-run-trailer-on-test-commits`, the trailer on test commits.

**Retire.** A case registered through `ru_refuse(` is read by the trailer check. The case that shows it is in `lint/test_rule_audit.py`.

Seen: 2026-12-12 x1
