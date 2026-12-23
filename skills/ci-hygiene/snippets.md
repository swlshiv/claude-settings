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
docs name no scope. The endpoint works only for accounts on the enhanced billing platform:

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
  schedule: [{cron: "0 3 * * *"}]   # nightly full run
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
      - uses: actions/checkout@<full-sha>  # v4.x.x
        with: {fetch-depth: 0, persist-credentials: false}
      - id: d
        env:
          EVENT: ${{ github.event_name }}
          BASE: ${{ github.event.pull_request.base.sha }}
        run: |
          slow=true                                   # fail safe: run
          if [ "$EVENT" = pull_request ]; then
            if files=$(git diff --name-only "$BASE" HEAD) && [ -n "$files" ]; then
              grep -Eq '^(src/|slow-check/)' <<< "$files" || slow=false
            fi
          fi
          echo "slow=$slow" >> "$GITHUB_OUTPUT"
  slow-check:
    needs: detect
    runs-on: ubuntu-latest
    steps:
      - name: Slow check
        if: ${{ needs.detect.outputs.slow == 'true' }}   # the scope skip sits on the CI step
        run: echo "run the slow check here"
```

Replace the grep pattern with the paths the check reads. Schedule and manual runs skip
detection, so `slow` stays true. If `slow` is false, the job still starts, so it bills its
setup minutes (step 19).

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
`if: always()`. Its check name stays fixed when the matrix changes.

The shared form requires no check now (ruling `own-all-jobs-passed-removed`). Exception: a repo whose merge queue is on requires `all-jobs-passed` (owner, 2026-12-22 15:06 CST). `protect.py`, the one script that
writes the ruled ruleset, still accepts only `all-jobs-passed` for `--check`, and refuses any other name.
Its code change is pending (builder work). For a repo that gets a merge queue, add `--queue`: it edits no existing ruleset, adds one ruleset with only the queue rule and the required check where no queue is on, and refuses a repo whose default-branch `all-jobs-passed` does not run on `merge_group`. The warnings below on the removed one-check form are for a run without `--queue`. Preview first. The preview changes nothing. It prints what differs from the ruled form, such as the checks the ruleset holds now.

```sh
# Preview: changes nothing
python3 ~/.claude/skills/project-ops/scripts/protect.py --repo <owner>/<repo> --check all-jobs-passed --branch <branch>

# Set it: the same command with --confirm. Do not run it until the code change lands: it writes the removed one-check form. Ask the owner.
python3 ~/.claude/skills/project-ops/scripts/protect.py --repo <owner>/<repo> --check all-jobs-passed --branch <branch> --confirm
```

With no ruleset on the branch, the script creates one (POST): the one check (the removed form, until the code changes), deletion and force-push
blocked, and the Admin role able to bypass on pull requests only. A ruleset that differs from that
form is updated in place (PUT): its other rules, its conditions and its strict value stay. The PUT sets the bypass list to the Admin role alone, so any other bypass actor is dropped. A ruleset
already in the form is left alone. The script never reads or writes classic protection.
`merge.requiredChecks` in `.github/stamp.json` needs no edit for this write. It says `"protection"` for a repo that names its checks there, and `"none"` on claude-settings `main`, which names none. A repo that
pins a list there edits it too. The write needs an admin login. Push rights are not enough on the
classic write, and the ruleset write is unmeasured (decision `main-branch-protection`). Do not write
the rule with `gh api` by hand: a PUT to a ruleset replaces its rules. Ask the owner, except to add a merge queue under the standing grant "Switch on merge queues". With `"protection"`, merge refuses a base that names no required check, so the code change must land before any repo moves to the no-check form. With `"none"`, merge does not stop.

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

## 5a. Skip every job on a draft

```yaml
on:
  pull_request:
    types: [opened, synchronize, reopened, ready_for_review]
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
      - uses: actions/checkout@<full-sha>  # v4.x.x
        with: {persist-credentials: false}
      - uses: actions/setup-node@<full-sha>  # v4.x.x
        with: {node-version: 22, cache: npm}
      - run: npm ci
  all-jobs-passed:
    # Lists every other job. Its draft guard keeps a draft run skipped.
    needs: [static, shards]
    if: ${{ always() && !github.event.pull_request.draft }}
    runs-on: ubuntu-latest
    steps:
      - uses: swlshiv/claude-settings/actions/all-jobs-passed@stable
        with:
          needs: ${{ toJSON(needs) }}
