# Lane `lane/test-pick-fair`, last part: the child parts, and two cases

Read briefs/common.md and briefs/test-pick.md first. The builder's work is on the branch, with main merged in. What is left sits in files that only a test-author edits (decision `builders-cannot-edit-tests`): hooks/mutate_guard.py, hooks/mutate_shared.py and the suites.

1. **Land the patch** /tmp/claude-0/s/536499221305/scratchpad/tp/mutate-profiles.patch (150 lines: `REPLAY_PROFILES` parts marked `pick_only`, and the skip in `replay_profile`). Read it as a review first. Do not land it blindly:
   - Each `tests` regex of a `pick_only` part names tests that the child really has, and each such test runs in a job of the child's CI. Read it from the clones: /home/user/swlshiv/mailaudit, /home/user/home, /home/user/degen, /home/user/ios-adblock (`git -C <clone> ls-tree -r --name-only origin/main`). A test that no CI job runs is not a test the pick may name: leave it out and report it.
   - The comment on `pick_only` sits between two comments. Put it so that each comment stands on its own subject.
   - mailaudit and degen become a profile with `parts`. Every reader that takes a flat profile must take them: `replay_profile`, `--known-defects`, `--profile`, `actions/mutation-report`, `actions/touched-tests`, `merge/merge_lane_lint.py` (`run_shared_touched`), pick_check.py. A `pick_only` part has no `argv`, `classify` or `install`, so a reader that indexes one of them would crash. Show with one case that `--known-defects` on a child with a `pick_only` part still runs, when no case shows it.
   - PR 5823 (branch lane/picker-all-line, another session) changes `_select_suites` and `_replay_in` in hooks/mutate_shared.py. Touch neither.
2. **CheckedElsewhere** in skills/ci-hygiene/tests/test_test_pick_check.py uses a `.gitignore` as a path that no rule covers. A `.gitignore` is excused now (point 2 of the brief). Give the case another path that still needs a test, so that it proves what it proved.
3. **A case for the skip in `picked_suites`** (actions/touched-tests/touched_tests.py, suite actions/touched-tests/test_action.py): a change that edits a test of a `pick_only` part and a test of a normal part runs the second and names the first as not run. Red on main's form of the function: take the `pick_only` line out in a scratch copy to show it.

The `ci` probe of lint/compliance_probes.py is out of scope: its own readers of a repo's jobs do not use the profile's parts.

Commits: each commit that adds test lines carries `Case:` and `Red-run:` lines with a run you made (read git log of this branch for the form). Never use `ci-pending`. Commit and push in two separate calls.
