# A Windows lane lint cannot PASS

- **What.** On Windows, a lane lint cannot PASS today, and it does not finish faster than the PR run (35 to 39 min). Five fixture suites fail 18 cases, and two of them are too slow. Every Windows lane hits this in normal work. The silent-undo suite, one of the two slow ones, is cut as of 2026-12-05, and only its share is cut: its 2 Windows errors are fixed (the fixture remote delete, PR 4292), one check run starts 14 git processes, not 26 (PR 4299), and `checks.yml` runs it as 4 shard steps (PR 4391). Measured on this PC, 2026-12-05, beside other lanes: unsharded, alone, 1672 s (main 4a65623535, CPU 90%); the 4 shards at once, 539 to 644 s each, 299 tests (CPU 67% before, 94% after). After the shards, one Windows lane lint ran (the win-lint lane's `merge --lane-lint` on a probe branch, head c7b26b6ba1, cut from main b627eeaa52, which holds the shards; 21:50 to 22:50 CST, 2026-12-05; relayed by Sim Manager, 2026-12-06 00:49 CST). It took 3619.9 s and printed "ci-job did not finish in 3600 s", so its verdict is UNKNOWN, not fail. Other steps, each run alone on a quiet PC by that lane (2026-12-06 00:34 CST): report guard 829.5 s, Glossary 357 s, ruled store 153 s, hook catalog 333 s, stable readers 229 s, compliance probes 1202 s; the role launcher suite (over 1320 s under load) leaves main in a pull request that is queued. That run's own times for the 4 shard steps were not reported. The 3600 s cap on the lane lint is removed (owner ruling `own-lint-bound-c-4115-first`, 00:51 CST Dec 6, 2026, option c). Still open: the compliance probes suite (987 s in one measure, 1202 s in the other, unsharded), the failing cases of the other suites, and the lane-lint author login below.
- **Where.** The lane lint fixture suites listed in note `windows-lint-m1-suites`. Author cause: `is_lane_lint_author` in `merge/merge.py` (lines 1298-1302, constants at 6980-6981) counts a lane-lint PASS only from OWNER, or from MEMBER with the owner's login `shivinate7`. A PC session posts as `ssemwal-cdc`, so its PASS does not count.
- **Decision.** `lanes-run-no-full-ci-job`. The route to a fix is the owner's open question 31, so this debt names no fix.
- **Retire.** Closes when a lane lint on Windows gives PASS on a clean head of main.

## Ruling

Owner, 19:40 CST Dec 3, 2026 (Mac mail e495adbcbf07), on the question "may a PC session post a lane-lint PASS as shivinate7 by a per-command token, with no account switch": "of course it can".

## Scope

The Mac lane relayed these limits with the ruling. They are not the owner's words: per command only, never a machine-wide switch; the lint must still pass first.
