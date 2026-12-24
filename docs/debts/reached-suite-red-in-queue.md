# A change that only reaches a suite goes red first in the merge queue

- **What.** A draft run on Linux and Windows skips a test that the change reaches and does not edit, so its red shows first in the merge queue, which drops the pull request. Claude hit it on pull request 4941: the change moved ready rows in `.github/stamp.json`, one case in `merge/test_lane_lint.py` named an old row, the draft run was green, and merge queue run 50065489133 failed. The selector does link `.github/stamp.json` to that suite (`suites_for_paths`, read 2026-12-19). The cases of `PreReadyDeclared` now read each row's job from `.github/workflows/checks.yml`, so a moved row no longer breaks them; every other reached test still waits for the merge queue. Claude also hit it on pull request 4996: new send guards moved the guard suite's shape variants, the draft run was green, and merge queue run 50548008920 failed.
- **Where.** `.github/scripts/touched-tests.py`: `REACHED_SUITES` is the one list of reached suites that a draft run still runs.
- **Decision.** `draft-until-reviewed`, the draft-PR decision: the draft run runs the tests a pull request edits, and a reached test waits for the merge queue (owner, about 15:20 CST Dec 13, 2026). The list takes a suite that builds its cases from product code, as a session's pick under his 18:30 CST ruling of that day. Any other reached suite costs draft-run time with no ruling, so it is the owner's pick.
- **Retire.** None yet. Closes when a draft run runs the tests that read a file the diff changes.

Seen: 2026-12-19 x2
