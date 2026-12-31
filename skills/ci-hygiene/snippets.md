# ci-hygiene snippets

## 1. Rank step times of a run

```sh
gh run view <run-id> --json jobs --jq '
  .jobs[] | .name as $j | .steps[]
  | [((.completedAt|fromdate)-(.startedAt|fromdate)), $j, .name] | @tsv' \
  | sort -rn | head
```

Each job's queue seconds and end seconds (from the run's start), over several runs. Pass the run ids as
arguments. Skipped jobs are left out. Each run prints its event. Compare runs of one event only, with the
same heavy jobs started. One run is one sample, so compare the median and the range of each job across
runs (SKILL step 1). A failed read exits non-zero.

```sh
for id in "$@"; do
  meta=$(gh api "repos/<owner>/<repo>/actions/runs/$id" --jq '.event + "\t" + .run_started_at') || exit 1
  event=${meta%%	*}
  start=${meta#*	}
  printf 'run %s event %s\n' "$id" "$event"
  START="$start" gh api "repos/<owner>/<repo>/actions/runs/$id/jobs" --paginate --jq '
    .jobs[] | select(.conclusion != "skipped" and .started_at and .completed_at)
    | [.name, ((.started_at|fromdate)-(.created_at|fromdate)), ((.completed_at|fromdate)-(env.START|fromdate))] | @tsv' \
    || exit 1
done
```

Read the billed minutes each week. In this repo, the `user` scope worked for this endpoint. The
docs name no scope. The endpoint works only for accounts on the enhanced billing platform. For a repo that an
organization owns, use `/organizations/<org>/settings/billing/usage` (not tried here):

```sh
gh auth refresh -s user
gh api /users/<owner>/settings/billing/usage --jq '.usageItems[] | select(.product=="actions")'
```

No template: a workflow token cannot read this endpoint, so an alarm would need a stored
personal token. Set the budget alarm in the billing settings (Budgets and alerts) instead.

## 3a. Run a slow check only on its inputs

```yaml
on:
  pull_request:
    types: [opened, synchronize, reopened, ready_for_review]
  merge_group:
  schedule: [{cron: "47 3 * * *"}]   # daily full run, off the hour: GitHub starts late at the top of the hour
  workflow_dispatch:
permissions:
  contents: read
jobs:
  detect:
    if: ${{ !github.event.pull_request.draft }}   # step 11, the form where a draft skips every job (section 5a)
    runs-on: ubuntu-latest
    outputs:
      slow: ${{ steps.d.outputs.slow }}
    steps:
      - name: Download hang-shell
        if: false
        uses: swlshiv/claude-settings/actions/push-skip@stable
      # depth 0: the diff below reads the queue group's base commit. filter: it reads file names only
      - uses: actions/checkout@<full-sha>  # v5.0.0
        with: {fetch-depth: 0, filter: blob:none, persist-credentials: false}
      - id: d
        env:
          EVENT: ${{ github.event_name }}
          QUEUE_BASE: ${{ github.event.merge_group.base_sha }}
        run: |
          slow=true                                   # fail safe: run
          case "$EVENT" in
            pull_request) base=HEAD^1 ;;              # the merge commit's first parent: the base as it is now
            merge_group) base=$QUEUE_BASE ;;
            *) base= ;;
          esac
          if [ -n "$base" ] && files=$(git -c core.quotePath=false diff --name-only --no-renames "$base" HEAD) && [ -n "$files" ]; then
            grep -Eq '^(src/|slow-check/)' <<< "$files" || { [ $? -ne 1 ] || slow=false; }
          fi
          echo "slow=$slow" >> "$GITHUB_OUTPUT"
  slow-check:
    needs: detect
    if: ${{ !cancelled() && !github.event.pull_request.draft }}   # a failed detect job still runs the check
    runs-on: ubuntu-latest
    steps:
      - name: Download hang-shell
        if: false
        uses: swlshiv/claude-settings/actions/push-skip@stable
      - name: Slow check
        if: ${{ needs.detect.outputs.slow != 'false' }}   # the scope skip sits on the CI step
        run: echo "run the slow check here"
```

Replace the grep pattern with the paths the check reads. Only grep's exit 1, no match, sets `false`: a pattern or a
pattern file it cannot use exits 2, and the check runs. Schedule and manual runs skip
detection, so `slow` stays true. If `slow` is false, the job still starts, so it bills its
setup minutes (step 19).

- `--no-renames` lists the old path of a moved file too. Without it, a file that moves out of `src/` starts no check.
  `core.quotePath=false` prints a path with non-ASCII letters as it is.
- `github.event.pull_request.base.sha` is the base when the event fired. It goes stale when the base moves, and it is empty
  in a merge queue run.
- When the detection is a script of the repo, run the copy from the base commit, not the pull request's own copy. Run
  everything when the base has none.
- A merge queue run may use this narrowing only where every PR of the group is judged by it. Else drop the
  `merge_group)` line, and the queue runs everything.

## 3b. Required checks

Read the ruleset first, the way the merge tool does:

```sh
gh api repos/<owner>/<repo>/rules/branches/<branch>
```

Read its `required_status_checks` rule. It must name no check (ruling `own-all-jobs-passed-removed`, 2026-11-15 19:08 CST), or only one that the repo's own ruling keeps (decision `main-branch-protection`). Exception: a repo whose merge queue is on requires `all-jobs-passed` (owner, 2026-12-22 15:06 CST). If no ruleset names a check, read the classic protection:

```sh
gh api repos/<owner>/<repo>/branches/<branch>/protection
```

Read `required_status_checks` in that output. The same rule holds.

A skipped job fails the rollup, unless `scope-skips` names it (step 19). So skip a scoped-out
suite at its CI step, and the job still passes. A required job that never starts, because of a
path filter on the whole workflow, stops the merge. Require a matrix through one fan-in job with
`if: always()`. Its check name stays fixed when the matrix changes. That holds for a job no tool reads by name. A job the merge tool or `push-skip` reads is never a matrix (section 21).

