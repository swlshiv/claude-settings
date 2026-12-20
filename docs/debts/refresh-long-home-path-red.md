# The install refresh test fails on a long home path

- **What.** Run 50563930749, a merge-queue run for pull request 5020 (head 82326bba), failed `test_d_a_long_home_path_keeps_staged_names_short_and_links_under_path_max` in the cloud whole refresh suite (job checks-hooks-2): a staged path came out longer than the limit. The pull request's diff holds no file of this test, so the red is outside its own diff. Not rerun on origin/main.
- **Where.** `hooks/test_refresh_whole.py`, class `Refresh`, the install refresh that the test pins.
- **Decision.** `install-hooks-whole` (names stay short under a long home path).
- **Retire.** `hooks/test_refresh_whole.py::Refresh.test_d_a_long_home_path_keeps_staged_names_short_and_links_under_path_max` goes green.

Seen: 2026-12-19 x1
