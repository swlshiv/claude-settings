# A hand-typed lane prompt skips the merge rule

- **What.** On 2026-12-30 triage started cloud lanes with start prompts that it wrote itself. The privacy lane's prompt said: "Send questions and merge requests by mail to repo/swlshiv-claude-settings/triage." That breaks decision `session-tiers` (each lane merges its own pull request). The line started in the handoff text of the old account's triage session, and the owner pasted that text into the start. The same line is in the 2026-12-30 port notes, on branch `roadmap`, line 37: "a lane asks it to merge." Nothing checks a start prompt against the merge rule.
- **Why no check ran.** The lane-start check (`is_lane_create_session`) runs only on a start prompt with a `Lane brief:` line. That prompt had none. It had no `Step:` or `PR:` line either, so no brief fill applied (decision `lane-brief-from-step`).
- **Branch.** No branch is set at lane start, so a lane can get an automatic `claude/...` name. The start call has an `outcome_branch` field. Whether that field sets the checkout is unchecked.
- **Refusal text.** The merge-confirm refusal (`REPO_REASON`) says a lane should switch to `lane/<slug>` and retry. Then it says "Otherwise: Leave the merge to the session that started you." A lane already told to send its merge to triage takes the second part.
- **Pull request branch (read in code; not run).** For a pull request whose head is a `claude/...` branch, `merge --ready` is still refused after the lane switches checkout. `lane_ready_hit` lets the call through only when the pull request head is a lane branch of the step. The refusal does not say so.
- **Where.** `hooks/guard_merge.py`: `REPO_REASON` (the merge-confirm refusal) and `lane_ready_hit` (about line 3175, the `merge --ready` check). `hooks/shared_names.py`: `LEAVE_THE_MERGE` (about line 402) and `is_lane_create_session` (about line 468), the lane-start check.
- **Decision.** `session-tiers` (each lane merges its own pull request).
- **Retire.** None yet. Closes when a lane start prompt that tells a lane to send its merge elsewhere is refused at the start, and when a lane whose pull request head is a `claude/...` branch can mark that pull request ready from its own checkout. A case in `hooks/test_shared_names.py` would show the first. A case in the guard merge tests would show the second. No such case exists yet.

## Ruling

- Owner, 2026-12-30 22:55 CST: ensure this debt is part of the mechanization work now running. Triage knows which session does that work.
