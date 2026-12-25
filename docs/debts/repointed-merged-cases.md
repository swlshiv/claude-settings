# A test-author can re-point another lane's merged cases with no ruling

**What.** A build brief on pull request 5766 made a test writer re-point the cases that pull request 5747 had already merged. Those cases cover a machine message with no title line. The re-pointed cases expect a new machine line. No owner ruling covered that change. Review passed it, because the cases were re-pointed, not dropped. The lane that caught it measured the line's length before merge. No check reads one lane's re-pointing of another merged lane's cases. A lane reported it on 2026-12-24. Rule `outcomes-grant-covers-named-act` says a ruling covers each test that expects exactly what it ruled out. No ruling covered this one.

**Where.** `role_offences` in `hooks/guard_paths.py`. For the test-author role, a test path passes. So a change to one is neither refused nor logged (`author-diff`). Only review reads it.

**Decision.** `builders-cannot-edit-tests` (who may change test content: a test-author, never a builder). It names no check for a test-author who re-points a case that a merged lane wrote.

**Retire.** Not built. It closes when a check reads a test-author's change to a case that an earlier merged lane wrote. The check logs the change unless an owner ruling covers the new expectation. Its red case: a test-author's commit re-points a merged case with no ruling, and the check logs it. Its green case: the same re-point with a ruling that names it passes. No runnable test file exists yet.

Seen: 2026-12-24 x1
