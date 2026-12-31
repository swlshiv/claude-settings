# A ready pull request runs marked Windows tests in its guard and merge slices

## The ruling

Question: which Windows tests do a ready pull request and a merge queue run?

Ruling: owner, 2026-11-24 21:19 CST, on "a ready PR runs only Windows-marked tests, full Windows suites daily": "approved with B done afterwards". B is an audit that marks every test that touches a Windows-only branch.

Ruling: owner, 2026-11-24 22:27 CST, on landing the cut before the fix that keeps a red daily visible: "that's fine, no work is currently occuring on windows, and the time savings would come now".

Ruling: owner, 2026-12-21 15:08 CST: lifts the Dec 13 limit, which barred any change to a Windows shard count or to which Windows shards the queue runs. His words: "Remove this fence." The words name no option for the queue's run.

The slice steps sit inside the two base Windows jobs, and no new job is added. This is the consultant's pick, not owner-typed, with no time recorded. The owner may reverse it.

## Reading of the ruling

The owner's words (21:19 CST Nov 24 2026) are "a ready PR runs only Windows-marked tests". This cut applies those words to the guard and merge shards, where the measured time is. Sixteen of the seventeen flag-gated Windows jobs keep their full suite when a PR touches the files they test. In the other one, `checks-windows-merge`, only its two launcher steps run whole; its git-half suite runs as the slice. That narrower reading is the consultant's pick (23:35 CST Nov 24 2026, undoable). It departs from the plain words. The owner has not confirmed it.

## What runs now

- A ready pull request starts 23 Windows jobs. The 23 are `checks-windows`, `pointer-windows`, `checks-windows-guard`, `checks-windows-guard-6` to `checks-windows-guard-8`, `checks-windows-merge`, `checks-windows-merge-state`, `checks-windows-merge-reads`, `checks-windows-rest`, `checks-windows-rest-2` to `checks-windows-rest-9`, `checks-windows-sweep`, `checks-windows-sweep-2`, `checks-windows-sweep-3`, `checks-windows-sweep-mutation` and `checks-windows-sweep-mutation-b`. The Stop-hook guard suite (three shards) and the session start suite (two shards) run inside `checks-windows-rest-5` to `checks-windows-rest-7`. The suite steps of `checks-windows-merge-state` and `checks-windows-merge-reads` are off on a pull request: they hold no Windows-marked case. On a base with a merge queue rule, a ready pull request starts none of them and the queue's run starts them (`pr_full` in `.github/scripts/ci-scope.sh`).
- On a ready pull request, base job `checks-windows-guard` runs the step "Guard fixture suite (Windows slice)", with `GUARD_TESTS=windows-slice`. It needs the scope flag `windows_guard`. A merge queue run does not run this step.
- On a ready pull request or a merge queue run, base job `checks-windows-merge` runs the step "Merge tool git-half fixture suite (Windows slice)", with `MERGE_TESTS=windows-slice`. It needs the scope flag `checks_windows_merge`. On a queue run it also needs the `code` flag.
- The slice runs only the tests marked for Windows. On a merge queue run, base job `checks-windows-guard` runs its "Guard fixture suite (shard 1 of 20)" step whole, when its scope flag is set. On a schedule or a dispatch, that step runs too, and the merge job runs "Merge tool git-half fixture suite (shard 1 of 10)" whole. That merge step does not run on a ready pull request or a queue run. The merge job's two launcher suites (`merge/test_launch.py` and `merge/test_cmd.py`) run whole on both, when the merge job runs and `checks_windows_merge` is set. A queue run also runs, in the three merge jobs, the whole files that `QUEUE_WHOLE_FILES` in `lint/test_windows_split.py` names, and shard 1 of 10 of the prose judge and main-run suites, when `checks_windows_merge` and `code` are set.
- Seventeen flag-gated Windows jobs run their full suite on a ready pull request when their scope flag is set, that is, when the pull request touches files they test: `pointer-windows`, `checks-windows`, `checks-windows-sweep`, `checks-windows-sweep-2`, `checks-windows-sweep-3`, `checks-windows-sweep-mutation`, `checks-windows-sweep-mutation-b`, `checks-windows-rest` and `checks-windows-rest-2` to `checks-windows-rest-9`, and `checks-windows-merge` for its two launcher steps, "Merge launcher fixture suite" and "Merge launcher fixture suite (merge.cmd)".
- The 13 full shard jobs, `checks-windows-guard-2` to `-5` and `checks-windows-merge-2` to `-10`, run on the daily schedule and on manual dispatch only. They are not in the `needs` of `all-jobs-passed`. `ci-done` still needs them.
- The merge queue's fifth of the Windows guard suite runs in four jobs, so it ends sooner: `checks-windows-guard` (`GUARD_SHARD` 1/20) and `checks-windows-guard-6`, `-7` and `-8` (`GUARD_SHARD` 6/20, 11/20 and 16/20). Those three start where `checks-windows-guard` starts. Their suite step runs on a merge_group, a schedule and a dispatch. On a ready pull request they start and skip that step, and they run no slice. `all-jobs-passed` needs them. Each of the four runs one process per CPU (decision `ci-job-caps`, the guard fixture shards); the slice stays one process. Source: the owner's ask to shard more on every run kind, 14:55 CST Dec 21 2026; the split is the session's pick.

