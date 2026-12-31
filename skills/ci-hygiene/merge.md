# Merge steps

This is step 8 of `SKILL.md` in full. First read whether the base has a merge queue (`SKILL.md`, "Where each check
runs"). Then read the section that fits.

## With no merge queue

Merge a ready PR with `merge <pr> --confirm`. It needs a clean merge with the base tip, and one proof of its head
(decision `merge-needs-current-base`):

- a green `all-jobs-passed` on the live head, or on the head under clean merges of main, or
- a lane-lint PASS that names the live head, while its CI run is still pending.

Whichever proof comes first merges it (decision `draft-until-reviewed`). A red or unknown run of the live head refuses.
Under `merge.requiredChecks` `"none"` no run is read, and a lane-lint PASS on the live head is the only gate (decision
`private-repos-no-ci`). The head need not hold the base tip. Another ready PR's run holds no merge.

After the merge, main's push run tests the combined tree. When a passing PR run proved that tree, the run skips (rule
`roles-each-layer-proves-once`; `SKILL.md`, step 20).

**When to run the lane lint.** On a computer, lint first by default where main has no merge queue and the lint is
likely to finish before CI (decision `draft-until-reviewed`, ruling Q2; owner, 12:44 CST Dec 1, 2026: "correct"). Run
`~/.claude/bin/merge --lane-lint <pr>` before the merge, unless `all-jobs-passed` is already green on that head. On a
computer whose main has a merge queue, no routine lint is owed. A cloud session runs no lane lint where CI can prove
the head: it reads its pull request's CI run (decision `cloud-lint-goes-to-ci`).

## With a merge queue

A lane-lint PASS counts for nothing here. Only CI proves the head.

1. Get a green ready run. It holds no heavy job, so it does not prove the suites.
2. Run `merge <pr> --confirm`. It only enqueues. It refuses a head that clashes with an entry ahead, or whose one merge base with that line is the head of an unmerged entry. Queue a stacked pull request after the one below it has merged.
3. GitHub starts the `merge_group` run, on the PR merged with main and with the entries ahead. That run proves what
   lands. A watch wakes you when the PR merges, goes red or drops.
4. Once the PR reads MERGED, run `merge <pr> --confirm` again. That call does the after-merge steps.

**To push to a queued PR**, run `merge <pr> --take-out`. It takes only your own PR out. It refuses a PR that is being
built, and a batch integration PR: then wait until the PR merges or drops, and do not push. After a take-out, return the PR to draft, push, pass review, run `merge <pr> --ready`, and
confirm again.

### A red queue run

A queue run holds the changes of the entries ahead of it, so a red may not be its own. Before you call a red yours or
a flake, read the failing cases of the entries ahead. Example: claude-settings PR 5721 went red (run 51653596021) on
cases that the runs of PR 5672 (51653585145) and PR 5720 (51653592055), both ahead of it, had failed. The queue dropped
those two and built it again, and it merged unchanged.

When the red is yours, fix it, pass review, and queue the PR again with the merge tool.

When the same case turns two unrelated queue runs red, and no entry they share caused it, it is flaky. Each red
rebuilds every entry behind it, so find its cause at once. One cause to look for: a test starts a program in the
background, then polls its output file. The file still holds the previous case's text until the program opens it. Empty
the file before the start (claude-settings PR 5680).

### A stuck queue run

A queue run can stand because one job sits in one step far past its usual time, and every other job is done. A third-party `uses:` step has no hang stop (decision `hang-stop`). Cancel that run of your own pull request (decision `run-cancel`). The guard refuses the cancel until the stuck job's latest finished step ended more than `HANG_SECONDS_DEFAULT` (10 minutes) ago. Then queue the pull request again with `merge <pr> --confirm --head <sha>`. The pull requests behind it rebuild.

### What the queue does with an entry

Observed 2026-12-13 on swlshiv/claude-settings. GitHub documents none of the first two. The claude-settings CI rule
names the pull requests that showed each one.

- A queued pull request refuses pushes, even after it returns to draft. It stays in the queue until it is taken out.
- An entry whose group run failed reads UNMERGEABLE. It stays while an entry ahead of it is unsettled. When that entry
  merges, GitHub removes it at once (reason `failed_checks`). Entries behind it that failed too rebuild without it.
- An UNMERGEABLE entry with no group build (a clash) gets no CI runners. Later entries build past it. It stays after
  the merge it clashed with until a person removes it.

### Move a repo to a queue

Every repo's main gets a merge queue (owner, 2026-12-22 15:06 CST; decision `main-branch-protection`). Until it has
one, it merges by the section above.

