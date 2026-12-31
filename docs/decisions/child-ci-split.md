# A child repo splits its CI the way claude-settings does

Kind: process
Home: actions/queue-scope/action.yml

## The ruling

- Owner, 2026-12-23 01:56 CST, relayed: he typed it in the test-map lane, quoting that lane's line "changing what draft runs run,": "child repos should just copy what claude-settings has divied up tests as between draft/ready/merge queue run".
- Lane's reading, not his words: each child's CI takes this repo's split and adds no split of its own. Where a child's CI starts by hand only, this reading does not turn that CI on.
- Owner, 2026-12-22 18:48 CST, grant "Switch on merge queues" in `.claude/CLAUDE.md`: "but with the banchi pilot you can prob set that one on itself first". Banchi is the merge queue pilot.
- B and D run as compliance lanes under the coordinator's grant (decision `session-tiers`, "Child repos" and "A coordinator in another repo").

Source: ruled store entry `own-child-repos-copy-test-split` on the roadmap branch. Roadmap step `test-map-design` names it.

## The design

A session's pick, not his words. A refuter read the plan at 06:11 CST Dec 23, 2026.

Each child calls the shared actions at `@stable`. Decision `action-pins-follow-sessions` sets that pin for every claude-settings action. A child keeps its own job names and its own `if:` lines. A shared action cannot set a job's `if:`, so each child's `if:` lines stay in the child. `lint/all_jobs_passed_rules.py` checks the wiring. Calling a shared action instead of copying workflow text is this session's pick. Decision `child-cites-not-copies` covers the text of rules and records, not workflow text, so it does not decide this.

### Stages

| Run | claude-settings | banchi |
|---|---|---|
| Draft | lint checks, `all-jobs-passed`, edited tests (`lane-touched-tests.yml`) | `records`, `checks`, `ci-static`, `zizmor`, `revert-guard`, `all-jobs-passed`, `queue-deferred`, `ci-done` |
| Ready, same head green on a draft | no lint check; install checks when `install_pr` is true, with the waiting page's view suite when the diff sets `code` (decision `draft-until-reviewed`, the bullet on marking a draft ready; `ci-scope.sh`) | none |
| Ready, not proven, or a push after ready | lint checks | the five lint checks |
| Queue run | heavy checks, narrowed to the diff. `mutation-report` runs the known-defect replay only, not the catch share (part M) | every check in full, not narrowed (until part E) |
| Ready, no queue, or a failed read | everything | everything |

Heavy checks are the test checks that a queue run narrows to the diff. `mutation-report` is not one of them: a queue run does not narrow it. Its job `if:` still ends in the `pr_full` clause, so a draft and a ready run with a queue skip it.

### Parts, in order

- M, claude-settings (built): the known-defect replay runs in each queue run. The job `mutation-report` runs the replay and not the catch share there (`actions/mutation-report/action.yml`, `case "$EVENT"`). Session pick, 2026-12-23 08:00 CST, after a refuter read a daily-only plan and named this route. The catch share runs on a batch pull request or by hand, as in claude-settings today. A child's queue run gets the replay once its `@stable` pin carries M.
- A, claude-settings (built, both halves): the stage rules moved from `.github/scripts/ci-scope.sh` into `actions/queue-scope`, and the script calls the action. The lint half is the child rollup rule set in `lint/all_jobs_passed_rules.py`, which a child's workflow must pass. New outputs: `pr_full`, `draft_unqueued`, `queued_ready`, `draft_proven`.
- B, banchi (built, banchi pull request 1286): the draft and ready stages. `mutation-report` copies claude-settings' queue rule: in a queue run it runs the replay and not the catch share. The queue run holds every check in full. Banchi's rollup differs from claude-settings' in two ways, both named in banchi's D136: it also runs on a run by hand, and it checks out and runs the shared wiring rule itself.
- C, claude-settings (built): `actions/touched-tests`, described under Built and not built. The test-map lane may later change the pick inside it.
- D, banchi: one job, `touched`, that picks and runs by calling C from `lane-touched-tests.yml`.
- E, banchi: its queue run narrows to the diff, as claude-settings' does. Later. A partial browser run earns no pass record yet.

