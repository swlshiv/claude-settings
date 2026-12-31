# kept-pick-followup: notes

Designer kind: informed. Mockup: `kept-pick-followup.html`. Screen: the waiting page,
`skills/waiting-page/page.html` on `build/page-next` at a9b3c2a478. Today's look was read from a live
render of that page with sample items, at 390 and 1456.

The job: the owner picks an answer and types a question beside it. The pick stands and is acted on.
Only the question stays open. The reply comes back to him, and he is never asked to pick again.

Owner's words (Dec 13 CST, from the brief): "if there's a quesiton on an answreed item, that should
mean it's not considered closed"; "it should just come back to the waiting area or honestly it
should be in its own area maybe even of just replies?"; "that shouldn't be necessray if i've already
picked an answer, it needs to be more complex than that"; 13:05: "closed items are to be deleted from
the page read or not".

## Frame

- Sizes: 390 and 1456, light and dark. `layout.py devices` prints `unknown` for this repo, so these
  are the brief's sizes. The page reflows at page.html's 960 px line, so the rail sits beside the
  cards at 1456 and above them at 390.
- Deep links: `#s=input|sent|count|reply|change|task-sent|task-reply|closed`, `&t=light|dark`,
  `&hide=` with any of `ask-any`, `ask-press`, `count-sent`, `count-open`, `tier`, `area`, `strip`
  joined by `+`, `&labels=off`, `&chrome=off`, `&focus=<id>`. No `s` shows every state, stacked.
- One link per option, the others hidden:
  - `#s=input&hide=ask-press&focus=f-ask-any`, `#s=input&hide=ask-any&focus=f-ask-press`
  - `#s=count&hide=count-open&focus=f-count-sent`, `#s=count&hide=count-sent&focus=f-count-open`
  - `#s=reply&hide=area+strip&focus=f-place-tier`, `#s=reply&hide=tier+strip&focus=f-place-area`,
    `#s=reply&hide=tier+area&focus=f-place-strip`
- Other focus ids: `f-sent`, `f-change`, `f-task-sent`, `f-task-reply`, `f-closed`.
- Tokens: copied by value from page.html `:root`, both sets. The repo has no token file. No font
  link, so fonts fall back offline. The purple dashed labels and the Sample banner are mockup chrome.
- Cards drawn as "stub" (title and one grey line) are today's cards, unchanged.

## Today, with cites (page.html at a9b3c2a478)

- `asksBack` counts only `choice === NONE` with a note on a decision, or `done !== true` with a note
  on a task. A pick with a question, or Mark done with a question, asks nothing. So `withTriage` is
  false and the card sinks to Sent. The question folds under "Show note" (`receipt`). A reply then
  sits under "Hide note and reply". This is the defect.
- `superseded` drops `savedOf` once a reply is newer than a None-with-note answer, so that card comes
  back with its options and "None of these" to press again. A kept pick must never take that path.
- `filedFor` keeps a filed answer in Sent after a newer reply, unless the answer has `commentOnly`.
  A kept pick is filed and still open, so it needs its own mark of the same shape.
- Decision `answered-returns-waiting` (an item the owner still owes comes back from Answered), "The
  return covers" list: "Neither covers: a plain option pick". This design changes that sentence.

## Design choices

