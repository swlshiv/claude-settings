# A lane messages its agents by the name given at spawn, never by a bare id

Kind: process
Home: hooks/guard_merge.py

## The ruling

Rule `sendmessage-session-id` (the rule that judges a SendMessage's `to`) denies a built-in `SendMessage` whose `to` is the bare agent id of a spawn that had a name. The reason tells the sender to use the name given at spawn. A spawn with no name is not refused. Layer: the port of the messaging lane's build, from the orchestrator's brief, 2026-12-17 03:02 CST.

## The mistake

- 2026-11-08 08:12 CST. The lane `notes-fix-page` sent three overlap lists to the wrong agents. It addressed each agent by its bare agent id. An id is an opaque string, so the mix-up looked like a normal send.
- The harm: a list reached an agent that was not meant to build it. Work was repeated or lost. The lane learned of it only from the replies.

## What is built

The send half, under rule `sendmessage-session-id` (the rule that judges a SendMessage's `to`). Decision `sendmessage-session-id-refused` holds the `session_` half of that rule. `agent_send_hit` in `hooks/guard_merge.py` is called from `judge` in `hooks/guard.py`, after the `session_` test.

- Judged only in a session that proves it is a lane. Its own newest get_session record tags `cs-build:lane` with the claude-settings repo tag (`_own_record_is_lane`). A call with an `agent_id` passes, so an agent's own send is never judged.
- Judged only when a built-in `SendMessage`'s `to` is the bare agent id of a spawn in the lane's transcript, after one trailing ` [ref]` is stripped.
  - Denied when that spawn had a non-blank `name`. The reason says to send to the name given at spawn. It names neither the agent id nor the name (rule `git-remedy-never-names-target`: a refusal's remedy never names its target).
  - Passed when that spawn had no name, or a name of spaces only. The `SendMessage` tool text prescribes the raw agent id for an agent with no name, so no name can reach it.
- Passed in every other case: a name, `main`, an id no spawn holds, a send from an agent, a session that is not a lane, and a transcript that cannot be read.
- The older of two spawns that took one name passes. The newer spawn holds the name, so the raw id is the only route to the older agent. A send to the newer id still denies.
- A spawn's id is the `toolUseResult.agentId` of its launch result. Its name is the `name` input of its Agent or Task call (`spawn_kinds`). `_scan_ready_records` in `hooks/guard_merge.py` and `_scan_audit` in `hooks/reread_check.py` also read `toolUseResult.agentId`. They answer other questions and keep no name, so `spawn_kinds` is a separate reader.

## What the deny costs

- A named spawn's launch result says `Use SendMessage with to: '<id>'`. A lane that sends the raw id is denied once, then retries by name: one retry.
- Volume: see Cost.

## What is dropped, and why

- Denying an Agent or Task spawn that has no `name`. Not built. The PreToolUse payload may strip `name`, so the rule could refuse every lane spawn. The measure is missing (unmeasured). A guard that denies every spawn is spent the first day.
- A rule for `mail send`. Not built. `mail send` takes session addresses, never an agent id, so no agent rule applies there.
- A spawn made by the Workflow tool. It is no Agent or Task call in the transcript, so a send to it is never judged.

## Cost

- Per call: no process, no network, no file written. A built-in `SendMessage` with a non-empty `to` reads the session transcript for the lane check, and again for the spawns when that check passes. A session with no cloud session id reads nothing, because the lane check fails first.
- Scan result: 0 bare-id sends to a still-named spawn in the 1,693 local main-session transcripts that hold a `SendMessage`. Those transcripts hold 43,800 `SendMessage` calls and 55 spawns that still hold a name. Lane sessions are a subset of them, so the count in local lane sessions is also 0.
- Unmeasured for cloud lanes whose transcripts are not local. The lane proof reads the session's own id from the environment, and local transcripts do not hold it. Of 124 local transcripts with the lane tag and a send, none proves a lane.
- Reviewer's count, not reproduced: 0 raw-id sends to a current name holder, against 61 sends by name.
- Method: a read-only scan, not kept in the repo. It calls the guard's `spawn_kinds`, `_own_record_is_lane` and `_AGENT_REF`.

## Limits

- A send to an id the transcript does not hold passes. The guard cannot tell a typo from an agent started by another session.
- Whether a bare-id send reaches the agent is unmeasured. The refusal rests on the incident above, not on a measured non-delivery.

## Tests

Protected by the `sendmessage-session-id` cases in `tests/guard/s15866-sendmessage-session-id.py`, in the section for bare agent ids (family `sendmessage-session-id` in `hooks/test_guard.py`).
