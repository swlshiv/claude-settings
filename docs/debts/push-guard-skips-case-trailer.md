# The push guard passes a commit that CI's Case check fails

- **What.** A commit that adds test lines with `Red-run: none` and no `Case:` line passes the guard at commit and push, then fails the `Red-run trailer` step of CI. No later commit can clear it, so the branch cannot go green without new history. Claude hit it on pull request 4996: commit 4ccf602d920, job 156056715436, step `Red-run trailer`.
- **Where.** `lint/check_red_run.py`: `case_findings`, which the push guard now calls too.
- **Decision.** `red-run-trailer-on-test-commits`, the red-run trailer rule.
- **Retire.** A push of a commit with `Red-run: none`, a changed test path and no `Case:` line is refused, shown by a case of section `s43400-red-run-push` in `hooks/test_guard.py`. The case is there. The debt closes on a pull request whose merge queue run holds the guard suite.

Seen: 2026-12-19 x1
