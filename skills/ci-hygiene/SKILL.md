---
name: ci-hygiene
description: Use when a session creates or edits CI config (GitHub Actions, workflow files, .github/workflows, other CI files), or when the user says CI is slow, queued, or flaky, or when a session splits tests into shards or a matrix, or says "ci-hygiene", or when a session batches lane PRs into one integration branch, or a batch's integration run is red. Not for ordinary code edits. Keeps CI fast, cheap, and trusted.
---

Written for GitHub Actions. The same ideas apply to other CI systems. Commands and YAML are in
`snippets.md` in this skill folder. Read it when you write the config.

Each repo keeps its own CI facts, such as its job names, its check scripts and its own rulings, in its
own `.claude/rules/` file. claude-settings keeps them in `.claude/rules/ci.md`. That rule loads only
when a session reads a file it matches, so read the repo's rule by hand before you change its CI.

## Procedure

0. **Read the visibility first.** Run `gh repo view --json visibility`. See `snippets.md`,
   section 11. Note which steps apply. Steps tagged **(private repos)** save billed minutes only.
   The **Public repos** section applies to a public repo. An internal repo counts as private.
1. **Measure first.** Rank the CI step times of a finished run. Optimize only a step on the longest
   `needs:` path (step 12).
   Never guess which CI step is slow. Measure wall time on the slowest job, not runner minutes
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
   CI step may already run in parallel, or be cached. A `container:` or `services:` key on a Linux job earns its pull only by the container-pays test in decision `ci-container-earns-its-pull`.
3. **Run slow checks only on their inputs.** Run a slow check after a change to the files it reads.
   Detect the change with `git diff` against the base commit. Add a nightly full run and a manual
   trigger. If detection cannot read the diff, run the check. That fails safe. A check that cannot
   read its own input exits non-zero in CI, never 0. CI reads the exit code as the verdict (decision
   `ci-unknown-is-red`, an unknown read is red in CI).
4. **Cancel superseded runs.** Set `concurrency` with `cancel-in-progress`. A new push to a ref then
   cancels the old run on that ref. Never cancel a run on the default branch. `cancel-in-progress: false`
   is not enough. A group keeps one pending run, and a newer run replaces it. Main's push runs share
   one group (owner, 2026-11-25 12:38 CST: option a; decision `test-strategy-reset`). A queued push run
   that a newer push replaces is cancelled before any job starts, so a red is blamed on a span of pull
   requests until the earlier run finishes. Put the PR draft state in the group, as `snippets.md`,
   section 4 shows. A draft run skips the heavy jobs (step 11), so it must never cancel a ready run.
   Runners with a low concurrency cap, such as hosted macOS, queue first.
   A workflow whose `pull_request` types include `labeled` or `unlabeled` keeps label runs out of the
   push group. This applies to a workflow-level group with `cancel-in-progress: true`. Key label runs
   (`labeled` and `unlabeled`) on `github.run_id`, so each has a group of its own. Key every other event
   on the ref, so a push still cancels the older run. Or leave both actions out of that workflow's
   `pull_request` types. Do not put the event action in the key: `opened` and `synchronize` would then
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
   gets the same stop. A third-party `uses:` step gets none. A step whose line finds no `bin/hang-shell` gets a
   `::warning::` and no stop. A silent loop that keeps starting short processes is not stopped. It runs
   to GitHub's 360-minute job limit, which `merge.deadlineMinutes` in `.github/stamp.json` matches.
   Decision `ci-job-caps` holds what each cap was. The merge tool's `warn` mode and `job_caps` read a
   cap only in a repo that sets one. When a job is slow, split its slowest suite by family into its own
   job (step 15). Give the measured CI time before and after. Decision `test-strategy-reset` (a test
   must not fail on runner speed) holds that split.
