# Intercom: one typed message reaches every local session

## The question

How does one message that the person types reach every live local session on this computer?

## The ask

Owner's ask, verbatim (the brief does not record its time):

> just like how we made /brake btw are you able to spawn a session that could essentially be /intercom where if i did that and said at 7am let all know wifi will be cutting off in 30 run a wind down etc it then messages every session in my sidebar (like how brake messages all sessions that are running once the brake hits same concept? it doesn't need to nest under u that new session but just guide it from what u already learned so it can sahrhe as much savings a s itcan

## The ruling

owner, 2026-12-17 08:33 CST: Build route A for this ask. Route A is the store route: a typed `/intercom` writes to the session-board store, and each local session reads it on its own beat. Route B, the git mailbox, comes later. Route A reaches local sessions only.

His words, typed in lane `intercom`'s chat (the grant for route A):

> "It's A for now but we will eventually shift to B so do A for the purposes of the ask here"

owner, 2026-12-21 16:52 CST: A bare `/intercom` also opens a read-only pane in the Message first design (`docs/design/intercom-pane-notes.md`). His words: "message first is better tho".

owner, 2026-12-22 15:16 CST: The pane picks who gets the draft and sends it. Buttons choose repos, working or waiting, recent activity, and skip single sessions. A send takes two presses: Send, then "Yes, send to N". His word: "approved", on the option "pick and send in the pane", after he said the read-only pane was "just ... a preview pane". The option said a send then no longer needs his typed word. This replaces "no press writes" for the pane only. Plugins, peers and schedules still may not send. The host types (2.1.353) give a plugin no call that raises a press; only the test harness has one.

owner, 2026-12-21 16:53 CST: Each session reads the message as the owner's own typed words. No tag, sender line or time line is added. His words: "no dont do so it should read as me it is my typed words lol". He was told first that a session may then take the text as his approval, and that anything that can write the store can then speak as him. He accepted this. Again at 16:53 CST: "i want no tag / no wrapper it should entirely read as me since it is literally me". The host's transcript still names the plugin, which the mod cannot change (`PromptSubmitArgs.asUser` in the host types).

owner, 2026-12-17 09:19 CST: The message text is free. The person may send any words. `wind down` is only a leading shortcut. It adds the `/safe-stop` text to the same prompt.

His words, typed in lane `intercom`'s chat (the grant for free text):

> "i was saying the wind down message as an example,. the intercom cna do whatever i want it to do"

owner, 2026-12-30 16:52 CST, page card 1459, "No": change nothing. A resumed conversation still gets an unfiltered message through the load-time fallback.

owner, 2026-12-30 16:52 CST, page card 1460, "Yes, leave it outside": intercom stays outside the SendMessage guard hooks (`agent-model-cap`, `hooks/sendmessage_state.py`). Route A calls no `SendMessage`.

Departs from: decision `session-messages`, section "One route", for `/intercom` only. The mailbox stays the route for every other message.

## The rule

The person drafts with the typed command, confirms with the typed command or the pane's two presses, and cancels with the typed command or the pane's Drop draft. Plugins, peers, schedules, continuations and coordinators may not send. A typed write checks the origin with `isUserOrigin`, the same one `/brake` uses. A press carries no origin, so no origin check runs for it. A typed confirm and each write press need an attended session (`CLAUDE_CODE_SESSION_ATTENDED` is "1") and are refused in a cloud session. A pick, Send or Drop draft press writes nothing when the stored draft is no longer the one it was drawn with. A Yes press writes nothing once its confirm step has ended. Put it back writes nothing once its copy is restored or replaced.

- Draft: `/intercom [at <time>] [to <filter>] [wind down] <text>` writes the person's draft, the key `intercom-draft:<senderId>`. The time comes first, then the filter. It sends nothing. The preview lists the sessions open now, or the sessions a filter matches, then the exact text, the due time, and the line `/intercom confirm`.
- Time forms: `at 7am`, `at 7:30pm` or `at 19:30` is the next such time on the computer's clock. `in 30m` or `in 2h` is that long from now. With no time, the message is due now. Only the leading words are read. A time word in the middle of the text is text.
- Text: any words, written into the prompt whole. A leading `wind down` (after the time, if there is one) sets the wind-down action. The prompt then also holds the `/safe-stop` text (decision `safe-stop-queues-one-prompt`). A `wind down` later in the text is text. A message cannot start with `/`, after the time, the filter and `wind down`: the host rejects a prompt submitted with `asUser` that starts with `/`, so the draft is refused. A message already stored with `/` is submitted the same one way, and the host drops it.
- Confirm: `/intercom confirm` deletes the draft first, then writes the message, the key `intercom:<msgId>` (`intercomf:<msgId>` with a filter). The message holds the sender, the text, the due time, the action, the filter and the list of recipients. The reply says "Intercom saved.", not "queued". If the write throws and the read-back also throws, the reply reads "Could not tell if it was saved.", "The draft is gone." and "If it is not listed, write it again." If the write throws and the read-back finds the message, the reply adds "The write reported an error, but the message was saved." The reply also says how many sessions are open now, or how many a filter matches. With a due time ahead, an unfiltered message adds "Sessions open at the due time also get it." A filtered message adds "Sessions that open later do not get it." Sample replies are in `mods/session-board/README.md`.
- Who gets it: a session gets the message if either of these holds. Its id is on the list frozen at confirm. Or, for an unfiltered message, its mod loaded at or before the due time, and no ack for the message exists under an id this process left behind. A session that started after the due time gets nothing. A session loaded before the due time but not on the list gets an unfiltered message once. The sender gets none of its own message, before or after a `/clear` or a resume. A listed session that has ended gets nothing. A filtered message reaches only the sessions its filter matched at confirm (see "Filters and groups").
- `/clear` and resume: a session that does `/clear` keeps its message, and the message reaches it under its new id. A session that already took the message under the old id does not take it again under the new id.
- Cancel: `/intercom cancel` deletes the draft. Nothing is sent.
- Delivery: each session checks on its own beat. The beat runs every 30 s (`HEARTBEAT_MS`). For each due message that reaches this session with no final ack yet, the session writes its ack `sending` (the key `ack:<msgId>:<id>`, or `ackf:<msgId>:<id>` for a filtered message), submits one prompt to itself, then writes `queued` if the host took the prompt or `refused` if the host dropped it. A failed ack write does not cause a second prompt on later beats.
- The prompt is the message text alone, submitted with `asUser: true`, so the host adds no "sent a message" frame. A wind-down message adds the `/safe-stop` text. Lateness drops no message: a late one sends at the next beat.
- Waiting: a session at or over the wind-down line (88%, decision `usage-brake`) waits. A session with a stop mark (`stopped:<id>`) also waits. Each gets its message once its usage drops or its mark clears. After a wind-down message, the session's other due messages wait for a later beat.
- Sweep: at session start and at each board read, the mod deletes a message only when two things hold. First, it is a day past the later of its sent and due time (`GC_MS`, the mod's one-day limit for its records). Second, every listed recipient has an ack for it, or has no live session entry left. A day alone drops nothing. Its ack keys go with it. The second test reads the confirm-time list only, so a session loaded by the due time and not on the list does not hold a message back.

## Filters and groups

Owner's asks, typed in lane `intercom`'s chat. Asks, not rulings:

- owner, 2026-12-18 22:54 CST: asked for a more configurable session list.
- owner, 2026-12-18 22:55 CST: asked for the list grouped by repo or by recent activity.

The build for them (lane branch `intercom-groups`, mod 0.1.26):

- One `to` token sits after the time and before the text: `/intercom [at <time> | in <len>] to <filter> [wind down] <text>`. The filter is one word with no spaces.
- Filter words, joined by commas: `working`, `waiting`, `repo:<name>`, `active:<N>m` or `active:<N>h` (N above 0), `skip:<4 hex digits>`.
- Words of one kind join with OR (repo names, states, activity windows). Different kinds join with AND. Each skip drops its session.
- `active unknown` never matches an activity window. Such a session counts as having no activity time.
- A skip id that two open sessions share is refused. The refusal names both sessions and says to filter by repo.
- A typed filter that matches no session is refused. Nothing is stored. A pick that matches no session is stored, and Send is absent.
- A filter has no length limit.
- A message whose text starts with the word `to` is read as a filter. A message cannot start with the word `to`.
- A filtered message is stored under `intercomf:` as version 2, and its acks under `ackf:`. The mod before filters (0.1.25, on origin/main) scans only `intercom:` and `ack:`, so it neither reads nor deletes them. Unfiltered messages stay version 1 under `intercom:` and `ack:`.
- A session loaded after confirm gets nothing from a filtered message, even before its due time. Only the sessions the filter matched at confirm get it.
- The session entry holds `act`, its activity time. The tracker sets it at turn start, at turn end and at `/clear`, reading the clock at each. It adds no store call and no timer.
- The list groups sessions by repo: a header row per repo with its count, repos in name order, and the most recent activity first within a repo.
- Activity text: `active now`, `active <N>m ago`, `active <N>h ago`, `active <N>d ago`, or `active unknown`.
- A message not yet due shows `not due yet` in the list.

## States

`/intercom` with no words lists each message and each recipient's state:

- `queued`: the host took the prompt. It waits for the session's next turn. A live desktop run on 2026-12-21 showed that a queued intercom prompt, sent without `asUser`, starts a turn. With `asUser` it is unmeasured (debt `sb-command-turn-unknown`).
- `refused`: the host dropped the prompt.
- `may be queued`: the ack still reads `sending`. The prompt may have been submitted, but its result was not saved.
- `not due yet`: the due time has not come.
- `not taken yet`: the due time came and the session wrote no ack, for one beat from the later of the saved time and the due time.
- `not reached`: that beat passed and the session wrote no final ack. Usual causes: the app is closed, the computer sleeps, or the session's mod did not beat. The confirm refuses a cloud session. A session on another machine has no entry in this store.

"Delivered" is never shown. The mod cannot read whether the session acted on the prompt. "Sent to all" is never shown. Each state is per session.

## The pane

The pane picks who gets the draft and sends it (the ruling of 2026-12-22 15:16 CST). Send writes nothing and shows the list. "Yes, send to N" saves the message and sends to the list shown. With nobody open and a later due time, the button reads "Yes, send it", and the message goes to the sessions open at the due time. Yes sends nothing and goes back to Send in any of these cases: the stored draft changed; a listed session closed; there is no filter and a session opened; or nobody is listed and the due time passed. A session that cannot write draws no pick, skip, clear, send or drop control. A draft due now is due at the moment of Yes. A pick writes the stored draft's filter. Drop draft deletes the draft, and Put it back writes it again. Its designs are `docs/design/intercom-pane-notes.md`, Message first, and `docs/design/intercom-pane-controls-notes.md`. `mods/session-board/README.md`, "The /intercom pane", says what it draws.

## What it cannot promise

- A closed app, a sleeping computer or a session without the mod gets nothing until it runs its beat again.
- A cloud session or a session on another machine is not reached.
- It cannot read whether a session acted on the message.
- A session loaded another way may use another store file, so it is not reached (`mods/session-board/README.md`, Limits; unmeasured).
- The origin check does not prove a person typed the command. `/brake` has the same limit.

## Cost

The cost, in short: the beat adds no process and no timer. The beat lists the store keys once when no intercom key exists. When a message exists, it reads each intercom key once, and a delivery writes at most two ack writes. The counts are pinned by the named test cases in decision `session-board-mod-limits`, section "The intercom command". The activity time `act` is saved in the session's own entry record, which the mod already writes at turn start and turn end. It adds no store call and no `store.keys`. An open pane that holds a draft reads the store and the hook env again on each beat, with no new timer. A write press also reads the hook env. The per-call cost is unmeasured.

## Why

- Route A adds no process and no timer. The due time is a value in the store. The session's own 30 s beat checks it, inside a process already running (rule `outcomes-mechanize-rules`).
- Route B, the mailbox, reaches cloud sessions and other machines. An idle session wakes for it only through its doorbell: the background process `mail wait`, or, for a session with the git-mail mod, the mod's beat (decision `session-messages`, section "The doorbell: mail wait"). Route A needs no such process.
- The usage brake already prompts each session from its own beat (decision `usage-brake`, "The mod sends no message to another session"). Route A uses the same shape.

## Open points

- Route B, the mailbox, is the later pick. Nothing is set for it.
- Note `intercom-groups-nits` lists what is left open.

## Build (picks, not ruled)

These picks come from the coordinator's design. The owner did not word them:

- Eligibility: the list frozen at confirm, or a mod loaded by the due time, as in "The rule".
- Time forms `at <time>` and `in <length>`, as above.
- The typed confirm is the line `/intercom confirm`.
- A past-due message sends at the next beat, with no mark in the prompt. No drop time is set (decision `outsider-fixed-numbers`).
- A session at or over the wind-down line, or with a stop mark, waits.
- The pane's Yes sends to the list that Send showed, and does not match the filter again.
- A fresh message reads `not taken yet` for one beat, then `not reached`.
- A pick that matches no session is stored, and Send is absent.
- Output rows are 60 characters or fewer, one fact per row, in blank-line groups. Each command stands alone on its line.

## Unmeasured

- The per-call cost of each store read and write.
- How often a session with the mod runs its beat.
- Whether a prompt submitted with `asUser` starts a turn (debt `sb-command-turn-unknown`).

## When this record changes

This record changes when the owner rules on an open point or a pick. It also changes when route B is built.

Kind: build
Plan: docs/decisions/intercom.md#the-ruling (all)
Home: mods/session-board
