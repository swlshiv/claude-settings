# A hand-typed lane prompt skips the merge rule

- **What.** On 2026-12-30 triage started a cloud lane with a start prompt that triage wrote itself, not one printed by the brief tool (`bin/brief` or `bin/lane-start`). The privacy lane's prompt said: "Send questions and merge requests by mail to repo/swlshiv-claude-settings/triage." That breaks decision `session-tiers` (each lane merges its own pull request). The line started in the handoff text of the old account's triage session, and the owner pasted that text into the start. The same line is in the 2026-12-30 port notes, on branch `roadmap`, line 37: "a lane asks it to merge." Nothing checks a start prompt against the merge rule. The brief tool could print the right prompt, and nothing forces its use.
- **Why no check ran.** The lane-start check (`is_lane_create_session`) runs only on a start prompt with a `Lane brief:` line. That prompt had none. It had no `Step:` or `PR:` line either, so no brief fill applied (decision `lane-brief-from-step`).
- **Branch.** No branch is set at lane start, so a lane can get an automatic `claude/...` name. The start call has an `outcome_branch` field for the branch to push to. Whether that field also sets the checkout is unchecked.
- **Refusal text.** The merge-confirm refusal (`REPO_REASON`) says a lane should switch to `lane/<slug>` and retry. Then it says "Otherwise: Leave the merge to the session that started you." The privacy lane saw the first part. About 20 seconds later it mailed triage without trying the switch. Its handoff then said, marked "measured", that a `claude/...` checkout may not merge, and "triage does it." This record does not check that claim.
- **Pull request branch (read in code; not run).** For a pull request whose head is a `claude/...` branch, `merge --ready` is still refused after the lane switches checkout. `lane_ready_hit` lets the call through only when the pull request head is a lane branch of the step. The refusal does not say so.
- **Where.** `hooks/guard_merge.py`: `REPO_REASON` (the merge-confirm refusal) and `lane_ready_hit` (about line 3175, the `merge --ready` check). `hooks/shared_names.py`: `LEAVE_THE_MERGE` (about line 402) and `is_lane_create_session` (about line 468), the lane-start check.
- **Decision.** `session-tiers` (each lane merges its own pull request).
- **Owner.** The brief tool, lane-start mechanization and this debt belong to the Mac lane that triage named. Its branch slug is not yet in this record.
- **Retire.** None yet. Closes when all hold. A lane start prompt that tells a lane to send its merge elsewhere is refused. A lane start with no `Lane brief:` line is refused. A started lane is on `lane/<step>`, and a check proves it. A lane whose pull request head is a `claude/...` branch can mark it ready from its own checkout. No test case for these exists yet.

## Ruling

- Owner, 2026-12-30 22:55 CST: ensure this debt is part of the mechanization work now running. Triage knows which session does that work.
- Owner, 2026-12-30 22:58 CST, on the branch gap: "gotcha ensure this. isresolve dtoo". The branch gap is to be resolved: a lane ends up on `lane/<step>`.
- Owner, 2026-12-30 22:58 CST, on the hand-typed prompt: the owner is surprised that triage could run a lane start by hand rather than through the tool.
- Owner, 2026-12-30 23:01 CST, typed "which is correct/fine." to: a lane start with no `Lane brief:` line, or one that hands its merge to another session, is refused and retyped.
