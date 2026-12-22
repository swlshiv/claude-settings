# strip-reply: notes

Designer kind: informed. Mockup: `strip-reply.html`. Screen: the "New replies" strip on the waiting page.
Today's page was read from `skills/waiting-page/page.html` and `SKILL.md` at d7baf72b3ec, and the strip's
look from its kept design, `artifact-exports/replies-and-settled-a`.

The job: he reads a reply in the strip and answers it there. Owner, 2026-12-21 21:12 CST: "yes add the
ability to reply". Today an open row (`replyRow`) has only Mark unread and Close, and Go to its card on a
kept pick.

## The design

An open row gains Reply. It opens the Ask area's reply box in place of the row's presses. After Send
reply, his words stay in the row with who has them, until he closes the row. The answer to them comes
back to the strip as a new reply.

## Frame

- Sizes: phone 390 and desktop 1100, light and dark. `layout.py devices` prints `unknown` for this repo,
  so these are the kept strip design's sizes.
- Links: `#s=<state>&t=light|dark&w=390`. States: `item`, `item-box`, `item-typing`, `item-sent`,
  `item-back`, `ask`, `ask-typing`, `ask-sent`, `kept`, `open`, `unsent`, `failed`. No `s` shows all. Each
  state has the focus id `f-<state>`. Also `labels=off`, `chrome=off`, and `hide=` with any of `press`,
  `box`, `words`, `unsent`, joined by `+`.
- The strip works: open, reply, send, undo, close.

## What Reply does on each kind of row

| Row | Send reply does | Undo |
|---|---|---|
| An ask | `sendAsk(<root id>)`, with the same draft as the Ask area (`repOf`, `saveReplyDraft`). | In the row, for 8 seconds, as `askReplyEnd` and `paintLine` draw it today. |
| A kept pick that is back (`keptBack`), or a question that waits on triage (`withTriage`) | Adds a message with `writeAdd`, from the same draft as the card (`state.add`). | In the bar (`sentBlock`). |
| A question still his to answer | Goes in as a comment, from the same draft as the card's box (`state.draft[id].note`), by `sendAll([it], it)`. If he picked an option on the card and did not send it, that pick goes too, and the hint says so: "Your pick B on its card goes with it." | In the bar. |
| An answer in Sent | See choice 3. | In the bar. |
| An item with `waits`, or one he parked | Goes as an ask about that item (`about`), because `superseded` and `asksBack` never bring such an item back. The hint reads: "Your reply goes to cs triage as an ask about No. 1214." | In the row. |
| A blocked item (`blocked`) | Reply is off, and its reason is the card's: "Cannot be sent." | None. |

A closed item has no row in the strip, so it has no Reply.

## Design choices

1. **How the box opens.** Two ways, both drawn.
   - A Reply press (`f-item`). Gain: a row he only reads stays short. Loss: one press more.
   - The box is always open (`f-item-box`). Gain: he types at once. Loss: each open row is taller, and an
     empty box asks for an answer that most replies do not need.
   - Pick: the Reply press. Main does this in `askReplyEnd` and `keptBackEls`.
2. **One box for items and asks (`f-item-typing`, `f-ask-typing`).** It is `replyForm`: a label, the box, a
   hint, Close, Send reply. It takes the place of the row's presses, so the row never shows two Close
   presses with two meanings. Gain: one box to learn. Loss: it is larger than the card's one-line box.
   Departs from: `keptBackEls`, whose item box has no hint and no Close. Pick: keep.
3. **A reply to an answer in Sent (`f-item-sent`).** The item goes to Waiting on triage with its pick kept,
   then comes back to its tier with the answer. Today that item has only Change. The record keeps its `at`
   and its pick, gains `followup: true`, and the reply joins `messages`, so the writer does not act on the
   pick again. The writer already answers each later message of such a record (`SKILL.md`, "Kept pick").
   Gain: one thread per item, and an open question is never hidden in Sent. Loss: he must press That
   answers it on the card to close the item. Departs from: `writeAdd`, which refuses an answer that asked
   nothing (`asksBack`). Basis: his words of Dec 13 in `kept-pick-followup-notes.md`, "if there's a
   quesiton on an answreed item, that should mean it's not considered closed". Pick: keep.
4. **Undo for each item reply.** Send reply on an item runs `sendAll([it], it)`, so the bar's receipt gives
   Undo send for 8 seconds, in main's words ("Message added. Waiting on triage."). Departs from:
   `addToQuestion`, the card's own Send reply, which has no Undo. Pick: keep.
5. **His sent words stay in the row (`f-item-sent`, `f-ask-sent`).** Under the reply, with "Waiting for cs
   triage". The row leaves at Close, as today. Gain: he sees what he sent where he sent it. Loss: the row
   is taller until he closes it. Pick: keep.
6. **His words above the answer (`f-item-back`).** An item row shows the last thing he wrote, then the
   reply to it. Gain: "Yes." makes sense with no trip to the card. Loss: two or three lines more.
   Departs from: `replyRow`, which shows only the pick (`pickLine`) on an item. An ask row shows his words
   today. Hide: Your words above the answer. Pick: keep.
7. **Words not sent keep their row (`f-unsent`).** A row with typed words stays in the strip after a fold,
   a Close or a reload, and its second line reads "Not sent:" with the words. Gain: a typed reply is never
   lost from sight. Loss: Close does not remove that row until he sends or clears the words. Departs from:
   the `replyRows` filter and `close` in `replyRow`. Hide: Not sent line. Pick: keep.
8. **Weights of the presses.** Reply is outlined, Mark unread is quiet, Close is solid. On a kept pick, Go
   to its card stays outlined and Close stays quiet, as today. Departs from: `replyRow`, where Mark unread
   is outlined; `askReplyEnd` has it quiet beside Reply. Pick: keep.
9. **A failed save (`f-failed`).** `syncReplyForm`'s words and its Copy reply, for items too. Departs from:
   `notAdded`, which gives an item no copy press. Pick: keep.

No choice needs an owner grant. He asked for the reply, and choice 3 follows his ruling.

## For the builder

- Give the strip's boxes ids of their own. `add-<id>`, `rt-<k>`, `rs-<k>`, `rh-<k>` and `askUndo` are taken
  by the card and the Ask area, which can show the same thread at the same time.
- `renderStrip` rebuilds its rows and restores the focus but not the caret. Restore both, as
  `renderAskList` does, or a push moves the caret while he types.
- Ctrl+Enter inside a `.replyform` calls `sendAsk`. An item's box in the strip must send that item.
- `pendingAdds` must also count words typed on an answer in Sent, so the bar's Send takes them.
- `messagesOf` starts the list with the note. When the note is empty, start with the reply, or the thread
  draws an empty row.
- `fitStrip` already keeps an open or focused row in view. A row with words not sent needs the same.

## Critique pass

Run in one context: this designer has no agent tool. The repo has no PRODUCT.md or DESIGN.md.

- Fixed: the open count in the bar fell when he replied to a sent answer; it falls only for a comment.
- Fixed: a row's first sentence stopped at "No."; it now follows `leadOf`.
- Fixed: two mockup labels were cut or covered words.
- Kept as today: "Message added." answers a press named Send reply. Those are main's receipt words
  (`WAIT_SENT`).
- Detector: 48 "cramped padding" hits on the frame, header, bar and receipt, whose inner `.in` holds the
  inset. False alarms. One "repeated text" hit counts hidden rows.