1. Check that GitHub offers a queue there: a public repo that an organization owns, or a private one of an organization
   on GitHub Enterprise Cloud. A repo that a person owns cannot have one.
2. The repo needs hosted CI with the `all-jobs-passed` rollup.
3. Merge the queue form of `snippets.md`, section 5a, to main: the `merge_group` trigger, `queue-scope`,
   `queue-deferred`, and a rollup `if:` that admits `merge_group`.
4. From a session on the owner's computer, preview
   `protect.py --repo <owner>/<repo> --check all-jobs-passed --branch main --queue`, then add `--confirm`
   (`snippets.md`, section 3b; the standing grant "Switch on merge queues").
5. Read the branch rules back, and see the `merge_queue` rule.

## In a cloud session

- `merge --ready`, `--confirm` and `--take-out` work by REST. There is no GraphQL.
- Return a PR to draft by the MCP call `update_pull_request` with `draft: true`.
- Cancel a run of your own PR either way: the MCP cancel (`actions_run_trigger`, method `cancel_workflow_run`), or `gh api -X POST repos/<owner>/<repo>/actions/runs/<id>/cancel`.
- Whether `gh run rerun` or `gh workflow run` works there is unknown.
- Wait as `SKILL.md`, step 9, says.

## A red main

A PR may merge onto a red main (owner ruling Q5 v, 2026-11-20 10:42 CST). A breaking merge is one after which main's
newest finished run is red. The red becomes the top lane. Its first act is a rerun of the failed jobs. If the rerun
stays red, revert the merge or fix it (ruling `own-1015-a-rerun-first`, owner, 13:30 CST Dec 6, 2026). A revert PR is an
ordinary lane PR, with no flag on a known red (decision `no-merge-onto-red-main`). The merge tool prints main's red
checks and failing tests on each merge. A main that reads UNKNOWN still refuses. `--base-red-ok "<reason>"` lifts an
unknown read, never a known red. A revert merged with its tree proven reads main green, so the red line stops (owner
ruling `own-823-b-revert-merge-lifts-red`, 2026-11-14 15:04 CST).

## Per-lane flow

Each PR merges alone, on its own proof and the review its risk needs, or joins a batch by the situation (rule
`git-integration-branch-merge`; decision `session-tiers`, the owner's 10:23 CST Nov 20 ruling).

- Each lane PR goes ready after its last review, and again after any return to draft.
- Never push to a ready PR while its CI run can still go green. Once a job is red, push the fix at once. The push
  cancels the old run, and the new run is the re-run.
- A ready PR that one of the owner's logins opened, red with no push for 2 hours, may be returned to draft (decision `idle-red-pr-returns-to-draft`).
  Fix it, push, and run `merge <pr> --ready`.
- Lanes bring main in only on a conflict (owner, 2026-11-17 14:20 CST, page item 925 `main-in-once-before-lint`, pick d;
  rule d, decision `merge-needs-current-base`). The lint step pushes no merge of main into a lane's branch. It lints the
  merged tree of the head and main's tip. A conflict still stops it. Its PASS names the head the branch holds (owner,
  23:31 CST Nov 28, 2026, question 20, option 20a, "approved"). The `--ready` step does not merge main into any head. A clean head
  is kept, and the green draft run stands (owner, 21:53 CST Dec 7, 2026, extending pick 1072 a).

**Run a lint.** Do not read the load yourself before you start a run. Each `merge --lane-lint`, each `merge --ready`, each
`bin/ci-job --lint` and each full `bin/cheap-lints` waits inside itself on the load brake (decision
`machine-load-brake`), and refuses at a full disk. `bin/cheap-lints --diff` never waits: over the CPU limit it runs no
row and reads unknown, and it refuses at a full disk. When the disk refuses one, free space first, then retry (decision
`lanes-run-no-full-ci-job`). Each `merge --lane-lint` run goes through `verdict` in the background, in its own command,
with no Bash `timeout` (the check-timeout guard rule refuses any `timeout` on it, a pick of the Sim Manager, decision
`background-check-through-verdict`). Only a hang stops it (decision `hang-stop`). A session that holds `lease/triage` gives the lint to one agent instead (decision `long-jobs-run-in-agents`).

A lane's `merge --lane-lint <pr> --touched-tests` runs each test file the diff touches, once, in the lint worktree,
after the lint passes. HEAVY and needs-setup tests skip, each printed as `skip <test>: <reason>`. A test with no output
and no CPU, or only repeated lines, for 600 s is stopped by the hang stop and reads unknown, which no
`--lint-unknown-ok` reason lifts. A test whose path names `mutate` gets the same 600 s stop.

