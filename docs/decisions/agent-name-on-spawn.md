# A lane messages its agents by the name given at spawn, never by a bare id

Kind: process
Home: hooks/guard_merge.py

## The mistake

- 2026-11-08 08:12 CST. The lane `notes-fix-page` sent three overlap lists to the wrong agents. It addressed each agent by its bare agent id. An id is an opaque string, so a mix-up reads as a normal send.
- The harm: a list reached an agent that was not meant to build it, so work was repeated or lost, and the lane learned of it only from the replies.

## What is built

The send half, under the existing rule `sendmessage-session-id` (no second rule; decision `sendmessage-session-id-refused` holds the `session_` half). `agent_send_hit` in `hooks/guard_merge.py`, called from `judge` in `hooks/guard.py` next to the `session_` test.

- Judged only in a session proved a lane: its own newest get_session record tags `cs-build:lane` with the claude-settings repo tag (`_own_record_is_lane`). A call with an `agent_id` passes, so an agent's own send is never judged.
- A built-in `SendMessage` whose `to` is the bare agentId of a spawn in the lane's transcript, one trailing ` [ref]` stripped:
  - deny when that spawn had a non-blank `name`. The reason says to send to the name given at spawn. It never carries the agent id or the name (rule `git-remedy-never-names-target`).
  - pass when that spawn had no name, or a name of spaces only. The `SendMessage` tool text prescribes the raw agent id for an agent with no name, so no name can address it and an ask was a false alarm.
- Passes: a name, `main`, a spawn with no name or a blank one, an id no spawn holds, the older of two spawns that took one name (the newer spawn holds the name, so the raw id is the only route to the older; a send to the newer id still denies), a send from an agent, a transcript that cannot be read, and a session that is not a lane.
- The spawn's id is the launch result's `toolUseResult.agentId`; its name is the Agent or Task call's input `name`. `spawn_kinds` reads both. The other readers of `toolUseResult.agentId` (`_scan_ready_records` in `hooks/guard_merge.py`, `_scan_audit` in `hooks/reread_check.py`) answer other questions and keep no name, so this is a separate reader on purpose.

## What the deny costs

- A named spawn's launch result says "Use SendMessage with to: '<id>'", so a lane that reads it sends the raw id once, is denied, and retries by name: one retry.
- Measured volume is low: in local transcripts, 0 raw-id sends to a current name holder against 61 sends by name (reviewer's count).

## What is dropped, and why

- Denying an Agent or Task spawn that has no `name`. Not built. The PreToolUse payload may strip `name`, so the rule could refuse every lane spawn, and the measure is missing (unmeasured). A guard that denies every spawn is spent the first day.
- A rule for `mail send`. Not built. `mail send` takes session addresses, never an agent id, so no agent rule applies there.
- A spawn made by the Workflow tool is no Agent or Task call in the transcript, so a send to it is never judged.

## Cost

- No process, no network, no file written. A transcript read, only for a built-in `SendMessage` from a session whose own record proves a lane (one more read for the spawns).

## Limits

- A send to an id the transcript does not hold passes. The guard cannot tell a typo from an agent started by another session.
- Whether a bare-id send reaches the agent is unmeasured. The refusal rests on the incident above, not on a measured non-delivery.

Protected by the `sendmessage-session-id` cases in `tests/guard/s15866-sendmessage-session-id.py` (family `sendmessage-session-id` in `hooks/test_guard.py`).
