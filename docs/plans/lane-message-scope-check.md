# Plan: lane-message scope check (step `route-reads-lane-scopes`)

Step: route-reads-lane-scopes. Owner ruling `own-1158-a-plan-refute-then-act`: a design between option a (check a message that names a step or topic) and option b (also require that line on every message), plan, refute, then build only on the owner's permission.

The point: a lane's scope is its title, `Lane <slug>: <topic>`. The guard already compares a lane brief with that title. It misses the Desktop send tool, and a relay of the owner's words that carries no brief line.

## Premises
- P1. Session tags are retired (ruling `own-tags-retired-leases-only`). Nothing here reads a tag.
- P2. Open PR 4768 moves the brief check to lane titles (`title_topic_hit`, `lane_title_parts`). Not on main. This plan builds on it and waits for it.
- P3. The brief check reads one tool, `mcp__claude-code-remote__send_message` (`BRIEF_TOOL`). A Desktop send (`mcp__ccd_session_mgmt__send_message`) gets no scope check.
- P4. A `Grant:` line with no `Lane brief:` line passes `brief_hit` unread.
- P5. The incident: a relayed-grant message went to two sessions whose names a peer guessed (step `route-reads-lane-scopes`, field "why"). The sender's platform is unknown.

## The rule
No new marker. The one scope line stays `Lane brief: <step>. Topic: <topic>.`, first or right after the `Grant:` line.

| Message | Verdict |
|---|---|
| Plain chat, question, status, parent alias | allow, no transcript read |
| Lane brief, cloud tool | as PR 4768 judges it |
| Lane brief, Desktop tool, target's title known | same judge: another topic is refused |
| Lane brief, Desktop tool, no record of the target | allow |
| `Grant:` line with no brief line, target a known lane, either tool | refuse: add the brief line for the step the owner's words are about |
| `Grant:` line, target unknown or no lane | allow |

- Between a and b: option a's set is the lane brief. The only message that must carry the line is one that carries the owner's grant, the incident's class.
- The refusal names the target's title. It names no other session's id.
- Override lifts it. No ask.
- Limit: a message with neither line is unchecked. A sender who copies the target's topic into the line passes.

## Acts, in order
1. Wait for PR 4768 to merge.
2. Read what a Desktop transcript records of a target's title. If it records none, the Desktop rows allow and the plan's value is the Grant row alone: say so to the owner before the build.
3. Red test: extend `tests/guard/s15173-lane-one-topic.py`: Desktop brief to another topic refused; Desktop brief with no record allowed; Grant relay to a lane with no brief line refused; plain chat allowed with no read.
4. `hooks/guard_merge.py` `brief_hit`: read both send tools from one tuple, fail open on the Desktop tool only, add the Grant row. `_step_call` stays cloud only.
5. `docs/decisions/session-tiers.md`, entry "Lane one topic": the two new rows and the limit.

## Cost
A message with neither line: no read. Otherwise one transcript read, as today. No new file, process, log or timer.

## Mistake the guard stops
A session sends a lane brief or the owner's grant to a lane on another topic, and the owner has to fix the routing.

Refuter: refuter opus, 2026-12-13, revise (run a0e0f13d32b29064e)

Open until settled:
1. The incident message may not have carried a `Grant:` line (unknown), so the Grant row may not stop it.
2. Settled in act 4: `_step_call` stays cloud only, or a Desktop brief is refused for having no target record.
3. No Desktop read of a target's title is known, so the Desktop rows may never fire, and local work is Desktop only.
4. Unsaid: whether the Grant row reads only the first line. Any line could refuse role briefs that carry `Grant:`.
5. The refusal could name the lane whose title holds the topic. Act 5 must also edit the `lane-one-topic` entry in `hooks/guard.py`.
Lane lean: do act 2 first. It needs no other PR. If no title is recorded, drop the Desktop rows and tell the owner the check covers cloud sends only.

## Check result (act 2), 2026-12-13 18:5x CST: do not build as written
Owner picked "check first, build only if it can work" (18:53 CST Dec 13). Read from this repo's session transcripts on this Mac, last 3 days.
- A desktop title can be read: `list_sessions` and `get_session` results hold it.
- The check would not fire. Of 11,460 sends (`SendMessage` and `send_message`, agent sends included), none has a `Grant:` line and 30 mention `Lane brief:` anywhere; no send to a lane carries it in its first three lines.
- Most sends to a `local_` id use `SendMessage` (6,912, against 1,034 `send_message`), which this plan does not read.

