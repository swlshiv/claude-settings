# Linux leg false reds from setup-dependent suites

- **What.** A suite whose checks.yml job installs setup (npm ci, tsc on PATH, full git history), when a lane touches it, goes red falsely on the draft Linux leg. The ready pass then refuses a lane that cannot fix it.
- **Where.** `.github/scripts/touched-tests.py`, its `LINUX_NEEDS_SETUP` table, and `.github/workflows/lane-touched-tests.yml`. Open gaps at head 2073708783, from the fix check:
  1. `lint/test_check_comment_narration.py` is not in `LINUX_NEEDS_SETUP`. checks.yml:414 runs it after tsc is put on PATH. Its `NEEDS_TSC` (test file line 46) does not skip under CI, so a CI=1 run with no tsc fails the suite on every tsc case (the count differs by OS).
  2. `hooks/test_mutate_ci.py` may belong in the table too. checks.yml (about lines 1400-1404) runs it with the same npm ci preamble. Unverified: it passed on run 47252296145.
  3. Pins on the table's entries: `lint/test_touched_tests.py` (lines 827-838) asserts the Linux leg skips `actions/code-check/test_action.py`. The other four entries (`hooks/test_mutate_replay.py`, `hooks/test_mutate_js.py`, `lint/test_zero_case_runs.py`, `lint/test_retired_names.py`) have no test that reads them, so deleting one stays green.
- **Decision.** `draft-until-reviewed`, the rule that the draft run gets a Linux leg (owner ruling 44b).
- **Retire.** Closes when the setup-dependent suites no longer depend on a hand-kept table, and gaps 1 to 3 above are closed. Runnable test, not yet written: `lint/test_linux_needs_setup.py`.
