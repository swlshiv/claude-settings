# Lane `lane/queue-speed-2`: the second cut of the merge queue run

Read briefs/common.md first. Base: origin/main.

**Goal** (the owner's lane goal, 12:12 CST Dec 24, 2026): cut CI and merge queue waiting time in claude-settings, and drop no test that can catch a break. No target number exists (decision ci-speed-no-time-targets): each cut states what it gains and costs.

**Measured** (scratchpad qs/trend.py, 120 full green queue runs, 12:00 CST Dec 24 to 02:00 CST Dec 25, 2026; the raw minutes per job and run are in qs/trend.json, the table in qs/trend.txt):
- Longest job, median per four hours: 13.1, 13.5, 14.4, 17.3 minutes. Whole run, median: 15.2, 15.5, 16.3, 19.2.
- The most wait of a job for a free runner: median 0.1 to 0.2 minutes. More jobs cost no waiting today. The repo is public, so runner minutes are free.
- "Windows: janitor sweep (2 of 2)": 10.6 to 17.2 since 23:51 CST Dec 24, when another session's janitor tests landed (PRs 5822, 5820, 5831, 5799). Its sister shard (1 of 2) stays at 11 to 14. "Windows: janitor sweep mutation test": 14.5 median, up to 19.2. "Linux: compliance probe suite": 9.3 to 12.5, up to 15.6, and it grows with each compliance lane. Then "Windows: Stop-hook guard 3/3, wrappers, stall watch and session setup suites" 13.4, "Windows: hook and judge suites" 12.6, "Windows: verdict/janitor/stamp suites" 12.2, "Windows: brief/time/mail suites" 11.8, single shards of "Windows: guard fixture suite" up to 17.4.
- Checkout with the whole history (`fetch-depth: 0`: every branch and tag): 56 fetches in four runs, median 49 s, up to 65 s. A checkout of one commit: median 2 s. (qs/fetch-times.txt)

**What the plan must answer**
1. Which jobs are cut, by which means (a third shard, a split of the mutation test, new weights, moving a suite), so that the longest job of a full run comes down the most for the fewest new jobs. Give the expected longest job after each step, from the measured numbers. Start with the janitor sweep, its mutation test and the compliance probe suite.
2. **How the shards stay even.** The sweep shards went uneven because new tests landed after the weights were set. Say what sets the weights today, what rebalances them, and the smallest change that lets a new test file or class land in the lighter shard by itself (the timed split by measured seconds that other suites have: .github/scripts/suite-seconds.json and its reader). No watcher, no timer, no new process on a tool call.
3. **The 49 second fetch.** Which of the jobs with `fetch-depth: 0` need every branch, which need only main's history, and which need neither. A partial clone (`filter: blob:none` or `tree:0` in actions/checkout), one ref with full depth, or a lower depth. Name per job what reads the history, and the failure if a ref is missing. A wrong cut here makes a check read "unknown" or, worse, pass: say how each job goes red when its history is short.
4. What each test file loses: nothing. Name the check that proves that every suite still runs once (lint/test_windows_split.py, the job list check, the coverage check of the shard lists).
5. The order of the steps, as at most two pull requests, each with its files, its red cases and its proof on a real run.

Look at how the last cut was made: PR 5705 and PR 5721, decision ci-job-caps, and the handoff on branch lane/queue-speed-handoff (handoff/queue-speed/plans3.json). Mutation jobs are often the first red (P5: 10 of 50 red runs), so a split there also shows a red sooner.

Other open work on checks.yml: lane/checkout-stall-stop adds two env lines at its top. Avoid nothing else.
