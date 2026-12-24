# A commit from a message file, pushed in the same call, skips the Case read

- **What.** `git commit -F <file>` and `git push` in one Bash call pass the push guard whatever the message holds. The guard judges the call before the commit exists, and it cannot read a message file. CI then fails the `Red-run trailer` step, and no later commit can clear a wrong `Case: new` line. Claude hit it on pull request 5685: commit 4206675602 has `Case: new` beside `Red-run: none`, and a new branch had to replace it (pull request 5690). The same push in a later call is refused. A commit in the same call as the read of its own test run has the same cause: on pull request 5692 such a commit said `Verified: ... -> OK` while the run was red, and was amended before the push.
- **Where.** `hooks/guard_merge.py`: `_commit_paragraphs` returns None for `-F <file>`.
- **Decision.** `red-run-trailer-on-test-commits`, items 9 (push time) and 12 (the Case read at push).
- **Retire.** A case in `tests/guard/s43400-red-run-push.py`: a test commit with `-F <file>`, then a push in the same call, is refused, or the file's text is judged.

Seen: 2026-12-24 x1
