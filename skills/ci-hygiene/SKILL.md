---
name: ci-hygiene
description: Use when a session creates or edits CI config (GitHub Actions, workflow files, .github/workflows, other CI files), or when the user says CI is slow, queued, or flaky, or when a session splits tests into shards or a matrix, or says "ci-hygiene", or when a session batches lane PRs into one integration branch, or a batch's integration run is red. Not for ordinary code edits. Keeps CI fast, cheap, and trusted.
---

Written for GitHub Actions. The same ideas apply to other CI systems. Read the other files when their case comes up:

| File | Read it when |
| --- | --- |
| `snippets.md` | you write a workflow: the commands and the YAML |
| `merge.md` | you merge, queue, batch or fix a red batch: with a merge queue, without one, and in the cloud |
| `platforms.md` | code or a job differs per system, or a job uses a Mac, a browser, a package cache, a container, a secret or a release |
| `../ios-apps/ci.md` | the repo ships an iPhone app: Xcode, simulators, screenshots of an app, signing |

Each repo keeps its own CI facts, such as its job names, its check scripts and its own rulings, in its
own `.claude/rules/` file. claude-settings keeps them in `.claude/rules/ci.md`. That rule loads only
when a session reads a file it matches, so read the repo's rule by hand before you change its CI.

## Where each check runs

First read whether the base has a merge queue: `gh api repos/<owner>/<repo>/rules/branches/<base>`. A rule of
type `merge_queue` means yes. No such rule means no. A failed read is unknown. A `merge_group` trigger, or an
organization as the owner, does not show that the queue is on. A child repo copies claude-settings' split
(decision `child-ci-split`).

| Stage | No merge queue | Merge queue |
| --- | --- | --- |
| Before a push | Your own cases, on your machine (below). | The same. |
| Draft | `scope` and the lint jobs. `touched`, a workflow of its own, runs the test files the PR edits. Heavy jobs skip. The rollup skips. | The same, but the rollup runs and judges the lint jobs. |
| Ready | The heavy jobs run. `all-jobs-passed` judges them. | No heavy job starts. `queue-deferred` and `all-jobs-passed` read green. That is expected. It does not prove that the suites passed. |
| Merge | `merge <pr> --confirm` merges on the proof of the head (`merge.md`). | `merge <pr> --confirm` only enqueues. GitHub starts a `merge_group` run on the PR merged with main and with the entries ahead of it. The heavy jobs run here. This run proves what lands. |
| After the merge | Main's push run. `push-skip` skips it when a PR run proved the same tree (step 20). | Once the PR reads MERGED, run `merge <pr> --confirm` again for the after-merge steps. The queue form in `snippets.md` has no `push:` trigger, so main starts no run. |
| Daily, or by hand | The full suite, where the repo runs one (step 3). | The same. |

Where the repo runs no CI (`merge.requiredChecks` is `"none"`), no run is read at any stage. A lane-lint PASS on the
live head is the gate. Where the repo declares `merge.readyChecks`, that PASS counts only once those rows passed on its
head: they run at `merge <pr> --ready`, and `merge --lane-lint` runs them only on a pull request that is no draft. So put the repo's test there. Where no row runs it, run the repo's own local command, such as `make native-check` for an app, before the merge.

**Before a push, run only these.** (1) The test cases you add or change, by name. (2) Their red run on the old code.
(3) Any check you build. (4) `~/.claude/bin/cheap-lints --diff <base>`, where the repo sets `merge.readyChecks`. Exit 2
means unknown. Run a whole test file only when it is short. Never run a whole CI job. Where the compile queue is on,
run each test or build as `compile-queue run -- <command>`. Then push. The draft run proves the lint jobs and the
edited test files, and no other suite. Decisions `lanes-run-no-full-ci-job` and `cloud-lint-goes-to-ci` say when a lane
lint is owed.

## Procedure

0. **Read the visibility first.** Run `gh api repos/<owner>/<repo> --jq .visibility`. See `snippets.md`,
   section 11. Note which steps apply. Steps tagged **(private repos)** save billed minutes only.
   The **Public repos** section applies to a public repo. An internal repo counts as private.
   In a private repo, read decision `private-repos-no-ci` before you add or restore a `push`, `pull_request`,
   `merge_group` or `schedule` trigger: it says when hosted CI may run there and what the owner is asked first.
   Where a repo's CI is off, or you take a trigger away, list each job, alarm, publish and record that
   relied on it. Give each a new trigger, or mark it off. A disabled workflow cannot be started by hand, so read
   `gh api repos/<owner>/<repo>/actions/workflows` before you count on a manual run. Where a manual run is the only
   trigger, let it take an input that names the suites, with "everything" as the default, so a web check starts no Mac.
1. **Measure first.** Rank the CI step times of a finished run. Optimize only a step on the longest
   `needs:` path (step 12).
   Never guess which CI step is slow. Measure wall time on the job that ends last, not runner minutes
   alone. A cut to a job that is off the longest path saves money, not waiting. **(private repos)**
   Also read the billed minutes each week. Set a spending alarm in the billing settings. See
   `snippets.md`, section 1.
   Time the before and the after back to back, under the same machine load. Note the load beside
   each time: CPU use, and what else ran. A time taken under load does not compare with one taken
   on a quiet machine.
   Measure draft, ready, merge-queue and daily runs apart, since each starts different jobs. Compare
   like with like: one run kind, with the same heavy jobs started. Only a cut on the longest `needs:`
   path, with queue time included, shortens the wait. Compare several finished runs on each side, by
   median and range. One run is one sample. No fixed time target (decision `ci-speed-no-time-targets`).
   Job times: `snippets.md`, section 1.
2. **Check what exists.** Read the current workflow and the log before you build a speedup. The
   CI step may already run in parallel, or be cached. A `container:` or `services:` key on a Linux job earns its pull only by the container-pays test in decision `ci-container-earns-its-pull` (`platforms.md`, Containers).
3. **Run slow checks only on their inputs.** Run a slow check after a change to the files it reads.
   Detect the change with `git diff --no-renames` against the base commit (`snippets.md`, section 3a). On a pull
   request, that is `HEAD^1` of the merge commit: the event's `base.sha` goes stale when the base moves. In a merge
   queue run it is `github.event.merge_group.base_sha`, and `pull_request.base.sha` is empty. If detection cannot
   read the diff, run the check. That fails safe. A check that cannot
   read its own input exits non-zero in CI, never 0. CI reads the exit code as the verdict (decision
   `ci-unknown-is-red`, an unknown read is red in CI).
   A job that waits on a detect job uses `!cancelled()` and skips only on an exact `'false'`. Without it, a failed
   detect job skips the check. A list of paths kept by hand needs a check that compares it with the files the suite
   loads, both ways.
   Add a manual trigger. Add a daily full run where the repo runs hosted CI and no ruling of its own forbids it.
   In a private repo that run is a spend choice. The merge tool shows a red daily only at the next merge, so give it
   a reader: `ci-alarm` (Opt-in templates).
   Data that changes upstream must not decide a PR's verdict. Pin it, or read it in a scheduled job that alarms.
