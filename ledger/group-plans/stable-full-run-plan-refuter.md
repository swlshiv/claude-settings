# Refuter: stable and the full run (returned 11:37 CST, word for word)

**Verdict: revise.** The plan reaches the owner's outcome: stable moves only on a full run, and that run starts in the background. But three premises fail on code, and each failure changes the acts.

Extra parts in the input: none. The file holds the brief and the plan, word for word.

**Premises**
- P1, sessions install from stable: holds. The cite is `install.sh:26`, not 27; `merge/launch.py:56` is right.
- P2, the purpose quote: holds (`docs/decisions/stable-branch.md:21`).
- P3, the mover is blind to jobs: holds (`stable.yml:27-31`, `actions/stable-mover/run.sh:14-21`).
- P4, a push run skips the slow jobs: holds (`checks.yml:2167,3017`, and the same skip on push at lines 2114-3155).
- The removal history holds: commit 2da836785e, and the merges on main of PR #2793 (first stable mover), #3540 (slow legs moved to the daily) and #3591 (stable follows main). The old proof step is at `ca664fd1b9^:actions/stable-mover/action.yml:28-48`.
- P5 and every run-id measure are unknown to me: my brief allows no `gh` call. The state of PR #3973 and PR #3982 is unknown for the same reason.
- **Act 2, "manual runs share one group, so a second run waits": fails.**
  - `checks.yml:30` gives each dispatch and schedule run its own group (`github.run_id`), and the comment at `checks.yml:26` says so.
  - So two dispatched runs run side by side. Only the read-then-dispatch check stops a duplicate. That check can race, and one duplicate costs about 900 job-min.
- **Act 1 and the opening line, "replaced dispatch runs would make every merge read UNKNOWN": fail.**
  - `clear_rule.py:276` says a dispatch run "is never replaced", so the push-only test at `clear_rule.py:279` is correct. Act 1 is not needed.
  - The plan's unknown about an in-flight manual run is answered by the code. `judge` keeps only completed runs and re-runs (`clear_rule.py:437`). A first-attempt dispatch still running is not judged, so it does not block merges.
- **Act 4, "a red run surfaces at the next merge, and a green push cannot clear it (`clear_rule.py:12`)": fails.**
  - Line 12 is about a red run in the schedule group. `events.json:2-3` puts `workflow_dispatch` in the same group as `push`.
  - `judge` takes the newest run per group in page order, which is creation order (`clear_rule.py:464-472`).
  - So any push run created after the full run hides the red as soon as that push run completes green. That is about 30 minutes after a merge.
  - A red full run is visible at most in that window. Since a red main only prints and does not refuse (`merge.py:5634-5654`), the red may never be seen.

**Simpler routes**
- **Drop act 1.** Nothing gives up.
- **Dispatch from the trigger stable.yml already has.** `stable.yml:13-16` already fires on every checks completion, so the dispatch step needs no new push trigger.
  - It saves about one job start per merge.
  - It gives up about 30 minutes of lag, because the full run starts when the push run ends, not at the merge.
- **Make main's push run the full run.** Remove `github.event_name != 'push'` from the slow jobs, and stop push-skip on main.
  - The existing push group runs one and keeps one pending, and a newer push replaces the pending run (`checks.yml:22-25`). That already gives "test the newest head".
  - `superseded_run` already handles the replaced runs. The mover keeps `push`.
  - It needs no dispatcher, no `actions: write`, and no unknown about whether a `GITHUB_TOKEN` dispatch starts runs.
  - A red full run then stays the head-group verdict at every merge, which also closes the wake gap below.
  - It gives up three things. Main's red-main verdict waits about 60 minutes, not about 30. It departs from item 880 (owner, Nov 15; push runs the Linux fast jobs only) and from the owner's 01:33 CST Nov 16 words "turn off all mac runs for now" (`checks.yml:2168`). Runner load is about the same as the plan's.

**Gaps**
- **Endless re-dispatch on a red head.** Act 2 dispatches when "none queued or running and stable is behind main".
  - After a red run, its completion fires stable.yml again. Stable is still behind, so it dispatches again at the same head, with no merge needed.
  - With 11 of the last 13 full runs red (plan's measure), that is about 23 runs a day of retries even on an idle day.
  - Add a condition: dispatch only when no completed full run has tested main's head.
- **Nothing surfaces a red full run.** This follows from the failed act 4. ci-alarm has no caller (`checks.yml:511-512` run only its tests), and `ci_wake` watches pull requests only. One candidate is to give `workflow_dispatch` its own group in `events.json`. Under ruling Q5 v (a PR may merge onto a red main), that changes only the print.
- **Order of acts.** The plan files the fix for the guard shards that stay red as a "cheaper run" candidate. But its own Q1 recommends (c), keep following push runs until those shards are green. So that fix comes before acts 2 and 3, not beside them. As listed, acts 2 and 3 would freeze stable now.
- **The cost line leaves out the main cost.** The cost of act 2 omits the dispatched run itself (about 900 job-min each). Rule outcomes-mechanize-rules asks for a stated cost, and the retry loop above makes that cost unbounded.

**Unknown**
- Whether the completion of a run that `GITHUB_TOKEN` dispatched fires `workflow_run`.
- All run-time and count measures, which I could not re-read without `gh`.

Files read: `C:\Users\ShivamSemwal\Clones\claude-settings\.github\workflows\checks.yml`, `...\.github\workflows\stable.yml`, `...\actions\stable-mover\run.sh`, `...\actions\ci-alarm\clear_rule.py`, `...\actions\ci-alarm\events.json`, `...\merge\merge.py`, `...\docs\decisions\stable-branch.md`, and the plan file `C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\stable-full-run-plan.md`.
