# Intercom: one typed message reaches every local session

## The ask

Owner's ask, verbatim (the brief does not record its time):

> just like how we made /brake btw are you able to spawn a session that could essentially be /intercom where if i did that and said at 7am let all know wifi will be cutting off in 30 run a wind down etc it then messages every session in my sidebar (like how brake messages all sessions that are running once the brake hits same concept? it doesn't need to nest under u that new session but just guide it from what u already learned so it can sahrhe as much savings a s itcan

## The ruling

owner, 2026-12-17 08:33 CST: Build route A for this ask. Route A is the store route: a typed `/intercom` writes to the session-board store, and each local session reads it on its own beat. Route B, the git mailbox, comes later. Route A reaches local sessions only.

His words, typed in lane `intercom`'s chat (the grant for route A):

> "It's A for now but we will eventually shift to B so do A for the purposes of the ask here"

owner, 2026-12-17 09:19 CST: The message text is free. The person may send any words. `wind down` is only a leading shortcut. It adds the `/safe-stop` text to the same prompt.

His words, typed in lane `intercom`'s chat (the grant for free text):

> "i was saying the wind down message as an example,. the intercom cna do whatever i want it to do"

Departs from: decision `session-messages`, section "One route", for `/intercom` only. The mailbox stays the route for every other message.

## The rule

Only the person's typed command can draft, confirm or cancel. The origin check is `isUserOrigin`, the same one `/brake` uses. Confirm also needs an attended session (`CLAUDE_CODE_SESSION_ATTENDED` is "1") and is refused in a cloud session. Any other origin writes nothing. No peer, plugin, schedule, continuation or coordinator can trigger a send.

- Draft: `/intercom [at <time>] [wind down] <text>` writes the person's draft, the key `intercom-draft:<senderId>`. It sends nothing. The preview lists the sessions open now, the exact text with the sender line, the due time, and the line `/intercom confirm`.
- Time forms: `at 7am`, `at 7:30pm` or `at 19:30` is the next such time on the computer's clock. `in 30m` or `in 2h` is that long from now. With no time, the message is due now. Only the leading words are read. A time word in the middle of the text is text.
- Text: any words. The text is written into the prompt whole. A leading `wind down` (after the time, if there is one) sets the wind-down action. The prompt then also holds the `/safe-stop` text (decision `safe-stop-queues-one-prompt`). A `wind down` later in the text is text.
- Confirm: `/intercom confirm` deletes the draft first, then writes the message, the key `intercom:<msgId>`. The message holds the sender, the text, the due time, the action and the list of recipients. The reply says "saved", not "queued". If the write throws and the read-back also throws, the reply reads "Could not tell if it was saved." If the write throws and the read-back finds the message, the reply adds "The write reported an error, but the message was saved." If no other session is open now, the reply says so. With a due time ahead, it adds "Sessions open at the due time also get it." The sample replies are in "Commands and output".
- Who gets it: a session gets the message if either of these holds. Its id is on the list frozen at confirm. Or its mod loaded at or before the due time, and no ack for the message exists under an id this process left behind. A session that started after the due time gets nothing. A session loaded before the due time but not on the list gets the message once. The sender gets none of its own message, before or after a `/clear` or a resume. A listed session that has ended gets nothing.
- `/clear` and resume: a session that does `/clear` keeps its message, and the message reaches it under its new id. A session that already took the message under the old id does not take it again under the new id.
- Cancel: `/intercom cancel` deletes the draft. Nothing is sent.
- Delivery: each session checks on its own beat. The beat runs every 30 s (`HEARTBEAT_MS`). For each due message that reaches this session with no final ack yet, the session writes its ack `sending` (the key `ack:<msgId>:<id>`), submits one prompt to itself, then writes `queued` if the host took the prompt or `refused` if the host dropped it. A failed ack write does not cause a second prompt on later beats.
- The prompt reads "Message from <sender> sent <HH:MM>: <text>". A message sent more than one beat past its due time reads "Message from <sender> sent late, was due <HH:MM>: <text>" instead. When the due time is not on the day of the send, the line names the day: "yesterday" for one day before, or "<n> days ago". Lateness drops no message. The late message sends at the next beat.
- Waiting: a session at or over the wind-down line (88%, decision `usage-brake`) waits. A session with a stop mark (`stopped:<id>`) also waits. Each gets its message once its usage drops or its mark clears. After a wind-down message, the session's other due messages wait for a later beat.
- Sweep: at session start and at each board read, the mod deletes a message only when two things hold. First, it is a day past the later of its sent and due time (`GC_MS`, the mod's one-day limit for its records). Second, every listed recipient has an ack for it, or has no live session entry left. A day alone drops nothing. Its ack keys go with it. The second test reads the confirm-time list only, so a session loaded by the due time and not on the list does not hold a message back.

## Commands and output

The commands, one per line:

- `/intercom <text>`: writes a draft and shows the preview. It sends nothing.
- `/intercom at 7am <text>`: the same, due at the next 7am. `at 7:30pm` and `at 19:30` also read. `at 7` alone is refused.
- `/intercom in 30m <text>`: due 30 minutes from now. `in 2h` also reads, and so do `in 30 minutes` and `in 2 hours`.
- `/intercom wind down <text>` and `/intercom at 7am wind down <text>`: the same, and the prompt also holds the safe-stop text.
- `/intercom confirm`: saves the draft as the message.
- `/intercom cancel`: drops the draft.
- `/intercom`: lists each message and each recipient's state.

The preview, with no time, one session open:

```
Intercom draft. Nothing goes out until you confirm.
It reaches local sessions only.

To 1 session open now:
  repo-b

Due now.

Message from repo-a, sent at the due time:
  Stand up

To send it, type:
/intercom confirm

To drop it, type:
/intercom cancel
```

The preview, with a wind-down time, two sessions open:

```
Intercom draft. Nothing goes out until you confirm.
It reaches local sessions only.

To 2 sessions open now:
  repo-b
  repo-c

Sessions open at the due time will get it too.

Due 07:00 tomorrow.
Each session then runs a safe stop.

Message from repo-a, sent at the due time:
  Wifi cuts off at 7:30. Save your work.

To send it, type:
/intercom confirm

To drop it, type:
/intercom cancel
```

The confirm reply, two sessions open:

```
Intercom saved.
2 sessions are open now.
Sessions open at the due time also get it.
Due 07:00 tomorrow.
Each open session checks every 30 s.
It reaches local sessions only.

To see each session, type:
/intercom
```

The confirm reply, one session open, due now:

```
Intercom saved.
1 session is open now.
Due now.
Each open session checks every 30 s.
It reaches local sessions only.

To see each session, type:
/intercom
```

The confirm reply, nobody open, due ahead:

```
Intercom saved.
No other session is open now.
Sessions open at the due time also get it.
Due 09:42 today.
Each open session checks every 30 s.
It reaches local sessions only.

To see each session, type:
/intercom
```

The list: four header rows, then one block per message. Each block has a "Due" row, which reads "late" when one ack landed more than one beat past the due time. The label "Says:" shows the text, cut at 52 characters with an ellipsis, and the characters `<`, `>`, `&`, `"` and a backtick show as underscores. The label "Sessions:" lists each recipient's state. A wind-down message has a "Wind down." row. A block with no recipient reads "No session was listed.". Two samples, both real:

```
Intercom reaches local sessions only.
Each open session checks every 30 s.
Queued means the session took the prompt.
A closed or sleeping session is checked again when it wakes.

From repo-a
  Wind down.
  Due 07:00.
  Says: Wifi cuts off at 7:30. Save your work.
  Sessions:
    repo-b: queued
    repo-c: may be queued
```

```
Intercom reaches local sessions only.
Each open session checks every 30 s.
Queued means the session took the prompt.
A closed or sleeping session is checked again when it wakes.

From repo-a
  Due 07:00 yesterday, late.
  Says: Standup moved to 10
  Sessions:
    repo-b: refused
    repo-c: queued
    repo-d: not reached
```

The day word in a "Due" row is "yesterday", "tomorrow", "in <n> days" or "<n> days ago". A due time on today's date has no day word. With no message yet, the list shows the four header rows and "No messages yet. To write one, type:" and "/intercom <text>".

The refusals. Most start with "Nothing was saved." A message from anyone but the person starts with "Ignored.":

```
Nothing was saved.
Time not understood.

Use one of:
/intercom at 7am <text>
/intercom at 19:30 <text>
/intercom in 30m <text>
```

```
Nothing was saved.
Add the words to send.
```

```
Nothing was saved.
Nobody is at this session.
The draft stays.
```

```
Ignored. Only a person typing it can write a message.
Nothing was saved.
```

```
Nothing was saved.
There is no draft to confirm.

To write one, type:
/intercom <text>
```

The sent prompt, on time, and late from the day before:

```
Message from repo-a sent 07:00: Wifi cuts off at 7:30. Save your work.
Message from repo-a sent late, was due yesterday 07:00: Standup moved to 10
```

## States

`/intercom` with no words lists each message and each recipient's state:

- `queued`: the host took the prompt. It waits for the session's next turn. A queued prompt may never start a turn (debt `sb-command-turn-unknown`).
- `refused`: the host dropped the prompt.
- `may be queued`: the ack still reads `sending`. The prompt may have been submitted, but its result was not saved.
- `waiting`: the due time has not come.
- `not reached`: the due time came and the session wrote no final ack. Usual causes: the app is closed, the computer sleeps, or the session's mod did not beat. The confirm refuses a cloud session. A session on another machine has no entry in this store.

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

- The SendMessage guard hooks (`agent-model-cap`, `hooks/sendmessage_state.py`). The brief asks that the design pass them. Route A calls no `SendMessage`, so those hooks do not read it. Whether that counts as routing around them is open.
- Route B, the mailbox, is the later pick. Nothing is set for it.

## Build (picks, not ruled)

These picks come from the coordinator's final design, built in commits dd8809a5d0 and 2a9478fd31 (round 3, code 601e8cc7c4). The owner did not word them:

- Eligibility: the list frozen at confirm, or a mod loaded by the due time, as in "The rule".
- Time forms `at <time>` and `in <length>`, as above.
- Confirm is the typed line `/intercom confirm`.
- A past-due message sends at the next beat, marked "sent late". No drop time is set (decision `outsider-fixed-numbers`).
- A session at or over the wind-down line, or with a stop mark, waits.
- Output rows are 60 characters or fewer, one fact per row, in blank-line groups. Each command stands alone on its line.

## Unmeasured

- The per-call cost of each store read and write. The cost line in `session-board-mod-limits` gives the pinned counts.
- Whether a queued prompt starts a turn in the app.
- How often a session with the mod runs its beat.

## When this record changes

This record changes when the owner rules on an open point or a pick. It also changes when route B is built.

Kind: build
Plan: docs/decisions/intercom.md#the-ruling (all)
Home: mods/session-board