```

A skipped `needs` job skips the job that needs it, so `if:` on `shards` stays: a draft skips both.
The rollup needs `always()`. Without it, GitHub skips the rollup when a needed job fails, and a
skipped required check reads as green. Without the draft guard, the rollup fails on a draft,
because every needed job is skipped there.

## 5b. Prove the head after `gh pr ready`

Read the head's runs first:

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

`gh workflow run` needs a `workflow_dispatch` trigger in the workflow. A manual run skips
`all-jobs-passed`, which runs only on a pull request. In a repo that requires it, run
`merge <pr> --ready` (a repo with no merge tool: `gh pr ready`), or push anew instead. In a cloud
session, mark it with MCP `update_pull_request` and `draft: false` (`gh` gets 403 there): after
`merge <pr> --ready` says it stays a draft, or at once with no merge tool.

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

Pins of claude-settings' `ste-lint` and `zizmor` actions follow the session's tools. Check drift with
the tool that reads the pins. A direct run exits 3 when a pin lags:

```sh
bin/ste-changed origin/main
```

Move the pin in a lane of its own (decision `action-pins-follow-sessions`, pins follow the session's
tools). Ask before moving a zizmor pin: the no-question grant covers ste-lint pins only. Other
pins keep full-SHA pinning, except `all-jobs-passed`, which pins `@stable`. Which bot, if any,
bumps them is set per repo.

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

## 9. Wait without loops

```sh
~/.claude/bin/merge <pr-number> --ready               # the CI-wake hook waits and wakes you
# cloud session: when it says "stays a draft (", MCP update_pull_request with draft: false (gh gets 403 there)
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

Decide a commit on the check's own exit code. A pipe takes the exit code of its last command:

```sh
# Wrong: tail's exit code is the pipe's. A red check still commits.
<check> | tail -1 && git commit -m "<subject>"
# Right: the check's exit code decides. Its output goes to a log.
if <check> > check.log 2>&1; then git commit -m "<subject>"; else tail -n 20 check.log; exit 1; fi
```

In bash, `set -o pipefail` makes a pipe fail when any stage fails.

## 11. Public repos: visibility, fork PRs, least privilege

Docs checked 2026-10-12.

Read the visibility first. The answer is `PUBLIC`, `PRIVATE` or `INTERNAL`:

```sh
gh repo view --json visibility
```

Fork PRs. Secrets are not passed to a fork's `pull_request` run, except `GITHUB_TOKEN`. That token is
read-only there.
Source: https://docs.github.com/en/actions/writing-workflows/choosing-when-your-workflow-runs/events-that-trigger-workflows#pull_request

Least privilege. Set `permissions` at the top level, and raise it on one job only when that job needs
more. An unset key inherits the repo or org default.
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
      - uses: actions/checkout@<full-sha>  # v4.x.x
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
`shell-macos`, `shell-macos-2`, `checks-macos`, `checks-macos-b` and `checks-macos-sweep`, also carry a flag in a job-level `if`, because
a step-level skip still starts a runner.

```yaml
  shell-suite:
    needs: scope
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@<full-sha>  # v5.0.0
        with: {persist-credentials: false}
      - name: Shell suite
        if: ${{ needs.scope.outputs.shell_suite == 'true' || github.event_name != 'pull_request' }}
        run: echo "run the shell suite here"
```

