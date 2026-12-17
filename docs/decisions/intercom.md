# Intercom: one typed message reaches every live local session

## The ask

Owner's ask, verbatim (the brief does not record its time):

> just like how we made /brake btw are you able to spawn a session that could essentially be /intercom where if i did that and said at 7am let all know wifi will be cutting off in 30 run a wind down etc it then messages every session in my sidebar (like how brake messages all sessions that are running once the brake hits same concept? it doesn't need to nest under u that new session but just guide it from what u already learned so it can sahrhe as much savings a s itcan

## The ruling

owner, 2026-12-17 08:33 CST: Build route A for this ask. Route A is the store route: a typed `/intercom` writes to the session-board store, and each local session reads it on its own beat. Route B, the git mailbox, comes later. Route A reaches local sessions only.

His words, typed in lane `intercom`'s chat (the grant for route A):

> "It's A for now but we will eventually shift to B so do A for the purposes of the ask here"

Departs from: decision `session-messages`, section "One route", for `/intercom` only. The mailbox stays the route for every other message.

## The rule

Only the person's typed command can draft, confirm or cancel. The origin check is `isUserOrigin`, the same one `/brake` uses. Confirm also needs an attended session (`CLAUDE_CODE_SESSION_ATTENDED` is "1"). Any other origin writes nothing. No peer, plugin, schedule, continuation or coordinator can trigger a send.

- Draft: `/intercom [at <time>] [wind down] <text>` writes the person's draft, the key `intercom-draft:<senderId>`. It sends nothing. The preview lists the recipients, the exact text with the sender line, the due time, and the line `/intercom confirm`.
- Time forms: `at 7am`, `at 7:30pm` or `at 19:30` is the next such time on the computer's clock. `in 30m` or `in 2h` is that long from now. With no time, the message is due now. Only the leading words are read. A time word in the middle of the text is text.
- Action word: `wind down` straight after the time sets the wind-down action. The recipient then gets one prompt that holds the message and the safe-stop text, the same text `/safe-stop` sends (decision `safe-stop-queues-one-prompt`). Any other text is a plain message.
- Confirm: `/intercom confirm` turns the draft into one message, the key `intercom:<msgId>`. It holds the sender, the text, the due time, the action and the recipients. The recipients are the live sessions at confirm, minus the sender. A session started after confirm gets nothing.
- Cancel: `/intercom cancel` deletes the draft. Nothing is sent.
- Delivery: each session checks on its own beat. The beat runs every 30 s (`HEARTBEAT_MS`). For each message that is due, that lists the session, and that has no final ack yet, the session writes its ack `sending` (the key `ack:<msgId>:<id>`), submits one prompt to itself, then writes `queued` if the host took the prompt or `refused` if the host dropped it. A failed ack write does not cause a second prompt on later beats.
- The prompt reads "Message from <sender> sent <time>: <text>". A message sent more than one beat past its due time reads "sent late, was due <time>" instead. No message is dropped for lateness.
- Waiting: a session at or over the wind-down line (88%, decision `usage-brake`) waits. A session with a stop mark (`stopped:<id>`) also waits. Each gets its message once its usage drops or its mark clears.
- `/clear`: a listed session that does `/clear` gets its message under its new id.
- Ended sessions: a listed session that has ended gets nothing.
- Sweep: at session start and at each board read, a message whose sent time is a day past (`GC_MS`) and its ack keys are deleted. This is the same one-day sweep the mod uses for its other records.

## States

`/intercom` with no words lists each message and each session's state:

- `queued`: the host took the prompt. It waits for the session's next turn. A queued prompt may never start a turn (debt `sb-command-turn-unknown`).
- `refused`: the host dropped the prompt.
- `waiting`: the due time has not come.
- `not reached`: the due time came and the session wrote no final ack. Usual causes: the app is closed, the computer sleeps, or the session's mod did not beat. A cloud session or a session on another machine is never reached.

"Delivered" is never shown. The mod cannot read whether the session acted on the prompt. "Sent to all" is never shown. Each state is per session.

## What it cannot promise

- A closed app, a sleeping computer or a session without the mod gets nothing until it runs its beat again.
- A cloud session or a session on another machine is not reached.
- A queued prompt may never start a turn (debt `sb-command-turn-unknown`, untested in the app).
- It cannot read whether a session acted on the message.
- A session loaded another way may use another store file, so it is not reached (`mods/session-board/README.md`, Limits; unmeasured).
- The origin check does not prove a person typed the command. `/brake` has the same limit.

## Why

- Route A adds no process and no timer. The due time is a value in the store. The session's own 30 s beat checks it, inside a process already running (rule `outcomes-mechanize-rules`).
- Route B, the mailbox, reaches cloud sessions and other machines. An idle session wakes for it only through `mail wait`, a background process (decision `session-messages`, section "The doorbell: mail wait"). Route A needs no such process.
- The usage brake already prompts each session from its own beat (decision `usage-brake`, "The mod sends no message to another session"). Route A uses the same shape.

The cost is in decision `session-board-mod-limits`, section "The intercom command".

## Open points

- Recipients at confirm or at due time. The plan's revision said to match live sessions at the due time. The test contract (commit a5eeaef17e, 2026-12-17 08:56 CST) fixes the list at confirm. Built as the test says. The owner has not ruled on it.
- The SendMessage guard hooks (`agent-model-cap`, `hooks/sendmessage_state.py`). The brief asks that the design pass them. Route A calls no `SendMessage`, so those hooks do not read it. Whether that counts as routing around them is open.
- Route B, the mailbox, is the later pick. Nothing is set for it.
- Debt `sb-command-turn-unknown` has no debt file yet. Its only entry is in the old notes file, which takes deletes only.

## Build (picks, not ruled)

These picks stand with the ruling. The owner did not word them:

- Time forms `at <time>` and `in <length>`, as above.
- Confirm is the typed line `/intercom confirm`.
- A past-due message is sent at the next beat, marked "sent late". No drop time is set (decision `outsider-fixed-numbers`).
- A session at or over the wind-down line, or with a stop mark, waits.
- The wind-down action sends one prompt: the message and the safe-stop text.
- Output rows are 60 characters or fewer, one fact per row, in blank-line groups. Each command stands alone on its line.

## Unmeasured

- The count of store reads and writes per beat. The cost line in `session-board-mod-limits` gives the pinned part.
- Whether a queued prompt starts a turn in the app.
- How often a session with the mod runs its beat.

## When this record changes

This record changes when the owner rules on an open point or a pick. It also changes when route B is built.

Kind: build
Plan: docs/decisions/intercom.md#the-ruling (all)
Home: mods/session-board