The shared form requires no check now (ruling `own-all-jobs-passed-removed`). Exception: a repo whose merge queue is on requires `all-jobs-passed` (owner, 2026-12-22 15:06 CST). `protect.py`, the one script that
writes the ruled ruleset, still accepts only `all-jobs-passed` for `--check`, and refuses any other name.
Its code change is pending (builder work). For a repo that gets a merge queue, add `--queue`: it edits no existing ruleset, adds one ruleset with only the queue rule and the required check where no queue is on, and refuses a repo whose default-branch `all-jobs-passed` does not run on `merge_group`. The warnings below on the removed one-check form are for a run without `--queue`. Preview first. The preview changes nothing. It prints what differs from the ruled form, such as the checks the ruleset holds now.

```sh
# Preview: changes nothing
python3 ~/.claude/skills/project-ops/scripts/protect.py --repo <owner>/<repo> --check all-jobs-passed --branch <branch>

# Set it: the same command with --confirm. Do not run it until the code change lands: it writes the removed one-check form. Ask the owner.
python3 ~/.claude/skills/project-ops/scripts/protect.py --repo <owner>/<repo> --check all-jobs-passed --branch <branch> --confirm

# A merge queue (merge.md, "Move a repo to a queue"): preview, then the same with --confirm
python3 ~/.claude/skills/project-ops/scripts/protect.py --repo <owner>/<repo> --check all-jobs-passed --branch main --queue
```

With no ruleset on the branch, the script creates one (POST): the one check (the removed form, until the code changes), deletion and force-push
blocked, and the Admin role able to bypass on pull requests only. A ruleset that differs from that
form is updated in place (PUT): its other rules, its conditions and its strict value stay. The PUT sets the bypass list to the Admin role alone, so any other bypass actor is dropped. A ruleset
already in the form is left alone. A ruleset that holds a merge queue is never updated: the shared ruleset is updated or created beside it. With no shared ruleset, and a queue ruleset already in the ruled form, nothing is written. The script never reads or writes classic protection.
`merge.requiredChecks` in `.github/stamp.json` needs no edit for this write. `SKILL.md`, "Before you skip a job", says which value a repo sets. A repo that
pins a list there edits it too. The write needs an admin login. Push rights are not enough on the
classic write, and the ruleset write is unmeasured (decision `main-branch-protection`). Do not write
the rule with `gh api` by hand: a PUT to a ruleset replaces its rules. Ask the owner, except to add a merge queue under the standing grant "Switch on merge queues". With `"protection"`, merge refuses a base that names no required check, so a repo with CI and no named check sets `"first-proof"`. With `"none"`, merge reads no run at all, so only a repo with no CI sets it.

## 4. Cancel superseded runs

```yaml
concurrency:
  # Push runs, main's included, share one group keyed on the ref. GitHub keeps one pending run per group,
  # so a newer push replaces a queued one (decision test-strategy-reset). cancel-in-progress is on for PR runs only.
  # The PR draft state is in the PR's key: a draft run (skips the heavy jobs) must not cancel a ready run.
  # Scheduled and manual runs key on the run id, so each has its own group.
  group: ${{ github.workflow }}-${{ github.event_name == 'pull_request' && format('{0}-{1}', github.ref, github.event.pull_request.draft) || github.event_name == 'push' && github.ref || github.run_id }}
  cancel-in-progress: ${{ github.event_name == 'pull_request' }}
```

Nothing in that block cancels the runs of a PR that closes or returns to draft. This workflow does. It runs claude-settings'
own script from the copy that GitHub downloads for a claude-settings `uses:`, so you copy no script (the same way as the
hang stop, next section):

```yaml
name: cancel-on-close
on:
  pull_request:
    types: [closed, converted_to_draft]
permissions:
  contents: read
concurrency:
  group: ${{ github.workflow }}-${{ github.event.pull_request.number }}
  cancel-in-progress: false
jobs:
  cancel:
    runs-on: ubuntu-latest
    permissions:
      actions: write
      contents: read
      pull-requests: read
    steps:
      - name: Download claude-settings
        if: false
        uses: swlshiv/claude-settings/actions/push-skip@stable
      - name: Cancel the PR's unfinished runs
        env:
          GH_TOKEN: ${{ github.token }}
          PR_NUMBER: ${{ github.event.pull_request.number }}
          REPO: ${{ github.repository }}
        run: python3 "$(dirname "$RUNNER_WORKSPACE")/_actions/swlshiv/claude-settings/stable/.github/scripts/cancel_closed_pr_runs.py" "$PR_NUMBER" "$REPO"
```

- Add the `defaults.run.shell` line of the next section.
- On a return to draft, the script cancels only runs of a workflow whose `name:` is `checks` (`CHECKS_WORKFLOW`). Name your
  main CI workflow so.
- On a close, it cancels every unfinished pull request run of that branch, whatever the workflow. So a repo with a workflow of
  its own that runs on `closed`, such as a preview teardown, does not use this one as it is.
- No child has run it yet. Read its first run's log: a path error there means the download lacks the script.

## Hang stop in a child repo

A child has no `bin/hang-shell`. It runs the copy that GitHub downloads for a claude-settings `uses:` at `@stable`
(decision `hang-stop`). Put this at the top level of each workflow:

```yaml
env:
  GIT_HTTP_LOW_SPEED_LIMIT: "1"
  GIT_HTTP_LOW_SPEED_TIME: "600"
defaults:
  run:
    shell: python3 -I -c "import os,runpy,shutil,subprocess,sys; p=os.path.dirname(os.environ['RUNNER_WORKSPACE'])+'/_actions/swlshiv/claude-settings/stable/bin/hang-shell'; os.path.exists(p) and runpy.run_path(p,run_name='__main__'); print('::warning::bin/hang-shell is missing, this step has no hang stop',flush=True); s=sys.argv[-1]; h=sys.argv[-2]; q=chr(39); n=os.name=='nt'; n and shutil.copy(s,s+'.ps1'); sys.exit(subprocess.call(['powershell' if h=='powershell' else 'pwsh','-command','$ErrorActionPreference='+q+'stop'+q+'; . '+q+s+'.ps1'+q+'; exit $LASTEXITCODE'] if n else ['bash','--noprofile','--norc','-e','-o','pipefail',s] if h=='bash' else ['bash','-e',s]))" {0}
```