**The compile queue.** Where it is on, a test run or a build is refused at any load unless it runs through
`compile-queue run -- <command>`, background calls and agents' calls too. The queued run waits as long as it needs.
While the CPU is at its busy limit, the queue may refuse one whole test-file run that the draft run on GitHub takes, or
one red run that the checks run can prove. It tells the session to commit, push and read the run on GitHub (decision
`machine-load-brake`). These still wait their turn here: a test file that the draft run does not take, a mutant, a build,
and a red run that CI cannot prove.

A hand list of checks never stands in for the lint: `bin/ci-job` reads its steps from the workflow, so it cannot miss
one. A lane never runs a whole CI job (decision `lanes-run-no-full-ci-job`).

## Batch

Combine lanes into one integration branch and one integration PR when the situation calls for it, in every repo
(decision `session-tiers`). A batch verdict decides, not a count (owner 15:27 CST Nov 25: no fixed count triggers a
batch). When k lane lints cost more minutes than one batch lint plus the clash rate times one rebuild,
`combine_train.batch_verdict` folds a backlog. It reads its measures from the closed integration PRs. Any unknown
measure goes alone (decision `session-tiers`, 'Merge alone or combine', design item 2). Under a merge queue, a batch
must also beat the queue's own wait and add no queue run.

A batch runs one CI run (rule `git-integration-branch-merge`). Only the integration PR goes ready. Each lane PR stays a
draft until the integration PR merges. A PR that merges alone has no batch to build, freeze, blame or stack.

1. **Lint each lane once** at the join, all lanes at once, where a lint is owed (decision `lanes-run-no-full-ci-job`;
   owner, 2026-11-18 19:32 CST). A red lane does not join. A ref target posts no comment, so it cannot satisfy the join.
   The lint counts a clash between two heads only when both merge clean with their base.
2. **Freeze the lane set when the build starts** (decision `batch-freeze-lane-set`). A release or a drop that arrives
   after that goes to the next batch. It never triggers a rebuild. A late lane joins the next batch. The one change
   after the freeze is the drop of a blamed lane, with any lane that depends on it. A lane is blamed when a red run of
   the batch head names it.
3. **Build it as a draft** with `python3 <claude-settings checkout>/merge/combine_train.py --root <repo> --build --name
   <name> --own <PRs>`. It
   takes only PRs this session opened. Put the freeze block it prints in the integration PR's body.
4. **Prove that no line was lost.** "No conflicts" does not prove the lanes work together, and a green run does not
   prove that no line was lost. Run `git fetch origin <base>`, then `~/.claude/lint/check_silent_undo.py` with
   `--upstream origin/<base>`, the PR's base branch, `--head <head SHA>`, the PR's head commit, and `--strict`, as CI
   does. Without `--strict`, a local run exits 0 on UNKNOWN, so a skipped check reads as clean. A child's CI uses
   `swlshiv/claude-settings/actions/silent-undo@stable`.
5. **Mark the integration PR ready** after its last review, and again after any return to draft, with no rebuild
   between. `merge <pr> --ready` runs the repo's ready checks (`merge.readyChecks`). A draft run skips the heavy jobs, so
   never rebuild a draft batch only to close it.
6. **Merge it** on the proof that the two sections at the top ask for. With no merge queue, a batch-head lane-lint PASS
   counts. That lint runs the mutation test when the batch touches a mutation test file. A FAIL keeps it a draft.
7. **Stack the next batch** on the one in CI. A drop changes the running batch's head, so the next batch is built on the
   new head before the running batch merges.

## A red integration run

Read the failing job. Find the lane whose files it touches. Search one lane merge commit at a time: for each lane merge
commit `M` on the integration branch, run `git diff --name-only M^1 M` or `git log -1 -m -S<text> M` as its own command,
and print the lane's name on the line before its hits. Each hit then names exactly one lane. Never run one search over
the whole range, such as `git log -p -S<text> main..<integration>`, and never run two searches in one command: their
output joins and the hits blame the wrong lane. A hit in two lanes is two names, so read each lane's diff before you
drop either. Example: the failing job reads `lint/foo.py`. Lane A's own search lists `lint/foo.py` and lane B's lists
nothing. Blame A. (At 17:10 CST on Nov 8 two searches printed together, and lane B was blamed for lane A's red.)

- Push the drop of the blamed lane, or its fix, at once. Put the fix on the lane branch, never on the integration
  branch. Run CI again, once, and merge the rest.
- A drop restarts CI at once and re-lints no lane that stays: each lane was linted at hand-off and once at the join,
  before the build, and the batch head once, before the merge (decision `batch-freeze-lane-set`). The dropped lane joins
  the next batch after its fix.
- A lane that failed round 3 (rule `roles-review-cap-three`, three review rounds) is the exception. Drop it. Its part
  that works lands in its own pull request, and the rest goes in a new lane that starts at round 1 (decision
  `hold-unsafe-after-round-3`). Nothing waits for the owner.
- When the batch has merged and turned main red, revert the blamed lane's merge as an ordinary PR, or fix it (rule
  `git-red-main-reverts`). A lane whose merge was reverted re-applies its diff after it merges main, and checks that
  each file is there.
