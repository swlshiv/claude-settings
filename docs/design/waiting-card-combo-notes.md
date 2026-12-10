# waiting-card-combo: notes

Designer kind: informed. One combined mockup of the page's question cards. Base: the owner's
round-4 mockup with his own in-page edits (notes: `waiting-card-final-notes.md` on branch
`design/waiting-card-final`). Everything in it that his picks below do not name is kept.

## The owner's rulings (Dec 9, 2026 CST, all required)

1. Keep the tier groups and the left list. Tier names as in `skills/waiting-page/page.html`
   `const TIERS`: Blocking, Upcoming, Whenever. Each question shows whose turn it is, "Your turn"
   or "Triage's turn", on the card and in the left list.
2. The back-and-forth with triage sits under the choices.
3. One Send for the whole page, in the fixed bottom bar, sends every ready answer.
4. Each card also has its own Send that sends that card alone.
5. That card Send is always shown. When the card has nothing to send it is disabled and says why.
6. A comment sent with no pick, no None of these and no Park is his question: the card leaves its
   tier for a "Waiting on triage" group. When triage replies it returns to its tier, marked new,
   "Your turn".
7. That group sits at the bottom, after the tiers and before Answered, one line per question. A
   line opens to read the thread and write more. The left list shows the group at the bottom too.
8. The four facts stay folded behind Details, and the card header stays two lines.

Earlier rulings kept: question above its answers; options adapt to content and width; compact
only; tier headers inside the sheet; only linked questions sit tight, every other pair has a
visible gap; one linked group drawn (Rail rows); nothing preselected; gain and loss visible
without a click; no vertical space spent on small facts.

## The owner's answers to the open choices (Dec 9, 2026, 23:22 CST)

Overall: "Build it with the changes in my note". These replace what items 3, 5, 6, 11 and 12 below say.

9. Turn words show once, then a small shape (item 3).
10. Opening a waiting question shows the thread and reply box only (item 12).
11. None of these with a note goes to Waiting on triage (item 11).
12. None of these with no note: the page's Send still sends the other ready answers (item 8).
13. None of these, Park and the card's Send share one row, under the thread (items 5, 6).
14. The "Nothing to send yet" reason shows on hover or focus of Send, or on a tap; it takes no row.

## Build plan

From a Plan agent and a refuter, Dec 9. Target: `skills/waiting-page/page.html` and what it needs.
Today's page is the default for everything no ruling names. Slices, in order; each works alone.

### Slice 1: the Waiting on triage group, the turn mark, return on reply (rulings 1, 6, 7, 9, 10, 11)

- An item is in the group when its saved answer asks back (`asksBack`), it has no reply newer than
  that answer, it does not wait on a run or PR (`waits`), and it is not a ruling. A filed or routed
  item with no reply stays in the group: triage still owes the reply (ruling 6).
- The group draws after the tiers and before Answered, one line per question, and last in the left
  list. A line opens to the thread and the reply box only (ruling 10).
- A card in a tier is "Your turn"; a group line is "Triage's turn"; an Answered card has no mark.
  The words show once, then the shape (ruling 9). A card repaints when its group membership changes.
- A comment alone and None of these with a note save `choice: "none"`. The page marks the comment
  alone on the answer record, so only a real None of these draws "None of these.", as the mockup does.
- "Add to your question" re-reads the answer, then keeps every message the owner sent, each with its
  own time. The writer's pinned delete catches an add that lands between its read and its reply.
- Only the added text goes to the Send wake and to `hooks/local_time.py --page-note`, so no note
  reaches the inbox twice.
- `stale_pages.py`: a task note with no `done` asks back too, as `asksBack` says, so `--unread`
  prints its `answer-needs-reply` line. One rule, no second copy.
- Records: rewrite `docs/decisions/answered-returns-waiting.md` and the SKILL.md lines on Answered,
  `replied` and `answers/<id>` in place.

### Slice 2: the card body and the card Send (rulings 2, 3, 4, 5, 8, 12, 13, 14)

- `buildCard`: the thread under the choices; None of these, Park and Send in one row; the "nothing
  to send" reason on hover, focus or tap; the header stays two lines.