The scope flag comes from the scope job's outputs. The scope job runs on a draft PR too. A heavy job
that needs it carries `needs.scope.outputs.pr_full != 'false'` in its job-level `if`, so it skips on a
draft (step 11). A job that runs only off pull requests skips at its CI steps the same way. A skipped job fails the rollup unless `scope-skips` names it. That input takes
`{job: [scope flag, ...]}`, and passes a listed job only when the scope job succeeded and each
listed flag is exactly `"false"`.

## 20. Skip a push whose tree a PR run already proved

The `push-skip` job asks the shared action whether the pushed commit's tree is the head tree of a
merged PR whose run passed. `scope` waits on the job. The suite jobs need `scope`, so a skip
reaches every job through `needs`, and the run ends green. The job starts on every event and its
steps run on a push only. A job-level `if` would leave it skipped on a pull request. A skipped
needed job fails the rollup unless `scope-skips` names it (step 19).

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
    steps:
      - uses: actions/checkout@<full-sha>  # v5.0.0
        if: ${{ github.event_name == 'push' }}
        with: {persist-credentials: false}
      - name: Decide whether the push can skip
        id: decide
        if: ${{ github.event_name == 'push' }}
        uses: swlshiv/claude-settings/actions/push-skip@<full-sha>  # <version>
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

## 21. Shard a suite by measured seconds

Save four scripts in the child repo's `.github/scripts/`: `list_cases.py`, `shard_plan.py`, `run_shard.py`
and `shard_check.py`. Each one is stdlib Python 3. The examples use unittest. A repo on pytest changes
only the lines the scripts mark `LIST` and `RUN`.

The jobs: a plan job lists the cases from the test tree and plans the shards. Each shard runs its own
cases and uploads what it ran. A check job joins the uploads. The list is built at run time, so a new
test is planned with no edit. Every step carries the scope condition of section 19. A scoped-out pull
request runs no step, and the check job passes with no file. A job-level `if:` would skip a needed job
and fail the rollup, so none is used. The rollup needs `plan`, `suite` and `shard-check`.

```yaml
jobs:
  plan:
    needs: scope
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@<full-sha>  # v5.0.0
        with: {persist-credentials: false}
      - name: List the cases and plan the shards
        if: ${{ needs.scope.outputs.tests == 'true' || github.event_name != 'pull_request' }}
        run: |
          python3 .github/scripts/list_cases.py tests > cases.txt
          python3 .github/scripts/shard_plan.py cases.txt ci/case-times.jsonl 3 > plan.json
      - name: Keep the plan
        if: ${{ needs.scope.outputs.tests == 'true' || github.event_name != 'pull_request' }}
        uses: actions/upload-artifact@<full-sha>  # v4.x, the first with overwrite
        with:
          name: plan
          path: |
            cases.txt
            plan.json
          overwrite: true
  suite:
    needs: [scope, plan]
    strategy:
      fail-fast: false
      matrix:
        shard: [1, 2, 3]
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@<full-sha>  # v5.0.0
        with: {persist-credentials: false}
      - name: Take the plan
        if: ${{ needs.scope.outputs.tests == 'true' || github.event_name != 'pull_request' }}
        uses: actions/download-artifact@<full-sha>  # v4.x
        with:
          name: plan
          path: plan
      - name: Run this shard's cases
        if: ${{ needs.scope.outputs.tests == 'true' || github.event_name != 'pull_request' }}
        env:
          SHARD: ${{ matrix.shard }}
          TOTAL: ${{ strategy.job-total }}
        run: |
          case "$SHARD" in ''|*[!0-9]*) echo "bad SHARD: '$SHARD'" >&2; exit 2 ;; esac
          if [ "$SHARD" -lt 1 ] || [ "$SHARD" -gt "$TOTAL" ]; then echo "SHARD $SHARD is outside 1..$TOTAL" >&2; exit 2; fi
          python3 .github/scripts/run_shard.py plan/plan.json "$SHARD" "ran-$SHARD.txt" "times-$SHARD.jsonl"
      - name: Keep what this shard ran
        if: ${{ always() && (needs.scope.outputs.tests == 'true' || github.event_name != 'pull_request') }}
        uses: actions/upload-artifact@<full-sha>  # v4.x
        with:
          name: ran-${{ matrix.shard }}
          path: |
            ran-${{ matrix.shard }}.txt
            times-${{ matrix.shard }}.jsonl
          overwrite: true
  shard-check:
    needs: [scope, suite]
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@<full-sha>  # v5.0.0
        with: {persist-credentials: false}
      - name: Take every artifact
        if: ${{ needs.scope.outputs.tests == 'true' || github.event_name != 'pull_request' }}
        uses: actions/download-artifact@<full-sha>  # v4.x
        with:
          path: all
          merge-multiple: true
      - name: Each case ran once
        if: ${{ needs.scope.outputs.tests == 'true' || github.event_name != 'pull_request' }}
        run: |
          cat all/ran-*.txt > all/ran.txt
          python3 .github/scripts/shard_check.py all/cases.txt all/plan.json all/ran.txt 3
```

