# A manual run stays off an open PR's head

## The ruling

Sim Manager pick 1, 2026-12-01 02:44 CST: the guard refuses a manual run when its ref's commit is the head of an open pull request (PR) that shows any run: queued, in progress, waiting, requested, pending or completed. The guard allows the manual run only when the head shows no run at all. A manual run is not needed while a run is going, and a manual run can still land red on that head.

Sim Manager pick a on finding F2, 2026-12-01 03:09 CST: a completed run whose jobs all skipped counts as a run, so it is refused too.

- A manual run is a run that `gh workflow run` starts (a `workflow_dispatch` run).
- A run counts whatever its status or conclusion. The guard reads only whether the head's run list is empty.
- The guard rule `dispatch-pr-head` (the rule this record defines) lives in `hooks/guard_merge.py`.
- The guard refuses. It never asks: decision `guards-never-ask` (guards refuse, and each refusal names the correct act). The owner's typed override lifts it: decision `owner-override`.

## The incident

- 2026-11-30 15:03 CST: a session ran `gh workflow run checks.yml --ref win-ready-rows`. That branch was the head of PR 4110 (the open pull request on `win-ready-rows`).
- The manual run went red on failures that only full runs reach on main. At 2026-11-30 19:17 CST it blocked `merge 4110 --confirm` (the merge tool's command for PR 4110).
- Harm: one blocked merge per head, until the head moves.
- Risk kind: a named incident (rule `building-guard-needs-mistake-or-grant`). Claude writes this by mistake, so the guard is in scope (decision `guard-guards-mistakes-only`: guards stop Claude's mistakes, not an attacker's).

## The cause, and why this is a bandaid

This guard is a bandaid (rule `building-fix-cause-not-symptom`). It works around the cause and does not remove it.

- The cause: the merge tool counts a manual run on a PR head as that PR's red.
- Changing that count loosens a merge check, so the owner decides it. Filed by Sim Manager.

## Why the head is read

Check runs attach to a commit, not to a branch. Read on origin/main 314db9ef94. The same lines hold on the branch base c6b368930d.

- `Host.checks` reads `commits/{sha}/check-runs` and `commits/{sha}/status`, with no event or branch filter (`Host.checks` in `merge/merge_host.py`).
- `Host.runs` reads `GET actions/runs` with `head_sha=<sha>` for every event (`Host.runs` in the merge tool).
- `judge_runs` keeps the newest run per workflow name (`Host.judge_runs` in `merge/merge_host.py`). So a manual run made after the PR run is the run that is judged.
- `head_state` reads both on the head (`Host.head_state` in `merge/merge_host.py`).

So a branch at the same commit marks the same commit. A manual run made after a green PR run still turns the head red.

## What the guard does

- Refuse when the head shows any run. The reason names the rule, the PR number and the remedy. It never names the branch (rule `git-remedy-never-names-target`: a refusal's remedy never names the forbidden target).
- Allow when the head shows no run at all.
- Allow when the PR read fails, with one stderr line that names the read. This copies the rule `ready-pr-push`, the closest precedent.
- A ref of `$(git branch --show-current)` or `$(git rev-parse --abbrev-ref HEAD)` is read as the current folder's branch, with a git read instead of a gh call. Any other ref with `$` or a backtick (`$BR`, a backtick form, an unquoted `$(...)` that splits into words) cannot be read: the guard allows it with one stderr line and no gh call.
- `-R` is read in the forms `-R owner/repo`, `-R=owner/repo`, `-Rowner/repo`, `-R github.com/owner/repo` and `-R https://github.com/owner/repo`, and `--repo` the same. When `-R` names a repo, the guard gates on that repo: the folder's merge-tool stamp is not read, and the open-PR list is the gate. A repo with no open PR on the ref is allowed after the one list read.
- Scope: any workflow, not only `checks.yml`. Any open PR, draft included. A fork's PR matches by commit only, not by branch name.
- The run read passes no `ignore=` to the merge tool, so a name in `merge.ignoreChecks` is not skipped: the guard sees every run of the head. A head whose only runs are ignored ones is refused.
- The skip for the default branch covers `main` and `master` only (`DEFAULT_BRANCH_FALLBACK`). The call `resolve_default_base` returns a name such as `origin/main` (or a local `main` or `master`, which the fallback list already holds), so its comparison adds no skip. A repo whose default branch has another name gets no skip. Left as built, unmeasured: how often a PR's head is the default branch.

## The remedy

The refusal names this route:

1. Make a new branch at the PR head's commit, with one empty commit on top (`git commit --allow-empty`). It has the same tree and a different commit.
2. Run the workflow on that branch. Its runs mark only the new commit.
3. When the run ends, archive the branch on origin (`archive/<branch>`), then delete it. The delete runs under rule `archive-push-gates-delete` (its home is decision `archive-then-delete-join`). The archive push and the delete must be joined by `&&`. The archive branch stays on origin. <!-- glossary-ok: the pinned rule id, as in hooks/guard_push_delete.py -->


A new branch at the same commit does not help. It marks the same commit.

Recovery after the harm: a new commit on the PR head moves the head, and the block ends. Unverified: whether a re-run of the PR's own run clears it. A re-run keeps its older run id, so the newer manual run likely still wins.

## Cost

- The read runs only on a `gh workflow run` whose ref is not `main` or `master`, in a repo with the merge tool and CI, or in the repo `-R` names. Other calls cost nothing.
- A matched call makes at most two `gh` calls: the open PR list (one call per 100 open PRs) and the head's run list. It also makes local `git` reads, which are no `gh` call and are not counted: the current branch (for the two substitution refs), the default-branch lookup (`resolve_default_base`: one `symbolic-ref` and up to five `rev-parse`), and the ref's tracking commit (one `rev-parse`).
- Each `gh` read stops only on the hook's silence window (decision `hang-stop`, a hook read stops on silence). They share no deadline.
- No timer, and no process left running.

## Limits

Not covered. Each becomes a note when seen.

- Order: PR 4127 (this guard's PR) merges after PR 4128 (the merge tool's reword (now in `Host.classify`, `merge/merge_host.py`), the machine lane's) lands. Sim Manager, 2026-12-01 03:09 CST, pick a on finding F2.
- The GitHub MCP `run_workflow` tool: not in the hook matcher.
- `gh api` calls to a workflow's `dispatches` endpoint: not read.
- A tag at the head's commit (`--ref refs/tags/<tag>`): not read.
- A local ref that is stale or missing, in the same-commit check. With `-R` naming a repo other than the folder's, the local branch is the folder's own: a PR in the named repo matches by branch name, or by a commit equal to it.
- `sh -c` wrappers beyond what the command readers see.
- `gh api --input <file>`: the body is not read.
- A repo named by a variable (`-R "$REPO"`): the name is passed on as written, and the read fails with the one stderr line.

Kind: process
Home: hooks/guard_merge.py