- A job that ends at GitHub's 360-minute limit with no red CI step has a loop that the hang stop does not stop: fix the
  loop or split the job. That is not a reason to drop the lane.
- A lane that is red on form (record format, version bump, lint) is dropped like any red lane.
- A lint red that `bin/ste-changed` passes, while it blames an old `ste-lint` pin, is not a strike (decision
  `action-pins-follow-sessions`). The session moves that pin to `@stable` in a lane of its own, with no question. That
  lane's reviewer checks only that it changes nothing but pin lines, to `@stable`, and the `ref-pin` line of
  `.github/zizmor.yml` (`SKILL.md`, step 7).

## After a batch merges: the PRs that now conflict

In the same turn as the merge report, the session that batches runs
`merge --release-check N... --lint N@<live head>:PASS` (the full 40-hex head) on the handed-in lane PRs. Without the lint
verdicts, every line FAILs on the lint. A line that says `not clean (merge conflict)` names a PR that conflicts with the
new main. A line that says `unknown` does not say there is a conflict. Route a PR only when the conflict is the line's
only reason. A line that also says the log was edited needs the full review. A line that also says the log is not done
follows the ledger's `lane round n`.

The session that builds the batch names each conflicting PR to its lane and picks nothing per PR, so no coordinator pick
is needed. The owner's ruling holds the route after a PASS fix verifier (record `pr-review-record`, The review a changed
head owes). On a log with no Fix check line, the ledger and `--fix-check` take one fix verifier too. A passing one ends
review, so an older head owes no full review. Each named lane does these acts in its own checkout:

1. If the PR is ready, return it to draft first. Merge main into the lane branch once: `git fetch origin main`, then
   `git merge origin/main`. Resolve the conflicted paths only. Never rebase, never force-push, never edit a path git
   merged without conflict. Push the merge. A review log can only name a head that is live.
2. Spawn a fresh fix verifier. Its brief opens `Fix check`, and gives the reviewed head (the Head of the PR's newest
   review log), and the conflicted paths as the named finding. The brief names the read: for each conflicted path,
   `git diff <merge head>^1 <merge head> -- <path>` and the same with `^2`. `git show --cc` prints nothing for a conflict
   that took one side whole, and `git diff origin/main...<merge head>` holds the lane's whole diff.
3. Post the log with `~/.claude/bin/merge <pr> --review-record --head <merge head>`, then the earlier `--round` lines,
   and `--net-value` when the earlier log has them, copied in, then
   `--fix-check <reviewed head>:reviewer:sonnet:<PASS|FAIL>`, then `--post`. The tool posts the log as a PR comment. It
   refuses a chain it cannot prove (record `pr-review-record`, the fix verifier order).
4. Get a proof of the merge head: a green CI run of it, or, with no merge queue and on a computer,
   `merge --lane-lint <pr>`. Where no CI run can prove the head, that lint is the proof, in the cloud too. Then merge.

A passing round, or a PASS fix check after any round, ends review for every change, with no net value owed. A negative
net value still does not land (record `pr-review-record`). A PR that merges clean needs no fix verifier and no new log:
the log stays valid (record `pr-review-record`, clean merge survival). It still needs item 4 of this list, because the
lint verdict names an exact head.

A refused chain means that the lane gets the full review of its new head. Two examples: a second fix verifier on a head
whose record is open (its fix verifier FAILed), and, after a PASS fix verifier, a merge whose second parent is not on the
base and does not head another open PR, unless both parents descend from the reviewed head. The first fix verifier on a
log with no Fix check line meets no merge-shape test, so the verifier's read is the check there. The lane never works
around the refusal. A FAIL owes the next round at the live head. After round 3 no round is left. A diff wider than the
finding starts a new lane at round 1 (decision `hold-unsafe-after-round-3`).
