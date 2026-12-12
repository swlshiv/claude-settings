# Plan: lane-message scope check (step `route-reads-lane-scopes`)

Step: route-reads-lane-scopes. Owner ruling `own-1158-a-plan-refute-then-act` (20:47 CST Dec 11): a design between option a and option b, plan, refute, then the owner's go. Nothing is built from this plan before that go.

The point: a check built only on tags would not have stopped the incident. The guard checks only the cloud send tool, and Desktop sessions carry no tags. The plan below takes each lane's step and topic from its start brief as well as from its tags. It checks only messages that carry a step or topic line or a Grant line.

## Premises
- P1. Each lane carries `cs-topic` and `cs-step` tags (source: brief; code). Holds for cloud lanes only. On Desktop it fails: debt `session-tags-not-readable` measured no tags and no tag tool.
- P2. `topic_hit` refuses a lane brief sent to a lane with other tags (source: brief; code). Holds, `hooks/guard_merge.py` `topic_hit` (~3855). Reached only through `BRIEF_TOOL`, the cloud send tool alone (`brief_hit`, ~3892).
- P3. `target_roster_hit` checks only that the target id is known (source: brief; code). Holds (~4406). Also cloud only.
- P4. Messages that are not briefs get no scope check (source: brief). Holds: `brief_hit` returns None when the marker is missing.
- P5. Ruling `own-1158-a-plan-refute-then-act` asks for a design between option a and option b, then the owner's go. Holds.
- P6. The incident was a relayed-grant message routed to two guessed sessions; the right lane was "Even mechanization" (source: step `route-reads-lane-scopes`, field "why"). Holds. Whether the sender was cloud or Desktop is unknown.
- P7. A check that reads tags would have fired in the incident. Fails or unknown: `settings.json` sends the Desktop tool `mcp__ccd_session_mgmt__send_message` to the guard, but no scope rule reads it.
- P8. Messages open with `Step:` or `Topic:` today (source: option a). Unknown. The only fixed form is the brief line (`skills/project-ops/templates/brief.md`). No relay or handoff form exists.

Simpler route: use the lane's start brief line (`Lane brief: <step>. Topic: <topic>.`) as its scope record (the Coordinator's own fix idea in the step note). A Desktop transcript holds the `start_session` prompt with that line. Whether the started id is in that transcript's result is unknown; `start_session_audit.py` reads the id from `tool_response`.

## The rule
Between option a (check any message that names a step or topic) and option b (require that line on every message). The guard reads only the first non-blank line after an optional `Grant:` line, on both send tools.

| Case | Verdict |
|---|---|
| No marker, or the parent alias, or plain chat | allow, no transcript read |
| A marker, but the target's step and topic are unknown (no record, stale record, read error) | allow, one stderr line (fail open) |
| The target is not a lane | allow |
| `Topic: t`, and the target holds t | allow |
| `Topic: t`, and the target holds another topic | refuse |
| `Step: s`, and the target carries s | allow |
| `Step: s`, the target does not carry s, and no seen lane does | allow (a new step) |
| `Step: s`, and another seen live lane carries s | refuse |
| `Grant:` line, no `Step:` or `Topic:` line after it, and the target lane's step and topic are known | refuse; the remedy is to add that line |
| `Lane brief:` on the cloud tool | `brief_hit` unchanged (it fails closed) |

- Ask: none. An ask hands the routing back to the owner, which is the harm in the incident.
- Override lifts every refusal.
- The reason names the lane ids whose tags or start brief, seen in the sender's own transcript, hold s or t. If none does, it says to start a new lane. It never names an id the sender has not seen.
- Why fail open: rule `verification-cry-wolf-guard-is-spent` and decision `guard-guards-mistakes-only`. Without it every Desktop send would be refused.
- False alarms on ordinary chat: a question, acknowledgement or status message has none of these markers, so it passes with no read. Only the Grant-line requirement moves toward option b, because messages that carry the owner's grant are the incident's class.