- The `env:` lines make git end a transfer that gets under 1 byte a second for 600 s, a dead connection, and checkout
  tries again. It mostly does not end on time a stuck server that keeps sending keepalives (8 of 10 test fetches ended, 5 of them late), and it never ends a slow download. A workflow that has an `env:` block takes the two lines inside it. 600 is the hang stop's
  default, not a number the owner picked for CI.
- A Windows job's line starts `python`, not `python3`.
- A step or job that names its own shell uses the same line, with `bash`, `pwsh` or `powershell` before `{0}`.
- No job or step sets `timeout-minutes`.
- GitHub downloads the repo of every `uses:` of a job before its first step, a skipped step's too (seen with a literal
  `if: false` too: swlshiv/banchi run 51995451255, job `queue-deferred`, Dec 26 2026; decision `hang-stop`). A job with a `run:` step and no
  claude-settings `uses:` at `@stable` adds this step:

```yaml
      - name: Download hang-shell
        if: false
        uses: swlshiv/claude-settings/actions/push-skip@stable
```

- A composite action takes no default. Each of its `run:` steps names the line in its own `shell:`, with `bash` or
  `pwsh` before `{0}`.

The `ci` probe's `hang-stop` item reads each workflow and each local action that a job uses. It reads no checkout inside a
local action.

## 5a. Skip every job on a draft

Only for a repo that has not moved to claude-settings' split, which is "Child form on a merge queue" below (decision
`child-ci-split`).

```yaml
on:
  pull_request:
    types: [opened, synchronize, reopened, ready_for_review]
permissions:
  contents: read
jobs:
  static:
    if: ${{ !github.event.pull_request.draft }}
    runs-on: ubuntu-latest
    steps: []   # the cheap checks, in one job
  shards:
    needs: static   # a red static job stops the shards
    if: ${{ !github.event.pull_request.draft }}
    runs-on: ubuntu-latest
    steps:
      - name: Download hang-shell
        if: false
        uses: swlshiv/claude-settings/actions/push-skip@stable
      - uses: actions/checkout@<full-sha>  # v5.0.0
        with: {persist-credentials: false}
      - uses: actions/setup-node@<full-sha>  # v4.x.x
        with: {node-version-file: .nvmrc, cache: npm}
      - run: npm ci
  all-jobs-passed:
    # Lists every other job. Its draft guard keeps a draft run skipped.
    needs: [static, shards]
    if: ${{ always() && !github.event.pull_request.draft }}
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@<full-sha>  # v5.0.0
        with: {persist-credentials: false}
      - uses: swlshiv/claude-settings/actions/all-jobs-passed@stable
        with:
          workflow: .github/workflows/checks.yml
          needs: ${{ toJSON(needs) }}
```

Each `run:` step in this file's child templates runs under the line of "Hang stop in a child repo", above. A workflow with
`actions/checkout` takes its `env:` lines too.

A skipped `needs` job skips the job that needs it, so `if:` on `shards` stays: a draft skips both.
The rollup needs `always()`. Without it, GitHub skips the rollup when a needed job fails, and a
skipped required check reads as green. Without the draft guard, the rollup fails on a draft,
because every needed job is skipped there.

### Child form on a merge queue

The stages follow claude-settings' own (`.github/workflows/checks.yml`). `SKILL.md`, "Where each check runs", has the table.
It works with a queue and without one. A draft runs the lint jobs. Ready runs the heavy jobs, or on a queued base leaves them to the queue's run. `actions/queue-scope` gives the answers:

| Output | Is `true` when | Read by |
| --- | --- | --- |
| `pr_full` | the heavy jobs run now. It is `false` on a draft, and on a ready PR whose base has a queue | each heavy job |
| `draft_unqueued` | this is a draft, and no queue is known on its base | the rollup, which then skips |
| `draft_proven` | the PR just went ready on a queued base, and its draft run passed on this head | each lint job, which then skips |

The workflow file is `checks.yml`, and the job names `scope` and `all-jobs-passed` are fixed: `draft_proven` reads them.

```yaml
on:
  pull_request:
    types: [opened, synchronize, reopened, ready_for_review]
  merge_group:
permissions:
  contents: read
jobs:
  scope:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      actions: read   # draft_proven reads the earlier run of this head
    outputs:
      pr_full: ${{ steps.stage.outputs.pr_full }}
      draft_unqueued: ${{ steps.stage.outputs.draft_unqueued }}
      draft_proven: ${{ steps.stage.outputs.draft_proven }}
    steps:
      - id: stage
        uses: swlshiv/claude-settings/actions/queue-scope@stable
  # A lint job.
  static:
    needs: [scope]
    if: ${{ !cancelled() && (github.event.action != 'ready_for_review' || needs.scope.outputs.draft_proven != 'true') }}
    runs-on: ubuntu-latest
    steps: []
  # A heavy job: a failed scope runs it.
  shards:
    needs: [scope]
    if: ${{ !cancelled() && needs.scope.outputs.pr_full != 'false' }}
    runs-on: ubuntu-latest
    steps: []
  # Says this head had no full run. The merge tool reads this job by name, and refuses a direct merge of such a head when the base has no queue.
  # Keep the name. all-jobs-passed does not need it.
  queue-deferred:
    needs: [scope]
    if: ${{ !cancelled() && github.event_name == 'pull_request' && needs.scope.outputs.pr_full == 'false' && needs.scope.outputs.draft_unqueued == 'false' }}
    runs-on: ubuntu-latest
    steps:
      - name: Download hang-shell
        if: false
        uses: swlshiv/claude-settings/actions/push-skip@stable
      - run: echo "queue-deferred - this head runs its full checks in the merge queue"
  all-jobs-passed:
    needs: [scope, static, shards]
    if: ${{ always() && (github.event_name == 'merge_group' || (github.event_name == 'pull_request' && (!github.event.pull_request.draft || needs.scope.outputs.draft_unqueued == 'false'))) }}
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@<full-sha>  # v5.0.0
        with: {persist-credentials: false}
      - uses: swlshiv/claude-settings/actions/all-jobs-passed@stable
        with:
          workflow: .github/workflows/checks.yml
          needs: ${{ toJSON(needs) }}
          scope-skips: '{"shards":["pr_full"]}'
```

