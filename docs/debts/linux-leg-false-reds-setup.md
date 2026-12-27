# Linux leg false reds from setup-dependent suites

- **What.** A suite whose checks.yml job installs setup (npm ci, tsc on PATH, full git history), when a lane touches it, goes red falsely on the draft Linux leg. The ready pass then refuses a lane that cannot fix it.
- **Where.** `.github/scripts/touched-tests.py`, its `LINUX_NEEDS_SETUP` table, and `.github/workflows/lane-touched-tests.yml`. Gaps from the fix check at head 2073708783:
  1. Closed. `lint/test_check_comment_narration.py` is now in `LINUX_NEEDS_SETUP`. Its checks job runs the "Code-check tools" step (`npm ci --prefix actions/code-check/tools`, pinned typescript, bin dir on PATH) before the suite, and its `NEEDS_TSC` does not skip under CI, so a CI=1 run with no tsc fails every tsc case.
  2. Checked, no entry needed. `hooks/test_mutate_ci.py` (checks.yml, checks-rest job). Its checks-rest step runs `npm ci` first, but the suite names no typescript or tsc, and its fixture profiles install nothing from node_modules (`NO_INSTALL`, or a small Python install into a fixture folder). Its Linux run is unverified: it passed on run 47252296145 only.
  3. Closed. `lint/test_touched_tests.py` `test_each_known_setup_suite_is_skipped_on_the_leg_naming_its_setup` pins all four table entries (`LINUX_SETUP_SUITES`): the Linux leg skips each suite, and the skip line names its setup. Deleting an entry goes red. The pin reads the test's own list, so a setup-dependent suite added to neither stays unpinned (that is the open part, below).
  4. Open, cost. `lint/test_check_comment_narration.py` is skipped whole on the draft Linux leg (`.github/scripts/touched-tests.py`, `LINUX_NEEDS_SETUP`). Only `JsTsScan` (class at :738) and `AstroScan` (class at :853) need tsc. The other cases run only in the ready checks job (`.github/workflows/checks.yml:415`).
  5. Open. `lint/test_touched_tests.py` copies the four keys (`LINUX_SETUP_SUITES`), so a row added to `LINUX_NEEDS_SETUP` (`.github/scripts/touched-tests.py`) goes unpinned. Fix: assert the two sets are equal.

  Found later, on 2026-12-24:

  6. Incident, false green. PR 5600 (run 51541452308, job 159291926683) edited `hooks/test_mutate_replay.py`. The draft Linux leg skipped it for want of `npm ci` and stayed green, and the merge queue dropped the pull request at 02:24 CST Dec 24, 2026. Closed for `hooks/test_mutate_replay.py` and `hooks/test_mutate_js.py`: the leg installs for them and runs them.
  7. Open. An edited suite still in `LINUX_NEEDS_SETUP` prints only a skip line, and the draft run stays green. Proposal: print `::warning::` for a skipped suite that the pull request edits.
- **Decision.** `draft-until-reviewed`, the rule that the draft run gets a Linux leg (owner ruling 44b).
- **Retire.** Stays open for setup-dependent suites added later: the table is hand-kept. Closes when the setup-dependent suites no longer depend on a hand-kept table. Gaps 1 to 3 above are closed. Runnable test, not yet written: `lint/test_linux_needs_setup.py`.
