Nov 25 queue wait is much worse than Nov 24, not better. The Windows cut lowered Windows running jobs but not the total, and Linux demand went up.

Window 16:41–18:56Z, jobs created in it, skipped jobs excluded. Wait = started_at minus created_at, for jobs that got a runner.
- **Nov 24:** 478 jobs (88 runs), 477 started. Median 0.25m, p90 5.5m, max 13.5m.
- **Nov 25:** 1616 jobs (284 runs), 675 started, 863 cancelled before any runner, 78 still queued at 13:03 CST. Median 6.8m, p90 27.7m, max 64.7m.
- **Nov 25 with the 78 still queued** (their wait so far, a lower bound): median 8.95m, p90 27.9m, max 64.7m. The oldest of the 78 had waited at least 26m.
- **Linux (median / p90 / max, minutes):** Nov 24 0.05 / 3.4 / 11.5 (n=333). Nov 25 7.0 / 27.6 / 64.7 (n=532 started, plus the 78 queued).
- **Windows:** Nov 24 2.2 / 9.0 / 13.5 (n=144). Nov 25 9.1 / 28.8 / 43.1 (n=112).
- **macOS:** none on Nov 24. Nov 25 1.2 / 3.9 / 5.8 (n=31).
- **Waits over 10m:** 2.5% of started jobs on Nov 24, 40.7% on Nov 25.
- **Peak running** (jobs holding a runner): Nov 24 40 (Linux 37, Windows 30). Nov 25 38 (Linux 35, Windows 15, macOS 5). Windows peak halved, total did not move.
- **Peak queue depth** (created but no runner yet): Nov 24 37, at the window's first minute. Nov 25 171, at 18:33Z.
- **Cause, partly:** on Nov 25, 411 Linux and 360 Windows jobs of the `checks` workflow were cancelled, nearly all at zero seconds held. Nov 24 had none. The count of Linux `checks` jobs that ran also rose, 301 to 413. I did not check why `checks` cancels this much.
- **API calls:** `gh api repos/shivinate7/claude-settings/actions/runs?created=<15:30Z..18:56Z>&per_page=100 --paginate` for each day (378 and 118 runs). Then `actions/runs/<id>/jobs?filter=all&per_page=100 --paginate` for every run, 496 calls, no failures. Jobs were filtered to created_at in the window.

Deviations: I read every run, not a sample, and fetched runs from 15:30Z so reruns and late-created jobs were not missed. Runs created before 15:30Z were not read. Unknown: the plan's runner limit, so I cannot say whether the ~40 running ceiling is a cap.

Next: Nov 25 data is still moving. Rerun it after the queue drains for a final number.

Files are in /private/tmp/claude-501/-Users-shivinate--claude-spares-spare-xrxXSi/a40b0243-42df-42c2-9e02-d139a24d9bf9/scratchpad/q/ (j24.tsv, j25.tsv, an.py).
- Correction (Consultant 18:14 Nov 25, REST, CST day; replaces its 17:53 note): the 771 count's method is unknown and does not reproduce. In 16:41-18:56 UTC the 18 cancelled runs were draft runs (421 jobs cancelled at 0 s, 128.5 runner-min). Day totals: checks.yml 40,747 runner-min; 105 ready-PR runs 31,020; 17 cancelled ready-PR runs wasted 7,172 (23%): lane push onto a ready PR 8 runs 2,547 min; main merge pushed while draft then ready mark 5 runs 3,388; PR merged mid-run 2 runs 569; ready mark on same sha 1 run 313. 2,157 min ran after a PR went back to draft (concurrency group at checks.yml:28 holds the draft flag). Full runs per merged PR: median 1, max 3, n=46.