- `scope-skips` names exactly the jobs whose `if:` has the `pr_full` clause.
- On a draft, a lint step that uses a shared lint action passes the compliance `ci` probe. A `run:` lint reads unknown
  there, so a strict run needs its hand reading.
- Add the `ci-done` job where sessions wait on this repo's CI (`SKILL.md`, "Opt-in templates").
- `scope-skips` also lets the rollup pass the lint jobs that `draft_proven` skips.
- A `mutation-report` job takes the `pr_full` clause too. With a merge queue, a draft and a ready run skip it. A queue run replays the known defects and runs no catch share.

### Child's edited-tests job

The child runs the test files that a pull request edits in one job, `touched`. The action is `actions/touched-tests`. Its required input is `profile`, a `REPLAY_PROFILES` name.

```yaml
on:
  pull_request:
    types: [opened, synchronize, reopened, converted_to_draft]
permissions:
  contents: read
env:
  GIT_HTTP_LOW_SPEED_LIMIT: "1"
  GIT_HTTP_LOW_SPEED_TIME: "600"
concurrency:
  group: ${{ github.workflow }}-${{ format('{0}-{1}', github.ref, github.event.pull_request.draft) }}
  cancel-in-progress: true
jobs:
  touched:
    if: ${{ github.event.pull_request.draft }}
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@<full-sha>  # v5.0.0
        with: {fetch-depth: 2, persist-credentials: false}
      # The action sets up neither Python nor Node. Before it, set up the versions this repo's CI pins:
      # - uses: actions/setup-python@<full-sha>  # v5.x.x
      #   with: {python-version-file: .tool-versions}
      # - uses: actions/setup-node@<full-sha>  # v4.x.x
      #   with: {node-version-file: .tool-versions}
      - uses: swlshiv/claude-settings/actions/touched-tests@stable
        with:
          profile: <REPLAY_PROFILES name>
```

- This is a workflow file of its own. Its `types:` leave out `ready_for_review`, so they never replace those of the main CI file.
- The job runs on a draft only, as `lane-touched-tests.yml` does. The edited tests belong to the draft stage, and a ready run would run them again.
- The default checkout of a pull request is its merge commit. `fetch-depth: 2` keeps its two parents. A depth-1 checkout is red. A repo whose tests read git history uses `fetch-depth: 0`, which keeps both parents too (swlshiv/mailaudit does).
- No `secrets:` and no secret in `env:`.
- A hosted runner. Never `pull_request_target`: it runs the pull request's code with the base repo's secrets.

A repo whose tests need Windows, such as PowerShell scripts, uses this form of the job. The triggers, the permissions, the `concurrency` block and the notes above stay.

```yaml
jobs:
  touched:
    if: ${{ github.event.pull_request.draft }}
    runs-on: windows-latest
    steps:
      - uses: actions/checkout@<full-sha>  # v5.0.0
        with: {fetch-depth: 2, persist-credentials: false}  # 0 only where tests read history
      - uses: actions/setup-python@e797f83bcb11b83ae66e0230d6156d7c80228e7c  # v6.0.0
        with: {python-version-file: .tool-versions}
      - uses: swlshiv/claude-settings/actions/touched-tests@stable
        with:
          profile: <REPLAY_PROFILES name>
```

- The action starts `python` on Windows, so `setup-python` puts it on PATH.
- The draft state is in the concurrency group, as in `lane-touched-tests.yml`. A run on a ready PR then cancels no draft run.

When the edited files take too long in one job, split them over runners. The input `shard` is `<i>/<n>`: part `i` of `n`. The
`n` parts together hold each edited test file once, whatever `n` is, so the count changes only the speed. Any other value is red.
The `touched` job only counts: it starts one shard per edited file under the test folder, three at most. It runs no test and
needs no job, so a check named `touched` exists from the start of the run. The parts are named `run (ubuntu, i of n)`. The
merge tool reads these two names, and a part under any other name is not judged. In a folder that holds only test files,
no shard is then empty when a test was edited. A change with no edited test starts one
empty part. A folder that also holds helpers, or test files that the profile does not pick, can start an empty
shard. A `batch-` head that edits tests starts shards that run nothing. Both stay green. The `touched` job has a
`run:` step, so the file takes the hang stop's `defaults:` too ("Hang stop in a child repo"). Replace the one `touched` job with these two jobs:

```yaml
defaults:
  run:
    shell: python3 -I -c "import os,runpy,shutil,subprocess,sys; p=os.path.dirname(os.environ['RUNNER_WORKSPACE'])+'/_actions/swlshiv/claude-settings/stable/bin/hang-shell'; os.path.exists(p) and runpy.run_path(p,run_name='__main__'); print('::warning::bin/hang-shell is missing, this step has no hang stop',flush=True); s=sys.argv[-1]; h=sys.argv[-2]; q=chr(39); n=os.name=='nt'; n and shutil.copy(s,s+'.ps1'); sys.exit(subprocess.call(['powershell' if h=='powershell' else 'pwsh','-command','$ErrorActionPreference='+q+'stop'+q+'; . '+q+s+'.ps1'+q+'; exit $LASTEXITCODE'] if n else ['bash','--noprofile','--norc','-e','-o','pipefail',s] if h=='bash' else ['bash','-e',s]))" {0}
jobs:
  touched:
    if: ${{ github.event.pull_request.draft }}
    runs-on: ubuntu-latest
    outputs:
      shards: ${{ steps.count.outputs.shards }}
    steps:
      - uses: actions/checkout@<full-sha>  # v5.0.0
        with: {fetch-depth: 2, persist-credentials: false}
      - name: Download hang-shell
        if: false
        uses: swlshiv/claude-settings/actions/push-skip@stable
      - id: count
        run: |
          files=$(git diff --name-only --diff-filter=d HEAD^1 HEAD -- '<test folder>')
          n=$(printf '%s\n' "$files" | grep -c . || true)
          if [ "$n" -lt 1 ]; then n=1; elif [ "$n" -gt 3 ]; then n=3; fi
          echo "shards=$(seq 1 "$n" | jq -cs .)" >> "$GITHUB_OUTPUT"
  parts:
    name: run (ubuntu, ${{ matrix.shard }} of ${{ strategy.job-total }})
    needs: touched
    if: ${{ github.event.pull_request.draft }}
    runs-on: ubuntu-latest
    strategy:
      fail-fast: false
      matrix:
        shard: ${{ fromJSON(needs.touched.outputs.shards) }}  # the only axis
    steps:
      - uses: actions/checkout@<full-sha>  # v5.0.0
        with: {fetch-depth: 2, persist-credentials: false}
      - uses: swlshiv/claude-settings/actions/touched-tests@stable
        with:
          profile: <REPLAY_PROFILES name>
          shard: ${{ matrix.shard }}/${{ strategy.job-total }}
          # seconds: <JSON file in the repo, {"path/of/test": seconds}>
```

