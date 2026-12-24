# The push guard passes a commit that CI's Case check fails

- **What.** A commit that adds test lines with `Red-run: none` and no `Case:` line, or with `Case: new`, passes the guard at commit and push, then fails the `Red-run trailer` step of CI. No later commit can clear it, so the branch cannot go green without new history. Claude hit it on pull request 4996: commit 4ccf602d920, job 156056715436, step `Red-run trailer`.
- **Where.** `lint/check_red_run.py`: `judge`, which the push guard calls, never reads a `Case:` line; only the command line run does.
- **Decision.** `red-run-trailer-on-test-commits`, the red-run trailer rule.
- **Retire.** A push of a commit with `Red-run: none`, a changed test path and no `Case:` line is refused, shown by a case in `tests/guard/s43400-red-run-push.py`.

Seen: 2026-12-24 x2 (latest: commit 4206675602: `Case: new` beside `Red-run: none`)
