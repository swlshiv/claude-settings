# A child repo splits its CI the way claude-settings does

Kind: process
Home: actions/queue-scope/action.yml

## The ruling

- Owner, 2026-12-23 01:56 CST, relayed: he typed it in the test-map lane, quoting that lane's line "changing what draft runs run,": "child repos should just copy what claude-settings has divied up tests as between draft/ready/merge queue run".
- Lane's reading, not his words: each child's CI takes this repo's split and adds no split of its own. It does not turn on CI that starts by hand only.
- Owner, 2026-12-22 18:48 CST, grant "Switch on merge queues" in `.claude/CLAUDE.md`: "but with the banchi pilot you can prob set that one on itself first". Banchi is the merge queue pilot.
- B and D run as compliance lanes under the coordinator's grant (decision `session-tiers`, "Child repos" and "A coordinator in another repo").

Source: ruled store entry `own-child-repos-copy-test-split` on the roadmap branch. Roadmap step `test-map-design` names it.

## The design

A session's pick, not his words. A refuter read the plan at 06:11 CST Dec 23, 2026.

Each child calls the shared actions at `@stable`, the pin that decision `all-jobs-passed-pins-stable` sets. A child keeps its own job names and its own `if:` lines. Calling a shared action instead of copying workflow text is this session's pick, under decision `child-cites-not-copies`.

### Stages

| Run | claude-settings | banchi (planned) |
|---|---|---|
| Draft | lint checks, `all-jobs-passed`, edited tests (`lane-touched-tests.yml`) | `records`, `checks`, `ci-static`, `zizmor`, `revert-guard`, `mutation-report`, `all-jobs-passed`, `queue-deferred`, `ci-done` |
| Ready, same head green on a draft | no lint check; install checks when `install_pr` is true | `mutation-report` only |
| Ready, not proven, or a push after ready | lint checks | the five lint checks and `mutation-report` |
| Queue run | heavy checks, narrowed to the diff | every check in full, not narrowed |
| Ready, no queue, or a failed read | everything | everything |

Heavy checks are the test checks that a queue run narrows.

### Pull requests, in order

- A, claude-settings: move the stage rules from `.github/scripts/ci-scope.sh` into `actions/queue-scope`. The script calls the action. New outputs: `pr_full`, `draft_unqueued`, `queued_ready`, `draft_proven`.
- B, banchi: the draft and ready stages, in one pull request. It waits for A on `stable` and for banchi pull requests 1261 and 1262.
- C, claude-settings: a shared action that runs only the test files a pull request edits. This work builds it. The test-map lane may later change the pick inside it.
- D, banchi: calls C from `lane-touched-tests.yml`, under the job names the merge tool reads (`touched`, `run (ubuntu`, `run (macos`, `run (windows`).

Until D lands, a banchi draft differs from claude-settings' draft.

### Open differences

Two differences from "just copy". Neither is an exception: a child gets one only with the owner's grant (decision `session-tiers`, "Child repos"). He has given none. B starts with both open.

- Banchi's `mutation-report` runs on drafts. claude-settings' does not do work in any of its three stages while its queue is on. Its job `if:` in `.github/workflows/checks.yml` (line 3875) skips a draft and a ready pull request through `pr_full`. Its steps (from line 3882) gate on `mutation_report`, which `.github/scripts/ci-scope.sh` sets false on a `merge_group` run (lines 599 to 607). It closes when claude-settings' `mutation-report` does work in a queue stage. The fix goes here first, and banchi then copies it.
- Banchi's queue run is full, not narrowed to the diff. claude-settings' queue run narrows its heavy checks. This is a part not yet copied: a partial browser run earns no pass record. It closes when banchi's queue run narrows the way claude-settings' does.

Not a difference: each `if:` line stays in the child. A shared action cannot set a job's `if:`. `lint/all_jobs_passed_rules.py` checks the wiring.

### Fail-safe, and two corrections

- On a ready pull request, no queue or a failed read of the queue rule gives full checks. `actions/queue-scope/queue-scope.sh` prints `false`, so `pr_full` stays true. A draft gets `pr_full=false` either way. In banchi, a failed `scope` job runs the heavy checks too (planned).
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

- Built on main: `actions/queue-scope` has one output, `queued`. `ci-scope.sh` holds the stage answers.
- Not built: A to D. This work builds all four. B and D run under the grant named in The ruling.
- Debt `child-ci-shared-actions` tracks the shared action. It closes when banchi calls the action.

Related: decision `draft-until-reviewed` (what a draft runs in this repo). Decision `child-cites-not-copies` (a child names a record and does not copy its text).