- A shard with no file stays green and installs nothing. Its log and job summary say `shard i/n holds none of the ... edited test
  files; this run proves no test`.
- `not run here:` in a shard's log names the other shards' files too. One green shard is not the whole list.
- With no `seconds` file the shards differ by one file at most. With one, the longest file goes first, to the lightest shard. A
  file that it does not list counts as the mean of those it lists, and still runs.
- A split by file cannot cut one long file. banchi's `harness/tests/t7/send_markdown.py` took about 22 minutes alone, so its
  shard takes that long at least.

## 5b. Prove the head after `gh pr ready`

Read the head's runs first. The fields are those `merge/merge_host.py` maps from `gh run list`, and `merge/test_merge_head_runs.py` fakes the `--commit` form:

```sh
gh run list --commit <head-sha> --json name,status,conclusion
```

If the head shows no run at all, start a manual run on the PR's branch:

```sh
gh workflow run <workflow-file> --ref <branch>
```

If the head shows any run, queued, in progress or completed, whatever its conclusion (a skipped run
too), do not start a manual run on the PR's branch. A manual run there marks the head, and a red job
blocks the merge. Start the manual run on a new branch instead. It has one empty commit on top of the
head: the same tree, a different commit.

```sh
new=$(git commit-tree <head-sha>^{tree} -p <head-sha> -m "CI run only")
git push origin "$new:refs/heads/<new-branch>"
gh workflow run <workflow-file> --ref <new-branch>
```

When the run ends, archive the branch on origin, then delete it. The `&&` must join the two pushes,
or the guard refuses the delete:

```sh
git push origin "origin/<new-branch>:refs/heads/archive/<new-branch>" && git push origin --delete <new-branch>
```

A new branch at the same commit does not help. It marks the same commit. Decision
`dispatch-not-on-pr-head` (a manual run stays off a PR head) holds this rule.

The run on the new branch tests the same tree, but it proves nothing for the PR's head. To prove the head itself, return the
PR to draft, push a new commit, and run `merge <pr> --ready`.

`gh workflow run` needs a `workflow_dispatch` trigger in the workflow. In the merge queue form, a manual run skips
`all-jobs-passed`, which runs on a pull request and in the merge queue. In a repo that requires it, run
`merge <pr> --ready` (a repo with no merge tool: `gh pr ready`), or push anew instead. In a cloud
session, `merge <pr> --ready` makes the mark itself; a cloud lane never marks by MCP, which the guard
refuses. With no merge tool, a session that is not a lane marks by MCP `update_pull_request` and
`draft: false` (`gh` gets 403 there).

## 6. Read every run after a merge

```sh
gh run list --commit <merge-sha> --json name,conclusion
```

## 7. Pin and audit

```yaml
- uses: actions/checkout@<full-40-char-sha>  # v4.2.2
  with: {persist-credentials: false}
```

Same-repo action: `uses: $/path` (GitHub changelog 2026-07-30). This repo's `checks.yml` uses
`$/actions/<name>`, and zizmor 1.30.1 passes it. zizmor 1.30.0 or later flags each local
`uses: ./...` call, an action or a workflow. For a reusable workflow call, the replacement is
unknown; read zizmor's docs for self-repository.

A repo other than claude-settings pins every `swlshiv/claude-settings/actions/<name>` at the literal
`@stable`. A SHA pin of one is a finding under audit item 8 of `SKILL.md`, unless the repo has a known
exemption with the owner's grant (decision `compliance-defined`). The repo's `.github/zizmor.yml` allows
`swlshiv/claude-settings/*: ref-pin`. `bin/ste-changed` reads SHA pins of `ste-lint` and `zizmor` only (decision `action-pins-follow-sessions`), so it
reads no `@stable` pin. For a SHA pin that an exemption keeps, check drift with the tool that reads it.
A direct run exits 3 when that pin lags:

```sh
bin/ste-changed origin/main
```

A kept SHA pin moves in a lane of its own. Ask before moving a zizmor pin: the no-question grant covers
ste-lint pins only. Third-party pins keep full-SHA pinning. Which bot, if any, bumps them is set per repo.

This repo's `.github/dependabot.yml` ignores every version update for `github-actions`, so only a
security fix opens a PR (decision `dependabot-security-only`, Dependabot runs security updates only):

```yaml
version: 2
updates:
  - package-ecosystem: github-actions
    directory: /
    schedule:
      interval: weekly
    cooldown:
      default-days: 7
    ignore:
      - dependency-name: "*"
        update-types: ["version-update:semver-major", "version-update:semver-minor", "version-update:semver-patch"]
```

This repo's `renovate.json` tracks three custom pins. None of them is an action.

Audit with zizmor. Run the CI command from the repo root. The zizmor CI step of
`.github/workflows/checks.yml` runs the `zizmor` action, whose `run.sh` holds the pin:

