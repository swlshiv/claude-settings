# A re-run after a pull request body edit reads the old body

## The ruling

Question: may a session re-run a CI run after it edits the pull request body, with no push between? Answer: yes, and it is told what the re-run reads. A re-run replays the event of the run it repeats, so a job that reads the body from that event (`lint/check_debt_retire.py` reads `GITHUB_EVENT_PATH`) judges the old body. Hook rule `rerun-after-body-edit-guard` never refuses the re-run. It adds one context line that names the old body and a new commit (roadmap step `rerun-after-body-edit-guard`).

- A re-run is `gh run rerun`, a `gh api` POST to a `rerun` or `rerun-failed-jobs` route, or the MCP call `mcp__github__actions_run_trigger` with method `rerun_workflow_run` or `rerun_failed_jobs`.
- A body edit is a `gh pr edit` with a body flag, a `gh api` write of the `body` field to a pull route, or `mcp__github__update_pull_request` with a `body`. A title edit is none.
- A push is a `git push` that is no dry run, or an MCP tool that commits to a branch (hooks/guard_run_cancel.py `MCP_PUSH_TOOLS`). Any later push clears every earlier edit.
- The guard reads the caller's transcript, an agent's own for an agent's call, then the current command in order. A call that failed or was refused counts for nothing.
- An unreadable transcript gets no context line.
- The line goes on stdout with no decision, so the normal permission flow runs and every later rule still judges the call (hooks/guard_core.py `CALL_CONTEXT`). A later refusal drops it.

## Incident, risk and cost

Mistake: a session fixes a red check by editing the body, then re-runs the run. Harm: the re-run is red again, and its run time is lost. Source: lane ready-stage-in-ci's message, Dec 13 2026, relayed and not measured. Risk kind: likely risk.

Cost: a substring test per shell call, not pinned. Only a call that re-runs reads the transcript, once, not pinned. A context line appends one line to the guard log, which `lint/guard_log_report.py` reads, not pinned. No GitHub read, process or timer.

## Unguarded

- A body edit by another session, by another agent of the session, or in the GitHub page.
- A push of another branch or repo clears the edit, though the edited pull request got no new commit.
- A re-run of another pull request's run, or of a default-branch run, gets the line too, though it does not apply.
- The merge tool's own pushes are not seen, so a re-run after one may get the line.

Kind: build
Plan: docs/decisions/rerun-after-body-edit-guard.md#the-ruling (all)
Home: hooks/guard_run_cancel.py
