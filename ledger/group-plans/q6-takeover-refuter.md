STANDS WITH CHANGES

The decision holds: the refusal offers no takeover of its own, and the guard reads no liveness. But the plan breaks its own rule in two cases. It also leaves out the step that puts a session id on local PRs, so as written the guard protects cloud PRs only.

Extra part in my brief: the orchestrator's "weigh above all" lines. They are emphasis, not a preferred option, and I judged the plan without them. The planner's Deviations line says it ran `git fetch` twice in /Users/shivinate/Developer/claude-settings, which broke the read-only brief.

**Premises**
- P1 holds: drafts pass today (`not info["draft"]`, hooks/guard_merge.py:603), and the ready refusal offers `gh pr ready --undo` (:563).
- P2 holds (owner-decisions.md:350).
- P3 holds as relayed, unmeasured (owner-decisions.md:287).
- P4 holds: `holder_id` reads the cloud env first, then the local id, then the hook payload's id (origin/lease-home hooks/lease.py:76-81). That one function serves all three platforms.
- P6 is unknown: "speaks for me" is not in owner-decisions.md.
- Owner Q6 at :352 asked "why does this happen" and is unruled. The owner's 10:48 message hands that call to this pair.

**Changes**
1. The coordinator case moves the PR itself (plan line 16), and so does the lane-died case when the parent is the refused session (line 15). Both rest on a liveness judgment, and line 21 admits a terminal session has no tool to make it. That is a takeover the refused session grants itself, followed by habit, and the exact mistake the guard exists to stop. Fix: a parent moves a PR only after a `get_session` read that ran and shows the lane ended. A failed or missing read goes to the owner.
2. Drop the `Session: none` give-back (lines 14 and 17).
   - It is a habit step at a session's end, which a dying session skips.
   - Before an account switch the owner held all messages to sessions (owner-decisions.md:287), so "give back before the move" will not happen.
   - `none` means pass (line 28), which opens the PR to every session.
   - Simpler route: on a handoff the outgoing session appends the successor's id when it knows it. Otherwise the starter or the owner appends it. This costs one owner act per orphaned PR.
3. Add the writer side. Rule `pr-create-session-link` covers only the MCP create tool, and its record says "A local `gh pr create` has no id to check" (docs/decisions/pr-create-session-link.md, Scope). Local PRs therefore carry no id, and the check passes when there is no id (line 28). So every local push passes and the guard works on cloud only, which breaks the 10:48 rule. Make local `gh pr create` write `Session: <holder_id>`, with a red test.
4. Placement contradicts itself. Line 26 puts the check "inside the row loop" and "above the no-CI skip (:592)", but the loop (:601) runs after that skip. The guard also skips every repo that does not use the merge tool (:589). The plan must say whether the list read moves above :592, and must state the scope limit from :589.
5. Widening `LANE_SESSION` and `footer_session` also changes two merge-tool readers: lane-lint's "same lane" grouping (merge/merge.py:3383-3388) and the lost-work rows (:7246). Add tests for both. `none` must never be read as an id, or every PR marked `none` groups as one lane.
6. Add to the measure-before-merge risk (line 41) a session moved from local to cloud (the `move_to_cloud` tool), not only compaction and resume. Whether the move changes the id is unknown, and a changed id refuses the session on its own PR.

The recourse is independent of platform: the owner's typed override works in cloud too (docs/decisions/owner-override.md:34 and :62), and the owner can edit the PR body on GitHub web. Both hold.

Files: /Users/shivinate/Developer/claude-settings-group-plans/q6-takeover-plan.md, /Users/shivinate/Developer/claude-settings/hooks/guard_merge.py, /Users/shivinate/Developer/claude-settings/merge/merge.py