# Handoff: claude-settings grants and fences review

## Rulings with NO HOME YET
- Owner, 14:34 CST Dec 26, page card 1409 (it replaced 1379), option a, "Lift two, keep the Never ones": his typed override lifts the git location variable limit and the role and model guards; the two "never" limits, the kill of pid 0, 1 or -1 and worktree-home, stay never lifted. Filed as `own-override-lifts-two-never-stay` on origin/roadmap; docs/decisions/owner-override.md is still to be rewritten, by the second draft PR below.

## Waiting on the owner in this session
- page:1423, his yes to build the override change in the guard code; unblocks step:typed-override-lifts-hard-limits. Auto mode refused `Agent` (the builder start) as "Self-Modification".

## Goal
- Owner, Dec 21: "i ... need to see every grant and every not-granted", "every single item interviewed through to get my say so on" (his message, 2026-12-24 12:06 CST). Rule item by item, a small PR per ruling.

## Working premises
- P1 [notes] Every limits card is closed, 1379 and 1409 included. Source: triage's mail e06d05813339 and the audit of 14:39 CST. Checked 2026-12-26.
- P2 [read] Four hard limits are never lifted on main today: git location variables; pids 0, 1 and -1 ("Never pass them", Oct 18 16:00 CDT); role and model guards; worktree-home ("Never lift it", Oct 18 18:37 CDT). Frozen paths not opened stay shut too. Source: docs/decisions/owner-override.md "Outside every override", origin/main. Checked 2026-12-26.
- P3 [read] Spent grants may leave a decision with no new yes. Source: docs/decisions/cull-rules.md, and the grant "Drop dead words" in .claude/CLAUDE.md. Checked 2026-12-26.
- P4 [measured] send_message reaches triage and page writer session_01MVD32Q2uwer74RiXSS4a5Y. Source: a delivered send. Checked 2026-12-26.
- P5 [notes] Two one-time grants are unsettled: Opus for the child clean-up (.claude/CLAUDE.md, agent-model-cap) and one session's yes for its override PRs (owner-override.md line 148). Source: the grants audit agent's report. Checked 2026-12-26.
- P6 [measured] This session cannot mark ready or merge from its claude/ branch: refused by `merge-confirm-repo`, then `merge-role-proof`. Triage merges its PRs. Source: `merge 5916 --ready`. Checked 2026-12-26.

## Where things stand
- Repo swlshiv/claude-settings, checkout /home/user/claude-settings, branch claude/compassionate-wright-b5t3dx, pushed, no PR. It holds main df1c50be12, the red tests (86015e5a45), and a commit with copies of this handoff, the spec and the feedback log under `handoff/grants-review/`. Leave that folder out of any PR. #5916 merged 15:21 CST Dec 26.
- The owner is switching accounts and has a resume prompt from this chat (13:41 CST Dec 27).

## Work in flight
- step:typed-override-lifts-hard-limits build of the owner's 14:34 ruling, parked on page:1423. Spec: `override-spec.md`, beside the committed copy of this handoff. A relayed grant lifts neither newly lifted group. Two sites beyond the spec, both role or model guards: builder-diff in hooks/guard_paths.py and the Explore row veto in hooks/call_judge.py; a one-act grant for another rule must not carry the Explore row. A newly lifted act must be judged by the load brake.
- Agent a753e885240c8b970 (red tests) finished; its commit 5631e949a2 is the original of 86015e5a45. No agents, no servers, mail watcher off.

## Next steps
- step:typed-override-lifts-hard-limits on his yes: a builder, then a fresh reviewer (it changes a guard's verdict), then the "second draft PR"; triage merges it. No other route around the refusal.
- step:grants-list-rulings-dec21 the owner's list: "21 used-up one-time grants not yet walked with me." (12:06 CST Dec 24). #5916 cut eleven under "Drop dead words". Still to do: walk the used-up one-time grants with the owner that remain, and bring the rest to the owner: the two in P5, and the count of at least 28 still cited, which he was told.
- "I want consultant rulings shown apart from my own rulings in backlog checks." (12:06 CST Dec 24): docs/decisions/session-tiers.md line 14 says a consultant ruling is marked as the consultant's, so backlog checks can tell them apart. Whether a check does it is unknown.
- Records clean-up PR, not started: `main-branch-protection.md` line 83 and standing-merge-grant.md lines 19-20 still name the retired batch runner. Same PR, from triage's mail 2354f8b97259: auto-mode-owner-acts.md lines 89 and 106 stale, 99 and 101 unbacked; claims-carry-backing.md line 141 and docs/plans/merge-queue-trial-day.md line 35 unbacked. Line 106 is wrong in part: close_replaced runs at --ready. The rest are unchecked.
- fb-1206-1 standing: the goal above. Feedback items fb-1206-3, fb-1206-4, fb-1206-5 and fb-1206-7 point at their homes in the feedback log.

## Files and commands
- hooks/guard.py (never_lifted), hooks/guard_core.py, hooks/override.py, hooks/guard_paths.py, hooks/call_judge.py, docs/decisions/owner-override.md, docs/decisions/agent-model-cap.md, .claude/CLAUDE.md.
- Run the suites with CLAUDE_CODE_REMOTE* and CLAUDE_CODE_SESSION_ID unset, such as `env GUARD_FAMILY=override python3 hooks/test_guard.py`.
- `grants-and-fences.md`, his grant list and Dec 21 rulings log, on his Mac under /Users/shivinate/Library/Application Support/Claude-Three/side-session-notes/local_43479ee7-20c1-4ae2-a909-f7fd123778e8; not readable from the cloud.
- ~/.claude/handoffs/cd856ec1-fb46-599f-918b-ea14a1a41b7e.inbox.md (feedback log).
- `~/.claude/bin/mail read`; `~/.claude/bin/mail wait --max-seconds 7000`.