- "Waiting on" and "Why here" move behind Details; rewrite `docs/decisions/question-form.md` to match.
- The card Send calls `sendAll(list)`: one home for sending. The bar reads "Send all N", "Send 1" or
  "Send" off with its reason.

### Slice 3: earlier rounds of the thread

- The mockup draws a thread of many messages, folded to the last two when there are more than three.
  Today an item keeps one round. A new item field, `earlier`, holds past rounds; only the page writer
  writes it, beside each reply and close. The page lists it in `itemFields` and draws it.
- The page must be republished before a writer writes `earlier`, or the field guard refuses it.

### Proof

- The page suite runs locally with
  `NODE_PATH=<live clone>/node_modules`, since no pull request is granted. Show each slice red on the
  old code with `bin/red-run` and `PAGE_UNDER_TEST`, then green.
- After slices 1 and 2, a design reviewer gives a verdict per screen at 390 and 1456 px, light and dark.

## Design choices

1. Tier names. Blocking, Upcoming, Whenever (ruling 1). This closes item 3 of the round-4 notes,
   which had used Stops work and Due soon. Gain: one name per tier across the page and the app.
   Loss: none. Pick: keep.
2. Turn mark on the card. A chip that leads header line 2: a pen and "Your turn" (accent ring),
   or the Pending disc and "Triage's turn" (grey). Line 2 then carries New reply, the stake, and
   the small facts, so the header stays two lines (ruling 8). The Pending disc is page.html's
   `.g.wait` shape, so one shape keeps one meaning: triage owes a reply. Gain: the turn sits at
   one x on every card. Loss: line 2 is a chip longer. Pick: keep.
3. Turn words on every question, against house rule `ux-label-once` (a label shows once). Ruling
   1 names the words; `label_once.py` flags "your turn" on the shot pages. The frame switch
   `turn=once` shows the word on the first card and in the left list's legend only, the shape
   elsewhere, with the word kept for screen readers; that mode passes `label_once.py` (only the
   sender name "You" repeats, which is data). Owner grant: yes. Pick: words on every question,
   as ruled, until he picks.
4. Turn in the left list. Wide (961 px and up): each row shows number, name and the turn word;
   the rail grows from 232 px to 280 px so a name still reads. Phone strip: each chip shows the
   number and the turn shape, and one legend line names both shapes; the chips have no room for
   the words. Departs from: the round-4 rail width (232 px). Gain: the turn reads on every row.
   Loss: names cut a few letters sooner at 280 px than a no-turn row would. Pick: keep.
5. Thread under the choices (ruling 2): the answers, then None of these and Park, then the
   thread, then the card's Send line. The round-4 `place=above` switch is dropped. Pick: keep.
6. Card Send (rulings 4, 5). One row at the card's foot: the ready line, then Send at the right
   edge. Ready: filled accent. Nothing to send: the shared disabled look, `aria-disabled`, the
   reason in the ready line beside it, in its `title` on hover, and tied by `aria-describedby`
   for focus (house rule `ux-control-earns-place`). The ready line now says why in one short
   sentence, the same on every card: "Nothing to send yet: pick an answer or write a comment."
   ("An answer" covers an option, None of these and Park.)
   Gain: every card says what its Send would do. Loss: one more control per card. Pick: keep.
7. Card Send answer at the press. A card sent alone folds in its own slot to a receipt: "Sent
   alone. You picked A, ..." with Undo and an 8 s count, then sinks to Answered (house rule
   `ux-answer-at-press`). The page's bar keeps counting the other ready cards. Gain: the owner
   sees the result where he pressed. Loss: the slot stays 8 s longer. Pick: keep.
8. Page Send (ruling 3). The round-4 sticky bar at the window's foot. Its button reads "Send all
   N" for two or more, "Send 1" for one, and "Send" off with its reason. A comment-only card goes
   in the count as "No. 924: comment". After Send, the bar says where each went: "Sent 3: 2
   answers to Answered, 1 comment to Waiting on triage", with Undo. A card that still needs a
   note (None of these with no note) no longer holds the whole bar: the others go, and the bar
   names that card. This matches today's page (`page.html` `sendAll` sends `staged()` only).
   Departs from: the round-4 mockup's `sendBar`, where one such card turned Send off. Pick: keep.