Until D lands, a banchi draft differs from claude-settings' draft. For D, the banchi profile names banchi's runnable `scripts/` self-tests (parts `selftest_py` and `selftest_sh`). It leaves out two, and the comment beside the profile gives each reason.

### Fail-safe, and two corrections

- On a ready pull request, no queue or a failed read of the queue rule gives full checks. `actions/queue-scope/queue-scope.sh` prints `false`, so `pr_full` stays true. A draft gets `pr_full=false` either way. In banchi, a failed `scope` job runs the heavy checks too on a ready pull request and in the queue, and the rollup is red.
- A lone copy of `ci-scope.sh` cannot use constant defaults. Its fallback still reads `EVENT` and `DRAFT`.
- A green draft run means: the newest earlier pull request run of the same head is completed and concluded success, and its jobs `scope` and `all-jobs-passed` concluded success (`.github/scripts/green-head.sh`). A run of another head never counts. An older green run never counts when a newer run is not green.

### Effect on banchi, measured once

The lane measured this on banchi with REST, on 2026-12-23. This repo did not re-read the figures.

- A heavy failure shows later, in the queue. Today it shows at a median of 9.8 min after ready. Queued at once, it shows at about 12.5 min. With the usual 3.8 min gap before queueing, it shows at about 16 min (9 cases).
- A heavy failure also drops the pull request from the queue. Each pull request behind it rebuilds, about 11 min each.
- Heavy failures: 16 of 83 ready runs since Dec 6. Since the queue went on, 1 of 13.
- Saving: a proven ready run has a median of 1.8 min. Today it is 7.7 min (12 green ready runs since the queue went on).
- The new `scope` check adds a few seconds. Unmeasured.

## Built and not built

- Built on main, A: `actions/queue-scope` reads the merge queue rule and holds the stage rules. `ci-scope.sh` calls it. The lint half is `lint/all_jobs_passed_rules.py`.
- Built on main, M: the known-defect replay runs in each queue run (Parts, M).
- Built on main, C: `actions/touched-tests` runs every edited file that the profile's `tests` pattern matches and HEAD still holds. A profile's `suite_filter` may drop one more. It runs no other test file. Its required input is `profile`, a `REPLAY_PROFILES` name. Two optional inputs split the edited files over runners: `shard` (`<i>/<n>`) and `seconds` (a JSON file of seconds by path) (skill `ci-hygiene` snippets, "Child's edited-tests job"). A head with the batch prefix (`batch-`) runs none, says so, and lists no file. It needs a merge checkout with `fetch-depth: 2`, and it is red when HEAD is not the commit the run is for (`GITHUB_SHA`), which on a pull request is its merge commit. It prints PASS or FAIL for each file it runs. It prints the changed files it did not run, as `not run here:`. It says when it proves nothing: with no edited test, it is green, and the log and the job summary say "this run proves no test".
- Built, C on Windows: `actions/touched-tests` runs on a Windows runner too, so a repo whose tests are PowerShell scripts can use it through its profile (skill `ci-hygiene` snippets, "Child's edited-tests job").
- Built on banchi's main, B: merge 0ae701dc093, 2026-12-23 16:29 CST. Each stage was read once over REST: draft run 51446526972, ready run 51451094275, queue run 51451584935, all green, with the jobs of the stage table. A throwaway pull request with one `scope-skips` entry removed turned the rollup red (run 51449731430).
- Not built: D and E. D runs under the grant named in The ruling.
- Unmeasured: whether GitHub accepts a draft's old green run after the queue is switched off and the draft is marked ready. The merge tool refuses such a head.

Related: decision `draft-until-reviewed` (what a draft runs in this repo). Decision `child-cites-not-copies` (a child names a record and does not copy its text).