4. **Cancel superseded runs.** Set `concurrency` with `cancel-in-progress`. A new push to a ref then
   cancels the old run on that ref. Never cancel a running run on the default branch. A queued one may be
   replaced: a group keeps one pending run, and a newer run takes its place. Main's push runs share
   one group (owner, 2026-11-25 12:38 CST: option a; decision `test-strategy-reset`). A queued push run
   that a newer push replaces is cancelled before any job starts, so a red is blamed on a span of pull
   requests until the earlier run finishes. Put the PR draft state in the group, as `snippets.md`,
   section 4 shows. A draft run skips the heavy jobs (step 11), so it must never cancel a ready run.
   Give a job no group that reads as its workflow's own group. GitHub then fails the job at its start, with no step and no
   log. In a workflow named `checks`, `${{ github.workflow }}-<ref>` and a job's `checks-<ref>` are one group.
   So start a job's group with text that the workflow's group does not start with, such as `checks-job-`.
   Runners with a low concurrency cap, such as hosted macOS, queue first.
   With the draft state in the group, a return to draft cancels nothing, and neither does a close. Add the
   `cancel-on-close` workflow of `snippets.md`, section 4 (decision `ci-speed-no-time-targets`). It cancels that PR's
   unfinished runs. The merge tool cancels a merge queue run that the queue replaced. The guard refuses a session's cancel of a default-branch run, of a finished run, or of a
   run that still finishes steps (decision `run-cancel`).
   A workflow whose `pull_request` types include `labeled` or `unlabeled` keeps label runs out of the
   push group. This applies to a workflow-level group with `cancel-in-progress: true`. Key label runs
   (`labeled` and `unlabeled`) on `github.run_id`, so each has a group of its own. Key every other event
   on the ref, so a push still cancels the older run. Or leave both actions out of that workflow's
   `pull_request` types. A label run that skips jobs must not cancel a run that did them. In a job that only a
   label starts, test `github.event.label.name`, so another label does not start it again. Do not put the event action in the key: `opened` and `synchronize` would then
   split into different groups, and a push would not cancel the opened run. GitHub's group rules, such
   as a new queued run replacing the pending one, are at
   https://docs.github.com/en/actions/writing-workflows/choosing-what-your-workflow-does/control-the-concurrency-of-workflows-and-jobs.
   That page does not say whether a run that skips every job joins its group. Where every job skips on a draft,
   the draft-run rule above assumes that it does. That assumption is unmeasured.
5. **Give no job or step a time cap.** No job or step in `.github/workflows` or `actions/` sets `timeout-minutes`
   (owner, 2026-12-13 23:30 CST: remove all time caps and give every CI step the same hang detection;
   decision `hang-stop`). Each workflow sets `defaults.run.shell` to a line that runs `bin/hang-shell`. A child repo
   takes that line from `snippets.md`, "Hang stop in a child repo". The hang shell stops a
   step that has no output and no CPU, or only repeated lines, for 600 s, and the run reads red. A composite action's run step
   gets the same stop. A third-party `uses:` step gets none. One stall still ends: a workflow with `actions/checkout` sets
   git's silence stop in its top-level `env:` (the same snippet), so a fetch that gets no byte for 600 s ends and checkout
   tries again. It ends a dead connection, never a slow download. A step whose line finds no `bin/hang-shell` gets a
   `::warning::` and no stop. A silent loop that keeps starting short processes is not stopped. It runs
   to GitHub's 360-minute job limit, which `merge.deadlineMinutes` in `.github/stamp.json` matches.
   Decision `ci-job-caps` holds what each cap was. The merge tool's `warn` mode and `job_caps` read a
   cap only in a repo that sets one. When the whole run waits on a job to end, split that job's tests by
   family into jobs of their own (step 15). Give the measured CI time before and after. Decision `test-strategy-reset` (a test
   must not fail on runner speed) holds that split.
   Do not cure a hung test run with a flag such as `--test-force-exit`. It can turn a late error into a green run.
   Fail the hung file by name, so the leak gets fixed.
6. **After a merge, read every run the push starts.** A deploy or nightly workflow is not a required
   check. So its failure shows on no PR. See `snippets.md`, section 6.
   A `merge N --confirm` also starts a watch of its merge commit's push run (the CI wake hook; the CI wait decision, `ci-wait-reads-run-status`). The watch wakes the session with the verdict line, green included. It stays silent on no verdict, on a red with nothing new, and on a run that a newer one replaced. On first red, rerun the failed jobs as the line names them (`gh run rerun <id> --failed`), and set one check-in at the rerun's end, by ruling `own-1015-a-rerun-first` (owner, 13:30 CST Dec 6, 2026, page item 1015, option a). A red again on the rerun is a new break: find an open fix with `merge --touches --run <id>`; with none, open a revert PR as a draft through the normal path. The revert-or-fix pick stays the session's. Open, not settled by that ruling: what counts as a flaky job, whether a cancelled attempt counts, and where a flaky list lives.
   Also check a deploy that a host starts by itself from main. No Actions run shows it, and a migration in such a repo
   changes live data at the merge.
7. **Pin and audit actions.** Pin each third-party action by full commit SHA. Put its version in a
   comment. Set `persist-credentials: false` on each checkout. Run an audit tool in CI, and run the
   same command locally. See `snippets.md`, section 7, for the zizmor command.
   Pin the audit tool's version too. Read its changelog before a bump (rule
   `verification-newest-that-passes`, take the newest version that passes). zizmor 1.30.0 added the
   `self-repository` audit. It flags each local `uses: ./...` call, an action such as `./actions/a`
   too, not only a workflow. A floating version once turned a PR red.
   A repo other than claude-settings pins every `swlshiv/claude-settings/actions/<name>` at the literal
   `@stable` (R44 part 1, in `docs/plans/restart-plan.md`). A SHA pin of one is a finding under audit item 8,
   unless the repo has a known exemption with the owner's grant (decision `compliance-defined`). The repo's
   `.github/zizmor.yml` allows `swlshiv/claude-settings/*: ref-pin`, or its zizmor step is red. `bin/ste-changed` reads SHA pins of `ste-lint` and `zizmor`
   only (decision `action-pins-follow-sessions`), so it reads no `@stable` pin.
   Third-party actions keep full-SHA pinning. Which bot, if any, bumps them is set per repo.
   State each tool's version once, in the root `.tool-versions`, `.python-version`, `.nvmrc` or `.node-version`. CI and the machines
   match it. Python is the newest that passes, unless a comment `pinned: <reason>` says why (decisions `tool-pins` and
   `ci-pins-newest-interpreter`). The strict run's `tool-versions` group reads a child's homes and workflows. No CI job
   compares the machine's tools yet. Check each interpreter and tool a script needs against the runner image you name. Pin a downloaded
   program by version and SHA-256, and check it before you unpack it.
8. **Batch lanes.** Every repo runs the per-lane flow (decision `all-repos-switch-together`): each PR merges alone
   through the merge tool, on its own proof and the review its risk needs, or joins a batch by the situation (rule
   `git-integration-branch-merge`; decision `session-tiers`). No fixed count starts a batch. `merge.md` holds every
   merge step. Read it before you merge, queue, batch, push to a queued PR, or read a red batch or queue run.
   A lone lane is its own integration PR. When the pull request that replaces a lane PR opens, the lane PR closes as
   replaced. A batch member is the exception: it closes later (below). The branch of a closed lane PR stays, for a
   batch member too.
   At `--ready`, a `Replaces #N` or `Carries #N` line closes the pull request it names, when this pull request is not
   an integration PR. A batch member closes only after its integration PR merges, with a pointer comment, and not at
   `--ready` (decision `session-tiers`, the close bullet under 'Archive'; `merge/merge.py` `close_members_landed`).
   The tool reopens a lane marked Dropped, if the tool closed it; the tool does this at the next lint pass.
