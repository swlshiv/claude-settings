# A re-run after a pull request body edit needs a new commit

## The ruling

Question: may a session re-run a CI run after it edits the pull request body, with no push between? Answer: no. A re-run replays the event of the run it repeats, so a job that reads the body from that event (`lint/check_debt_retire.py` reads `GITHUB_EVENT_PATH`) judges the old body. Guard rule `rerun-after-body-edit-guard` refuses the re-run and names the old body and a new commit (roadmap step `rerun-after-body-edit-guard`).

- A re-run is `gh run rerun`, a `gh api` POST to a `rerun` or `rerun-failed-jobs` route, or the MCP call `mcp__github__actions_run_trigger` with method `rerun_workflow_run` or `rerun_failed_jobs`.
- A body edit is a `gh pr edit` with a body flag, a `gh api` write of the `body` field to a pull route, or `mcp__github__update_pull_request` with a `body`. A title edit is none.
- A push is a `git push` that is no dry run, or an MCP tool that commits to a branch (hooks/guard_run_cancel.py `MCP_PUSH_TOOLS`). Any later push clears every earlier edit.
- The guard reads the caller's transcript, an agent's own for an agent's call, then the current command in order. A call that failed or was refused counts for nothing.
- An unreadable transcript passes. An override lifts the refusal (decision `owner-override`).

## Incident, risk and cost

Mistake: a session fixes a red check by editing the body, then re-runs the run. Harm: the re-run is red again, and its run time is lost. Source: lane ready-stage-in-ci's message, Dec 13 2026, relayed and not measured. Risk kind: likely risk.

Cost: a substring test per shell call, not pinned. Only a call that re-runs reads the transcript, once, not pinned. No GitHub read, process, timer or file written.

## Unguarded

- A body edit by another session, by another agent of the session, or in the GitHub page.
- A push of another branch or repo clears the edit, though the edited pull request got no new commit.
- A re-run of another pull request's run, or of a default-branch run, is refused too. This is a false alarm that the override lifts.
- The merge tool's own pushes are not seen, so a re-run after one may be refused.

Kind: build
Plan: docs/decisions/rerun-after-body-edit-guard.md#the-ruling (all)
Home: hooks/guard_run_cancel.py