```sh
ZIZMOR_PATHS=".github/ actions/" bash actions/zizmor/run.sh
```

A child's CI uses `swlshiv/claude-settings/actions/zizmor@stable`. On your machine, run the same script from a claude-settings
checkout, in the child's root: `ZIZMOR_PATHS=.github/ bash <claude-settings checkout>/actions/zizmor/run.sh`. The Markdown lint
there is `~/.claude/bin/ste-changed origin/main`.

## 9. Wait without loops

```sh
~/.claude/bin/merge <pr-number> --ready               # the CI-wake hook waits and wakes you
# cloud session: it marks by REST; when it says "stays a draft (", do what the reason says
# a repo with no merge tool: gh pr ready <pr-number>
gh run view <run-id> --json status,conclusion         # one read, after the notice
```

Never run `gh run watch`: it makes about 131 API calls a minute. Never send a command's output
to `/dev/null`.

## 10. Prove a check red

```sh
# break one target in a copy of HEAD, for example replace one pinned SHA with a tag
~/.claude/bin/red-run HEAD --replace <file> <pinned SHA> <tag> -- env ZIZMOR_PATHS=".github/ actions/" bash actions/zizmor/run.sh   # must not exit 0
```

That is claude-settings' own zizmor command. Put your own check there. It must go red, and its output must name the defect
you planted. A missing file or a tool error also exits non-zero, and proves nothing.

Decide a commit on the check's own exit code. A pipe takes the exit code of its last command:

```sh
# Wrong: tail's exit code is the pipe's. A red check still commits.
<check> | tail -1 && git commit -m "<subject>"
# Right: the check's exit code decides. verdict prints the answer and keeps the log.
if ~/.claude/bin/verdict <check>; then git commit -m "<subject>"; fi
```

In bash, `set -o pipefail` makes a pipe fail when any stage fails.

## 11. Public repos: visibility, fork PRs, least privilege

Docs checked 2026-10-12.

Read the visibility first. The answer is `public`, `private` or `internal`:

```sh
gh api repos/<owner>/<repo> --jq .visibility
```

Fork PRs. Secrets are not passed to a fork's `pull_request` run, except `GITHUB_TOKEN`. That token is
read-only there.
Source: https://docs.github.com/en/actions/writing-workflows/choosing-when-your-workflow-runs/events-that-trigger-workflows#pull_request

Least privilege. Set `permissions` at the top level, and raise it on one job only when that job needs
more. With no `permissions` key at all, the repo or org default applies.
Source: https://docs.github.com/en/actions/writing-workflows/workflow-syntax-for-github-actions#permissions

```yaml
on:
  pull_request:
permissions:
  contents: read   # default for every job
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@<full-sha>  # v5.0.0
        with: {persist-credentials: false}
```

Pin every third-party action by full SHA. A full-length SHA guards against a backdoor added to the action's repository.
Source: https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions#using-third-party-actions

`pull_request_target`. This trigger runs the default branch with secrets and write access. Do not
check out the PR's head in it. Do not write this:

```yaml
on: pull_request_target
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@<full-sha>
        with:
          ref: ${{ github.event.pull_request.head.sha }}   # refused: fork code runs with secrets
```

Source: https://docs.github.com/en/actions/writing-workflows/choosing-when-your-workflow-runs/events-that-trigger-workflows#pull_request_target
and https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions

Billing. Standard GitHub-hosted runners are free for public repos.
Source: https://docs.github.com/en/billing/managing-billing-for-github-actions/about-billing-for-github-actions

## 19. Scope skip on a CI step

Each job that needs `scope` carries the scope flag on its CI step. Five macOS jobs,
`shell-macos`, `shell-macos-2`, `checks-macos`, `checks-macos-b` and `checks-macos-sweep`, also carry an event guard in a job-level `if`, because
a step-level skip still starts a runner. A flag beside that guard must not be joined by `||` with a test the guard already
makes true: it then skips nothing. For a Mac job that a pull request can start, see `platforms.md`, Mac runners.

```yaml
  shell-suite:
    needs: scope
    runs-on: ubuntu-latest
    steps:
      - name: Download hang-shell
        if: false
        uses: swlshiv/claude-settings/actions/push-skip@stable
      - uses: actions/checkout@<full-sha>  # v5.0.0
        with: {persist-credentials: false}
      - name: Shell suite
        if: ${{ needs.scope.outputs.shell_suite != 'false' || github.event_name != 'pull_request' }}
        run: echo "run the shell suite here"
```

The scope flag comes from the scope job's outputs. Compare it with `!= 'false'`: a missing or empty
output then runs the step, where `== 'true'` skips it silently. (claude-settings' own `checks.yml` mostly uses `== 'true'`, and a test
pins each condition. Do not copy that form without such a test.) The scope job runs on a draft PR too. A heavy job
that needs it carries `needs.scope.outputs.pr_full != 'false'` in its job-level `if`, so it skips on a
draft (step 11). A job that runs only off pull requests skips at its CI steps the same way. A skipped job fails the rollup unless `scope-skips` names it. That input takes
`{job: [scope flag, ...]}`, and passes a listed job only when the scope job succeeded and each
listed flag is exactly `"false"`. With `workflow:` set, it names only the jobs whose `if:` ends in the `pr_full` clause, each with
`["pr_full"]`, so any other scope condition goes on the steps.

## 20. Skip a push whose tree a PR run already proved

The `push-skip` job asks the shared action whether the pushed commit's tree is the head tree of a
merged PR whose run passed, or whether a merge queue run of that commit passed. `scope` waits on the job. The suite jobs need `scope`, so a skip
reaches every job through `needs`, and the run ends green. The job starts on every event and its
steps run on a push only. A job-level `if` would leave it skipped on a pull request. A skipped
needed job fails the rollup unless `scope-skips` names it (step 19).

- A job whose `if:` holds `!cancelled()` runs even when `scope` was skipped. Add `needs.scope.result != 'skipped' &&` to it.
- The rollup's `if:` is false on a push. Copy the line from `actions/all-jobs-passed/action.yml`.
- The action finds each suite job by its exact check name. A matrix job shows as `suite (1)`, and a called workflow as
  `x / y`, so neither is found and the push never skips. Write such shards as separate, named jobs.

