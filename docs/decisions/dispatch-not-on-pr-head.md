# A dispatch run stays off an open PR's head

## The ruling

Sim Manager pick 1, 2026-12-01 02:44 CST: the guard refuses a dispatch run when its ref's commit is the head of an open pull request (PR) that shows a run, completed or in progress. The guard allows the dispatch run only when the head shows no run at all. A manual run is not needed while a run is going, and a dispatch run can still land red on that head.

- A dispatch run is a run that `gh workflow run` starts (a `workflow_dispatch` run).
- A run counts whatever its status: queued, in progress or completed. Reading, not yet confirmed by the owner: a queued run, and a skipped or cancelled run, also count.
- The guard rule `dispatch-pr-head` (the rule this record defines) lives in `hooks/guard_merge.py`.
- The guard refuses. It never asks: decision `guards-never-ask` (guards refuse, and each refusal names the correct act). The owner's typed override lifts it: decision `owner-override`.

## The incident

- 2026-11-30 15:03 CST: a session ran `gh workflow run checks.yml --ref win-ready-rows`. That branch was the head of PR 4110 (the open pull request on `win-ready-rows`).
- The dispatch run went red on failures that only full runs reach on main. At 2026-11-30 19:17 CST it blocked `merge 4110 --confirm` (the merge tool's command for PR 4110).
- Harm: one blocked merge per head, until the head moves.
- Risk kind: a named incident (rule `building-guard-needs-incident`). Claude writes this by mistake, so the guard is in scope (decision `guard-guards-mistakes-only`: guards stop Claude's mistakes, not an attacker's).

## The cause, and why this is a bandaid

This guard is a bandaid (rule `building-fix-cause-not-symptom`). It works around the cause and does not remove it.

- The cause: the merge tool counts a dispatch run on a PR head as that PR's red.
- Changing that count loosens a merge check, so the owner decides it. Filed by Sim Manager.

## Why the head is read

Check runs attach to a commit, not to a branch. Read on origin/main 314db9ef94. The same lines hold on the branch base c6b368930d.

- `Host.checks` reads `commits/{sha}/check-runs` and `commits/{sha}/status`, with no event or branch filter (`merge/merge.py:1842-1855`).
- `Host.runs` reads `gh run list --commit <sha>` for every event (`merge/merge.py:1973-1987`).
- `judge_runs` keeps the newest run per workflow name (`merge/merge.py:1995-2011`). So a dispatch run made after the PR run is the run that is judged.
- `head_state` reads both on the head (`merge/merge.py:2140-2163`).

So a branch at the same commit marks the same commit. A dispatch run made after a green PR run still turns the head red.

## What the guard does

- Refuse when the head shows a run, completed or in progress. The reason names the rule, the PR number and the remedy. It never names the branch (rule `git-remedy-never-names-target`: a refusal's remedy never names the forbidden target).
- Allow when the head shows no run at all.
- Not built yet: the guard still reads only completed runs (`_dispatch_run_shown` in `hooks/guard_merge.py`).
- Allow when the PR read fails, with one stderr line that names the read. This copies the rule `ready-pr-push`, the closest precedent.
- Scope: any workflow, not only `checks.yml`. The run read covers every run except those named in `merge.ignoreChecks`. Any open PR, draft included. A fork's PR matches by commit only, not by branch name.

## The remedy

The refusal names this route:

1. Make a new branch at the PR head's commit, with one empty commit on top (`git commit --allow-empty`). It has the same tree and a different commit.
2. Run the workflow on that branch. Its runs mark only the new commit.
3. When the run ends, archive the branch on origin (`archive/<branch>`), then delete it. The delete runs under rule `archive-push-gates-delete` (its home is decision `archive-then-delete-join`). The archive push and the delete must be joined by `&&`. The archive branch stays on origin. <!-- glossary-ok: the pinned rule id, as in hooks/guard_push_delete.py -->


A new branch at the same commit does not help. It marks the same commit.

Recovery after the harm: a new commit on the PR head moves the head, and the block ends. Unverified: whether a re-run of the PR's own run clears it. A re-run keeps its older run id, so the newer dispatch run likely still wins.

## Cost

- The read runs only on a `gh workflow run` whose ref is not the default branch, in a repo with the merge tool. Other calls cost nothing.
- A matched call makes at most two `gh` calls: the open PR list (one call per 100 open PRs) and the head's run list. It also makes at most two local `git rev-parse` calls.
- The reads share a 10 s deadline.
- No timer, and no process left running.

## Limits

Not covered. Each becomes a note when seen.

- The GitHub MCP `run_workflow` tool: not in the hook matcher.
- `gh api` calls to a workflow's `dispatches` endpoint: not read.
- A tag at the head's commit (`--ref refs/tags/<tag>`): not read.
- A local ref that is stale or missing, in the same-commit check.
- `sh -c` wrappers beyond what the command readers see.
- `gh api --input <file>`: the body is not read.

Kind: process
Home: hooks/guard_merge.py