1. **What counts as a kept pick with a question (`#s=input`).** A decision pick, or Mark done on a
   task, sent with text in the comment box. (a) and (b) are drawn: Any text counts (`f-ask-any`) and
   An Ask press beside the box (`f-ask-press`).
   - (a) Any text counts. A note that only gives a reason gets a reply like any other, and the item
     stays open until the owner presses "That answers it". Gain: no new control; the owner types as
     today, and the writer judges no note. Loss: a reason costs one more press.
   - (b) A separate "Ask a question" press beside the box. Gain: no judging. Loss: one more control on
     every card.
   - (c) The page counts text that ends in "?". Gain: no control. Loss: wrong on a question with no
     mark, or a reason that quotes one.
   - Pick: (a). Departs from: `asksBack` and decision `answered-returns-waiting` ("Neither covers: a
     plain option pick"). Owner grant: yes.
2. **After Send (`#s=sent`).** The card leaves its tier for Waiting on triage, as a comment does
   today. Its line reads "B stands." in the done colour, then "You:" and the question. Opened, it
   shows the kept band, the thread, "Waiting for waiting-page lane" and today's add box. The group's
   line changes from "Comments wait here for triage. A reply returns each to its tier, marked New
   reply." to "Questions wait here for triage. A reply brings each one back." Gain: the question is
   never hidden in Sent. Loss: the group now holds two kinds of line. Departs from: `#tier-wait` header
   text. Pick: keep.
3. **The bar receipt.** "No. 1202 keeps pick B. waiting-page lane acts on it now. Your question waits
   for its reply." with today's Undo send and Close. Pick: keep.
4. **The rail count (`#s=count`).** Options, both drawn: (a) Counts as sent (`f-count-sent`), "1 of 3
   sent", the chip with the Triage's-turn disc; (b) Out of the count until closed (`f-count-open`),
   "0 of 3 sent", as `renderRail` treats `withTriage` today. Gain of (a): the count says what he has
   decided. Loss: a sent item is not yet off the page. (a) needs a new predicate, `keptPick(it)`:
   the answers record or `lastAnswer` has `followup: true` and the item is not closed. `renderRail`
   counts it as sent in states 1 and 2, where `isAnswered` is false. Departs from: `renderRail`
   `sent`. Owner grant: yes. Pick: (a).
5. **The kept band.** One green band at the head of the card: a check, "Your pick stands: B, On each
   card's edge." (or "You marked it done."), and one line on what was done with it. Before filing:
   "Goes to <owner> to act on now." After a `filed` receipt: "<owner> acted on it. Filed in
   <home>". The pick comes from the answers record, else from `lastAnswer`, never from a picker. No
   option list shows; the context sits under Details. Gain: the pick reads as made; nothing invites a
   second pick. Loss: the options are one press away (Change). Pick: keep.
6. **Where the reply lands (`#s=reply`).** Every option keeps the strip row. In Back in its tier and
   in A Follow-ups area, the open strip row adds "Go to its card" (drawn open on the tier option
   only; the area option draws the row closed).
   - Back in its tier (its card, id f-place-tier): the card returns to its tier, marked Your turn and New reply,
     as a comment's card returns today. Gain: one rule for every item he owes; no new area. Loss: it
     sits among cards that ask for a pick.
   - A Follow-ups area (`f-place-area`): a new area above the tiers holds only kept picks with a reply.
     Gain: one place for "only a question is open". Loss: one more area and one more rail group.
   - The replies strip only (`f-place-strip`): the strip row holds the kept band, the thread, Reply
     and That answers it, and stays until That answers it. No card in the tiers. Gain: the reply is
     where he looks first. Loss: the strip's rule "It leaves once you close it" no longer holds for
     this row, and the strip grows.
   - Pick: Back in its tier. Owner grant: yes (the other two depart from the page's areas).
7. **The thread.** Oldest first: his question, then the reply, then each later message. The reply
   leads with its decision in bold, as the kept replies-and-settled design says. Departs from: today's
   returned card draws the reply above his note. Pick: keep.
8. **The end row.** "Reply" (outline) asks again. "That answers it" (solid) closes the item. One grey
   line beside them: "Only your question is open." The bar receipt and its Undo say the item left
   (item 11). Labels considered: "Close" (taken by the strip row and the receipts), "Mark done" (taken by the
   task card), "Done" (reads as Mark done on a task). Pick: "That answers it". Owner grant: yes (new
   act name).
9. **Change (`#s=change`).** The quiet "Change" in the band is today's act name. It opens the
   options with the current pick marked. "Keep my pick" puts the band back. The thread stays, with
   the usual Reply box under it. The writer undoes the old act and acts on the new pick. Pick: keep.
   Changed (owner, 20:21 CST Dec 30, 2026: "three buttons", "lost my ability to chat on that
   question"): the box is back, and Keep my pick and Send are the only two buttons. Send carries a
   different pick, with or without words, or words alone as a reply that keeps the pick. It stays
   off until there is one or the other.
10. **A task (`#s=task-sent`, `#s=task-reply`).** The same flow. The band reads "You marked it done.";
    Mark done is absent; Change reopens Mark done. Pick: keep.
11. **After That answers it (`#s=closed`).** The card, its strip row and its rail chip leave at once.
    The bar shows a "Closed" stamp: "No. 1202 is closed. Your pick B stands. It leaves the page." with
    Undo for today's window. Closed items leave whether read or not (owner, 13:05 CST Dec 13). It
    adds the answer value `act: "close"`, which SKILL.md must carry. Owner grant: yes. Pick: keep.
12. **Asking again.** Reply opens today's reply box. Send reply adds a message, and the item goes back
    to Waiting on triage with its pick still kept (state 1 again). Not drawn: it is state 1 with one
    more message.

## What the page and the writer must store or do

| State | The page writes or reads | The writer does |
|---|---|---|
| 1. After Send | Writes the answers record as today (`choice`, `label`, `optionId`, `note`; a task: `done: true`, `note`) plus a new mark `followup: true`, the shape of `commentOnly`. `asksBack` is true for it, so `withTriage` holds and the line joins Waiting on triage. | Acts on the pick at once (files it to `home`, writes the `filed` receipt). Keeps the item `status: open`. Writes `lastAnswer` = `{choice, label, at, note}`, which holds the pick. Sets no `waits`. A note that asks nothing gets a reply too, and the item stays open until "That answers it" (item 1 a). |
| 2. Reply is back | One rule: a `followup` answer is superseded by a newer reply, as a comment is. The `commentOnly` exception in `superseded`'s `filedFor` test extends to `followup`, and `routedTo` does not apply to a `followup` answer (a busy lane must not hold it in Sent). So `savedOf` is `undefined` and the item returns to its tier. The card then draws the kept band, never the options: the pick comes from `supersededOf`, else `lastOf`, and a superseded record with `followup: true` selects the band. `pickLine` (the strip row) reads the same record. | Writes `reply` (decision first) and `replied`, later than the answer's `at`. Keeps `lastAnswer`. May set `lane`: the page ignores it for a `followup` answer. |
| 2, after Change | Writes a new answers record with the new `choice`, `followup: true`, and the old `messages`. | Undoes the old act, acts on the new pick, rewrites `lastAnswer`. |
| 3. Task | The same as 1 and 2, with `done: true`. | The same. |
| Ask again | Adds `{text, at}` to the answer's `messages` (today's `messagesOf`). The item goes back to Waiting on triage. | Replies again (`reply`, `replied`). |
| 4. After That answers it | Writes `act: "close"` with its `at` on the answers record. `asksBack` is false for `act: "close"`, as for `park`. The page hides the item from the press on, whatever the writer has done; the bar's Undo deletes the record within today's window and the item comes back. | Sets `status: closed`. The page drops a closed item, read or not (13:05 ruling). The record of the act stays in the repo. |

`stale_pages.py` mirrors these predicates and needs the same `followup` reading, the `routedTo`
exception and the `act: "close"` case.

## Outside this design folder

- `skills/waiting-page/page.html`: `answerBody` (`followup`), `asksBack`, `superseded`, `filedFor`,
  `withTriage`, `renderRail` (`sent`), the Waiting on triage line and its header text, the kept band
  on the returned card, the end row, Change on a kept pick, the close act and its bar receipt.
- `skills/waiting-page/SKILL.md`: the `followup` and `act: "close"` answer fields; the writer's duty
  to act on a kept pick at once, keep the item open with `lastAnswer`, and close it on `act: "close"`.
- `skills/waiting-page/stale_pages.py`: the same predicates.
- Decision `answered-returns-waiting`: the "Neither covers" sentence and the group's description.

## Critique pass

Run as `impeccable critique` in one context: this designer has no agent tool, and the snapshot
step is outside the write scope. The launcher context step did not run; the repo has no PRODUCT.md
or DESIGN.md.

13. The end row's grey line repeated the button's label. Fixed: it reads "Only your question is
    open."
14. An open Waiting on triage line said the pick twice ("B stands." on the line, the band below).
    Fixed: the line hides its "B stands." while open.
15. The Change options had `aria-checked` with no radio role. Fixed: each option is `role="radio"`.
16. Detector: 20 "cramped padding" hits on the rail chips (32 px chips with 13 px text, today's
    `page-strip-polish` sizes) and 10 on the header and bar (their inner `.in` carries the inset):
    false alarms. One "flat type hierarchy" hit: today's page scale, not changed here.
17. Kept as today: the Waiting on triage line shows both "Triage's turn" and the thread's "Waiting
    for <owner>" row, and the rail repeats tier names (`label_once.py` names "Whenever" twice in
    each frame). Both are today's page.
18. Not drawn: the add box's own Send reply in state 1; it is today's box.