## Acts, in order
1. Measure whether a local transcript holds the started session id for a `start_session` call. If not, the start-brief source covers cloud starts only; record that in the decision.
2. `hooks/shared_names.py`: add one tuple of the send tools after one search (`answered_claims.py` and `guard_search_claim.py` each list the three senders). Move the brief line pattern `_BRIEF_LINE` (`hooks/guard_merge.py`) next to `LANE_BRIEF_MARKER`.
3. `hooks/own_session.py`, one home for lane scope: `lane_scope(transcript, sid)` returns (topics, steps), the newest of the tag record and the sender's own start prompt of that session. `lanes_holding(transcript, step=None, topic=None, repos=None)` lists the live seen lanes that hold a step or topic, remolded from `step_dup_hit`'s live scan.
4. `hooks/guard_merge.py`: add `scope_hit` beside `brief_hit`. Make `topic_hit` read tags through `_tag_values` (fixes a case bug: a step in the brief is compared against casefolded tags). Point `step_dup_hit` at `lanes_holding`. Do not touch `target_roster_hit`: open PR 4643 edits it.
5. `hooks/guard.py`: call `scope_hit` in the send block after `brief_hit`, under rule `lane-one-topic`. Extend its index line.
6. `docs/decisions/session-tiers.md`, entry "Lane one topic": add the table, the Grant-line requirement, the scope sources, the cost and the fail-open case. The relay form is set here: `Grant:` followed by a `Step:` or `Topic:` line.

## Cost
A message with no marker: no read. A marked message: one transcript read. A refusal: one more read to name the right lane. No new file, process, log or timer.

## Failure classes
- A false refusal on chat. Checked by the plain-chat row.
- A Desktop send that slips past the check. Checked by the Desktop row.
- A guessed id in the reason. The reason uses only seen ids.
- An unreadable record that refuses. It must fail open.
- `step_dup_hit` behaviour drifting after the shared scan is moved out. Its existing cases stay green.

## Red test
Remold family `lane-one-topic` in `hooks/test_guard.py` (decision `test-practices` P12, remold before add). `hooks/test_sendmessage_state.py` has no topic cases. New rows:
- (a) Cloud tool, `Step: x` sent to a lane carrying y while a seen lane carries x: refused, and the reason names that lane's id.
- (b) The same on the Desktop tool, with the lane's step taken from its start prompt.
- (c) A Grant-led relay with no step or topic line: refused.
- (d) Plain chat: allowed, transcript read count pinned at 0.
- (e) No record: allowed, one stderr line.
- (f) A matching step: allowed.

## Mistake the guard stops
A session sends a relay, handoff or grant to a lane whose step or topic differs, and the owner has to fix the routing himself.

## Risks
- Act 3 edits `hooks/own_session.py`, which open PR 4643 (roster from leases) also edits. Merge main before review.
- Relays may not open with `Grant:` today (P8). If so, the Grant-line row catches nothing until senders adopt the form act 6 sets.

Refuter: opus, verdict revise (20:58 CST Dec 11). Findings the owner's go must settle:
1. The row "`Step: s`, target lacks s, no seen lane has s: allow" passes the incident itself (the sender had not seen the right lane). Act 1 (is the sender Desktop or cloud) must run first and gate the design.
2. The Grant-line row catches nothing today (P8), and "add that line" invites copying the target's step. The reason should ask for the step the grant is for.
3. Simpler route: `step_dup_hit` and `topic_hit` already do the step and topic rows and miss only the Desktop send tool (`BRIEF_TOOL`, `_step_call`). Widen those two readers to both tools, add the start-prompt scope source, fail open on Desktop only; the relay form is `Grant:` plus the existing `Lane brief: <step>. Topic: <topic>.` line. That drops `scope_hit`, the new `Step:`/`Topic:` grammar and the `lanes_holding` move.
4. P1 holds on origin/main; Desktop `start_session` sets no tags, so the start prompt is the only Desktop source, and covers only lanes the sender started.
5. The act 4 case-bug claim is misworded: neither side of the compare in `topic_hit` is casefolded; the fix lowers the brief's step too.
6. Act 3's `step_dup_hit` move and the shared send-tool tuple are not needed. Desktop session titles may carry scope; unknown.
Lane lean: take the refuter's simpler route (finding 3) after act 1.
