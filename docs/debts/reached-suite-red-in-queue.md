# A change that only reaches a suite goes red first in the merge queue

- **What.** A draft run on Linux and Windows skips a test that the change reaches and does not edit, so its red shows first in the merge queue, which drops the pull request. Claude also hit it on pull request 4996: new send guards moved the guard suite's shape variants, the draft run was green, and merge queue run 50548008920 failed. Claude hit it first on pull request 4941: the change moved ready rows in `.github/stamp.json`, one case in `merge/test_lane_lint.py` named an old row, the draft run was green, and merge queue run 50065489133 failed. The selector does link `.github/stamp.json` to that suite (`suites_for_paths`, read 2026-12-19).
- **Where.** `.github/scripts/touched-tests.py`: `REACHED_SUITES` is the one list of reached suites that a draft run still runs, and it has one entry.
- **Decision.** `draft-until-reviewed`, the draft-PR decision: the draft run runs the tests a pull request edits, and a reached test waits for the merge queue (owner, about 15:20 CST Dec 13, 2026). A fix that adds a suite to the list costs draft-run time, so it is the owner's pick.
- **Retire.** None yet. Closes when a diff that moves a ready row runs the case that reads the row before the merge queue.

Seen: 2026-12-19 x2