The `3` in `plan` and in `shard-check` is the matrix length. Step 16's guard proves that they match. The
`overwrite` input is in `actions/upload-artifact` v4 and later (its `action.yml`). It lets a rerun of failed
jobs replace an artifact of the same name.

The times file is `ci/case-times.jsonl`: one JSON line per case per run, with `case` and `s` (seconds).
`run_shard.py` writes those lines as `times-N.jsonl`. To refresh the table, copy the `times-*.jsonl`
artifacts of a finished run into it. An empty file splits by turns. A stale line unbalances the shards and
drops no case. A case with no time gets the median of the timed cases.

**`.github/scripts/list_cases.py`**

```python
#!/usr/bin/env python3
"""Print one unittest id per line for every test under START (default tests). Stdlib only.

Runs at CI time, so a new test file is listed with no edit. Exits 1 when no test is found.
For pytest, replace the discover call (the line marked LIST) with `pytest --collect-only -q`.
"""
import sys
import unittest


def flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flatten(item)
        else:
            yield item.id()


def main(start):
    ids = list(flatten(unittest.TestLoader().discover(start, top_level_dir=start)))  # LIST
    if not ids:
        print("no test found under %s" % start, file=sys.stderr)
        return 1
    print("\n".join(ids))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "tests"))
```

**`.github/scripts/shard_plan.py`**

```python
#!/usr/bin/env python3
"""Split case ids into K shards, longest first into the lightest shard. Stdlib only.

Usage: shard_plan.py CASES TIMES K > plan.json
CASES: one case id per line. TIMES: JSON lines, one row per case per run, with "case" and "s" (seconds).
A case with no time gets the median of the timed cases. Every case goes to exactly one shard, so a
stale time only unbalances the shards. A missing or unreadable file exits non-zero.
"""
import heapq
import json
import statistics
import sys


def read_cases(path):
    with open(path, encoding="utf-8") as f:
        cases = [line.strip() for line in f if line.strip()]
    if len(set(cases)) != len(cases):
        raise SystemExit("duplicate case id in %s" % path)
    return cases


def read_times(path):
    runs = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                row = json.loads(line)
                runs.setdefault(row["case"], []).append(float(row["s"]))
    return {case: statistics.median(vals) for case, vals in runs.items()}


def plan(cases, times, k):
    if k < 1:
        raise SystemExit("K must be 1 or more")
    fallback = statistics.median(times.values()) if times else 1.0
    weighted = sorted(((times.get(c, fallback), c) for c in cases), key=lambda w: (-w[0], w[1]))
    heap = [(0.0, i) for i in range(k)]
    shards = [[] for _ in range(k)]
    for weight, case in weighted:
        load, i = heapq.heappop(heap)
        shards[i].append(case)
        heapq.heappush(heap, (load + weight, i))
    return [sorted(s) for s in shards]


if __name__ == "__main__":
    cases_path, times_path, k = sys.argv[1], sys.argv[2], int(sys.argv[3])
    json.dump({"shards": plan(read_cases(cases_path), read_times(times_path), k)}, sys.stdout, indent=1)
    print()
```