9. Waiting on triage group (rulings 6, 7). A band after the tiers and before Answered, with the
   Pending disc, its count, and one sentence on how a question leaves it. One line per question:
   the tier shape (so the stake still shows), number, title, your last message, "sent ... ago",
   "Triage's turn", a chevron. The line is one button; it opens the thread, the "Waiting for
   triage to reply" row, a reply box ("Add to your question") and the card's Send. Added text
   keeps the question in the group. Each line has the usual 8 px gap. On a phone, the turn and
   the age sit under the title in the same item. Departs from: page.html, where an answer that
   asks back (`asksBack`: None of these with a note, or a task note with no done) sinks to
   Answered and comes back once its reply is newer (`superseded`). Pick: keep, as ruled.
10. Return on reply (ruling 6). `#s=replied`: 921 is back in Blocking in its sorted place, with
    "Your turn" and "New reply" on line 2 and triage's reply last in its thread. Pick: keep.
11. None of these with a note. Ruling 6 names only a comment with no pick, no None of these and no
    Park. So None of these with a note keeps today's path: it goes to Answered and comes back
    when the reply is newer (page.html `asksBack`, `superseded`; PR #4417, an item you still owe
    comes back from Answered). Gain: the ruling's words, read narrowly. Loss: two homes for an
    answer that asks back. Owner grant: yes. Pick: keep until he rules.
12. Picking from an opened waiting line. The open line shows the thread and the reply box only, as
    ruling 7 says. To pick an option he waits for the reply, or the question has to come back
    first. Owner grant: yes. Pick: thread and reply only.
13. Details (ruling 8). Details opens the rest of the background and the four facts: Waiting on,
    Departs from, Goes to, Why here. On a Blocking card, the stake on line 2 already names what
    waits, so its Waiting on fact says "the work named above; the batch runner merges next". This
    fixes the second "Waiting on" under the red stake. Pick: keep.
14. Header at 390 px. The header has two rows: title, then line 2. On a phone a long Blocking
    stake wraps, so line 2 takes three or four text lines on 912. That may not meet ruling 8 read
    strictly. Options: (a) let line 2 wrap on a phone, so the stake reads whole; (b) clamp line 2
    to one text line on a phone, with the stake cut by an ellipsis and whole under Details.
    Recommend (a): the stake is the reason the card is first, and a cut stake hides what waits.
    Owner grant: yes. Pick: (a) until he rules.

## Defects fixed from earlier rounds

15. Command block. `.cmd pre` no longer wraps: each command stays on one line and a long one
    scrolls inside its block (keyboard reachable), so `--web` never splits off. Checked at 768 px.
16. Hover. Every button now has a hover state: `.btn`, `.btn.primary`, the card Send, `.linkbtn`,
    `.nchip`, `.view`, the rank buttons, the tabs and the waiting lines.
17. Choice tap target. A press anywhere in an option cell picks it: the picture, the rank line and
    the reason included. View full size, Earlier and Later keep their own acts.
18. Grouped padding. Every card's text starts 20 px in (the 4 px bar plus 16 px), with or without a
    bar, alone or in a group, and the group band uses the same 20 px.
19. The reply box grows with its text (`field-sizing: content`, where the browser has it), so a
    comment reads whole before Send.

## Frame

20. Deep links: `#s=open|picked|sent-one|comment|waiting|replied|details`, with `t=light|dark`.
    Extras kept: `none`, `sent`, `thread`, `empty`, `failed`; old names `sheet` and `bgopen` open
    `open` and `details`. Frame switches: `labels=off` hides the dashed Today/New labels,
    `turn=once` (item 3), and `at=<id>` scrolls to a part, for example `at=band-wait`.
21. Critique pass. The detector flags the 4 px tier bar as a "side-tab" accent. It is kept: the bar
    is the owner's tier mark from his base and carries the tier, not decoration.
22. Sizes: `layout.py devices` prints "unknown" for this repo, so the Mac is drawn at 1456 px (the
    brief's size) and the phone at 390 px, light and dark. The task card was also checked at 768 px.