6. **After a merge, read every run the push starts.** A deploy or nightly workflow is not a required
   check. So its failure shows on no PR. See `snippets.md`, section 6.
   A `merge N --confirm` also starts a watch of its merge commit's push run (the CI wake hook; the CI wait decision, `ci-wait-reads-run-status`). The watch wakes the session only on a verdict that needs a person. On first red, rerun the failed jobs as the line names them (`gh run rerun <id> --failed`), and set one check-in at the rerun's end, by ruling `own-1015-a-rerun-first` (owner, 13:30 CST Dec 6, 2026, page item 1015, option a). A red again on the rerun is a new break: find an open fix with `merge --touches --run <id>`; with none, open a revert PR as a draft through the normal path. The revert-or-fix pick stays the session's. Open, not settled by that ruling: what counts as a flaky job, whether a cancelled attempt counts, and where a flaky list lives.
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
8. **Batch lanes.** Every repo runs the per-lane flow (decision `all-repos-switch-together`). The batch rules below apply when the situation calls for a batch.

   Per-lane flow: each PR merges alone through the merge tool, on its own green run and the review its risk needs, or joins a batch by the situation (rule `git-integration-branch-merge`; decision `session-tiers`, the owner's 10:23 CST Nov 20 ruling). Joining a batch is decided by the batch verdict, not a count: when k lane lints cost more minutes than one batch lint plus the clash rate times one rebuild, `combine_train.batch_verdict` folds a backlog, on measures read from the closed integration PRs, and any unknown measure goes alone (decision `session-tiers`, 'Merge alone or combine', design item 2; owner 15:27 CST Nov 25: no fixed count triggers a batch). Each lane PR goes ready after its last review, and again after any return to draft. It merges on whichever proof of its head arrives first: a green `all-jobs-passed` rollup or, where main has no merge queue, a local lane-lint PASS or the green rollup of the head under clean merges of main (decision `merge-needs-current-base`: while main has a merge queue, only a green run of the live head counts; decision `draft-until-reviewed`, owner ruling 2026-11-20 13:06 CST). On a computer, lint first by default where main has no merge queue and the lint is likely to finish before CI (decision `draft-until-reviewed`, ruling Q2, when a lane PR goes ready; owner, 12:44 CST Dec 1, 2026: "correct"); the lint waits on the load brake (decision `machine-load-brake`). After a merge, when a passing PR run proved the tree, main's run skips (rule `roles-each-layer-proves-once`). A breaking merge is one after which main's newest finished run is red. Its revert PR is an ordinary lane PR, with no flag on a known red (decision `no-merge-onto-red-main`). A PR may merge onto a red main (owner ruling Q5 v, 2026-11-20 10:42 CST): the red becomes the top lane, by revert or fix: its first act is a rerun of the failed jobs, then, if the rerun stays red, the revert-or-fix lane (ruling `own-1015-a-rerun-first`, owner, 13:30 CST Dec 6, 2026), and the merge tool prints main's red checks and failing tests on each merge. A revert merged with its tree proven reads main green, so the red line stops (owner ruling `own-823-b-revert-merge-lifts-red`, 2026-11-14 15:04 CST).

   Every repo combines lanes into one integration branch and one integration PR when the situation calls for it (decision `session-tiers`, the owner's 10:23 CST Nov 20 ruling). A batch runs one
   CI run (rule `git-integration-branch-merge`, one CI run per batch). Only the integration PR goes
   ready. Each lane PR stays a draft until the integration PR merges. A cloud session runs no lane lint where CI
   can prove the head: it reads its pull request's CI run (decision `cloud-lint-goes-to-ci`). On a computer whose main has a merge
   queue, no routine lint is owed (same decision). Elsewhere a lane runs `~/.claude/bin/merge --lane-lint <pr>` before it merges, and a session that batches its own PRs runs it again on
   each head before the build starts, once per lane, all lanes at once (decision `lanes-run-no-full-ci-job`; owner, 2026-11-18 19:32 CST). Each `merge --lane-lint`, each `merge --ready`, each `bin/ci-job --lint` and each full `bin/cheap-lints` waits inside itself on the load brake. `bin/cheap-lints --diff` waits for no CPU and refuses only at a full disk. Where the compile queue is on, a test run or a build is refused at any load unless it runs through `compile-queue run -- <command>`, background calls and agents' calls too. The queued run waits as long as it needs. While the CPU is at its busy limit, the queue may refuse one whole test-file run that the draft run on GitHub takes, or one red run that the checks run can prove. It tells the session to commit, push and read the run on GitHub (decision `machine-load-brake`). A test file the draft run does not take, a mutant, a build and a red run CI cannot prove still wait their turn here. A red lane does not join. The session that batches
   marks the integration PR ready after its last review, and again after any return to draft. The PR merges on whichever proof of its live head arrives first: a green `all-jobs-passed` rollup, or, where main has no merge queue, a `~/.claude/bin/merge --lane-lint <PR number>` PASS on the head. The ready route (`merge <pr> --ready`) runs the repo's ready checks (`merge.readyChecks`).
   Start each run with no load read of your own: the run waits on the load brake (decision `machine-load-brake`), and refuses at a full disk. Each `merge --lane-lint` run goes through `verdict` in the background, in its own command, with no Bash `timeout`
   (the check-timeout guard rule refuses any `timeout` on it, a pick of the Sim Manager, decision `background-check-through-verdict`); only a hang stops it (decision `hang-stop`). When the disk refuses one, free space first, then retry (decision `lanes-run-no-full-ci-job`).
   A lane's `merge --lane-lint <pr> --touched-tests` runs each test file the diff touches, once, in the lint worktree, after the lint passes. HEAVY and needs-setup tests skip, each printed as `skip <test>: <reason>`. A test with no output and no CPU, or only repeated lines, for 600 s is stopped by the hang stop and reads unknown, which no `--lint-unknown-ok` reason lifts; a test whose path names `mutate` gets the same 600 s stop. That catches a test that fails only on that head before the CI run. A ref target posts no comment, so it cannot
   satisfy the join. The integration PR's lint runs the mutation test when the batch touches a mutation test file. A FAIL keeps it a draft. The lint counts a clash between two heads only when both
   merge clean with their base (decision `lanes-run-no-full-ci-job`). A hand list of checks never stands in for that run: `bin/ci-job`
   reads its steps from the workflow, so it cannot miss one. A lane never runs a whole CI job
   (decision `lanes-run-no-full-ci-job`, a lane runs no full CI job).
   **When the build starts, freeze the lane set** (decision `batch-freeze-lane-set`, a batch's lane set
   freezes at its build). A release or a drop that arrives after that goes to the next batch. It never
   triggers a rebuild. The one change after the freeze is the drop of a blamed lane, with any
   lane that depends on it. A lane is blamed when a red run of the batch head names it. Build the batch as a draft,
   mark the integration PR ready, with no rebuild between. It merges on whichever proof of its head arrives first: a green `all-jobs-passed` rollup, or, where main has no merge queue, a batch-head lane-lint PASS
   (decision `draft-until-reviewed`). A draft run skips the heavy jobs, so never rebuild a draft batch
   only to close it. The
   next batch builds and runs on top of the one in CI. A drop
   changes the running batch's head, so the next batch is built on the new head before the running batch merges.
   A PR that merges alone uses `merge <pr> --confirm`, which takes one PR, with no batch to build, freeze, blame or stack.
   Never push to a ready PR while its CI run can still go green. A late lane joins the next batch.
   Once a job is red, push the lane drop or the lane fix at once. The push cancels the old run, and
   the new run is the re-run. A lone lane is its own integration PR. When the pull request that replaces a lane PR opens, the lane PR closes as replaced, and its branch stays, unless it is a batch member.
   At `--ready`, a `Replaces #N` or `Carries #N` line closes the pull request it names, when this pull request is not an integration PR.
   A batch member closes only after its integration PR merges, with a pointer comment, and not at `--ready` (decision `session-tiers`, the close bullet under 'Archive'; `merge/merge.py` `close_members_landed`). The tool reopens each lane it closed that is marked Dropped
   at the next lint pass.
   When the integration run is red, read the failing job. Find the lane whose files it touches.
   Search one lane merge commit at a time: for each lane merge commit `M` on the integration branch,
   run `git diff --name-only M^1 M` or `git log -1 -m -S<text> M` as its own command, and print the
   lane's name on the line before its hits. Each hit then names exactly one lane. Never run one
   search over the whole range, such as `git log -p -S<text> main..<integration>`, and never run
   two searches in one command: their output joins and the hits blame the wrong lane. A hit in two
   lanes is two names, so read each lane's diff before you drop either. Example: the failing job
   reads `lint/foo.py`. Lane A's own search lists `lint/foo.py` and lane B's lists nothing. Blame A.
   (At 17:10 CST on Nov 8 two searches printed together, so the runner blamed lane B for lane A's
   red.) Then the red is the top lane: revert the blamed lane's merge as an ordinary PR, or fix it, with no flag on a known red (rule `git-red-main-reverts`). A lane whose merge was reverted re-applies its diff after it merges main, and checks that each
   file is there. A job that ends at GitHub's 360-minute limit with no red CI step has a loop that the
   hang stop does not stop: fix the loop or split the job. That is not a reason to drop the lane.
   A lane that is red on form (record format, version bump, lint) is dropped like any red lane. Its
   fix goes in its own lane, and it joins the next batch.
   A lint red that `bin/ste-changed` passes, while it blames an old `ste-lint` pin, is not a strike
   (decision `action-pins-follow-sessions`). The session moves that pin to `@stable` in a lane of its
   own, with no question. That lane's reviewer checks only that it changes nothing but pin lines, to `@stable`,
   and the `ref-pin` line of `.github/zizmor.yml` (step 7). The tool's printed remedy still names a SHA of main: a known gap.
   Put the fix on the lane branch, never on the integration branch. Run CI again, once, and merge the
   rest. A drop restarts CI at once and re-lints no lane that stays: each lane was linted at hand-off and
   once at the join, before the build, and the batch head once, before the merge (decision
   `batch-freeze-lane-set`). Fix the dropped lane in its own lane. It joins the next batch after its fix. A lane that failed
   round 3 (rule `roles-review-cap-three`, three review rounds) is the exception. Drop it. Its part that works lands in its own
   pull request, and the rest goes in a new lane that starts at round 1 (decision `hold-unsafe-after-round-3`). Nothing waits for the owner.
   Another ready PR's run holds no merge. A merge needs a green
   run, or, where main has no merge queue, a lane-lint PASS on a pending one, and a clean merge with the base tip (decision
   `merge-needs-current-base`). The head need not hold the tip.
   "No conflicts" does not prove the lanes work together. A green integration run does not prove that
   no line was lost either. Run `lint/check_silent_undo.py` before the merge. First run `git fetch origin <base>`. Then pass `--upstream origin/<base>`, the PR's base branch, `--head <head SHA>`, the PR's head commit, and `--strict`, as CI does. Without `--strict`, a local run exits 0 on UNKNOWN, so a skipped check reads as clean.
   GitHub's merge queue needs an organization-owned repo. A personal repo batches by hand or through
   the merge tool.

   Observed 2026-12-13 on swlshiv/claude-settings, which an organization owns. GitHub documents none of the first two.
   - A queued pull request refuses pushes, even after it returns to draft. It stays in the queue. To push, dequeue it (GraphQL `dequeuePullRequest`), push, pass review again, then queue it again.
   - An entry whose group run failed reads UNMERGEABLE. It stays while an entry ahead of it is unsettled. When that entry merges, GitHub removes it at once (reason `failed_checks`). Entries behind it that failed too rebuild without it.
   - An UNMERGEABLE entry with no group build (a clash) gets no CI runners. Later entries build past it. It stays after the merge it clashed with until a person removes it.
   The claude-settings CI rule names the pull requests that showed each one.

   **After a batch merges, route the PRs that now conflict with main.** In the same turn as the merge
   report, the session that batches runs `merge --release-check N... --lint N@<live head>:PASS` (the full 40-hex head) on the handed-in
   lane PRs. Without the lint verdicts, every line FAILs on the lint. A line that says `not clean (merge
   conflict)` names a PR that conflicts with the new main. A line that says `unknown` does not say there is a conflict. Route a PR only when the
   conflict is the line's only reason. A line that also says the log was edited needs the full review. A line that also says the log is not done follows the ledger's `lane round n`.
   The session that builds the batch names each conflicting PR to its lane and picks nothing per PR, so no coordinator pick is
   needed. The owner's ruling holds the route after a PASS fix verifier (record `pr-review-record`, The review
   a changed head owes). On a log with no Fix check line, the ledger and `--fix-check` take one fix verifier
   too. A passing one ends review, so an older head owes no full review (record `pr-review-record`, The review a changed head owes). Each named lane does these acts in its own checkout:
   1. If the PR is ready, return it to draft first. Merge main into the lane branch once: `git fetch origin main`, then `git merge origin/main`.
      Resolve the conflicted paths only. Never rebase, never force-push, never edit a path git merged
      without conflict. Push the merge. A review log can only name a head that is live.
   2. Spawn a fresh fix verifier. Its brief opens `Fix check`, and gives the reviewed head (the
      Head of the PR's newest review log), the conflicted paths as the named finding. The brief names the read: for each conflicted path, `git diff <merge head>^1
      <merge head> -- <path>` and the same with `^2`. `git show --cc` prints nothing for a conflict that
      took one side whole, and `git diff origin/main...<merge head>` holds the lane's whole diff.
   3. Post the log with `~/.claude/bin/merge <pr> --review-record --head <merge head>`, then the
      earlier `--round` lines, and `--net-value` when the earlier log has them, copied in,
      then `--fix-check <reviewed head>:reviewer:sonnet:<PASS|FAIL>`, then `--post`. The tool posts the
      log as a PR comment. The tool refuses a chain it cannot prove (record
      `pr-review-record`, the fix verifier order).
   4. Get a proof of the merge head: a green CI run of it, or, with no merge queue and on a computer,
      `merge --lane-lint <pr>`. Where no CI run can prove the head, that lint is the proof, in the cloud too. Then merge.
   A passing round, or a PASS fix check after any round, ends review for every change, with no net value owed.
   A negative net value still does not land (record `pr-review-record`). A PR that merges clean needs no fix verifier and no new log: the log
   stays valid (record `pr-review-record`, clean merge survival). It still needs item 4 of this list, because the
   lint verdict names an exact head. A refused chain means that the lane gets the full review of its
   new head. Two examples: a second fix verifier on a head whose record is open (its fix verifier FAILed), and, after a
   PASS fix verifier, a merge whose second parent is not on main. The first fix verifier on a log with
   no Fix check line meets no merge-shape test, so the verifier's read is the check there. The lane never works around the refusal. A FAIL starts a
   new lane at round 1.
   **Lanes bring main in only on conflict; the merge tool does one main-in at merge time and keeps the green run
   (needs claude-settings PRs 3481 and 3552 on main)** (owner, 2026-11-17 14:20 CST, page item 925 `main-in-once-before-lint`,
   pick d; rule d, decision `merge-needs-current-base`).
   The lint step (`merge --lane-lint`) pushes no merge of main into a lane's branch. It lints the merged tree of
   the head and main's tip, a conflict still stops it, and its PASS names the head the branch holds (owner,
   23:31 CST Nov 28, 2026, question 20, option 20a, "approved"; decision `merge-needs-current-base`). The
   `--ready` step merges main into no head: a clean head is kept and the green draft run stands (owner, 21:53 CST Dec 7, 2026, extending pick 1072 a; decision `merge-needs-current-base`).
   Batches across sessions follow the same situation rule, in every repo (`git-integration-branch-merge`).
9. **Wait without loops.** Wait for the CI-wake notice that follows `gh pr ready`, a draft
   create or a push to a draft, except a call that starts no watch (a failed call, or a background push in a form that decision `ci-wait-reads-run-status` lists under "Not watched"). A push to a ready PR starts no notice. On a computer, where main has no merge queue and the lane lint is likely to finish before CI, wait on its PASS rather than on CI (decision `draft-until-reviewed`, ruling Q2; owner, 12:44 CST Dec 1, 2026: "correct"). Run `merge <pr> --ready` first. A cloud lane sends its role and step in that same call:
   `merge <pr> --role lane --step <step> --ready` (usage in `merge/merge.py`). `--ready` makes the ready mark itself, in cloud by REST
   (route pr-ready-gh-api-cloud). When it exits 0 with the line "stays a draft (", do what the reason after it says (on a
   computer, `gh pr ready`). A cloud lane never marks by MCP: the guard refuses it (`lane_mcp_ready_hit` in `hooks/guard_merge.py`, reason `LANE_READY_REASON`; rule `merge-role-proof`). Never mark
   before `--ready` has run. Then run `merge <pr> --confirm`. The tool's
   printed hint gives those last steps (decision `records-index-at-merge`). The same CI-wake notice is meant to follow (decision
   `ci-wait-reads-run-status`; seen in cloud for draft and ready runs, but a machine restart ends the watch), so
   also wait on the PR subscription and a check-in. Never run `gh run watch`. One watch made 131 API calls in one minute (decision
   `ci-wait-reads-run-status`, CI waits read the run status). Never poll with a sleep loop. Repeated
   `gh run view` or `gh pr checks` calls are a poll. To wait for any other condition, use the
   Monitor tool (decision `agents-wait-with-monitor`, agents wait with the Monitor tool). See
   `snippets.md`, section 9.
   A cloud session waits on its PR subscription, with a `send_later` check-in (`git-ci-wait-checks-in`).
   A red run's `ci-done-comment` posts from the last job. In the desktop app a plain comment woke a session once (claude-settings PR 5106, one sample), so do not count on it: keep Auto-fix on, and set a check-in after a red or unknown verdict (`git-ci-wait-checks-in`).
10. **Prove each new check red once** (`verification-trust-guard-after-red`; recipe: skill `fresh-prose`,
    Proof). A pipe hides a check's
    exit code. `lint | tail -1` exits 0 when lint fails. So a commit after it runs on a red check.
    Decide on the command's own exit code. See `snippets.md`, section 10.
11. **No heavy CI on a draft.** Run the PR workflow on `opened`, `synchronize`, `reopened` and
    `ready_for_review`. Skip every heavy job while the PR is a draft. A repo may skip every job, as
    `snippets.md`, section 5a does, or run its lint jobs on a draft. Where
    every job skips, the rollup job skips too. Its `if:` is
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
    ran, or start a manual run. See `snippets.md`, section 5b. Never mark ready in the same second as the
    create. The merge tool refuses an all-skipped head. Incidents: claude-settings PR 352 (per-file checkout in a
    worktree) and claude-settings PR 360 (rm rules beside a redirect).
12. **Cheap checks first.** Give each expensive job `needs:` the cheap static job. A red static check
    then stops the shards from starting. The static job's time adds to the longest path, since the
    shards wait on it. Measure that job too (step 1).
13. **Merge tiny jobs (private repos).** Each job bills its minutes rounded up, plus its setup
    (measured; GitHub does not document per-job rounding). Put checks under about a minute into one job. This saves money in private repos only. Standard
    hosted runners are free in public repos. Measure billed minutes and wall time before and after.
    Merged jobs can make the wait longer. For wall time, see step 15.
14. **Cache the install.** Cache the package install. For example, `actions/setup-node` with
    `cache: npm`. Measure the CI step before and after.
15. **Split the slowest job for wall time.** Use it where minutes are free, as in a public repo.
    Step 13 saves money, not time. Split the slowest serial job into parallel jobs. Try these in
    order, and measure after each (step 1):
    (1) Fix a case that is slow for no reason. Read the case times from the runner, such as
    `pytest --durations=0`.
    (2) Move a step off the longest job to a job with room. A move adds no setup.
    (3) Add shards. Each shard repeats the checkout and the setup. Shards past the account's
    concurrent-job limit queue, so count both first.
    Before you add shards, look for one setup that many processes repeat, and build it once.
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
    own shard flag first (`snippets.md`, section 21). Then read each shard's seconds. When one stays
    long, balance by seconds where the runner can, else split its slowest file. Before the split, name the job that ends last and read its time. Splitting only jobs outside the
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
    A merge queue run holds the changes of the entries ahead of it, so a red may not be its own. Before you call a red
    yours or a flake, read the failing cases of the entries ahead. Example: claude-settings PR 5721 went red (run
    51653596021) on cases that the runs of PR 5672 (51653585145) and PR 5720 (51653592055), both ahead of it, had
    failed. The queue dropped those two and built it again, and it merged unchanged.
    When the same case turns two unrelated queue runs red, and no entry they share caused it, it is flaky: each red rebuilds every entry behind it, so find
    its cause at once. One cause to look for: a test starts a program in the background, then polls its output file.
    The file still holds the previous case's text until the program opens it. Empty the file before the start (claude-settings PR 5680).
    actionlint 1.7.12 refuses both keys, so a repo that runs it waits for a version that takes them.
    claude-settings runs most of its lint jobs and its merge and install suites this way. The merge and install job took 1044 to 1201 s in a row
    (3 queue runs, 51499989065 to 51501024971) and 397 to 530 s side by side (5 queue runs, 51504573747 to 51517345949), on Dec 23, 2026.
    A job that takes its proof from other jobs of the same run compares the tree those jobs tested with its own.
    In a merge queue run it never asks that the merged tree equal the pull request's. It asks that the merged
    commit hold the pull request's head. That holds only where the queue merges by merge commit. A queue that squashes
    or rebases makes new commits, so there the job does its own run. A shard whose steps all skip still reads success,
    so the proof also reads the flag that says the shards ran.
16. **Guard every split.** A split-job guard pins each suite's CI step `if:`, `shell:` and
    `!cancelled()`, and no env that overrides the scope. The rollup needs
    every shard job. A split written by hand (named shards, or a list in a file) also needs a guard
    that each case runs in exactly one shard, and that the shard total equals the number of jobs. A
    test that counts a shard variable matches its whole name: `GUARD_SHARD` is part of
    `REPORT_GUARD_SHARD`. A runner's shard flag, or every n-th file of the tree, needs no such guard.
    A bad or missing shard value fails. A filter, case name or hand-written shard that selects no case must exit
    non-zero (decision `zero-cases-fail`: a run of zero cases is a failure). A runner's own shard flag
    is not in that list: it can pass an empty shard, and the other shards run its cases. A repo where a
    split dropped a case records that in its CI rule. A CI step's `if:` names only its own scope flag, or a non-PR
    event (step 19).
    Prove a move too. Read the workflow before and after with a YAML parser, and compare every step with its
    `if:`, `shell:`, `env:` and `run:`. Only the steps you meant to change may differ. A text diff of a large move hides a lost step.
    Then search the repo for each job id and step name that moved: tests, scripts and the path map of the scope
    job. A new helper file that a suite imports needs a row in that map, or an edit to it starts no suite.
    A tool that copies part of the repo to run a suite there, such as a mutation test, must copy the helper too. A check
    that pins a step to its job can turn an older open branch red. Merge main into that branch.
17. **Slice tests on a slow platform.** On PRs, run a platform-specific test slice. Run the full suite
    in the daily run. A repo may name a platform as slice-only, or keep its slow jobs off push runs. A
    job kept off an event that way carries the guard in a job-level `if:`, because a step-level skip
    still starts the runner (step 13); step 19 says which jobs may do so. The repo's CI rule names its
    slow-platform jobs, the events each runs on, and the daily skip.
18. **Profile before you refactor test setup.** Compare setup time to test-body time. If the saving is
    under 20%, stop.
19. **Run one scope job first.** Make it a cheap Linux job named `scope`. Every other job needs it.
    A scope skip sits on the CI step that runs the suite or lint. A job that runs only on a daily or
    dispatch run carries its event guard and its flag in a job-level `if:`, because a step-level skip
    still starts a runner and bills its setup minutes (step 13), macOS most. The repo's CI rule names
    those jobs. Decision `same-check-kinds` (every repo runs the same check kinds)
    and decision `main-branch-protection` (the branch protection on main) hold the rule. The rollup fails a
    skipped job it needs, and it does not need those jobs.
    Apart from those jobs and the push-off jobs (a job whose job-level `if:` is `github.event_name != 'push'`
    with the records-only conditions; the repo's CI rule names them), a job-level `if:` holds only the draft guard, or the records-only condition
    `needs.scope.outputs.records_only_skip != 'true'`. That condition stands alone, or joins a shard's
    draft guard as `(draft guard) && it`, or joins the guard of `ci-done`, or joins a push-off job's guard as `(push guard) && it`. A records-only run skips those
    jobs. The rollup reads that all-skipped run as green on the output `true` alone. A job that runs only off pull
    requests, such as a push-only job, also skips at its CI steps. A job-level trigger guard would
    skip a needed job on every PR, and the rollup would fail on it. Each scoped CI step's `if:` names
    its scope flag and `|| github.event_name != 'pull_request'`, so push, nightly and dispatch runs
    start it. See `snippets.md`, section 19.
    Two jobs may share a flag. A docs-only PR skips the code suites. Lint CI steps still run. An
    unreadable diff or an unmapped path runs everything.
20. **Skip a push whose tree a PR run already proved.** The `push-skip` job runs the shared action
    `actions/push-skip`. It says skip only when the push tree equals the head tree of a merged PR
    (a `batch-*` PR or a lone lane) whose run passed: every suite job passed. A step that scope skipped does not stop the skip.
    A direct push, an admin merge, a tree mismatch and any read error run everything. A schedule or
    dispatch run never skips. A suite a narrowed PR run left out is not run on main until a later change touches it. Decision
    `push-skip-on-proven-tree` (a push skips on a proven tree). See `snippets.md`, section 20.
21. **Check out the head tree only, unless a step reads history.** A job takes `fetch-depth: 0` only
    when one of its steps reads history or another branch (a base diff, `merge-base`, `git log`,
    a ref such as `origin/main`; a suite that skips its rows on a shallow clone counts, since it stays green), and a comment above its checkout names that reader. Every other
    job keeps the default depth, which fetches one commit. Full history costs time per job, and a repo with many branches pays more. Decision `ci-checkout-cut` (checkout depth follows the reader) holds the measure.
22. **Run the test-pick check.** Every run of this skill on a repo runs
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
    | `shared: <path> n/m` | the path picks more than half of the tests | Split the shared file, so each test loads only the part it uses. A file every test reads stays: record it |
    | `skip-any: K of N`, K low | few changes skip any test | Fix the `no-rule` and `shared` lines, the usual causes |
    | `whole-tree: <suite>` | the suite runs on every change | Move each check that reads named files to a suite those files pick. Record the rest |
    | `checked-by: <path> <check>` | a shared check reads this config, and `select` printed no test for it | Nothing |
    | `gone: <count>` | changed paths that HEAD does not hold, with no `no-rule` or `shared` line | Nothing |
    | `every-test: <path>` | the profile's lockfile, or the `package.json` beside a `package-lock.json`, picks every test | Nothing |
    | `missing-test: <path>: <test>` | `select` names a test file that is not there | Re-point or drop the name. Build the list from the tree where you can |
    | `select-failed: <path> <why>` | `select` crashed, hung or did not start | Run the printed command in that checkout. Install what it loads. It must exit 0 for a path that is gone |
    | `pick-miss: <run>: <test>` | today's pick of a stored red run's changes leaves out a test that failed it | Fix `select`, or the queue's pick, until the stored run replays clean |
    | `stale-case: <run>: <path or test>` | a stored test or changed path is gone, so the run is not proven | Re-point the name in `skills/ci-hygiene/red_runs/<run>.json` in the checked repo's own checkout, never under `~/.claude`, or delete the file |
    | `ERROR no profile named <name>` | the repo has no profile | Pass `--profile-file` with `tests` (a pattern of test paths) and `select` (an argument list that holds `{path}`), or add the profile to `REPLAY_PROFILES` in `hooks/mutate_guard.py` |
    | `ERROR ... stale` or `... shallow` | the checkout lacks commits | Run it on a checkout at `origin/HEAD` with full history |
    | `ERROR no tracked file matches ...`, `ERROR the profile ...` | the profile is wrong | Correct its `tests`, `select` or `suite_filter` |
    | any other `ERROR` | the report could not be read | Unknown. Fix what the line names |

    `no-rule` clears by a printed test, or as `checked-by` or `gone`. `CHECKED_BY` in `pick_check.py` lists the
    configs of `checked-by`. A `zizmor` or `code-check` config needs a workflow step that runs the check on a
    change. For any other `no-rule` line, find the cause:

    - A test reads the path and `select` cannot see it. Teach `select` that link.
    - A test runs a script with no file extension, and that script imports the path. `select` must read
      such a script as code, by its first line. When a changed code file has no test, a queue run that picks
      by changed file runs every test. A test that only globs or lists the
      file's folder is not its test.
    - Every test reads it, such as a config file. Print every test. The line then shows as `shared`, or as
      `every-test` for the lockfile and the `package.json` beside a `package-lock.json`.
    - No test covers it. A test-author extends or writes one, or you record the gap.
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

In the shared form, the branch protection names no required check. `merge.requiredChecks` in
`.github/stamp.json` says `"protection"` for a repo that names its checks there, so `merge` reads the names from there. A pinned list in
`stamp.json` stops `merge` when it differs from a non-empty list in the ruleset, or in classic protection
when the ruleset names none, and the refusal names both sets. An empty or unreadable list does not stop
`merge`: the pinned list stays in force, and an unreadable one is said aloud. A rename edits the protection. A PUT on the protection API replaces the whole rule. It drops any field
you leave out (decision `main-branch-protection`, the branch protection on main).

## Docs

CI claims in README or docs go stale too. See the `fresh-prose` skill.

## Opt-in templates

Each template has one home: a composite action under `actions/<name>/`, or a plain file (decision
`opt-in-ci-templates-composite`, opt-in templates are composite actions). Adopt an action with
`uses: swlshiv/claude-settings/actions/<name>@stable`, or copy the file. Each line below
gives the action's purpose from its `action.yml`.

The seven opt-in templates of that decision:

- `all-jobs-passed`: fan-in check. Fails when a needed job failed, was cancelled or was skipped.
  The caller sets `needs: [...]`, `if: always()`, and `with: needs: ${{ toJSON(needs) }}`.
- `ci-done-comment`: posts one PR comment when a run ends with a failed or cancelled job. The caller
  is the last job. It sets `needs:` on every other job,
  `if: ${{ !cancelled() && github.event_name == 'pull_request' && !github.event.pull_request.draft }}`,
  `permissions: {pull-requests: write}`, and `with: needs: ${{ toJSON(needs) }}`.
- `ci-alarm`: opens or comments on one issue when the latest completed run per workflow and per
  event group on a branch (default `main`) is red. Groups: `actions/ci-alarm/events.json`. Runs of
  other events, such as a Pages build, a `workflow_run` or a `repository_dispatch`, and runs of a
  deleted workflow, are not judged. A failed `gh` read prints `unknown` with a warning, never a red
  job. The caller is a scheduled workflow with `permissions: {actions: read, issues: write}`. It
  needs no checkout.
- `readme-links`: checks the external https links in a markdown file (default `README.md`). Run it
  from a weekly schedule, never per PR. `open-issue: true` opens or updates one issue.
- `ruling-kind`: fails a PR that adds or edits a record with no valid Kind line. The caller needs
  checkout at `fetch-depth: 0`. It fails closed when the base cannot be read.
- `claude-md-cites`: fails a run when a unit of the caller's rule files (`CLAUDE.md`, `.claude/**/*.md`,
  `docs/rules/**/*.md`, `skills/ci-hygiene/SKILL.md` and `snippets.md`) copies claude-settings record text instead of naming the record. On a pull request it also
  fails when a record and a rule unit that cites it change without each other (probe group `aligned`), unless
  the PR body has `Rules checked: <record> — no change`. It reads the PR body from the event through env. The
  caller needs checkout first, at `fetch-depth: 0`, and must not skip it on a docs-only change: records are `.md`.
- `githooks/main-ref`: refuses a local move of main to a commit that origin lacks. Run
  `sh githooks/main-ref/install.sh` in each clone. `sh githooks/main-ref/install.sh --check` writes
  nothing and compares each armed copy to main; the shared pre-commit runs it and refuses a commit
  while a copy is missing or behind main.
- `testing/skip-locally-fail-in-ci.mjs`: wrap an env-dependent probe in `needEnv`. It skips locally,
  and fails when `CI` is set.

The other composite actions in `actions/`, in the same home:

- `code-check`: one type check and one lint for defects per language. The caller needs checkout at
  `fetch-depth: 0` and setup-python.
- `zizmor`: audits the caller's workflows and actions with one pinned zizmor (input `paths`, default
  `.github/`). The caller needs checkout and pipx on PATH. `run.sh` holds the pin.
- `playwright-setup`: installs the Playwright that a lockfile pins, and its browsers. No apt step by
  default.
- `ste-lint`: runs `lint/ste_lint.py` on changed Markdown, or on every file with `scope: all`.
- `stamp`: runs `stamp.mjs --check` on the records. A pending record on the default branch fails it.

## Audit a repo

Run these checks against `.github/workflows/*.yml` and the branch protection. Answer yes or no, or
n/a where an item says so. A no is a finding. A read that cannot run is unknown, never yes or no (rule
`verification-report-unknown-reads`, report a read that cannot run as unknown).

1. Does a job named `all-jobs-passed` exist? Read `.github/workflows/*.yml`. <!-- hand:ci-rollup-job -->
2. Does that job list every other job in `needs:`, with `if:` holding `always()` and
   the draft guard? Read its job block. A job skipped by design may stay off `needs:` when its own
   job-level `if:` skips it on every `pull_request` event, such as a nightly-only or push-only job. A
   PR can then never turn it red. Read that job's `if:`. A job off `needs:` that can run on a PR is a no. Three jobs are
   no finding: `ci-done`; the marker job `queue-deferred`, when its `if:` is the one in `snippets.md`; and the
   edited-tests job, which has a workflow file of its own and runs on drafts only.
   A job with a scope flag in its job-level `if:` stays in `needs:`, and `scope-skips` names it with that flag. <!-- hand:ci-rollup-needs -->
3. In a repo with no merge queue, does branch protection require no status check (ruling `own-all-jobs-passed-removed`, 2026-11-15 19:08 CST), or only one that
   the repo's own ruling keeps and its CI rule names? Read `gh api repos/<owner>/<repo>/rules/branches/main` and
   `gh api repos/<owner>/<repo>/branches/main/protection`. Read each `required_status_checks`. A 403 is unknown.
   In a repo with a merge queue, the queue ruleset must require `all-jobs-passed` (owner, 2026-12-22 15:06 CST; decision `main-branch-protection`). <!-- hand:ci-required-checks -->
4. Do the PR triggers include `opened`, `synchronize`, `reopened` and `ready_for_review`? Read each
   `on: pull_request: types:` line. A repo with a merge queue also names `merge_group` under `on:`. The
   edited-tests workflow (`snippets.md`, "Child's edited-tests job") serves drafts only, so it must leave out
   `ready_for_review`. <!-- hand:ci-pr-types -->
5. Does every heavy job skip on a draft, directly or through `needs:`? Read each job's `if:` and `needs:`. <!-- hand:ci-heavy-on-draft -->
6. Does the top-level `concurrency:` group hold the PR draft state, and never cancel a default-branch
   run? Read the block. Compare it with `snippets.md`, section 4. <!-- hand:ci-run-groups -->
7. Does no job or step set `timeout-minutes`, and does each `run:` step run under a hang-shell line
   (decision `hang-stop`)? The `ci` probe's `hang-stop` item reads each tracked workflow and each local action
   that a job uses. Item 20 holds what it does not read. <!-- probe:ci -->
8. Is every `uses:` pinned by a full 40-character SHA, except same-repo `$/` actions and every
   `swlshiv/claude-settings/actions/<name>`, which pins the literal `@stable`? A SHA pin of a claude-settings
   action is a finding, unless the repo has a known exemption with the owner's grant (decision `compliance-defined`).
   No exemption covers `all-jobs-passed`: the owner did not approve a SHA pin for it (decision `all-jobs-passed-pins-stable`). Run
   `grep -n "uses:" .github/workflows/*.yml` and read each line. A local `./` call is a finding under
   zizmor 1.30.0 or later (step 7). <!-- hand:ci-action-pins -->
9. Does every `actions/checkout` set `persist-credentials: false`? Run
   `grep -n -A3 "actions/checkout" .github/workflows/*.yml`. <!-- hand:ci-checkout-creds -->
10. Is the top-level `permissions:` read-only, with `contents: read` or narrower? Read the lines above
    `jobs:` in each workflow. <!-- hand:ci-token-scope -->
11. Is there no `pull_request_target` that checks out the PR head? Run
    `grep -n "pull_request_target" .github/workflows/*.yml`. For each hit, read its `ref:`. <!-- hand:ci-pr-target -->
12. Does every job-level `if:` hold only the draft guard, the guard of `ci-done`, the records-only
    condition (alone, as `(draft guard) && it`, or in the guard of `ci-done`), the push-off guard of a
    Windows or mutation job (`github.event_name != 'push'`, alone or with the draft guard and the
    records-only condition), the `draft_proven` guard of a lint job or the `push-skip` guard of `scope`, each in
    the form `snippets.md` gives, or the scope flag and event guard of a job that `scope-skips` names?
    Run `grep -n "^    if:" .github/workflows/*.yml`.
    Any other scope flag or trigger guard at job level is a finding. It skips a needed job. A job that
    no rollup needs is judged by items 1 and 2 instead, so do not flag it here. <!-- hand:ci-job-ifs -->
13. If sessions wait on this repo's CI, is the last job `ci-done`, with `needs:` every other job and a
    call to `ci-done-comment`? Read the last job block. A repo no session waits on answers n/a. <!-- hand:ci-done n/a -->
14. Does no `run:` pipe a check into `tail` or `head` without `set -o pipefail`? Run
    `grep -nE "\| *(tail|head)" .github/workflows/*.yml`. Read each hit. A version print that decides
    no verdict is not a finding. <!-- hand:ci-pipe-exit -->
15. Does an audit step run in CI, with a pinned version? Run
    `grep -n "zizmor" .github/workflows/*.yml`, then read each zizmor step to the next `- ` step line. A
    version given as `zizmor==<x.y.z>`, or as that step's own `with:` input such as `version: <x.y.z>`,
    is a yes. A `version:` in another step is not the zizmor pin. A step
    that runs the shared action (`actions/zizmor@stable`, `$/actions/zizmor`, or a SHA that item 8 lets stand) is also a yes: its
    `run.sh` holds the pin. No version and no shared action is a no. <!-- hand:ci-audit-step -->
16. Does each `fetch-depth: 0` name the step that reads history? Run
    `grep -n -B4 "fetch-depth: 0" .github/workflows/*.yml`. A checkout with no reader named is a no
    (step 21). <!-- hand:ci-fetch-depth -->
17. Did this run of the skill run `pick_check.py` on the repo (step 22), with each finding fixed or
    recorded? A `missing-test` line is a finding. Any other non-zero exit is unknown. <!-- probe:test-pick -->
18. Does each sharded suite use its runner's shard flag, or every n-th file of the tree, or a guard
    that proves each case runs in exactly one shard (step 16)? n/a with no shards. <!-- hand:ci-shard-guard n/a -->
19. For each run kind (draft, ready, merge queue, daily), is the longest job measured over several
    runs (step 1, `snippets.md`, section 1), and is it split (step 15) or explained? Read the times
    from the repo's past runs first, also when its CI is off now. A job that plainly does little needs
    no clock. If a job's commands changed since those runs, say what the change adds. A longest job
    with one run as its sample, or with no split and no reason, is a no. <!-- hand:ci-longest-job -->
20. Does each of these keep item 7: a remote reusable workflow that a job calls, and a tracked action that no
    job uses? Read its jobs or steps. n/a with neither. A third-party action has no hang stop, and that is no
    finding (decision `hang-stop`). <!-- hand:ci-hang-unread n/a -->
21. Does a draft push run the test files that the pull request edits (`snippets.md`, "Child's edited-tests job")?
    The `ci` probe's `edited-tests` item reads each tracked workflow. A repo with no test file answers n/a. A repo with no replay profile is unknown. <!-- probe:ci -->