```yaml
  push-skip:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      pull-requests: read
      checks: read
      actions: read
    outputs:
      skip: ${{ steps.decide.outputs.skip }}
      base: ${{ steps.decide.outputs.base }}
    steps:
      - uses: actions/checkout@<full-sha>  # v5.0.0
        if: ${{ github.event_name == 'push' }}
        with: {persist-credentials: false}
      - name: Decide whether the push can skip
        id: decide
        if: ${{ github.event_name == 'push' }}
        uses: swlshiv/claude-settings/actions/push-skip@stable
        env:
          GH_TOKEN: ${{ github.token }}
          REPO: ${{ github.repository }}
          HEAD_SHA: ${{ github.sha }}
          PUSH_TREE: ${{ github.event.head_commit.tree_id }}
          EVENT: ${{ github.event_name }}
  scope:
    if: ${{ !cancelled() && needs.push-skip.outputs.skip != 'true' }}
    needs: [push-skip]
```

The action reads your suite jobs from your own `.github/workflows/checks.yml`: the jobs your
`all-jobs-passed` needs, except `scope`, `push-skip` and the rollup. Set the `workflow` input when
the file has another name. A step that scope skips in a suite job does not stop the skip: a narrowed
PR run that passed still skips the push. A `schedule` or manual run never skips on this action.

The `base` output is the newest proven push head on main. A scope job may diff a push from it, after it checks that `base` is an
ancestor of `HEAD`. Empty means run everything.

## 21. Shard a suite

Use the runner's own shard flag first. It puts each case in exactly one shard, so it needs no list and
no guard of yours. Shards count from 1.

**A job that a tool reads by its exact check name is never a matrix.** A matrix job's rows read `<id> (1)`, `<id> (2)`, and no row
carries the id, so the tool finds nothing. The merge tool reads the lint job `checks` this way: a green run of the live head covers
a failed proof only when that job passed (decision `merge-needs-current-base`, ruling of 20:31 CST Nov 25 2026). `push-skip` reads each
suite job the same way (step 20). Shard such a job as separate jobs, each with its own id and a literal `name:`: `checks`,
`checks-2`, `checks-3`. List them all in the rollup's `needs:`. A matrix is fine for a job that no tool reads by name. The example
below is that form: with `push-skip`, write each shard as its own job. A name written with `${{ }}` reads as the job id to the merge tool, so
give a job it reads a literal name. Name each job for what it does (section 24).