9. **Wait without loops.** Wait for the CI-wake notice that follows `gh pr ready`, a draft
   create or a push to a draft, except a call that starts no watch (a failed call, a background draft create, a `gh api` draft create, an MCP file push, or a push in a form that decision `ci-wait-reads-run-status` lists under "Not watched"). A push to a ready PR starts no notice. On a computer, where main has no merge queue and the lane lint is likely to finish before CI, wait on its PASS rather than on CI (decision `draft-until-reviewed`, ruling Q2; owner, 12:44 CST Dec 1, 2026: "correct"). Run `merge <pr> --ready` first. A cloud lane sends its role and step in that same call:
   `merge <pr> --role lane --step <step> --ready` (usage in `merge/merge.py`). `--ready` makes the ready mark itself, in cloud by REST
   (route pr-ready-gh-api-cloud). When it exits 0 with the line "stays a draft (", do what the reason after it says (on a
   computer, `gh pr ready`). A cloud lane never marks by MCP: the guard refuses it (`lane_mcp_ready_hit` in `hooks/guard_merge.py`, reason `LANE_READY_REASON`; rule `merge-role-proof`). Never mark
   before `--ready` has run. Then run `merge <pr> --confirm`. The tool's
   printed hint gives those last steps (decision `records-index-at-merge`). The same CI-wake notice is meant to follow (decision
   `ci-wait-reads-run-status`; seen in cloud for draft and ready runs, but a machine restart ends the watch), so
   a cloud session also waits on the PR subscription and a check-in. A local session needs no check-in for a run the
   watch covers. On a merge queue, `merge <pr> --confirm` also wakes you on the merge, a red queue run or a drop. Never run `gh run watch`. One watch made 131 API calls in one minute (decision
   `ci-wait-reads-run-status`, CI waits read the run status). Never poll with a sleep loop. Repeated
   `gh run view` or `gh pr checks` calls are a poll. To wait for any other condition, use the
   Monitor tool (decision `agents-wait-with-monitor`, agents wait with the Monitor tool). See
   `snippets.md`, section 9.
   A cloud session waits on its PR subscription, with a `send_later` check-in (`git-ci-wait-checks-in`).
   `ci-done-comment` posts from the last job, and from a job's own last step where the workflow adds one (Opt-in templates). In the desktop app a plain comment woke a session once (claude-settings PR 5106, one sample), so do not count on it: keep Auto-fix on, and set a check-in after a red or unknown verdict (`git-ci-wait-checks-in`).
10. **Prove each new check red once** (`verification-trust-guard-after-red`; recipe: skill `fresh-prose`,
    Proof). A pipe hides a check's
    exit code. `lint | tail -1` exits 0 when lint fails. So a commit after it runs on a red check.
    Decide on the command's own exit code. See `snippets.md`, section 10.
    Make every suite exit 1 when it runs no case, split or not. A run whose cases all skip exits 0 (decision
    `zero-cases-fail`).
11. **No heavy CI on a draft.** Run the PR workflow on `opened`, `synchronize`, `reopened` and
    `ready_for_review`. Skip every heavy job while the PR is a draft. A child takes claude-settings' split: a draft
    runs the lint jobs and the edited tests (decision `child-ci-split`; `snippets.md`, "Child form on a merge queue"
    and "Child's edited-tests job"). A repo that has not moved to it may skip every job, as `snippets.md`, section 5a
    does. Where every job skips, the rollup job skips too. Its `if:` is
    `always() && !github.event.pull_request.draft`. A fan-in job with `if: always()` needs its own
    draft guard where a job it needs skips on a draft, or it fails there. Read "Before you skip a
    job". Decision `draft-until-reviewed` (every PR opens as a draft) holds the rule. A draft cannot
    merge, so it needs no check to pass. A PR goes ready after its last review, and again after any return to draft (step 8): a lane PR in the per-lane flow, the integration PR in a batch.
    A workflow that also has `on: push` for all branches still runs on a draft branch.
    `gh pr create --draft` then `gh pr ready` fires two runs. Keep the draft state in the concurrency
    group (step 4). Otherwise the draft run cancels an in-progress ready run. A label run
    is the same case: keep a label run out of the main run's group (step 4).
    Run `merge <pr> --ready` first. A cloud lane sends its role and step in that same call: `merge <pr> --role lane --step <step> --ready` (usage in `merge/merge.py`). When it exits 0 with the line "stays a draft (", do what the reason after it says (on a computer, `gh pr ready`), and only after the draft run shows in `gh run list`. A ready sent seconds after the
    PR opens can give both runs `draft=false`. One then cancels the other. Its cancelled check runs
    can stop the merge, even for an admin (claude-settings PR 381, Sonnet prompt judges).
    After `gh pr ready`, a run of only skipped jobs proves nothing. Wait for a run on the head that
    ran. A manual run on the PR's branch is only for a head with no run at all. See `snippets.md`, section 5b. Never mark ready in the same second as the
    create. The merge tool refuses an all-skipped head. Incidents: claude-settings PR 352 (per-file checkout in a
    worktree) and claude-settings PR 360 (rm rules beside a redirect).
12. **Cheap checks first.** Give each expensive job `needs:` the cheap static job. A red static check
    then stops the shards from starting. The static job's time adds to the longest path, since the
    shards wait on it. Measure that job too (step 1). The merge queue form in `snippets.md` leaves this gate off.
13. **Merge tiny jobs (private repos).** GitHub rounds each job's billed minutes up, and each job
    repeats its setup. Put checks under about a minute into one job. This saves money in private repos only. Standard
    hosted runners are free in public repos. Measure billed minutes and wall time before and after.
    Merged jobs can make the wait longer. For wall time, see step 15.
14. **Cache the install.** Cache the package install. For example, `actions/setup-node` with
    `cache: npm`. Measure the CI step before and after. A cache that only a PR run saves helps no other PR.
    `platforms.md`, Packages and caches, says who can read a cache, and covers browsers, apt and install scripts.
