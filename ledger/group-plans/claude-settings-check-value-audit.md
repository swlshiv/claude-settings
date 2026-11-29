# checks workflow: what each job caught, 14-day view

Window actually read: 2500 `pull_request` runs of workflow `checks`, 11-15 12:37 to 11-23 23:02 CT (8.4 days). Cap that hit: 2,500-run cap. Runs that exist in the 14-day window (sum of one-day slice totals from the API): 7063. Runs whose job list failed to load: 0. Runs with more than 100 jobs (list cut at 100): 0. Job executions read: 88000. API calls made by the script: 190. Budget floor hits: 0.
Run conclusions: {None: 4, 'success': 1912, 'cancelled': 482, 'failure': 98, 'skipped': 4}. Cancelled job minutes (not in total min): 29907.

Method: gh api only, one job-list call per run (filter=all, all attempts). Runs are listed in one-day slices (the API caps one query at 1,000 results). Red = failure or timed_out; cancelled and skipped are not reds and not in counts or durations. Duration = completed_at minus started_at of completed jobs (success, failure, timed_out). Heads per branch are ordered by first run created_at. Red then green (rtg) = a red on a head with no later green on that same head, followed by a success of the same job on a later head of the same branch. Rerun = red then green on the same head. Product catches = rtg events whose next non-merge head changed a product path (sampled events confirmed against the commit range; the others use the tip commit's file list only). Shards fold only on a trailing -N; -b and -c suffixes stay separate. Rollups (all-jobs-passed, ci-done) repeat other jobs' reds and have no catch of their own.

## Per job family (shards folded), sorted by total minutes

| job | execs | reds | red then green, same head (rerun) | red then green, later head | red never green | last red (CT) | median min | p90 min | total min | cancelled min | red-then-green per 1,000 min | product catches per 1,000 min | what good looks like |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| checks-windows-merge (10 shards) | 1914 | 155 | 0 | 81 | 74 | 11-23 16:16 | 26.2 | 34.4 | 49998.0 | 7798 | 1.62 | 0.28 | costs 49998 min; good = product catches; here 14 product of 81 red then green |
| checks-windows-guard (5 shards) | 1133 | 51 | 0 | 44 | 7 | 11-23 02:26 | 27.7 | 34.5 | 30040.6 | 4995 | 1.46 | 0.40 | costs 30041 min; good = product catches; here 12 product of 44 red then green |
| checks-windows-rest (2 shards) | 759 | 5 | 0 | 5 | 0 | 11-22 07:41 | 17.6 | 31.1 | 15529.1 | 2672 | 0.32 | 0.26 | costs 15529 min; good = product catches; here 4 product of 5 red then green |
| checks-guard (4 shards) | 836 | 20 | 0 | 16 | 4 | 11-23 02:11 | 17.3 | 23.3 | 12435.8 | 1764 | 1.29 | 0.72 | costs 12436 min; good = product catches; here 9 product of 16 red then green |
| checks-install-checkout (3 shards) | 436 | 23 | 1 | 13 | 9 | 11-23 16:57 | 21.5 | 27.9 | 8414.8 | 761 | 1.54 | 0.36 | costs 8415 min; good = product catches; here 3 product of 13 red then green |
| checks | 414 | 95 | 0 | 51 | 43 | 11-23 18:04 | 20.6 | 27.6 | 8325.8 | 501 | 6.13 | 2.40 | costs 8326 min; good = product catches; here 20 product of 51 red then green |
| checks-hooks | 409 | 6 | 0 | 6 | 0 | 11-22 07:36 | 18.5 | 24.8 | 7422.0 | 655 | 0.81 | 0.54 | costs 7422 min; good = product catches; here 4 product of 6 red then green |
| checks-rest | 426 | 23 | 0 | 17 | 5 | 11-23 22:46 | 13.8 | 18.1 | 5822.2 | 490 | 2.92 | 0.52 | costs 5822 min; good = product catches; here 3 product of 17 red then green |
| checks-mutate-guard | 398 | 28 | 0 | 14 | 14 | 11-23 22:56 | 14.5 | 27.1 | 5362.0 | 1248 | 2.61 | 0.37 | costs 5362 min; good = product catches; here 2 product of 14 red then green |
| checks-mutate-guard-b | 407 | 26 | 0 | 16 | 10 | 11-21 09:36 | 11.6 | 23.7 | 4761.5 | 929 | 3.36 | 0.42 | costs 4762 min; good = product catches; here 2 product of 16 red then green |
| checks-merge-git | 426 | 35 | 0 | 24 | 11 | 11-23 22:18 | 11.7 | 15.8 | 4684.5 | 494 | 5.12 | 0.64 | costs 4685 min; good = product catches; here 3 product of 24 red then green |
| checks-windows-sweep | 413 | 6 | 1 | 3 | 2 | 11-18 22:05 | 12.8 | 16.6 | 4078.2 | 613 | 0.74 | 0.00 | costs 4078 min; good = product catches; here 0 product of 3 red then green |
| checks-mutate-guard-c | 403 | 25 | 0 | 12 | 13 | 11-23 22:49 | 10.2 | 18.6 | 3992.2 | 1065 | 3.01 | 0.25 | costs 3992 min; good = product catches; here 1 product of 12 red then green |
| checks-merge-install | 441 | 2 | 0 | 2 | 0 | 11-19 17:18 | 6.9 | 8.8 | 2885.5 | 236 | 0.69 | 0.35 | costs 2886 min; good = product catches; here 1 product of 2 red then green |
| checks-waiting-page | 439 | 5 | 0 | 5 | 0 | 11-17 09:18 | 5.7 | 7.2 | 1761.3 | 377 | 2.84 | 0.00 | costs 1761 min; good = product catches; here 0 product of 5 red then green |
| shell-macos | 34 | 2 | 0 | 1 | 1 | 11-15 16:52 | 44.7 | 48.1 | 1461.5 | 197 | 0.68 | 0.00 | costs 1462 min; good = product catches; here 0 product of 1 red then green |
| checks-macos | 42 | 0 | 0 | 0 | 0 | - | 24.6 | 27.6 | 990.1 | 271 | 0.00 | 0.00 | costs 990 min; good = product catches; here 0 product of 0 red then green |
| pointer-windows | 449 | 0 | 0 | 0 | 0 | - | 0.1 | 6.3 | 981.3 | 354 | 0.00 | 0.00 | costs 981 min; good = product catches; here 0 product of 0 red then green |
| checks-shoot | 445 | 0 | 0 | 0 | 0 | - | 2.9 | 3.8 | 943.5 | 453 | 0.00 | 0.00 | costs 943 min; good = product catches; here 0 product of 0 red then green |
| checks-windows | 441 | 0 | 0 | 0 | 0 | - | 1.4 | 3.3 | 738.6 | 512 | 0.00 | 0.00 | costs 739 min; good = product catches; here 0 product of 0 red then green |
| checks-macos-b | 44 | 1 | 0 | 0 | 1 | 11-16 11:47 | 11.8 | 13.0 | 518.9 | 209 | 0.00 | 0.00 | costs 519 min; good = product catches; here 0 product of 0 red then green |
| scope | 487 | 0 | 0 | 0 | 0 | - | 0.8 | 0.9 | 362.9 | 77 | 0.00 | 0.00 | costs 363 min; good = product catches; here 0 product of 0 red then green |
| push-skip | 2249 | 0 | 0 | 0 | 0 | - | 0.1 | 0.1 | 199.2 | 1388 | 0.00 | 0.00 | costs 199 min; good = product catches; here 0 product of 0 red then green |
| nightly-skip | 2257 | 0 | 0 | 0 | 0 | - | 0.1 | 0.1 | 117.8 | 1339 | 0.00 | 0.00 | costs 118 min; good = product catches; here 0 product of 0 red then green |
| all-jobs-passed | 530 | 307 | 4 | 129 | 170 | 11-23 23:03 | 0.1 | 0.2 | 80.9 | 0 | 1593.90 | 0.00 | rollup: its reds repeat other jobs' reds; good = near-zero cost, no catch of its own |
| ci-done | 322 | 0 | 0 | 0 | 0 | - | 0.1 | 0.2 | 53.9 | 44 | 0.00 | 0.00 | rollup: its reds repeat other jobs' reds; good = near-zero cost, no catch of its own |
| mutation-report | 451 | 0 | 0 | 0 | 0 | - | 0.1 | 0.1 | 41.0 | 463 | 0.00 | 0.00 | costs 41 min; good = product catches; here 0 product of 0 red then green |
| waiting page suite (${{ matrix.leg }}) | 0 | 0 | 0 | 0 | 0 | - | 0.0 | 0.0 | 0.0 | 0 | 0.00 | 0.00 | cheap; good = stays near zero cost |

## Per job name (every shard), sorted by total minutes

| job | execs | reds | red then green, same head (rerun) | red then green, later head | red never green | last red (CT) | median min | p90 min | total min | cancelled min | red-then-green per 1,000 min | product catches per 1,000 min | what good looks like |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| checks-windows-merge | 369 | 23 | 0 | 17 | 6 | 11-21 00:39 | 28.1 | 37.4 | 10319.8 | 1495 | 1.65 | 0.10 | costs 10320 min; good = product catches; here 1 product of 17 red then green |
| checks-windows-guard-2 | 378 | 17 | 0 | 15 | 2 | 11-23 02:24 | 27.6 | 34.4 | 10089.6 | 1477 | 1.49 | 0.40 | costs 10090 min; good = product catches; here 4 product of 15 red then green |
| checks-windows-guard | 373 | 16 | 0 | 13 | 3 | 11-23 02:26 | 28.4 | 34.8 | 9950.0 | 1633 | 1.31 | 0.40 | costs 9950 min; good = product catches; here 4 product of 13 red then green |
| checks-windows-merge-5 | 373 | 23 | 0 | 13 | 10 | 11-21 16:18 | 26.2 | 33.4 | 9896.6 | 1556 | 1.31 | 0.20 | costs 9897 min; good = product catches; here 2 product of 13 red then green |
| checks-windows-merge-3 | 375 | 44 | 0 | 21 | 23 | 11-23 16:16 | 26.2 | 34.0 | 9884.6 | 1518 | 2.12 | 0.51 | costs 9885 min; good = product catches; here 5 product of 21 red then green |
| checks-windows-merge-2 | 372 | 35 | 0 | 20 | 15 | 11-22 04:45 | 26.2 | 34.6 | 9793.7 | 1544 | 2.04 | 0.51 | costs 9794 min; good = product catches; here 5 product of 20 red then green |
| checks-windows-rest-2 | 363 | 3 | 0 | 3 | 0 | 11-22 07:41 | 27.4 | 31.9 | 9780.0 | 1632 | 0.31 | 0.20 | costs 9780 min; good = product catches; here 2 product of 3 red then green |
| checks-windows-guard-3 | 362 | 18 | 0 | 16 | 2 | 11-23 02:18 | 27.6 | 34.9 | 9612.5 | 1818 | 1.66 | 0.42 | costs 9612 min; good = product catches; here 4 product of 16 red then green |
| checks-windows-merge-4 | 367 | 30 | 0 | 10 | 20 | 11-22 02:30 | 25.4 | 35.4 | 9434.8 | 1608 | 1.06 | 0.11 | costs 9435 min; good = product catches; here 1 product of 10 red then green |
| checks | 414 | 95 | 0 | 51 | 43 | 11-23 18:04 | 20.6 | 27.6 | 8325.8 | 501 | 6.13 | 2.40 | costs 8326 min; good = product catches; here 20 product of 51 red then green |
| checks-install-checkout | 407 | 23 | 1 | 13 | 9 | 11-23 16:57 | 22.0 | 28.1 | 8176.4 | 761 | 1.59 | 0.37 | costs 8176 min; good = product catches; here 3 product of 13 red then green |
| checks-hooks | 409 | 6 | 0 | 6 | 0 | 11-22 07:36 | 18.5 | 24.8 | 7422.0 | 655 | 0.81 | 0.54 | costs 7422 min; good = product catches; here 4 product of 6 red then green |
| checks-guard | 407 | 9 | 0 | 7 | 2 | 11-23 02:11 | 17.4 | 23.5 | 6091.8 | 803 | 1.15 | 0.66 | costs 6092 min; good = product catches; here 4 product of 7 red then green |
| checks-guard-2 | 404 | 11 | 0 | 9 | 2 | 11-23 02:11 | 17.7 | 23.5 | 6086.6 | 937 | 1.48 | 0.82 | costs 6087 min; good = product catches; here 5 product of 9 red then green |
| checks-rest | 426 | 23 | 0 | 17 | 5 | 11-23 22:46 | 13.8 | 18.1 | 5822.2 | 490 | 2.92 | 0.52 | costs 5822 min; good = product catches; here 3 product of 17 red then green |
| checks-windows-rest | 396 | 2 | 0 | 2 | 0 | 11-21 02:21 | 14.6 | 17.5 | 5749.2 | 1040 | 0.35 | 0.35 | costs 5749 min; good = product catches; here 2 product of 2 red then green |
| checks-mutate-guard | 398 | 28 | 0 | 14 | 14 | 11-23 22:56 | 14.5 | 27.1 | 5362.0 | 1248 | 2.61 | 0.37 | costs 5362 min; good = product catches; here 2 product of 14 red then green |
| checks-mutate-guard-b | 407 | 26 | 0 | 16 | 10 | 11-21 09:36 | 11.6 | 23.7 | 4761.5 | 929 | 3.36 | 0.42 | costs 4762 min; good = product catches; here 2 product of 16 red then green |
| checks-merge-git | 426 | 35 | 0 | 24 | 11 | 11-23 22:18 | 11.7 | 15.8 | 4684.5 | 494 | 5.12 | 0.64 | costs 4685 min; good = product catches; here 3 product of 24 red then green |
| checks-windows-sweep | 413 | 6 | 1 | 3 | 2 | 11-18 22:05 | 12.8 | 16.6 | 4078.2 | 613 | 0.74 | 0.00 | costs 4078 min; good = product catches; here 0 product of 3 red then green |
| checks-mutate-guard-c | 403 | 25 | 0 | 12 | 13 | 11-23 22:49 | 10.2 | 18.6 | 3992.2 | 1065 | 3.01 | 0.25 | costs 3992 min; good = product catches; here 1 product of 12 red then green |
| checks-merge-install | 441 | 2 | 0 | 2 | 0 | 11-19 17:18 | 6.9 | 8.8 | 2885.5 | 236 | 0.69 | 0.35 | costs 2886 min; good = product catches; here 1 product of 2 red then green |
| checks-waiting-page | 439 | 5 | 0 | 5 | 0 | 11-17 09:18 | 5.7 | 7.2 | 1761.3 | 377 | 2.84 | 0.00 | costs 1761 min; good = product catches; here 0 product of 5 red then green |
| shell-macos | 34 | 2 | 0 | 1 | 1 | 11-15 16:52 | 44.7 | 48.1 | 1461.5 | 197 | 0.68 | 0.00 | costs 1462 min; good = product catches; here 0 product of 1 red then green |
| checks-macos | 42 | 0 | 0 | 0 | 0 | - | 24.6 | 27.6 | 990.1 | 271 | 0.00 | 0.00 | costs 990 min; good = product catches; here 0 product of 0 red then green |
| pointer-windows | 449 | 0 | 0 | 0 | 0 | - | 0.1 | 6.3 | 981.3 | 354 | 0.00 | 0.00 | costs 981 min; good = product catches; here 0 product of 0 red then green |
| checks-shoot | 445 | 0 | 0 | 0 | 0 | - | 2.9 | 3.8 | 943.5 | 453 | 0.00 | 0.00 | costs 943 min; good = product catches; here 0 product of 0 red then green |
| checks-windows | 441 | 0 | 0 | 0 | 0 | - | 1.4 | 3.3 | 738.6 | 512 | 0.00 | 0.00 | costs 739 min; good = product catches; here 0 product of 0 red then green |
| checks-macos-b | 44 | 1 | 0 | 0 | 1 | 11-16 11:47 | 11.8 | 13.0 | 518.9 | 209 | 0.00 | 0.00 | costs 519 min; good = product catches; here 0 product of 0 red then green |
| scope | 487 | 0 | 0 | 0 | 0 | - | 0.8 | 0.9 | 362.9 | 77 | 0.00 | 0.00 | costs 363 min; good = product catches; here 0 product of 0 red then green |
| push-skip | 2249 | 0 | 0 | 0 | 0 | - | 0.1 | 0.1 | 199.2 | 1388 | 0.00 | 0.00 | costs 199 min; good = product catches; here 0 product of 0 red then green |
| checks-windows-guard-4 | 10 | 0 | 0 | 0 | 0 | - | 22.2 | 23.6 | 196.2 | 42 | 0.00 | 0.00 | costs 196 min; good = product catches; here 0 product of 0 red then green |
| checks-windows-guard-5 | 10 | 0 | 0 | 0 | 0 | - | 19.9 | 24.6 | 192.3 | 24 | 0.00 | 0.00 | costs 192 min; good = product catches; here 0 product of 0 red then green |
| checks-windows-merge-6 | 13 | 0 | 0 | 0 | 0 | - | 14.9 | 19.4 | 145.9 | 0 | 0.00 | 0.00 | costs 146 min; good = product catches; here 0 product of 0 red then green |
| checks-windows-merge-8 | 12 | 0 | 0 | 0 | 0 | - | 18.4 | 21.5 | 145.3 | 13 | 0.00 | 0.00 | costs 145 min; good = product catches; here 0 product of 0 red then green |
| checks-install-checkout-2 | 15 | 0 | 0 | 0 | 0 | - | 9.9 | 10.9 | 135.3 | 0 | 0.00 | 0.00 | costs 135 min; good = product catches; here 0 product of 0 red then green |
| checks-guard-4 | 13 | 0 | 0 | 0 | 0 | - | 11.6 | 14.3 | 134.1 | 1 | 0.00 | 0.00 | costs 134 min; good = product catches; here 0 product of 0 red then green |
| checks-windows-merge-10 | 11 | 0 | 0 | 0 | 0 | - | 13.8 | 21.6 | 134.0 | 27 | 0.00 | 0.00 | costs 134 min; good = product catches; here 0 product of 0 red then green |
| checks-windows-merge-7 | 12 | 0 | 0 | 0 | 0 | - | 13.4 | 19.5 | 127.4 | 11 | 0.00 | 0.00 | costs 127 min; good = product catches; here 0 product of 0 red then green |
| checks-guard-3 | 12 | 0 | 0 | 0 | 0 | - | 12.1 | 13.6 | 123.3 | 23 | 0.00 | 0.00 | costs 123 min; good = product catches; here 0 product of 0 red then green |
| nightly-skip | 2257 | 0 | 0 | 0 | 0 | - | 0.1 | 0.1 | 117.8 | 1339 | 0.00 | 0.00 | costs 118 min; good = product catches; here 0 product of 0 red then green |
| checks-windows-merge-9 | 10 | 0 | 0 | 0 | 0 | - | 16.0 | 19.2 | 115.9 | 26 | 0.00 | 0.00 | costs 116 min; good = product catches; here 0 product of 0 red then green |
| checks-install-checkout-3 | 14 | 0 | 0 | 0 | 0 | - | 8.0 | 9.0 | 102.9 | 0 | 0.00 | 0.00 | costs 103 min; good = product catches; here 0 product of 0 red then green |
| all-jobs-passed | 530 | 307 | 4 | 129 | 170 | 11-23 23:03 | 0.1 | 0.2 | 80.9 | 0 | 1593.90 | 0.00 | rollup: its reds repeat other jobs' reds; good = near-zero cost, no catch of its own |
| ci-done | 322 | 0 | 0 | 0 | 0 | - | 0.1 | 0.2 | 53.9 | 44 | 0.00 | 0.00 | rollup: its reds repeat other jobs' reds; good = near-zero cost, no catch of its own |
| mutation-report | 451 | 0 | 0 | 0 | 0 | - | 0.1 | 0.1 | 41.0 | 463 | 0.00 | 0.00 | costs 41 min; good = product catches; here 0 product of 0 red then green |
| waiting page suite (${{ matrix.leg }}) | 0 | 0 | 0 | 0 | 0 | - | 0.0 | 0.0 | 0.0 | 0 | 0.00 | 0.00 | cheap; good = stays near zero cost |

## Sample: the 15 job names with the most red then green; newest 2 events each, plus one same-head rerun where one exists

Path rule: T = tests, fixtures, testing/, *_test.*, test_*, *.test.*; F = docs/, *.md, *.html, record lists, lockfile; P = everything else (hooks, lint, merge, skills, actions, .github, bin, mods, settings, install). Label rule on the next non-merge head (merge of main = every head up to the green one was a merge of main, so no branch change is visible): same head green on rerun, or an infra pattern in the ##[error] lines, or a timed_out job, or a next head that changed no files = flake; else any P file = product; else any T = test only; else F only = docs or generated. link = a changed P file name appears in the failing lines (link=no means the label rests on the file rule alone).

- **all-jobs-passed** job 138144088675 red 11-23 19:21 CT head 698f2d19d on `ready-pr-takes-no-push`; failed step: ['Run shivinate7/claude-settings/actions/all-jobs-passed@78995a84f5b73374be668c4862d18eddea67a8f3']; later heads: 1; next head -, 0 files (-) link=-; skipped merge 8d00045; => **rollup** (basis: file rule)
    - `##[error]Process completed with exit code 1.`
    - `##[end-action id=__self.__run;outcome=failure;conclusion=failure;duration_ms=40]`
- **checks** job 138101158940 red 11-23 18:04 CT head f2911fb1f on `ready-pr-takes-no-push`; failed step: ['Scope detector fixture suite']; later heads: 2; next head 698f2d19d, 1 files (P1/T0/F0) link=no; range 1 commit(s); => **product** (basis: file rule)
    - `self.fail("shoot stays off when a pull request changes only one of these export suite files, "`
    - `AssertionError: shoot stays off when a pull request changes only one of these export suite files, so the suite is skipped:`
    - `FAILED (failures=1)`
    - `##[error]Process completed with exit code 1.`
    - changed (first 5): ['.github/scripts/ci-scope.sh']
- **checks** job 138045466780 red 11-23 16:53 CT head ff7740e76 on `ci-wake-waits-for-checks`; failed step: ['Scope detector fixture suite']; later heads: 1; next head b95a857b7, 3 files (P3/T0/F0) link=no; range 1 commit(s); => **product** (basis: file rule)
    - `self.fail("shoot stays off when a pull request changes only one of these export suite files, "`
    - `AssertionError: shoot stays off when a pull request changes only one of these export suite files, so the suite is skipped:`
    - `FAILED (failures=1)`
    - `##[error]Process completed with exit code 1.`
    - changed (first 5): ['.github/scripts/ci-scope.sh', 'install.ps1', 'install.sh']
- **checks-merge-git** job 138204199752 red 11-23 22:18 CT head e47cf9396 on `proof-carries-over-heal`; failed step: ['Merge tool git-half fixture suite']; later heads: 1; next head 5efcf15af, 1 files (P0/T1/F0) link=no; range 1 commit(s); => **test only** (basis: file rule)
    - `merge: main is RED. Red checks: checks (run 901). Failing tests: none named; the failing tests could not be read. This merge goes onto the red main; a new name in this li`
    - `merge: the read of the head's checks is unknown: unknown (reading commits/4f42bb397ca96fd6fdb6a28000d1ab9b1237a63c/check-runs from GitHub failed on page 1: {"message":"No`
    - `FAILED (failures=1, skipped=6)`
    - `##[error]Process completed with exit code 1.`
    - changed (first 5): ['merge/test_merge.py']
- **checks-merge-git** job 137173568203 red 11-22 05:12 CT head 851847f10 on `fix-brief-suite-scope`; failed step: ['Merge tool git-half fixture suite']; later heads: 2; next head -, 0 files (-) link=-; skipped merge 5889e62; => **merge of main** (basis: file rule)
    - `merge: #7 prose judge UNKNOWN: 6 lines not judged (6 model error)`
    - `merge: #7 where-else UNKNOWN: the model gave no answer (model error).`
    - `FAILED (failures=1, skipped=6)`
    - `##[error]Process completed with exit code 1.`
- **checks-windows-merge-3** job 138000667282 red 11-23 16:16 CT head d766026c5 on `ready-runs-record-cites`; failed step: ['Merge tool git-half fixture suite (shard 3 of 5)']; later heads: 1; next head 4a8777c47, 1 files (P1/T0/F0) link=yes; range 1 commit(s); => **product** (basis: file rule)
    - `merge: the ready checks of e97ab5921 against main FAIL:`
    - `(no FAIL line read; ci-job exit 1)`
    - `FAILED (failures=1, skipped=3)`
    - `##[error]Process completed with exit code 1.`
    - changed (first 5): ['bin/ci-job']
- **checks-windows-merge-3** job 137169529729 red 11-22 05:04 CT head d4c8735fa on `goal-order-not-wait`; failed step: ['Merge tool git-half fixture suite (shard 3 of 5)']; later heads: 3; next head -, 0 files (-) link=-; skipped merge 529e0a7; => **merge of main** (basis: file rule)
    - `FAIL: test_a_tree_whose_merge_pid_is_dead_goes_and_a_live_one_stays (__main__.StaleMergeTrees.test_a_tree_whose_merge_pid_is_dead_goes_and_a_live_one_stays)`
    - `AssertionError: True is not false : a merge-wt tree whose merge pid 2912 is dead must be removed when add_worktree starts`
    - `FAILED (failures=3, skipped=2)`
    - `##[error]Process completed with exit code 1.`
- **checks-windows-merge-2** job 137167039149 red 11-22 04:45 CT head 8bc5ee8a6 on `lint-load-gate-check`; failed step: ['Merge tool git-half fixture suite (shard 2 of 5)']; later heads: 1; next head -, 0 files (-) link=-; skipped merge e77b94a; => **merge of main** (basis: file rule)
    - `AssertionError: True is not false : a mutate_guard folder whose pid 8880 is dead must be removed when add_worktree starts`
    - `AssertionError: 'C:\\Users\\runneradmin\\AppData\\Local\\Temp\\claude-settings-test-temp\\3668-4cef41067a6c471798db86d561f1616a\\tmpvl_s2cfh\\tmp\\merge-fresh-dead\\tree'`
    - `FAILED (failures=6, skipped=2)`
    - `##[error]Process completed with exit code 1.`
- **checks-windows-merge-2** job 137169529672 red 11-22 04:42 CT head d4c8735fa on `goal-order-not-wait`; failed step: ['Merge tool git-half fixture suite (shard 2 of 5)']; later heads: 3; next head -, 0 files (-) link=-; skipped merge 529e0a7; => **merge of main** (basis: file rule)
    - `AssertionError: True is not false : a mutate_guard folder whose pid 3592 is dead must be removed when add_worktree starts`
    - `AssertionError: 'C:\\Users\\runneradmin\\AppData\\Local\\Temp\\claude-settings-test-temp\\4264-e94443c49883469c99d9455f18d9256f\\tmp8s35lr8z\\tmp\\merge-fresh-dead\\tree'`
    - `FAILED (failures=6, skipped=2)`
    - `##[error]Process completed with exit code 1.`
- **checks-rest** job 137324119040 red 11-22 13:28 CT head 9954dfcd0 on `goal-order-not-wait`; failed step: ['Mutation verdict fixture suite']; later heads: 1; next head 7e0da67cd, 1 files (P0/T1/F0) link=no; range 1 commit(s); => **test only** (basis: file rule)
    - `Traceback (most recent call last):`
    - `AssertionError: False is not true : stage 1 printed no line for 'mockup-home: a design with a file under the machine home is denied': the suite died before its own case`
    - `FAILED (failures=1)`
    - `##[error]Process completed with exit code 1.`
    - changed (first 5): ['hooks/test_guard.py']
- **checks-rest** job 137213075143 red 11-22 07:04 CT head 529e0a781 on `goal-order-not-wait`; failed step: ['Mutation verdict fixture suite']; later heads: 2; next head 9954dfcd0, 1 files (P1/T0/F0) link=no; range 1 commit(s); => **product** (basis: file rule)
    - `Traceback (most recent call last):`
    - `AssertionError: False is not true : stage 1 printed no line for 'mockup-home: a design with a file under the machine home is denied': the suite died before its own case`
    - `FAILED (failures=1)`
    - `##[error]Process completed with exit code 1.`
    - changed (first 5): ['hooks/precompact_handoff.py']
- **checks-windows-merge** job 136753364058 red 11-21 00:39 CT head 1d9f88dad on `merge-onto-red-main`; failed step: ['Merge tool git-half fixture suite (shard 1 of 5)']; later heads: 5; next head -, 0 files (-) link=-; skipped merge 69ee91f; => **merge of main** (basis: file rule)
    - `AssertionError: True is not false : a mutate_guard folder whose pid 6032 is dead must be removed when add_worktree starts`
    - `AssertionError: 'C:\\Users\\runneradmin\\AppData\\Local\\Temp\\claude-settings-test-temp\\8304-0585c71e97c94318b00350eaa3f7c273\\tmpubu10iht\\tmp\\merge-fresh-dead\\tree'`
    - `FAILED (failures=6, skipped=3)`
    - `##[error]Process completed with exit code 1.`
- **checks-windows-merge** job 136745049751 red 11-20 23:51 CT head 01de3f52b on `merge-onto-red-main`; failed step: ['Merge tool git-half fixture suite (shard 1 of 5)']; later heads: 6; next head -, 0 files (-) link=-; skipped merge 1d9f88d; skipped merge 69ee91f; => **merge of main** (basis: file rule)
    - `AssertionError: True is not false : a mutate_guard folder whose pid 8308 is dead must be removed when add_worktree starts`
    - `AssertionError: 'C:\\Users\\runneradmin\\AppData\\Local\\Temp\\claude-settings-test-temp\\1468-b8463d8edc1946f2956598ba20265956\\tmpfnjsjnkv\\tmp\\merge-fresh-dead\\tree'`
    - `FAILED (failures=6, skipped=3)`
    - `##[error]Process completed with exit code 1.`
- **checks-mutate-guard-b** job 136893650525 red 11-21 09:36 CT head afd2ed3c8 on `glued-amp-on-any-filter`; failed step: ['Guard mutation test, shard 2/3']; later heads: 3; next head 6e94fca3e, 1 files (P1/T0/F0) link=no; range 1 commit(s); => **product** (basis: file rule)
    - `ERROR stale mutation, anchor text not found: check-tail: any command word runs the roster script, not only an interpreter`
    - `##[error]Process completed with exit code 1.`
    - changed (first 5): ['hooks/mutate_guard.py']
- **checks-mutate-guard-b** job 136062923170 red 11-19 21:45 CT head 703bbe84a on `glued-amp-on-any-filter`; failed step: ['Guard mutation test, shard 2/3']; later heads: 6; next head -, 0 files (-) link=-; skipped merge 0a677de; => **merge of main** (basis: file rule)
    - `ERROR stale mutation, anchor text not found: lane-floor: is_lane_create_session is always False, so no lane check fires`
    - `##[error]Process completed with exit code 1.`
- **checks-windows-guard-3** job 137324119254 red 11-22 13:21 CT head 9954dfcd0 on `goal-order-not-wait`; failed step: ['Guard fixture suite (shard 3 of 3)']; later heads: 1; next head 7e0da67cd, 1 files (P0/T1/F0) link=no; range 1 commit(s); => **test only** (basis: file rule)
    - `macos arm check FAIL: untagged darwin arm hooks/precompact_handoff.py::_lint_targets: add a row to MACOS_REACH`
    - `##[error]Process completed with exit code 1.`
    - changed (first 5): ['hooks/test_guard.py']
- **checks-windows-guard-3** job 137213075401 red 11-22 07:18 CT head 529e0a781 on `goal-order-not-wait`; failed step: ['Guard fixture suite (shard 3 of 3)']; later heads: 2; next head 9954dfcd0, 1 files (P1/T0/F0) link=yes; range 1 commit(s); => **product** (basis: file rule)
    - `macos arm check FAIL: untagged darwin arm hooks/precompact_handoff.py::_lint_targets: add a row to MACOS_REACH`
    - `##[error]Process completed with exit code 1.`
    - changed (first 5): ['hooks/precompact_handoff.py']
- **checks-windows-guard-2** job 137324119567 red 11-22 13:21 CT head 9954dfcd0 on `goal-order-not-wait`; failed step: ['Guard fixture suite (shard 2 of 3)']; later heads: 1; next head 7e0da67cd, 1 files (P0/T1/F0) link=no; range 1 commit(s); => **test only** (basis: file rule)
    - `macos arm check FAIL: untagged darwin arm hooks/precompact_handoff.py::_lint_targets: add a row to MACOS_REACH`
    - `##[error]Process completed with exit code 1.`
    - changed (first 5): ['hooks/test_guard.py']
- **checks-windows-guard-2** job 137213075415 red 11-22 07:23 CT head 529e0a781 on `goal-order-not-wait`; failed step: ['Guard fixture suite (shard 2 of 3)']; later heads: 2; next head 9954dfcd0, 1 files (P1/T0/F0) link=yes; range 1 commit(s); => **product** (basis: file rule)
    - `macos arm check FAIL: untagged darwin arm hooks/precompact_handoff.py::_lint_targets: add a row to MACOS_REACH`
    - `##[error]Process completed with exit code 1.`
    - changed (first 5): ['hooks/precompact_handoff.py']
- **checks-mutate-guard** job 136893650591 red 11-21 09:35 CT head afd2ed3c8 on `glued-amp-on-any-filter`; failed step: ['Guard mutation test, shard 1/3']; later heads: 3; next head 6e94fca3e, 1 files (P1/T0/F0) link=no; range 1 commit(s); => **product** (basis: file rule)
    - `ERROR stale mutation, anchor text not found: check-tail: any command word runs the roster script, not only an interpreter`
    - `##[error]Process completed with exit code 1.`
    - changed (first 5): ['hooks/mutate_guard.py']
- **checks-mutate-guard** job 136062923046 red 11-19 21:39 CT head 703bbe84a on `glued-amp-on-any-filter`; failed step: ['Guard mutation test, shard 1/3']; later heads: 6; next head -, 0 files (-) link=-; skipped merge 0a677de; => **merge of main** (basis: file rule)
    - `ERROR stale mutation, anchor text not found: lane-floor: is_lane_create_session is always False, so no lane check fires`
    - `##[error]Process completed with exit code 1.`
- **checks-install-checkout** job 138046621920 red 11-23 16:57 CT head e6d5dfb53 on `ready-pr-takes-no-push`; failed step: ['install.sh checkout-detection suite']; later heads: 4; next head e60e444d1, 4 files (P4/T0/F0) link=yes; range 1 commit(s); => **product** (basis: file rule)
    - `ok   - caseM18: a mirror whose main moved off mirrorSha keeps its main when the full-history fetch fails, with one WARN that says could not tell`
    - `ok   - caseM19: a mirror whose main moves to origin's tip, when the mirrorSha write fails, is warned that the move could not be recorded, and is not called kept`
    - `215 passed, 12 failed, 0 skipped`
    - `##[error]Process completed with exit code 1.`
    - changed (first 5): ['.github/scripts/ci-scope.sh', 'hooks/guard_merge.py', 'install.ps1', 'install.sh']
- **checks-install-checkout** job 138045466705 red 11-23 16:56 CT head ff7740e76 on `ci-wake-waits-for-checks`; failed step: ['install.sh checkout-detection suite']; later heads: 1; next head b95a857b7, 3 files (P3/T0/F0) link=yes; range 1 commit(s); => **product** (basis: file rule)
    - `ok   - caseM18: a mirror whose main moved off mirrorSha keeps its main when the full-history fetch fails, with one WARN that says could not tell`
    - `ok   - caseM19: a mirror whose main moves to origin's tip, when the mirrorSha write fails, is warned that the move could not be recorded, and is not called kept`
    - `216 passed, 8 failed, 0 skipped`
    - `##[error]Process completed with exit code 1.`
    - changed (first 5): ['.github/scripts/ci-scope.sh', 'install.ps1', 'install.sh']
- **checks-install-checkout** job 138003024020 red 11-23 15:33 CT head 5ccb228ab on `nightly-skip-sees-windows`; failed step: ['install.sh checkout-detection suite']; later heads: 0; next head same head, 0 files (-) link=-; same head went green on rerun; => **flake** (basis: same head green on rerun)
    - `ok   - caseK17: a refresh whose roadmap fetch fails exits 0, keeps the old roadmap ref, and logs one WARN line naming roadmap`
    - `ok   - caseR5: a cloud install whose skills copy fails after rm -rf writes no install record and does not exit 0 quietly`
    - `ok   - caseM18: a mirror whose main moved off mirrorSha keeps its main when the full-history fetch fails, with one WARN that says could not tell`
    - `##[error]The action 'install.sh checkout-detection suite' has timed out after 30 minutes.`
- **checks-windows-merge-5** job 136775887693 red 11-21 02:38 CT head bde299b88 on `brake-reads-load-before-lint`; failed step: ['Merge tool git-half fixture suite (shard 5 of 5)']; later heads: 3; next head 38adff7c2, 2 files (P1/T0/F1) link=no; tip commit; => **product** (basis: file rule)
    - `FAIL: test_a_tree_whose_merge_pid_is_dead_goes_and_a_live_one_stays (__main__.StaleMergeTrees.test_a_tree_whose_merge_pid_is_dead_goes_and_a_live_one_stays)`
    - `AssertionError: True is not false : a merge-wt tree whose merge pid 8384 is dead must be removed when add_worktree starts`
    - `FAILED (failures=2, skipped=3)`
    - `##[error]Process completed with exit code 1.`
    - changed (first 5): ['docs/decisions/machine-load-brake.md', 'hooks/guard.py']
- **checks-windows-merge-5** job 136753363935 red 11-21 00:43 CT head 1d9f88dad on `merge-onto-red-main`; failed step: ['Merge tool git-half fixture suite (shard 5 of 5)']; later heads: 5; next head -, 0 files (-) link=-; skipped merge 69ee91f; => **merge of main** (basis: file rule)
    - `merge: #7 prose judge UNKNOWN: 6 lines not judged (6 model error)`
    - `merge: #7 where-else UNKNOWN: the model gave no answer (model error).`
    - `FAILED (failures=1, skipped=4)`
    - `##[error]Process completed with exit code 1.`
- **checks-windows-guard** job 137324119207 red 11-22 13:21 CT head 9954dfcd0 on `goal-order-not-wait`; failed step: ['Guard fixture suite (shard 1 of 3)']; later heads: 1; next head 7e0da67cd, 1 files (P0/T1/F0) link=no; range 1 commit(s); => **test only** (basis: file rule)
    - `macos arm check FAIL: untagged darwin arm hooks/precompact_handoff.py::_lint_targets: add a row to MACOS_REACH`
    - `##[error]Process completed with exit code 1.`
    - changed (first 5): ['hooks/test_guard.py']
- **checks-windows-guard** job 137213075407 red 11-22 07:26 CT head 529e0a781 on `goal-order-not-wait`; failed step: ['Guard fixture suite (shard 1 of 3)']; later heads: 2; next head 9954dfcd0, 1 files (P1/T0/F0) link=yes; range 1 commit(s); => **product** (basis: file rule)
    - `macos arm check FAIL: untagged darwin arm hooks/precompact_handoff.py::_lint_targets: add a row to MACOS_REACH`
    - `##[error]Process completed with exit code 1.`
    - changed (first 5): ['hooks/precompact_handoff.py']
- **checks-mutate-guard-c** job 136893650430 red 11-21 09:35 CT head afd2ed3c8 on `glued-amp-on-any-filter`; failed step: ['Guard mutation test, shard 3/3']; later heads: 3; next head 6e94fca3e, 1 files (P1/T0/F0) link=no; range 1 commit(s); => **product** (basis: file rule)
    - `ERROR stale mutation, anchor text not found: check-tail: any command word runs the roster script, not only an interpreter`
    - `##[error]Process completed with exit code 1.`
    - changed (first 5): ['hooks/mutate_guard.py']
- **checks-mutate-guard-c** job 136062923110 red 11-19 21:45 CT head 703bbe84a on `glued-amp-on-any-filter`; failed step: ['Guard mutation test, shard 3/3']; later heads: 6; next head -, 0 files (-) link=-; skipped merge 0a677de; => **merge of main** (basis: file rule)
    - `ERROR stale mutation, anchor text not found: lane-floor: is_lane_create_session is always False, so no lane check fires`
    - `##[error]Process completed with exit code 1.`

## Supplement: newest red never green (no later green of that job in the window), 1 per job, rollups left out

No next head with a green exists, so the label comes from the log only.

- **checks** job 137575617232 red 11-23 02:38 CT head 555a61a34 on `fix-red-brief-words`; failed step: ['Code check']; later heads: 0 => **unknown**
    - `##[error]installing shellcheck-py from spec 'shellcheck-py==0.11.0.1'...`
    - `code-check: FAIL, 11 problems`
    - `##[error]Process completed with exit code 1.`
    - `##[end-action id=__self_2.__run;outcome=failure;conclusion=failure;duration_ms=31089]`
- **checks-windows-merge-3** job 137147334384 red 11-22 03:51 CT head ae373c9c9 on `builder-runs-cheap-lints`; failed step: ['Merge tool git-half fixture suite (shard 3 of 5)']; later heads: 0 => **unknown**
    - `FAIL: test_a_tree_whose_merge_pid_is_dead_goes_and_a_live_one_stays (__main__.StaleMergeTrees.test_a_tree_whose_merge_pid_is_dead_goes_and_a_live_one_stays)`
    - `AssertionError: True is not false : a merge-wt tree whose merge pid 2832 is dead must be removed when add_worktree starts`
    - `FAILED (failures=3, skipped=2)`
    - `##[error]Process completed with exit code 1.`
- **checks-windows-merge-4** job 137141389121 red 11-22 02:30 CT head 2238e7809 on `mutate-shard-load-budget`; failed step: ['Merge tool git-half fixture suite (shard 4 of 5)']; later heads: 0 => **unknown**
    - `FAIL: test_a_tree_whose_merge_pid_is_dead_goes_and_a_live_one_stays (__main__.StaleMergeTrees.test_a_tree_whose_merge_pid_is_dead_goes_and_a_live_one_stays)`
    - `AssertionError: True is not false : a merge-wt tree whose merge pid 9828 is dead must be removed when add_worktree starts`
    - `FAILED (failures=2, skipped=2)`
    - `##[error]Process completed with exit code 1.`
- **checks-windows-merge-2** job 137147334388 red 11-22 03:50 CT head ae373c9c9 on `builder-runs-cheap-lints`; failed step: ['Merge tool git-half fixture suite (shard 2 of 5)']; later heads: 0 => **unknown**
    - `AssertionError: True is not false : a mutate_guard folder whose pid 7856 is dead must be removed when add_worktree starts`
    - `AssertionError: 'C:\\Users\\runneradmin\\AppData\\Local\\Temp\\claude-settings-test-temp\\1464-a78499c1960d41a6abf59531d1ccb4a8\\tmpce65z9yl\\tmp\\merge-fresh-dead\\tree'`
    - `FAILED (failures=6, skipped=2)`
    - `##[error]Process completed with exit code 1.`
- **checks-mutate-guard** job 138223340078 red 11-23 22:56 CT head e17e8440c on `claude/handoff-one-area-33dcdd`; failed step: ['Guard mutation test, shard 1/3']; later heads: 1 => **unknown**
    - `SURVIVED    handoff-unread: a failed import of reread_check fails open again  0 red`
    - `KILLED      records-page: stacked clause, an is-ancestor exit of 0 or an error passes, so a failed read is a pass  1 red`
    - `311 of 312 mutations killed (1 survived, 0 wrong cause, 0 skipped)`
    - `##[error]Process completed with exit code 1.`
- **checks-mutate-guard-c** job 138215496021 red 11-23 22:49 CT head 5ef6c8d4b on `guards-never-ask`; failed step: ['Guard mutation test, shard 3/3']; later heads: 1 => **unknown**
    - `KILLED      ruling home: every failure stands the hook down, git present or not  5 red`
    - `KILLED      handoff-unread: a failed import of reread_check fails open again  1 red`
    - `308 of 309 mutations killed (1 survived, 0 wrong cause, 0 skipped)`
    - `##[error]Process completed with exit code 1.`
- **checks-merge-git** job 137152835737 red 11-22 03:22 CT head 009808f27 on `windows-stale-merge-trees`; failed step: ['Merge tool git-half fixture suite']; later heads: 0 => **unknown**
    - `merge: #7 prose judge UNKNOWN: 6 lines not judged (6 model error)`
    - `merge: #7 where-else UNKNOWN: the model gave no answer (model error).`
    - `FAILED (failures=1, skipped=6)`
    - `##[error]Process completed with exit code 1.`
- **checks-mutate-guard-b** job 136316656726 red 11-20 07:29 CT head 635b9843c on `run-dirs-swept-at-end`; failed step: ['Guard mutation test, shard 2/3']; later heads: 0 => **unknown**
    - `ERROR stale mutation, anchor text not found: lane-floor: is_lane_create_session is always False, so no lane check fires`
    - `##[error]Process completed with exit code 1.`
- **checks-windows-merge-5** job 136995642852 red 11-21 16:18 CT head 6bb321d25 on `agent-browser-file-open`; failed step: ['Merge tool git-half fixture suite (shard 5 of 5)']; later heads: 0 => **unknown**
    - `FAIL: test_a_tree_whose_merge_pid_is_dead_goes_and_a_live_one_stays (__main__.StaleMergeTrees.test_a_tree_whose_merge_pid_is_dead_goes_and_a_live_one_stays)`
    - `AssertionError: True is not false : a merge-wt tree whose merge pid 2280 is dead must be removed when add_worktree starts`
    - `FAILED (failures=2, skipped=3)`
    - `##[error]Process completed with exit code 1.`
- **checks-install-checkout** job 136995642653 red 11-21 16:12 CT head 6bb321d25 on `agent-browser-file-open`; failed step: ['install.sh checkout-detection suite']; later heads: 0 => **unknown**
    - `ok   - caseM18: a mirror whose main moved off mirrorSha keeps its main when the full-history fetch fails, with one WARN that says could not tell`
    - `ok   - caseM19: a mirror whose main moves to origin's tip, when the mirrorSha write fails, is warned that the move could not be recorded, and is not called kept`
    - `215 passed, 12 failed, 0 skipped`
    - `##[error]Process completed with exit code 1.`
- **checks-windows-merge** job 136318637250 red 11-20 08:04 CT head 65935548d on `owner-model-word-no-floor`; failed step: ['Merge launcher fixture suite', 'Merge tool git-half fixture suite (shard 1 of 5)']; later heads: 0 => **unknown**
    - `AttributeError: module 'os' has no attribute 'killpg'`
    - `FAIL: test_sigterm_removes_the_work_folder (__main__.WorkFolderOnSignal.test_sigterm_removes_the_work_folder)`
    - `AssertionError: Lists differ: ['mutate_guard_3080-trb3b16i'] != []`
    - `FAILED (failures=1, errors=1, skipped=3)`
- **checks-rest** job 138215495439 red 11-23 22:46 CT head 5ef6c8d4b on `guards-never-ask`; failed step: ['Scanner trap lint']; later heads: 1 => **unknown**
    - `ok - watchdog, child: a go file that never appears runs no test and fails by name (STAMP_SUITE_GO_WAIT_MS=500)`
    - `FAIL guard shell quote reading: a deny text inside echo's quotes is data, and bash -c runs the same text and asks: bash -c runs the quoted text: got "deny", want "ask"`
    - `77 passed, 1 failed`
    - `##[error]Process completed with exit code 1.`

## Lists

### Zero reds over the full window (9 families, 4428 total min, 4901 cancelled min)

- checks-macos: 42 execs, 990 min, 271 cancelled min
- pointer-windows: 449 execs, 981 min, 354 cancelled min
- checks-shoot: 445 execs, 943 min, 453 cancelled min
- checks-windows: 441 execs, 739 min, 512 cancelled min
- scope: 487 execs, 363 min, 77 cancelled min
- push-skip: 2249 execs, 199 min, 1388 cancelled min
- nightly-skip: 2257 execs, 118 min, 1339 cancelled min
- ci-done: 322 execs, 54 min, 44 cancelled min
- mutation-report: 451 execs, 41 min, 463 cancelled min

By single job name (shards apart): 20 names with zero reds, 5981 min.
Families with no completed executions (skipped or cancelled only): ['waiting page suite (${{ matrix.leg }})']

### Sampled reds with no product label (flake, docs/generated or test-only; merge-of-main and unknown events set aside)

- checks-merge-git: ['test only', 'merge of main']

### Caught product defects (sampled)

- checks: 2 of 2 sampled events
- checks-windows-merge-3: 1 of 2 sampled events
- checks-rest: 1 of 2 sampled events
- checks-mutate-guard-b: 1 of 2 sampled events
- checks-windows-guard-3: 1 of 2 sampled events
- checks-windows-guard-2: 1 of 2 sampled events
- checks-mutate-guard: 1 of 2 sampled events
- checks-install-checkout: 2 of 3 sampled events
- checks-windows-merge-5: 1 of 2 sampled events
- checks-windows-guard: 1 of 2 sampled events
- checks-mutate-guard-c: 1 of 2 sampled events

### Product catches by file rule over all red-then-green events (not only the sample)

- checks: 20 product of 51 red then green (8326 min)
- checks-guard-2: 5 product of 9 red then green (6087 min)
- checks-windows-merge-2: 5 product of 20 red then green (9794 min)
- checks-windows-merge-3: 5 product of 21 red then green (9885 min)
- checks-guard: 4 product of 7 red then green (6092 min)
- checks-hooks: 4 product of 6 red then green (7422 min)
- checks-windows-guard: 4 product of 13 red then green (9950 min)
- checks-windows-guard-2: 4 product of 15 red then green (10090 min)
- checks-windows-guard-3: 4 product of 16 red then green (9612 min)
- checks-install-checkout: 3 product of 13 red then green (8176 min)
- checks-merge-git: 3 product of 24 red then green (4685 min)
- checks-rest: 3 product of 17 red then green (5822 min)
- checks-mutate-guard: 2 product of 14 red then green (5362 min)
- checks-mutate-guard-b: 2 product of 16 red then green (4762 min)
- checks-windows-merge-5: 2 product of 13 red then green (9897 min)
- checks-windows-rest: 2 product of 2 red then green (5749 min)
- checks-windows-rest-2: 2 product of 3 red then green (9780 min)
- checks-merge-install: 1 product of 2 red then green (2886 min)
- checks-mutate-guard-c: 1 product of 12 red then green (3992 min)
- checks-windows-merge: 1 product of 17 red then green (10320 min)
- checks-windows-merge-4: 1 product of 10 red then green (9435 min)

## Caveats

- Red-then-green events with no next-head file list because of the budget floor: 0. Events whose next heads up to the green head were all merges of main (label: merge of main, cause unknown): 147, plus the sampled ones.
- Labels come from a file rule on the next non-merge head. A product label means a product path changed, not that the change fixed the failure.
- Red never green can be an open branch, a branch merged under another head, or a later run still queued.
- Sample holds 15 names, 29 red then green events and 1 same-head reruns.
