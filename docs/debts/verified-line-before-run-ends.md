# A commit can state its test run's verdict before the run ends

- **What.** A commit in the same call as the read of its own test run writes its `Verified:` line before the run ends: on pull request 5692 such a commit said `Verified: ... -> OK` while the run was red, and was amended before the push.
- **Where.** The commit's `Verified:` line, which `lint/check_red_run.py` reads for presence only.
- **Decision.** `verified-trailer`, the line that names the command that proved a commit.
- **Retire.** A case in `hooks/test_guard.py`: a commit whose `Verified:` line names a run that the same call makes is refused.

Seen: 2026-12-24 x1