**`.github/scripts/run_shard.py`**

```python
#!/usr/bin/env python3
"""Run the cases that plan.json gives shard SHARD (1-based). Stdlib only.

Usage: run_shard.py PLAN SHARD RAN TIMES
Writes each case id to RAN when the case starts, so a failed case still counts as ran. Writes one JSON
line per case to TIMES: {"case": id, "s": seconds}. Exits 1 when a case fails, 2 on a bad SHARD.
For pytest, replace the loader and the runner (the lines marked RUN).
"""
import json
import sys
import time
import unittest

sys.path.insert(0, "tests")  # the folder list_cases.py discovers from


class Recorder(unittest.TextTestResult):
    ran = None
    times = None

    def startTest(self, test):
        super().startTest(test)
        self.began = time.monotonic()
        Recorder.ran.write(test.id() + "\n")
        Recorder.ran.flush()

    def stopTest(self, test):
        Recorder.times.write(json.dumps({"case": test.id(), "s": round(time.monotonic() - self.began, 4)}) + "\n")
        super().stopTest(test)


def main(plan_path, shard, ran_path, times_path):
    with open(plan_path, encoding="utf-8") as f:
        shards = json.load(f)["shards"]
    if not shard.isdigit() or not 1 <= int(shard) <= len(shards):
        print("bad SHARD %r: want 1..%d" % (shard, len(shards)), file=sys.stderr)
        return 2
    ids = shards[int(shard) - 1]
    with open(ran_path, "w", encoding="utf-8") as ran, open(times_path, "w", encoding="utf-8") as times:
        Recorder.ran, Recorder.times = ran, times
        suite = unittest.TestSuite(unittest.TestLoader().loadTestsFromName(i) for i in ids)  # RUN
        result = unittest.TextTestRunner(resultclass=Recorder, verbosity=2).run(suite)      # RUN
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:5]))
```

**`.github/scripts/shard_check.py`**

```python
#!/usr/bin/env python3
"""Exactly-once check for a split. Stdlib only. Exits 0 only when every line passes.

Usage: shard_check.py CASES PLAN RAN JOBS
CASES: one case id per line. PLAN: the planner's JSON. RAN: the case ids the jobs reported, one per
line, joined from every job. JOBS: the number of shard jobs the workflow started.
"""
import collections
import json
import sys


def read_lines(path):
    with open(path, encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip()]


def main(cases_path, plan_path, ran_path, jobs):
    cases = read_lines(cases_path)
    with open(plan_path, encoding="utf-8") as f:
        shards = json.load(f)["shards"]
    ran = read_lines(ran_path)
    problems = []
    if len(shards) != jobs:
        problems.append("shard total %d is not the job count %d" % (len(shards), jobs))
    for i, shard in enumerate(shards, 1):
        if not shard:
            problems.append("shard %d holds no case" % i)
    planned = collections.Counter(c for shard in shards for c in shard)
    ran_count = collections.Counter(ran)
    for case in cases:
        if planned[case] != 1:
            problems.append("planned %d times: %s" % (planned[case], case))
        if ran_count[case] != 1:
            problems.append("ran %d times: %s" % (ran_count[case], case))
    for case in sorted(set(ran) - set(cases)):
        problems.append("ran but not in the case list: %s" % case)
    for line in problems:
        print("FAIL " + line)
    if not problems:
        print("PASS %d cases, each in one shard and run once, %d shards" % (len(cases), jobs))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])))
```
