# Task brief (Sim Manager feed, 09:07 CST Nov 29)

Feed: G20 lane B, the push-time guard one-session-per-pr.
Outcome: a second session cannot push to another session's PR branch by mistake (the Nov 13 case, PRs 1166 and 2366), and local sessions are covered the same as cloud ones.
Task, in this order:
1. Measure first, no build: does a local session's payload `session_id` change across a compaction, a resume, and a move to cloud? Read it from transcripts or guard.log of sessions that did each (this lane and the other three lanes all resumed or compacted on Nov 28 and 29). Report the result before step 3. If the id changes, a guard keyed on it refuses a session's own PR: stop after step 2 and report; I park it for the owner.
2. Plan from /Users/shivinate/Developer/claude-settings-group-plans/group-20-plan.md items I2 and I3 with group-20-refuter.md G1 (no key: pass, no read) and G2 (order with group 21 item 1). Re-check each premise's line numbers on main fa5d36d624 or later; guard.py has split since (PR 4074 moved the paths family to hooks/guard_paths.py; PR 4076 is moving scratchpad-owner). Stay out of the files the guard split lane is moving.
3. Build only if step 1 shows a stable id: test-author red first on the Nov 13 case, builder, a fresh reviewer (it changes a guard's verdict).
Picks this feed rests on, all the planner's, not the owner's; each is on the sheet: Q1 (a) a `Session:` line written at PR creation, one home `override.session_key()`, and the merge tool's CLI reads the same local key so local and cloud behave alike (owner 21:50 Nov 28 caught a cloud-only split: keep them the same). Q2 (a) the refusal sends the change to the owning session; no self-service line swap.
Prior work: PR 3231 (open draft, to be closed by lane A, not by you), decision pr-create-session-link, owner ruling handed-in-push-fourth-way (a failed read passes with one stderr line).
Limits: this guard only adds a refusal. If any step would make a guard or the merge tool pass what main refuses, stop and report. No close, no delete, no record-branch write. The PR stays a draft after review until I confirm the measure with you.
Proof: the new guard test red on main through bin/red-run, green on the branch; green controls for each allowed case; the cost pin (gh calls per push) from the call log.

Step 1 measure as first reported (Explore sonnet, 09:08 CST): compaction STABLE; resume CHANGES (9723d02a -> 9ad978d8 on Nov 23, 9ad978d8 then hit 6 worktree-home refusals; the old id kept logging through Nov 24; same shape eac65fff, 1d6497ea, 8d589053); move to cloud UNKNOWN.

# Plan (Plan agent, 09:27 CST Nov 29), word for word

The lane's park reason fails. A plain local resume kept its session id in 13 of 13 recorded cases, so the payload `session_id` can be the local key. A buildable guard still needs one owner pick (Q3): the guard must not refuse the granted merge pushes into another session's PR, and part of the Nov 10-11 incident was exactly that act.

**1. Premises** (checked on origin/main fa5d36d624)
- [notes] The payload id survives compaction: **Holds.** 51 lineage records (`derived-from`, "via compact") name the session's own id.
- [notes] A resume changes the id: **Fails for a plain resume.** 13 "via resume" records (20 transcripts, Nov 23) kept their own id. 9ad978d8's lineage lists fork, clear and launch (started 9ad978d8) from 9723d02a, which kept logging until Nov 24. That is a fork shape. 23 older new-id transcripts (Sep 5 to Nov 12) carry no lineage, so their kind is unknown. Decision `an-agent-outside-its-home-tree-must-stop` (line 63) states the same premise, unmeasured until now.
- [notes] 9ad978d8's 6 worktree-home refusals came from the id change: **Unknown.** guard.log reads "shell cwd outside recorded agent home", which is an agent rule.
- [notes] Move to cloud: **Unknown.** No cloud transcript is on this machine.
- [read] `remote_session_id` override.py:1099 (`session_id_in` :1092), 21 non-test call sites, merge.py:8512 and :8520: **Holds.** `session_key()` does not exist: **Holds.**
- [read] `own_session_link` merge.py:8508, cloud only: **Holds.** `LANE_SESSION` :3619, `footer_session` :3621. The list rows carry `body` (merge.py:1554).
- [read] In guard_merge.py: `ready_push_hit` :635, merge-tool skip :643, CI-off skip :649, draft test :663, `create_pr_link_hit` :2647 (MCP tool, cloud only, :2655-2657). **Holds.** The group-20 plan's cites 579/592/602/616/8008/6372 are stale.
- [ruling] `handed-in-push-fourth-way` (origin/roadmap, 21:17 CST Nov 18, status open), point 2: a failed read passes with one stderr line. **Holds.** s43740 applies it to ready-pr-push.
- [notes] The Nov 13 case has no record on main: **Holds.** Git shows what happened. Cloud session session_013NEJL42Sv3… committed code on #1166 (3721f038ef, 930637829a) and on #2366 (68299273c1), whose bodies link other sessions. It also hand-merged main and #2431 into them with conflict resolutions (d7b0c558f5, 61ff1757c6, 6bf7dc4feb), so the merge tool did not make those merges. The acts ran Nov 8-11. #2366 merged into batch-76 on Nov 10 at 22:10, not Nov 11. Refuter gap G3 (incident shape) is answered: a hand-push red case replays it.
- [notes] Refuter gap G2 (group 21 item 1 edits the same CI-off skip): **Fails.** That item edits ci_wake.py `watch_pr` (group-21-plan.md:17) and only reads `pinned_required` (group-21-refuter.md:13).
- [notes] PR 4076 moves the scratchpad-owner rule: hooks/guard_scratchpad_owner.py is already an 8-line stub on main (6e780df8fc). This plan touches neither that file nor guard_paths.py.

**2. Key candidates** (compaction / resume / fork / cloud move)
- **Payload `session_id` (recommended):** stable / stable, 13 of 13 / new id / unknown. Costs nothing. Agents carry the parent's id (guard_checkout.py:615).
- **`CLAUDE_CODE_SESSION_ID` env:** equalled the payload id in one sample (this session). It is the merge CLI's local read, which answers the refuter's minor point.
- **`CLAUDE_CODE_REMOTE_SESSION_ID`:** cloud only. Keep it as the cloud key.
- **`bridgeSessionId` (the cse_ value in local transcripts):** changed across the fork, and it is not in the env. Reject.
- **First transcript id or the lineage ancestors:** a fork inherits its parent's key, so two live sessions pass (9723d02a and its fork eac65fff, Nov 23). It costs a 20k-80k-line read per push, or one file write per session start. Reject, unless Q1 (b) is picked.
- **Worktree home record (guard_checkout.py:671), or a `lease/<branch>`:** both still need a key, and both miss other clones or cost one remote read per push. Reject.

**3. Build steps** (test-author red first, then builder, then one fresh reviewer, because the guard's verdict changes)
- **S1.** `override.session_key(payload_id=None)`: cloud env first, then the payload id, then `CLAUDE_CODE_SESSION_ID`. An id outside the shape in `guard_shared_tree.SESSION_ID_RE` gives None.
- **S2.** merge.py: add `body_sessions(body)` beside `LANE_SESSION`, reading cloud links plus `Session: <id>` lines. `own_session_link` takes `key=`. CLI callers are unchanged until N31.
- **S3.** Widen `pr-create-session-link` to cover local `gh pr create` (body read via guard_cite.py:236) and the MCP create tool. Without S3, no local body names a key and S4 never fires locally. Departs from: decision `pr-create-session-link`, "Scope: the MCP create tool only".
- **S4.** Add rule `one-session-per-pr` inside `ready_push_hit`'s row loop (the refuter's route). The skip at :649 then gates the ready verdict only. guard.py:3736 passes `session_id`, and the rule text goes beside :281.
  - Red cases: Nov 10 shape (a draft whose body links session_013NEJL19P…, env cse_013NEJL42Sv3…, a code commit, a hand push: deny); local twin (body names uuid A, payload carries uuid B: deny).
  - Green cases: own key, cloud and local; a compacted or resumed own session (same id, new transcript_path); no key: pass, with 0 gh calls (G1); failed read: pass, with one stderr line; archive push, merge-tool segment, agent, override, dry run; Q3's merge-only push.
  - Cost pin: a draft push makes 1 gh call and a ready push 2 (unchanged). A CI-off push makes 1 (was 0). No key makes 0. Q3's single `rev-list` runs on the deny path only.
- **S5.** docs/decisions/one-session-per-pr.md: the mistake, the harm, the Nov 10-11 shape and the cost.

**4. Order**: K14 soft order (whichever merges second takes a plain merge of main). N31: S1-S2 are the key home N31 needs; N31 then adds the takeover text and the appended line, widens `LANE_SESSION` and `footer_session` (merge.py:3619-3624), and extends the local `--confirm`.

**5. Owner questions**
- Q1, the local key: (a) payload id, recommended (loss: a fork must take the PR over); (b) ancestor id (loss: two live sessions pass on one PR, the incident shape); (c) cloud only (loss: fires on almost no push today). Before (a) builds, one owner test: resume a throwaway local session and compare its id in guard.log.
- Q2, two `Session:` lines on one PR: (a) the last line rules, recommended; (b) any line rules.
- Q3, granted pushes ("Main merge into handed-in branches", "Overlaps between lane branches"): (a) pass when every new commit is a merge, recommended (loss: an edit hidden inside a merge passes); (b) pass the batch-runner role only; (c) no pass.