| Runner | Shard 1 of 3 |
|---|---|
| [Playwright](https://playwright.dev/docs/test-sharding) | `npx playwright test --shard=1/3` |
| [Vitest](https://vitest.dev/guide/cli) | `npx vitest run --shard=1/3` |
| [Jest](https://jestjs.io/docs/cli) | `npx jest --shard=1/3` |
| pytest, with [pytest-split](https://github.com/jerry-git/pytest-split) | `pytest --splits 3 --group 1` |

Of these, only pytest-split balances by seconds. `pytest --store-durations` writes the times, and the repo
keeps that file. The others split by file or by case count.

Where the runner cannot balance by time, or cannot shard one long script, keep a list of seconds per file or per case. One
command refreshes it from a CI log, never from a laptop's times. A cheap job reads the list, prints the matrix, and gives each
job the count it must run, under the guard of `SKILL.md`, step 16. A new cut changes which cases run together, so a case
that leaned on another can go red.

`xcodebuild` has no shard flag: see `../ios-apps/ci.md`, Shards.

`pr_full` and `tests` below are outputs of your own `scope` job (section 19). Use its names. The job's
`if:` reads `pr_full`, and the suite step's `if:` reads `tests`. Each output skips the suite only when it is
`'false'`, so a missing output runs the suite. A job in `needs:` that failed or was skipped also skips the
suite. The rollup is then red for a failed job, and for a skip that its inputs do not allow (`scope-skips`,
section 19).

```yaml
  suite:
    needs: scope  # and your cheap static job (step 12)
    if: ${{ needs.scope.outputs.pr_full != 'false' }}  # skips on a draft, section 19
    runs-on: ubuntu-latest
    strategy:
      fail-fast: false  # one red shard does not cancel the others
      matrix: {shard: [1, 2, 3]}  # the only axis: give a second system its own job. No tool may read this job by name (see above)
    steps:
      - name: Download hang-shell
        if: false
        uses: swlshiv/claude-settings/actions/push-skip@stable
      - uses: actions/checkout@<full-sha>  # v5.0.0
        with: {persist-credentials: false}
      - uses: actions/setup-node@<full-sha>  # v4.x.x; this and npm ci are Node's: use your language's setup and install
        with: {node-version-file: .nvmrc, cache: npm}
      - run: npm ci
      - name: Suite
        if: ${{ needs.scope.outputs.tests != 'false' || github.event_name != 'pull_request' }}
        env:
          SHARD: ${{ matrix.shard }}
          SHARDS: ${{ strategy.job-total }}  # jobs in the matrix, so a second axis would leave shards that never run
        run: npx vitest run --shard="$SHARD/$SHARDS"
```

With no such flag, each shard lists the test files from the tree and takes every n-th one. All shards
read the same list, so each file is in exactly one of them, and a new file needs no edit. Set the test folder,
the file pattern and the last line, and replace the setup step, the install step and the `run:` above:

```bash
set -euo pipefail
case "$SHARD" in ''|*[!0-9]*) echo "bad shard: $SHARD"; exit 1 ;; esac
[ "$SHARD" -ge 1 ] && [ "$SHARD" -le "$SHARDS" ] || { echo "shard $SHARD is not in 1 to $SHARDS"; exit 1; }
mine=$(find tests \( -name 'test_*.py' -o -name '*_test.py' \) | LC_ALL=C sort | awk -v i="$SHARD" -v n="$SHARDS" 'NR % n == i % n')
[ -n "$mine" ] || { echo "shard $SHARD has no file"; exit 1; }
printf '%s\n' "$mine" | tr '\n' '\0' | xargs -0 python3 -m pytest
```

When one file holds most of the cases, a split by file cannot cut it. Node's own `--test-shard` splits files, not the
cases of one file. Take every n-th case inside the file. For `node:test`, wrap `test` at the top of the file. This
form takes plain `test(...)` calls only, so `test.skip` fails at once. Import no `it` or `describe` beside it: their cases
would run in every shard. In CI a missing value fails, so a lost `env:` line cannot run the whole file in each job. claude-settings holds tested forms: `testing/shards.mjs`
for `node:test` and `testing/shards.py` for `unittest`. These two run the whole file on a missing value, and a lint
of the workflow file (`lint/test_windows_split.py`) checks each job's value instead.

```js
import { test as everyCase } from "node:test";
const value = process.env.CASE_SHARD || (process.env.CI ? "" : "1/1");  // a laptop runs the whole file
const [i, n] = value.split("/").map(Number);
if (!/^[1-9][0-9]*\/[1-9][0-9]*$/.test(value) || i > n) throw new Error("CASE_SHARD: want <i>/<n>");
let seen = 0, kept = 0;
const test = (...args) => (seen++ % n === i - 1 ? (kept++, everyCase(...args)) : undefined);
// ... every test(...) of the file ...
if (!kept) throw new Error("CASE_SHARD: this shard holds no case");  // the last line of the file
```

Cases that lean on an earlier case break under such a split. Look for a variable that one case sets and another reads.

When the longest suite is one loop that runs each check over many inputs, cut the inputs inside each check, not the list of
checks. One check can hold a third of the time, as in claude-settings, where one check of
`hooks/test_checks_never_raise.py` took 300 of 788 seconds (timed once in a cloud session, Dec 24, 2026).

Read each shard's time over several runs (section 1). When the run still waits on one, split or move the file
that takes most of its time, or use a runner that balances by seconds.

A job that takes its proof from the shards (step 15). Each shard writes the tree it tested, and that job
compares it with its own. With a matrix, the outputs overwrite each other, so name each shard as its own job:

```yaml
  shard-1:
    outputs:
      tree: ${{ steps.tree.outputs.tree }}
    steps:  # after the checkout
      - id: tree
        run: echo "tree=$(git rev-parse 'HEAD^{tree}')" >> "$GITHUB_OUTPUT"
  proof:
    needs: [scope, shard-1]  # list every shard
    if: ${{ !cancelled() && needs.scope.result == 'success' }}  # a red or skipped shard must not skip this job
    steps:  # after the checkout
      - id: tree
        run: echo "tree=$(git rev-parse 'HEAD^{tree}')" >> "$GITHUB_OUTPUT"
      - name: Run what the shards did not prove
        # for each shard: its result and its tree. `tests` is the flag that says the shards ran.
        if: ${{ !(needs.scope.outputs.tests == 'true' && needs.shard-1.result == 'success' && needs.shard-1.outputs.tree == steps.tree.outputs.tree) }}
        run: npm test
```

Suites side by side in one job (step 15). Keep the checkout, the setup and the install as normal steps
above these:

```yaml
      - name: Unit suite
        background: true
        run: npm run test:unit
      - name: API suite
        background: true
        run: npm run test:api
      - name: Wait for every suite
        wait-all:  # no `if:` here: GitHub refuses the whole file
```

A normal step after the first background step and before the wait does not wait for the suites, so it runs
beside them. A red suite turns the wait step red. A step after the wait needs `!cancelled()` in its `if:` to run then.

## 22. A service beside the tests

For a suite that needs a database (`platforms.md`, Containers). The job runs on Linux. Put your steps in, and name the job
in the rollup's `scope-skips` with `["pr_full"]`.

```yaml
  store-tests:
    needs: scope
    if: ${{ needs.scope.outputs.pr_full != 'false' }}
    runs-on: ubuntu-latest
    services:
      postgres:
        image: mirror.gcr.io/library/postgres:<version>@sha256:<digest>  # production's version; an image that holds its extensions
        env:
          POSTGRES_HOST_AUTH_METHOD: trust  # loopback only, so no password exists
        ports: ["127.0.0.1:5432:5432"]
        options: >-
          --health-cmd pg_isready
          --health-interval 10s
          --health-timeout 5s
          --health-retries 10
    steps: []
```

## 23. Keep a browser suite's evidence

```yaml
      - name: Upload the results of a red run
        if: ${{ failure() }}
        uses: actions/upload-artifact@<full-sha>  # v7.x.x
        with:
          name: browser-results-${{ matrix.shard }}
          path: test-results/
          retention-days: 5
```

Set the runner to record a trace on failure (Playwright: `trace: 'retain-on-failure'`). Where the job holds a secret, scan the
folder in a step with `id: scan` and `if: ${{ failure() }}`, and give the upload
`if: ${{ failure() && steps.scan.outcome == 'success' }}` (`platforms.md`, Releases and secrets).

## 24. Name each job for what it does

A reader of the checks list on GitHub sees a job's `name:`, and its id only when it has no name. Give every job a `name:` in plain
words that says what it does, such as `Unit tests (shard 2 of 3)`, `Lint workflows`, `Build the site`. Never leave the default, which
shows a bare id like `checks-2`. Keep these:

- Write the name as a literal. The merge tool reads a name with `${{ }}` as the job id (`lint/workflow_steps.py`, `job_name`), so a
  job it reads (`checks`, the rollup `all-jobs-passed`) keeps a literal name. A job that no tool reads may carry `${{ matrix.shard }}`
  in its name, as in section 5a's example.
- Leave a name that a rule or a tool reads as it is: `all-jobs-passed`, `scope`, and the workflow name `checks`. A new name is a new
  check name. So when a ruleset requires the check that you rename, change the ruleset in the same step.
- Name a step in plain words too (`- name: Run the unit tests`), so the log shows what failed.
- Say what the job does, not how: `Check the shell scripts`, not `shellcheck-job`.