## The cost removed

- Measure: Windows was 62.8% of job-seconds on run 45526976959. Each Windows shard ran 956 to 1,396 s on that run. The lane read these figures; they were not re-read for this record.
- Unmeasured: the slice steps' own time. The lane's first PR run measures it.

## The accepted risk

A Windows-only break in an unmarked guard or git-half test now reaches main. A ready pull request does not run it, and a merge queue run does not run it either, except where it sits in guard shard 1, 6, 11 or 16 of 20. So an unmarked git-half test in shard 1 of 10 first shows in the daily run (or a manual run). An unmarked guard test outside those four guard shards also first shows there.

## What narrows it

- The daily run runs every Windows shard, marked and unmarked tests alike.
- A ready pull request on a base with no merge queue runs every Windows-marked test in the guard and merge slices. On a base with a merge queue, a ready pull request runs none of these jobs, and its queue run runs the marked merge tests. The guard slice runs on no queue run.

## What does not narrow it yet

- The marking audit judged 130 cases: 67 guard, 59 merge, and 4 merge-skip-by-nature cases marked today. It did not judge 638 more: 261 guard and 377 merge. Count: `grep -v '^#' claude-settings-windows-unmarked-cases.tsv | cut -f1,6 | sort | uniq -c`, run on the audit file, which sits outside this repo. The slice stays incomplete until the marking build lands. Debt `windows-slice-marks-incomplete`.
- 82 of 1,948 distinct guard log checks carry the Windows flag. Measured at commit b731279b501 by importing `hooks/test_guard.py` and counting `WINDOWS_CHECKERS` against `LOG_CHECKS`. The set is 18 checks listed by hand in `tests/guard/s40805-role-model.py`, plus the fail-closed set (48), the load-brake set (13) and three override checks, added by `WINDOWS_CHECKERS.update`.
- A red daily on a Windows shard that left the rollup is shown to the next merge: the red-main read takes the scheduled runs as their own list (`push-skip-on-proven-tree`, Risk C). Reverting a merge does not clear that red. Debt `red-daily-not-yet-visible`.

## Departs from

- The plain words of the 21:19 CST Nov 24 ruling. Sixteen flag-gated Windows jobs still run whole on a ready PR that touches their files. The merge job's two launcher steps also run whole.
- Decision `ci-cut-in-steps`, rule R4a, as it stood on main: Windows shards on a pull request ran under their scope flag. Now the 13 shard jobs do not run on a pull request.
- The full Windows shards on a ready pull request, from roadmap step R62. Its record lives on the roadmap branch, not on main.

Kind: process
Home: .github/workflows/checks.yml