15. **Split what the whole run waits on.** Use it where minutes are free, as in a public repo.
    Step 13 saves money, not time. Find the serial job, or the group of jobs, that the run waits on to end, and split
    it into parallel jobs. Keep a split only when a measure shows that the whole run ends sooner (decision `test-strategy-reset`).
    Try these in order, and measure after each (step 1):
    (1) Fix a case that is slow for no reason. Read the case times from the runner, such as
    `pytest --durations=0`.
    (2) Move a step off the longest job to a job with room. A move adds no setup.
    (3) Add shards. Each shard repeats the checkout and the setup. Shards past the account's
    concurrent-job limit queue, so count both first. macOS has the lowest limit (`platforms.md`, Mac runners).
    A browser suite has cheaper cuts to try first (`platforms.md`, Browsers).
    Before you add shards, look for one setup that many processes repeat, and build it once.
    A mutation test reruns each case it names once for each planted fault, so one slow case costs its time times the faults: split a case that does several independent things into one test per thing before you add a shard (claude-settings: a 144 s case under six planted faults; PR 5922's one test per arm took the Windows half from 25.1 min, run 52010859236, to 11.4 min, run 52013928023).
    Then read one log of the job. Compare its fixed start with its case time. Two halves
    each pay the whole start, so a cut pays only where the cases are most of the time. Then count the
    cases that a shard would select. A suite that is one case gives an empty second shard. Example, claude-settings run
    51517345949: a Windows guard job had 25 s of start in 1222 s, so it halves well. A 1067 s suite beside it was
    one case, so the runner's shard flag cannot cut it. When such a case walks a list, give it a shard value of its
    own and cut the list. Each item must still be checked whole in its one shard. Put the new shard in a job
    that has room and already does the same setup, so the cut adds no job. That job's setup steps then wait on
    either suite's scope flag, and each suite step keeps its own.
    Before you build, work out what each cut is worth. Take the job times of several runs of one kind. Scale the
    jobs you plan to cut. Read the longest job that is left in each run. Stop where the next cut gains little.
    Example: over 8 queue runs of claude-settings (51499989065 to 51517345949), a model of five cuts took the middle of the
    longest jobs from 20.1 to 16.6 min. Then measure: the longest job took 15.9 min in one full run with the cuts
    (51541447150) and 16.5 min in another (51531221546). After each cut, take the step times of a full run again and place the suites by them, because the room moves. Here the Windows wrappers suite fell from 551 s (run 51585886390) to 76 s (run 51608325092), so placement by the old times no longer held. A child repo compares only runs that started the same jobs.
    Expect less than the model says, and judge a cut on five full runs or more. One suite on one kind of runner can take
    half as long again in the next run: a Windows half took 534 to 881 s over 8 full queue runs of claude-settings
    (51643829403 to 51655933441). There a model gave 12.9 min for the longest job. Eight full runs after the cuts
    (51655929340 to 51659642038) gave 13.5 on average, 11.7 to 15.0.
    List when each job ends, not only the longest one. Jobs that end close together are one group.
    Cut the whole group in one change, or none. When the group is too large to cut, stop, and skip the
    tests the change does not touch instead (step 3). Use the runner's
    own shard flag first (`snippets.md`, section 21). Then read each shard's seconds. When the run still
    waits on one, balance by seconds where the runner can, else split the file that takes most of its time. Before the split, name the job that ends last and read its time. Splitting only jobs outside the
    group that ends last saves no wait. After the merge, find the job that ends last again and read
    its time. Example, from claude-settings: its install suite went from three to four shards, and its slowest job fell from
    a 689 s median (12 queue runs) to 514 s in one run (51384060230). The job that ended last in that
    run was another, which took 2432 s. Say so when no saving shows. A split check proves that each suite runs in exactly one job, for the Windows,
    Linux and macOS splits. The repo's CI rule names its check.
    Suites can also run side by side in one job: `background: true` on each suite step, then one
    `wait-all` step after the last (`snippets.md`, section 21). This adds no job, so it repeats no setup.
    Try it where paid minutes or job capacity are the limit, or on a job that a split leaves long. Use
    one wait at the end, not groups. GitHub runs at most 10 of them at once in a job and queues the rest.
    Example, two tries each in claude-settings run 51418882151: a lint job took 608 and
    695 s in a row, 627 and 556 s in groups of four, and 283 and 419 s with one wait. The job
    never ends before its longest suite, and suites slow each other down. In claude-settings run 51421267354, one Windows
    suite took 373 and 391 s in a row, and 912 and 974 s side by side. The suites share one runner, so a
    suite that depends on timing or on shared files can go red: two suites went red in both tries of that
    run. So try each job several times before you change it. When a suite goes red beside the others,
    run that suite on its own: as a normal step before the first background step, or after the wait.
    actionlint 1.7.12 refuses `background` and `wait-all`, so a repo that runs it waits for a version that takes them.
    claude-settings runs most of its lint jobs and its merge and install suites this way. The merge and install job took 1044 to 1201 s in a row
    (3 queue runs, 51499989065 to 51501024971) and 397 to 530 s side by side (5 queue runs, 51504573747 to 51517345949), on Dec 23, 2026.
    A job that takes its proof from other jobs of the same run compares the tree those jobs tested with its own.
    In a merge queue run it never asks that the merged tree equal the pull request's. It asks that the merged
    commit hold the pull request's head. That holds only where the queue merges by merge commit. A queue that squashes
    or rebases makes new commits, so there the job does its own run. A shard whose steps all skip still reads success,
    so the proof also reads the flag that says the shards ran.
    A red queue run may come from an entry ahead of yours. Read `merge.md`, "A red queue run", before you call a red
    yours or a flake.
    A step that only keeps a measurement, a trace or a log for later takes `continue-on-error: true`. A step whose
    file a later job needs does not take it, and whoever reads such a file treats a missing one as missing, never as zero.
    A step that runs only on a red job does not need it.
16. **Guard every split.** Write a shard of a job that a tool reads by its exact check name (the merge tool's `checks`, `push-skip`'s suite jobs) as its own job, never as a matrix (`snippets.md`, section 21). A split-job guard pins each suite's CI step `if:`, `shell:` and
    `!cancelled()`. It also fails on any env that overrides the scope. The rollup needs
    every shard job. A split written by hand (named shards, or a list in a file) also needs a guard
    that each case runs in exactly one shard, and that the shard total equals the number of jobs. A
    test that counts a shard variable matches its whole name: `GUARD_SHARD` is part of
    `REPORT_GUARD_SHARD`. A runner's shard flag, or every n-th file of the tree, needs no such guard.
    A bad or missing shard value fails. A filter, case name or hand-written shard that selects no case must exit
    non-zero (decision `zero-cases-fail`: a run of zero cases is a failure). A runner's own shard flag
    is not in that list: it can pass an empty shard, and the other shards run its cases. `xcodebuild` passes when
    it ran no test (`../ios-apps/ci.md`). A repo where a
    split dropped a case records that in its CI rule. A CI step's `if:` names only its own scope flag, or a non-PR
    event (step 19).
    Prove a move too. Read the workflow before and after with a YAML parser, and compare every step with its
    `if:`, `shell:`, `env:` and `run:`. Only the steps you meant to change may differ. A text diff of a large move hides a lost step.
    Then search the repo for each job id and step name that moved: tests, scripts and the path map of the scope
    job. A new helper file that a suite imports needs a row in that map, or an edit to it starts no suite.
    A tool that copies part of the repo to run a suite there, such as a mutation test, must copy the helper too. A check
    that pins a step to its job can turn an older open branch red. Merge main into that branch.
17. **Slice tests on a slow platform.** First move what needs no Mac or Windows to Linux: shell, Node and lint
    suites. When unsure, keep a suite on every system (decision `test-strategy-reset`). On PRs, run a
    platform-specific test slice. Run the full suite in the daily run. An iPhone or Mac app is different: its full
    run is at milestones, not on every merge (decision `swift-tests-at-milestones`). Before a repo takes its full suites off
    the PR, it meets the bar in decision `ci-step2-bar`. A repo may name a platform as slice-only, or keep its slow jobs off push runs. A
    job kept off an event that way carries the guard in a job-level `if:`, because a step-level skip
    still starts the runner (step 13); step 19 says which jobs may do so. The repo's CI rule names its
    slow-platform jobs, the events each runs on, and the daily skip.
18. **Profile before you refactor test setup.** Compare setup time to test-body time. If the saving is
    under 20%, stop.
19. **Run one scope job first.** Make it a cheap Linux job named `scope`. Give every job a `name:` that says what it does (`snippets.md`, section 24). Every other job needs it.
    A scope skip sits on the CI step that runs the suite or lint. A job that runs only on a daily or
    dispatch run carries its event guard in a job-level `if:`, because a step-level skip
    still starts a runner and bills its setup minutes (step 13), macOS most. A job that a PR can start on a Mac, or
    as a large matrix, needs one of the two forms in `platforms.md`, Mac runners. The repo's CI rule names
    those jobs. Decision `same-check-kinds` (every repo runs the same check kinds)
    and decision `main-branch-protection` (the branch protection on main) hold the rule. The rollup fails a
    skipped job that it needs. So it does not need a job that runs only on a daily or dispatch run.
    Where the repo has a merge queue, a gate on a step is true there: `github.event_name == 'merge_group' || (...)`.
    Audit item 12 lists every form that a job-level `if:` may take. Any other scope flag there skips a needed job.
    The draft guard of a heavy job is `needs.scope.outputs.pr_full != 'false'`. The records-only condition is
    `needs.scope.outputs.records_only_skip != 'true'`. A records-only run skips those
    jobs. The rollup reads that all-skipped run as green on the output `true` alone, once it sets
    `scope-skips` (`'{}'` where no job carries the `pr_full` clause). Without that input, every skipped job is red. A job that runs only off pull
    requests, such as a push-only job, also skips at its CI steps. A job-level trigger guard would
    skip a needed job on every PR, and the rollup would fail on it. Each scoped CI step's `if:` names
    its scope flag and `|| github.event_name != 'pull_request'`, so push, nightly and dispatch runs
    start it. See `snippets.md`, section 19. Narrow a push or queue run only from a proven base, with a daily full
    run behind it (decision `push-skip-on-proven-tree`).
    Two jobs may share a flag. A docs-only PR skips the code suites. Lint CI steps still run. An
    unreadable diff or an unmapped path runs everything.
20. **Skip a push whose tree a PR run already proved.** The `push-skip` job runs the shared action
    `actions/push-skip`. It says skip only when the push tree equals the head tree of a merged PR
    (a `batch-*` PR or a lone lane) whose run passed, or when a merge queue run of the pushed commit itself
    passed: every suite job passed. A step that scope skipped does not stop the skip.
    A direct push, an admin merge with no green run, a tree mismatch and any read error run everything. A schedule or
    dispatch run never skips. A suite a narrowed PR run left out is not run on main until a later change touches it, or until
    the daily full run. The action finds a job by its exact check name, so a matrix job (`suite (1)`) or a called
    workflow (`x / y`) is never found, and the push runs everything. Decision
    `push-skip-on-proven-tree` (a push skips on a proven tree). See `snippets.md`, section 20.
21. **Check out the head tree only, unless a step reads history.** A job takes `fetch-depth: 0` only
    when one of its steps reads history or another branch (a base diff, `merge-base`, `git log`,
    a ref such as `origin/main`; a suite that skips its rows on a shallow clone counts, since it stays green), and a comment above its checkout names that reader. Every other
    job keeps the default depth, which fetches one commit. Full history costs time per job, and a repo with many branches pays more. Decision `ci-checkout-cut` (checkout depth follows the reader) holds the measure.
    Add `filter: blob:none` to such a checkout: git then fetches an old file only when a step reads it (claude-settings: 9 to 10 s, against 54 s). `git archive`, `git diff` and `git worktree add` fetch all they miss in one request, so they need no extra step. A command that walks history and reads file contents (a loop of `git show` or `git cat-file`, `git blame`, `git log -p`) fetches many times: a job with many such reads keeps the full fetch, as does a job that clones its own checkout. With no filter, the comment says `no blob filter: <reason>`. A failed fetch must turn a step red or unknown, never pass. In a private repo `persist-credentials: false` leaves no token for that fetch, so use the filter only where each step reads commits and file names (`merge-base`, `git diff --name-only --no-renames`), and not on a job that runs the shared `code-check` action with a base until `stable` holds the version that reports a failed base read.
    When a job does not read a large folder, leave it out with a sparse checkout: `sparse-checkout: |` with the lines `/*` and `!/<folder>/`, and `sparse-checkout-cone-mode: false`. Measured in banchi, Dec 25, 2026, 12 browser shards in one run each: median 15 s with the full download (banchi run 51779840107), 6 s without its 290 MB demo folder (banchi run 51780141984). Add a check that fails when a step needs a left-out folder. The files then come in a second fetch, which has no retry of its own. In a job that reads history, old files then come on demand, as with the filter above.
22. **Run the test-pick check.** The check is how this skill ensures that a repo's tests are split
    and mapped. Every run of this skill on a repo runs
    `python3 ~/.claude/skills/ci-hygiene/pick_check.py --root <repo>`, on a checkout at
    `origin/HEAD`. For a repo with no profile, write one and pass `--profile-file <json>`. The run of
    the skill is not complete without its output. Fix each finding or record it. Wire the pick into CI
    only where it pays. A non-zero exit is never a pass. A `missing-test` or `pick-miss` line is a
    real finding. Any other non-zero exit is unknown, a `select-failed`, `stale-case` or `ERROR` line
    too. The check also replays the stored red runs of the repo's profile. The replay judges the
    picker, not the whole CI run, and only failures that the run's change caused are stored. With
    `--profile-file` it replays none. Fix each finding by its line:

    | Line | Means | Fix |
    | --- | --- | --- |
    | `no-rule: <path>` | `select` printed no tracked test for the path, so a change to it counts as running every test | See the causes below |
    | `shared: <path> n/m` | the path picks more than half of the tests | Split the shared file, so each test loads only the part it uses. Look first at a test helper file that many tests import. Let `select` follow the names that a test uses from it, or move its light helpers to a file that imports no product code. Then split the base classes that build more than their tests use. A strict compliance run counts each `shared` line as a miss, and a split is the fix (decision `strict-run`). A file every test reads stays: record it |
    | `skip-any: K of N`, K low | few changes skip any test | Fix the `no-rule` and `shared` lines, the usual causes |
    | `whole-tree: <suite>` | the suite runs on every change, a records-only one aside | Move each check that reads named files to a suite those files pick. Record the rest |
    | `checked-by: <path> <check>` | a shared check reads this config, and `select` printed no test for it | Nothing |
    | `gone: <count>` | changed paths that HEAD does not hold, with no `no-rule` or `shared` line | Nothing |
    | `also: <path> n/m wide` or `narrow`, `also: <path> no rule`, `also: <path> gone` | the answer for each `--also <path>`, judged as `shared` is, whether or not a change holds the path. A strict run passes the files of a `test-pick: shared` exception row (decision `strict-run`) | A `narrow` or `gone` file leaves the row. A `no rule` file needs a line in the picker's map |
    | `every-code-file: <n> asked; not asked: <t> tests, <o> other paths` | with `--every-code-file`, each code file HEAD holds was judged, whether or not a change holds it. Not asked: tests, data, SQL, templates, Excel macros, Dockerfile, Makefile, a language that the code standard does not list and no profile `code` pattern matches, the design folder | Nothing. A strict run adds `--every-code-file` |
    | `every-test: <path>` | the profile's lockfile, or the `package.json` beside a `package-lock.json`, picks every test | Nothing |
    | `missing-test: <path>: <test>` | `select` names a test file that is not there | Re-point or drop the name. Build the list from the tree where you can |
    | `select-failed: <path> <why>` | `select` crashed, hung or did not start | Run the printed command in that checkout. Install what it loads. It must exit 0 for a path that is gone |
    | `pick-miss: <run>: <test>` | today's pick of a stored red run's changes leaves out a test that failed it | Fix `select`, or the queue's pick, until the stored run replays clean |
    | `pick-miss: <defect id>: <file>: <suite>` | the pick of a planted defect's file leaves out the suite its `argv` catches | Fix `select`, or repair the defect's entry in `.github/known-defects.json` |
    | `stale-case: <run>: <path or test>` | a stored test or changed path is gone, so the run is not proven | Re-point the name in `skills/ci-hygiene/red_runs/<run>.json` in the checked repo's own checkout, never under `~/.claude`, or delete the file |
    | `stale-case: <defect id>: its file or catcher cannot be read` | a planted defect's `file` is not in the checkout, or its `argv` names no suite | Repair the entry in `.github/known-defects.json`. A defect has no `red_runs/<run>.json` |
    | `ERROR no profile named <name>` | the repo has no profile | Pass `--profile-file` with `tests` (a regex of test paths) and `select` (an argument list that holds `{path}`; it prints one test path per line, from the repo root, and exits 0; with `{paths}` in place of `{path}` it takes many paths in one run, prints a `== <path>` line for each path asked and then that path's lines, and exits 0), or add the profile to `REPLAY_PROFILES` in `hooks/mutate_guard.py` |
    | `ERROR ... stale` or `... shallow` | the checkout lacks commits | Run it on a checkout at `origin/HEAD` with full history |
    | `ERROR no tracked file matches ...`, `ERROR the profile ...` | the profile is wrong | Correct its `tests`, `select` or `suite_filter` |
    | any other `ERROR` | the report could not be read | Unknown. Fix what the line names |

    A test of a profile's `pick_only` part, such as a Swift suite, covers a path and is not counted in the
    totals of `shared` and `skip-any`. A `.gitignore`, a lock file and a mockup need no test
    (`NEEDS_NO_TEST` in `pick_check.py`; the profile's own lockfile is not excused).
    `no-rule` clears by a printed test, or as `checked-by` or `gone`. `CHECKED_BY` in `pick_check.py` lists the
    configs of `checked-by`. A `zizmor` or `code-check` config needs a workflow step that runs the check on a
    change. For claude-settings itself, the score lines use a narrower pick than the merge queue does,
    so check a `no-rule` line there against `queue_pick` first. For any other `no-rule` line, find the cause:

    - A test reads the path and `select` cannot see it. Teach `select` that link.
    - A test runs a script with no file extension, and that script imports the path. `select` must read
      such a script as code, by its first line. When a changed code file has no test, a queue run that picks
      by changed file runs every test. A test that only globs or lists the
      file's folder is not its test.
    - Every test reads it, such as a config file. Print every test. The line then shows as `shared`, or as
      `every-test` for the lockfile and the `package.json` beside a `package-lock.json`.
    - No test covers it. A test-author extends or writes one. A recorded gap still counts as a miss: the probe reads no record.
    - Never print an unrelated test to clear the line.

## Public repos

Fork PRs run code you did not write. Apply these to a public repo. See `snippets.md`, section 11.

- Never expose secrets to a fork's run. A fork's `pull_request` run gets no secrets. Its
  `GITHUB_TOKEN` is read-only.
- Avoid `pull_request_target` with a checkout of the PR's head. That trigger runs the default
  branch with secrets and write access.
- Pin every third-party action by full SHA. Step 7 applies in full, and matters more here.
- Give workflows least-privilege `permissions`. Default the token to read-only at the top level.
  If a job needs more, restate `contents: read` in that job's block with the extra scope. A
  `permissions` block sets every scope it does not name to `none`.
- Keep one CI run per batch (step 8). Free minutes do not remove queue time. Each run costs `gh`
  calls on the shared token.
- Others can read a trace, a log or a screenshot that a public run uploads. Scan it for secrets first (`platforms.md`, Releases
  and secrets).
- Avoid a self-hosted runner. Where the owner's record allows one, the guard is the approval setting for fork pull
  requests, never a `runs-on` expression (decision `mac-runner-try`; `platforms.md`, Mac runners).

## Before you skip a job

A repo with no merge queue: branch protection requires no status check (ruling `own-all-jobs-passed-removed`, 2026-11-15 19:08 CST). A repo with a merge queue: its queue ruleset requires `all-jobs-passed` (owner, 2026-12-22 15:06 CST; decision `main-branch-protection`).
A repo's own ruling may keep one. Its CI rule names it (decision `main-branch-protection`).
Decision `same-check-kinds` (every repo runs the same check kinds) sets the rule for the rollup. The
`all-jobs-passed` rollup still runs. It lists every other job in `needs:`, and its `if:` holds `always()`. The rollup fails a
needed job that failed, was cancelled or was skipped, unless `scope-skips` names the skip. Without
the rollup, a skipped job reads as passing. So a scoped-out suite skips at its CI step, and its job
still runs and passes (step 19).
A draft cannot merge, so a rollup that skips on a draft blocks nothing (step 11). Read the protection rule first:
`snippets.md`, section 3b.

`merge.requiredChecks` in `.github/stamp.json` tells `merge` which proof to ask for:

| Value | Use it when | What `merge` does |
| --- | --- | --- |
| `"protection"` (the default) | the ruleset or the branch protection names a check, as every merge queue's ruleset does | reads the names from there, and refuses a base that names none |
| `"first-proof"` | CI runs, and the base names no check. claude-settings uses it too, although its queue requires `all-jobs-passed` | asks for a green `all-jobs-passed` on the head or, with no merge queue, a lane-lint PASS |
| `"none"` | the repo runs no CI (decision `private-repos-no-ci`) | reads no run. Only a lane-lint PASS, which covers `merge.readyChecks`, holds a bad head back, so never set it where CI runs |

A pinned list in
`stamp.json` stops `merge` when it differs from a non-empty list in the ruleset, or in classic protection
when the ruleset names none, and the refusal names both sets. An empty or unreadable list does not stop
`merge`: the pinned list stays in force, and an unreadable one is said aloud. When you rename a required check, you must also edit the protection. A PUT on the protection API replaces the whole rule. It drops any field
you leave out (decision `main-branch-protection`, the branch protection on main).

A push or a merge that a workflow makes with `GITHUB_TOKEN` starts no other workflow. Only `workflow_dispatch` and
`repository_dispatch` do, so start each follow-on workflow by name. A PR that such a bot opens waits for a
person to approve its run. Where main requires no check, GitHub's auto-merge does not wait for CI, so never arm it: the
job waits for the run of its head, reads the verdict, and merges that head only.

## Docs

CI claims in README or docs go stale too. See the `fresh-prose` skill.

## Opt-in templates

Each template has one home: a composite action under `actions/<name>/`, or a plain file (decision
`opt-in-ci-templates-composite`, opt-in templates are composite actions). Adopt an action with
`uses: swlshiv/claude-settings/actions/<name>@stable`, or copy the file. Each line below
gives the action's purpose from its `action.yml`.

The opt-in templates of that decision:

- `all-jobs-passed`: fan-in check. Fails when a needed job failed, was cancelled or was skipped.
  The caller sets `needs: [...]`, `with: needs: ${{ toJSON(needs) }}`, and an `if:` that holds `always()` and the
  draft guard (step 11). Copy the `if:` from the merge queue form of `snippets.md`, section 5a. It is false on a push, as a
  workflow with a `push:` trigger needs. The shorter `if:` at the top of section 5a is true on a push.
- `ci-done-comment`: posts one PR comment when a run ends with a failed or cancelled job. The caller
  is the last job. It sets `needs:` on every other job,
  `if: ${{ !cancelled() && github.event_name == 'pull_request' && !github.event.pull_request.draft }}`,
  `permissions: {pull-requests: write}`, and `with: needs: ${{ toJSON(needs) }}`. To hear of the first red at once,
  also end a job with this action: `if: ${{ failure() && github.event_name == 'pull_request' }}`,
  `with: {job: <the job's id>}` and the same permission. That step posts on a draft too. claude-settings does both.
- `ci-alarm`: opens or comments on one issue when the latest completed run per workflow and per
  event group on a branch (default `main`) is red. Groups: `actions/ci-alarm/events.json`. Runs of
  other events, such as a Pages build, a `workflow_run` or a `repository_dispatch`, and runs of a
  deleted workflow, are not judged. A failed `gh` read prints `unknown` with a warning, never a red
  job. The caller is a scheduled workflow with `permissions: {actions: read, contents: read, issues: write}`. It
  needs no checkout. Without `contents: read`, a private repo's alarm can read unknown and open no issue.
  `reader:` names who reads the issue. `dropped-start: 'true'` also flags a ready PR with no real `all-jobs-passed` run and no
  `checks.yml` run still going, since GitHub can drop a `pull_request` event. A run that is queued or ended with
  `action_required` counts as going. The check must sit in `checks.yml`; without that file the step prints `unknown` and
  flags nothing. It needs `pull-requests: read` and `checks: read` too. The cure for such a PR is a return to draft,
  then ready again, never an empty commit.
- `readme-links`: checks the external https links in a markdown file (default `README.md`). Run it
  from a weekly schedule, never per PR. `open-issue: true` opens or updates one issue, and
  needs `issues: write`. The caller needs a checkout.
- `ruling-kind`: fails a PR that adds or edits a record with no valid Kind line. The caller needs
  checkout at `fetch-depth: 0`. It fails closed when the base cannot be read.
- `githooks/pre-commit`: refuses a commit that holds an env file, or a symlink that is absolute or leaves the repo.
  Run `sh githooks/pre-commit/install.sh` in each clone.
- `githooks/main-ref`: refuses a local move of main to a commit that origin lacks. Run
  `sh githooks/main-ref/install.sh` in each clone. `sh githooks/main-ref/install.sh --check` writes
  nothing and compares each armed copy to main; the shared pre-commit runs it and refuses a commit
  while a copy is missing or behind main.
- `testing/skip-locally-fail-in-ci.mjs`: wrap an env-dependent probe in `needEnv`. It skips locally,
  and fails when `CI` is set.
- `sim-boot`: creates and boots an iPhone Duo, an iPhone 18 Pro or both on a GitHub macOS runner, and writes
  `SIM_UDID_DUO` and `SIM_UDID_PRO` for later steps. The caller sets `with: devices: duo pro`. It refuses outside
  GitHub Actions.

The other composite actions in `actions/`, in the same home:

- `claude-md-cites`: fails a run when a unit of the caller's rule files (`CLAUDE.md`, `.claude/**/*.md`,
  `docs/rules/**/*.md`, and the Markdown files of `skills/ci-hygiene/`) copies claude-settings record text instead of naming the record. On a pull request it also
  fails when a record and a rule unit that cites it change without each other (probe group `aligned`), unless
  the PR body has `Rules checked: <record> — no change`. It reads the PR body from the event through env. The
  caller needs checkout first, at `fetch-depth: 0`, and must not skip it on a docs-only change: records are `.md`.
  It also fails on a rule file that replaces a shared rule on the same question, and on a claude-settings record whose
  `Facts:` line no longer holds. Give it a workflow of its own whose types include `edited`, so an edited PR body gets
  a new run.
- `code-check`: one type check and one lint for defects per language. The caller needs checkout at
  `fetch-depth: 0`, setup-python and Node. Pass
  `base: ${{ github.event.pull_request.base.sha || github.event.merge_group.base_sha || github.event.before }}`. An
  empty base on a dispatch, schedule or push run skips the checks on added lines and says so. An empty base on a
  pull request or queue run is red. In CI a read that fails is red.
- `zizmor`: audits the caller's workflows and actions with one pinned zizmor (input `paths`, default
  `.github/`). The caller needs checkout and pipx on PATH. `run.sh` holds the pin.
- `playwright-setup`: installs the Playwright that a lockfile pins, and its browsers. No apt step by
  default (`platforms.md`, Browsers).
- `ste-lint`: runs `lint/ste_lint.py` on changed Markdown and app screen files, or on the `paths` files with `scope: all`. The caller needs
  checkout at `fetch-depth: 0`.
- `stamp`: runs `stamp.mjs --check` on the records. A pending record on the default branch fails it. The caller sets
  `with: config: <stamp config path>`.
- `silent-undo`: fails when a merge lost lines (`merge.md`). The caller needs checkout at `fetch-depth: 0`.
- `phone-install`: installs an app file on the iPhone from a Linux job (skill `ios-apps`).
- `push-skip` (step 20), `queue-scope` and `touched-tests` (`snippets.md`, section 5a).
- `full-run-once`: a repo with a merge queue and a `workflow_dispatch` full run calls it in `scope`, so a run by hand on
  proven work skips the jobs the queue runs. Declare an `again` input and pass it, joined by `||` with any input that widens the run. Gate those jobs on the `skip` output
  (decision `full-run-once`).
- Also there: `branch-sweep`, `mutation-report`, `pages`, `excel-checks` and `stable-mover`. Read each `action.yml` before you use it.

## Audit a repo

Run these checks against `.github/workflows/*.yml` and the branch protection. Answer yes or no, or
n/a where an item says so. A no is a finding. A read that cannot run is unknown, never yes or no (rule
`verification-report-unknown-reads`, report a read that cannot run as unknown).

The `ci` probe reads items 8 and 9 in every tracked workflow and action. Of item 14 it reads the
pipe, and of item 16 only that a comment is there.

1. Does a job named `all-jobs-passed` exist? Read `.github/workflows/*.yml`. <!-- hand:ci-rollup-job reads: .github -->
2. Does that job list every other job in `needs:`, with `if:` holding `always()` and
   the draft guard? Read its job block. A job skipped by design may stay off `needs:` when its own
   job-level `if:` skips it on every `pull_request` event, such as a nightly-only or push-only job. A
   PR can then never turn it red. Read that job's `if:`. A job off `needs:` that can run on a PR is a no. Three jobs are
   no finding: `ci-done`; the marker job `queue-deferred`, when its `if:` is the one in `snippets.md`; and the
   edited-tests job, which has a workflow file of its own and runs on drafts only. A workflow of its own that starts no
   test is no finding either: the `cancel-on-close` one (step 4) and the `claude-md-cites` one. Nor is a test job that
   only a label starts (step 4), when no rollup needs it.
   A job whose job-level `if:` ends in the `pr_full` clause stays in `needs:`, and `scope-skips` names it with `["pr_full"]`. <!-- hand:ci-rollup-needs -->
3. In a repo with no merge queue, does branch protection require no status check (ruling `own-all-jobs-passed-removed`, 2026-11-15 19:08 CST), or only one that
   the repo's own ruling keeps and its CI rule names? Read `gh api repos/<owner>/<repo>/rules/branches/main` and
   `gh api repos/<owner>/<repo>/branches/main/protection`. Read each `required_status_checks`. A 403 is unknown.
   In a repo with a merge queue, the queue ruleset must require `all-jobs-passed` (owner, 2026-12-22 15:06 CST; decision `main-branch-protection`).
   A public repo whose workflow is ready for a queue (item 4), and whose `main` has no `merge_queue` rule, is a no: every
   repo's `main` gets a queue by that ruling. A private repo waits (debt `private-repo-queue-clash`). <!-- hand:ci-required-checks -->
4. Do the PR triggers include `opened`, `synchronize`, `reopened` and `ready_for_review`? Read each
   `on: pull_request: types:` line. Every repo with the rollup also names `merge_group` under `on:`, and its
   rollup runs there, so its queue can be switched on (the `ci` probe's `queue-ready` item). A private repo with CI off
   on purpose (`requiredChecks` `"none"`) is judged on its CI-on commit (decision `strict-run`). The
   edited-tests workflow (`snippets.md`, "Child's edited-tests job") serves drafts only, so it must leave out
   `ready_for_review`. The `cancel-on-close` workflow starts on `closed` and `converted_to_draft` only, and `claude-md-cites` adds `edited`.
   A workflow whose `pull_request` types are `labeled` alone is no finding, when it holds neither
   `all-jobs-passed` nor a job that `all-jobs-passed` or a required check waits for. Step 4 covers its
   group and the test of the label's name. <!-- hand:ci-pr-types reads: .github -->
5. Does every heavy job skip on a draft, directly or through `needs:`? Read each job's `if:` and `needs:`.
   A heavy job is no finding when it runs on a draft only while the pull request carries a label that a
   person adds, tested by the label's name: that person asked for the run. <!-- hand:ci-heavy-on-draft reads: * :!*.md -->
6. Does the top-level `concurrency:` group hold the PR draft state, and never cancel a running
   default-branch run? Read the block. Compare it with `snippets.md`, section 4. Does a close or a return to draft
   cancel the PR's runs (step 4)? Does no job's group read as its workflow's own group (the `ci` probe's
   `group-clash` item)? <!-- hand:ci-run-groups reads: .github -->
7. Does no job or step set `timeout-minutes`, does each `run:` step run under a hang-shell line, and does each
   checkout have git's silence stop (decision `hang-stop`)? The `ci` probe's `hang-stop` item reads each tracked workflow and each local action
   that a job uses. Item 20 holds what it does not read. <!-- probe:ci -->
8. Is every `uses:` pinned by a full 40-character SHA, except same-repo `$/` actions and every
   `swlshiv/claude-settings/actions/<name>`, which pins the literal `@stable`? A SHA pin of a claude-settings
   action is a finding, unless the repo has a known exemption with the owner's grant (decision `compliance-defined`).
   No exemption covers `all-jobs-passed`: the owner did not approve a SHA pin for it (decision `all-jobs-passed-pins-stable`). Run
   `grep -n "uses:" .github/workflows/*.y*ml` and read each line. Run `git grep -nE 'claude-settings/[0-9a-f]{40}' -- .github`
   too: a claude-settings file fetched at a fixed commit goes stale in the same way. Read it from the folder that a
   `uses: ...@stable` step downloads. A job that holds signing
   secrets keeps a claude-settings SHA pin only with the owner's grant. A local `./` call is a finding under
   zizmor 1.30.0 or later (step 7). <!-- hand:ci-action-pins reads: .github *action.yml *action.yaml *.md -->
9. Does every `actions/checkout` set `persist-credentials: false`? Run
   `grep -n -A3 "actions/checkout" .github/workflows/*.y*ml`. <!-- hand:ci-checkout-creds reads: .github *action.yml *action.yaml -->
10. Is the top-level `permissions:` read-only, with `contents: read` or narrower? Read the lines above
    `jobs:` in each workflow. <!-- hand:ci-token-scope reads: .github -->
11. Is there no `pull_request_target` that checks out the PR head? Run
    `grep -n "pull_request_target" .github/workflows/*.y*ml`. For each hit, read its `ref:`. <!-- hand:ci-pr-target reads: .github -->
12. Does every job-level `if:` hold only the draft guard (the `pull_request.draft` test, or `pr_full != 'false'`),
    the guard of `ci-done`, the records-only
    condition (alone, as `(draft guard) && it`, or in the guard of `ci-done`), the push-off guard of a
    Windows or mutation job (`github.event_name != 'push'`, alone or with the draft guard and the
    records-only condition), the `draft_proven` guard of a lint job or the `push-skip` guard of `scope`, or
    the scope flag and event guard of a job that `scope-skips` names? `snippets.md` gives the form of the draft guard,
    `draft_proven` and `push-skip`. Step 19 and the `ci-done-comment` template give the rest. A guard that holds
    `!cancelled()` under a `push-skip` job also holds `needs.scope.result != 'skipped'`, or it runs on a skipped push.
    Run `grep -n "^    if:" .github/workflows/*.y*ml`.
    A result test of a job in this job's own `needs:` is no finding when it skips this job only on a run
    where the tested job failed or where this job has no work. So `== 'success'` on a job that can be
    skipped while this job has work is a finding.
    Any other scope flag or trigger guard at job level is a finding. It skips a needed job. A job that
    no rollup needs is judged by items 1 and 2 instead, so do not flag it here. <!-- hand:ci-job-ifs reads: .github -->
13. If sessions wait on this repo's CI, is the last job `ci-done`, with `needs:` every other job and a
    call to `ci-done-comment`? Read the last job block. A repo no session waits on answers n/a. <!-- hand:ci-done n/a -->
14. Can each check step turn its job red? Run `grep -nE "\| *(tail|head)" .github/workflows/*.y*ml`. A `run:` that pipes a
    check into `tail` or `head` without `set -o pipefail` is a no. Run `grep -nE -e "continue-on-error" -e "\|\| *true" .github/workflows/*.y*ml`.
    A check step with `continue-on-error`, or with a `|| true` that can hide the check's own failure, is a no, unless a
    comment or a record says that it is advisory. A `|| true` on a log print, a count, or a read that a later line fails
    on is no finding. Read each hit. A version print that decides no verdict is not a finding. <!-- hand:ci-pipe-exit reads: * -->
15. Does an audit step run in CI, with a pinned version? Run
    `grep -n "zizmor" .github/workflows/*.y*ml`, then read each zizmor step to the next `- ` step line. A
    version given as `zizmor==<x.y.z>`, or as that step's own `with:` input such as `version: <x.y.z>`,
    is a yes. A `version:` in another step is not the zizmor pin. A step
    that runs the shared action (`actions/zizmor@stable`, `$/actions/zizmor`, or a SHA that item 8 lets stand) is also a yes: its
    `run.sh` holds the pin. No version and no shared action is a no. <!-- hand:ci-audit-step reads: .github -->
16. Does each `fetch-depth: 0` name the step that reads history? Run
    `grep -n -B4 "fetch-depth: 0" .github/workflows/*.y*ml`. A checkout with no reader named is a no
    (step 21). <!-- hand:ci-fetch-depth -->
17. Did this run of the skill run `pick_check.py` on the repo (step 22), with each finding fixed or
    recorded? A `missing-test` or `pick-miss` line is a finding. Any other non-zero exit is
    unknown. <!-- probe:test-pick -->
18. Does each sharded suite use its runner's shard flag, or every n-th file of the tree, or a guard
    that proves each case runs in exactly one shard (step 16)? n/a with no shards. <!-- hand:ci-shard-guard n/a reads: * :!*.md -->
19. For each run kind (draft, ready, merge queue, daily), is the job that the run waits on to end measured over
    several runs (step 1, `snippets.md`, section 1), and is it split where that ends the run sooner (step 15), or explained? Read the times
    from the repo's past runs first, also when its CI is off now. A job that plainly does little needs
    no clock. If a job's commands changed since those runs, say what the change adds. A job that the
    run waits on, with one run as its sample, or with no split and no reason, is a no. <!-- hand:ci-longest-job -->
20. Does each of these keep item 7: a remote reusable workflow that a job calls, and a tracked action that no
    job uses? Read its jobs or steps. n/a with neither. A third-party action has no hang stop, and that is no
    finding (decision `hang-stop`). <!-- hand:ci-hang-unread n/a reads: .github *action.yml *action.yaml -->
21. Does a draft push run the test files that the pull request edits (`snippets.md`, "Child's edited-tests job")?
    The `ci` probe's `edited-tests` item reads each tracked workflow. A repo with no test file answers n/a. A repo with no replay profile is unknown. <!-- probe:ci -->
22. Does a job run each test folder, and build each thing the repo ships (an app scheme, a Docker image)? List them,
    and name the job for each. One with no job is a no. <!-- hand:ci-coverage reads: * :!*.md -->
23. Where a scope output narrows a queue run: does an unread or empty diff, or a failed match command, turn everything
    on, does the script treat merge_group as a diff event, and does a check compare each path list with the files the
    suite loads, both ways? A strict run reads this row as `unknown - no reading` until the row is read, and that is meant.
    <!-- hand:ci-queue-narrowing n/a -->
24. In a public repo, does no job run on a self-hosted runner? Read each `runs-on:`, its matrix and its variables. One that
    does passes only where a record holds the owner's grant for it, and
    `gh api repos/<owner>/<repo>/actions/permissions/fork-pr-contributor-approval` reads `all_external_contributors`
    (decision `mac-runner-try`). A private repo answers n/a. <!-- hand:ci-self-hosted n/a -->
