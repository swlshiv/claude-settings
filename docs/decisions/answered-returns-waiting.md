# An item the owner still owes comes back from Answered

## The ruling

A question that still waits on the owner does not stay in the Answered section. A saved answer that asked
something back waits in the "Waiting on triage" group until the page writer replies. The item then returns
to its tier, where the owner reads it.

An answer asked something back when it is a comment with no pick, "None of these" with a note, a task
answer with a note and a `done` that is not `true`, or a follow-up: any text sent beside a pick or beside Mark done.

- The group covers: an open item whose saved answer asked something back and has no newer reply. A filed
  item with no newer reply stays in the group, since triage still owes the reply. A linked group with a
  member still open stays whole in its tier, and its waiting member is marked "Triage's turn" there. It goes to the
  group when no member is open.
- The return covers: an open item whose saved answer asked something back, and whose reply is newer than
  that answer.
- Neither covers: a pick or Mark done sent with no text (until he replies to it from the strip), a park answer, a close, a closed item, an arbiter ruling or
  an item with `waits`. These stay in Answered. A filed item with a newer reply stays in Answered, unless its answer is
  marked `commentOnly` (a comment with no pick; owner, 2026-12-11 20:31 and 20:34 CST) or `followup`. A filed "None of these" with a note
  still stays in Answered. An answer saved before the mark existed stays in Answered once filed (note `old-comment-reads-none`).
  An item on a lane whose `lastAnswer.at` equals the answer's `at` also stays in Answered, except for a follow-up.

The owner's words, with their times:

- Owner, 2026-11-13 14:3x CST, on a page save. The roadmap step `answered-returns-waiting-question` (the step
  that filed the ask) gives the minute as "14:3x": "if there's a question still waiting for me in there, it
  has to come out of answered and come back to me in the question area else i'll never go through that area
  to get an answer to you".
- Owner, 2026-12-06 01:15 CST, typed in the Sim Manager's chat: "look at how poorly made the artifact's
  condition is in right now nothing is in the waiting for me area to know i need to answer how are you
  expecting me to answer? (there's been a bunch of previous gripes and prior work of open/closed/draft prs on
  improvements to the artifact as ive echod this a thousand times)". The roadmap step has no verbatim words
  for this one.
- Ruling `own-answered-page-fix-go-a` (the go to land this fix), owner, 2026-12-06 01:23 CST. Typed in the Sim
  Manager's chat and relayed; not read first-hand: "go  land it now here with [agents] of ur session thinking
  big and well include a planner, design reviewer etc". (word in brackets edited to the repo term; the verbatim text is in ruling own-answered-page-fix-go-a)
- Owner, 2026-12-11 20:31 CST, relayed by the page writer: "let this be known to the page lane".
- Owner, 2026-12-11 20:34 CST, typed in the waiting-page lane chat, said of page items 1153 and 1135, shown under
  Answered though open with only his comment: "are u fixing this in our improved page that's gonna land?"

The owner's rulings on the group, 2026-12-09 CST (design `waiting-card-combo`, the question cards):

- Ruling 6: a comment sent with no pick, no None of these and no Park is his question. The card leaves its
  tier for the group. When triage replies it returns to its tier, marked new, "Your turn".
- Ruling 7: the group sits after the tiers and before Answered, one line per question. A line opens to read
  the thread and write more. The left list shows the group at the bottom too.
- Answer 9 (23:22 CST): the turn words show once, then a small shape.
- Answer 10 (23:22 CST): opening a waiting question shows the thread and the reply box only.
- Answer 11 (23:22 CST): None of these with a note goes to the group.

## A kept pick (design `kept-pick-followup`, approved by the owner, Dec 13 CST 15:14)

The owner's words, Dec 13 CST: "if there's a quesiton on an answreed item, that should mean it's not considered
closed"; "that shouldn't be necessray if i've already picked an answer, it needs to be more complex than that". On the
mockup, at 15:14: "this is exactly what i was looking for, perfect. good job". He picked the option "Back in its tier".

- Any text sent beside a pick, or beside Mark done, is a follow-up (`followup: true` on the answer). A note that only
  gives a reason gets a reply like any follow-up, and the item stays open. Only the owner's "That answers it" (or a park) closes a
  follow-up, and only those closes need no written reply (owner approved, Dec 13 CST 22:05).
- The pick stands and is acted on at once. Only the question stays open. The item is never asked to be picked again.
- The card waits in "Waiting on triage" with its pick named. A reply brings it back to its tier with the pick shown as
  made, never its options. "Change" opens the options and keeps the reply box, which opens without the old note. Its
  two presses are "Keep my pick" (task: "Keep it done") and "Send"; a task also keeps its Mark done toggle. Send goes with a different pick, the box's words as a new
  message, or with words and the same pick, a reply that keeps the pick. "Keep my pick" keeps the typed words (owner,
  20:21 CST Dec 30, 2026: "three buttons on this quetsion and i've lost my ability to chat on that question"). His words
  cover the three buttons and the lost chat. Which button goes is the session's reading of them.
- A kept pick counts as sent in the rail.
- "That answers it" closes the item (`act: "close"`). "Reply" asks again.
- Every open card with a reply from a session shows "That answers it", a card with no pick and a task card included
  (owner, 19:26 CST Dec 27, 2026, page item 1435, option a). It needs no done report, even with `waits` or a routed lane.
  The change view of a kept pick is the exception: it hides the press until he keeps the pick. This is the session's
  reading of his 20:21 CST Dec 30, 2026 words above, not his own words, and it narrows the page item 1435 ruling. The
  mockup he approved on Dec 13 draws only "Keep my pick" and "Send" there (docs/design/kept-pick-followup.html, commit
  8567ca7182).
- The press saves the close and sends no comment, so the writer files it at its next wake (owner, page item 1429, option a, "Yes, no turn", 15:55 CST Dec 27, 2026). The hosted page sends mail on this press, and no doorbell announces it (decision `session-messages`, "The doorbell: mail wait"). The writer files the close at its next turn from `mail read`.
- The writer keeps `answers/<id>` until the item closes. No remedy deletes it when a newer reply lands.
- A follow-up's later message makes an earlier reply no answer to it, so the item waits again.
- A record saved before the mark keeps its old reading: a pick with a note asks nothing.

## Why

- 2026-11-13: a stale saved answer kept an open item in Answered after the writer replied with a question, or
  after a "None of these" asked for more. Triage moved page items 700, 715, 720 and 728 back by deleting the
  stale answer. Replies were owed on items 240, 324, 328, 398, 476, 572, 584, 713, 716, 724, 727, 735 and 742.
- 2026-11-16 11:55 CST: page items 896, 897, 894, 862 and 854 sat in Answered with no reply to "none of these".
  Triage lifted them.
- Cause (audit, 2026-12-06 01:19 CST, Explore agent): `page.html` filled Answered from a saved answer and never
  read the item's status or reply. Earlier fix attempts (PR 2317, PR 2756 and PR 3327: folds and age-out)
  closed unmerged.
- The owner reads the open list, not Answered. A question left in Answered is never answered.
- 2026-12-09: a question he asks is not an answer he gave. The group shows what triage still owes him.

## What it does

Layer 1, the writer side. `skills/waiting-page/stale_pages.py` (the page writer's check) names an open item
when its reply is newer than its kept saved answer, its saved answer asked something back (the same test as
layer 2), the item has no `waits` (a malformed `waits` counts as one), and no routing holds it. A pick sent with no
text, and a follow-up, are never named.

- Line: `kept-answer: item <n> (<id>) is open and its reply is newer than answers/<id>`.
- Remedy (skill `waiting-page`, "Route and close", `SKILL.md`): write the reply and `replied`, write the
  receipt with `read`, and delete `answers/<id>` (pinned). Put all three in one `batch` call.

`stale_pages.py` reads the same test (`asks_back`) for `--unread` (`answer-needs-reply`) and for
`--close-batch`. The close does not use that test. It refuses an answer that carries a note (not the legacy note, not a park, not a
close) when the answer asks something back: a follow-up, a task, or a comment-only mark. The writer answers it with `--reply-batch`; only the
owner's That answers it closes the item (owner, 22:05 CST Dec 13, "keep that press"). A decision's plain pick or "None of these" with a note
still closes with a written `--reply`, when it has no follow-up, no comment-only mark and no uncovered message. Decision `rework-leaves-page` rules this
(owner, 2026-11-01 17:44 CST). A pick saved before the follow-up mark reads this way too. An item a chat answer already closed is not refused.
A close of a live item is also refused for a message in the answer, with or without `--reply`, in two cases. A follow-up's message is never
answered by a close, even with a reply at or after it: a reply never closes a follow-up (owner, 20:18 CST Dec 16, `fb-2018-1`). Another
answer's message is refused until the item's reply is at or after it. A reply already on the item does not stand in for the note's reply,
since a wait that ends moves `replied`. A follow-up whose note box was cleared on Change still asks while it
holds a message. Owner, 13:09 CST Dec 13: "My problem was that on questions I'd pick an answer and answer the question but in the comments
area i'd have a follow up comment/question id want answered to and we'd end up losing it, that's the
whole gripe".

Layer 2, the page. `skills/waiting-page/page.html`:

- `asksBack()` is true for a saved answer when all of these hold. It is not a park or close answer. It has a note
  (not the legacy note). It is marked `followup`, or it is `choice: "none"` on a decision or on a task whose `done` is not `true`. A comment with no pick is
  saved as `choice: "none"` with `commentOnly: true`, and the page draws no "None of these." for it.
- `withTriage()` puts an item in the group when its answer asked something back, no reply is newer, it has no
  `waits` and it is not a ruling. It draws as one line. `inWait()` places that line: a linked group with an open
  member keeps the line in the group's frame in its tier, and with none open the line moves to "Waiting on triage".
- A line opens to the owner's messages and the box "Add to your question". It has no
  option to pick. A kept pick's line also opens to the band that names the pick, with "Change". The add re-reads the answer, saves `messages` (a list of {text, at}, first
  the note), keeps `at`, and tells the session the added text only. The page's Send in the bottom bar takes this text too.
- A card in a tier is marked "Your turn", a line "Triage's turn", and an answered card has no mark. Each
  word shows on the first mark of its kind, then the shape alone. The left list's chips carry no mark for
  "Your turn" (owner, 15:38 to 15:40 CST Dec 10, 2026: the pen on every chip was noise) and a disc on each
  "Triage's turn" chip, wherever it sits. The legend holds that one entry and shows only while a disc is on screen.
- The rail's "N of M sent" counts a pick, a done task, a kept pick and a park. A comment sent with no pick does not count, and
  its receipt reads "Comment sent. Waiting on triage." (owner, 16:09 CST Dec 10, 2026: it read as answered).
  "None of these" with a note is left uncounted for the same reason: the designer's recommendation, not yet ruled.
- `superseded()` is true when all of these hold. The item is open (status not `closed`). It is not a ruling. It has reply text. It has no `waits` (a malformed
  one counts as `waits`). It is not on a lane (a lane counts only when its `lastAnswer.at` equals the saved
  answer's `at`).
  It has no filing receipt at or after the answer (not checked for an answer marked `commentOnly` or `followup`). Its
  answer asked something back. `replied` is later than
  the answer's `at` (for a follow-up, it is also later than its latest message). Both times must read. A lane does not hold a follow-up.
- A superseded answer is no saved answer. The card leaves the group and sorts into the open list in its place
  (Blocking, Upcoming or Whenever), marked "New reply". Its thread still shows that answer as a "You" row. A kept
  pick shows its band and his messages oldest first instead, with no options.
- A pick sent with no text never returns on the page, until he replies to it from the "New replies" strip. That reply marks the answer
  `followup`, keeps its pick and `at`, and the item waits on triage (design `strip-reply`). Layer 1 never names such a pick, nor a follow-up.
- On load, an item that could supersede (open, reply newer than its answer, answer asks back) waits for its
  receipts before it sorts. Every other saved answer sorts at once. A filing receipt that arrives
  keeps the item in Answered, unless the answer is marked `commentOnly` or `followup`. Without one, the item stays in the open
  list. So a card can move when its receipts arrive.

## Departs from the old behaviour

- Departs from: an answer that asked back sank to Answered until a newer reply. Now it waits in the group
  (rulings 6 and 7, answer 11).
- Departs from: a saved answer kept its card in Answered whatever came after it. Now a reply that asks again
  moves the card to the open list (`SKILL.md`, the Answered section line).
- Departs from: "Route and close" steps 3 and 4 said to ask, or to say what was unclear, in the terminal. Now
  the question goes on the item as its `reply`, in the same `batch` call as the update. Rule
  `rule:questions-go-to-owner` names the page writer as the place for each question.
- Departs from: the page's empty sentence showed only when the page held no items. Now it shows whenever none
  of the open sections (Blocking, Upcoming, Whenever) holds an item, so a page whose only items are answered
  shows it (element `empty-top`).

## Known limits

- Layer 1 does not read the filing receipt that layer 2 reads. The remedy's delete can return a filed item to
  the open list. How often this happens is unmeasured.
- An answer saved before the page wrote the `commentOnly` mark stays in Answered once filed, even when a newer reply
  lands. Note `old-comment-reads-none` holds this limit.
- A reply with no `replied` time: layer 1 names the item, because a reply with no time counts as newer. The
  page keeps the card in Answered until `replied` is written.
- A return moves a card with no owner act. The house rule `ux-order-holds-still` (decision `ux-house-rules`)
  covers rows moved by an owner act. This record does not change that rule.

## Related records

- Decision `rework-leaves-page` (a rework item leaves the page): a different question. It keeps its rule that
  an open item is one the owner can answer now.
- Decision `relayed-grant-read-from-page` (a relayed grant is read from the page): layer 1 skips a routed
  answer, so that record's rule on deleted answers holds.

## Cost

- No new process, file, timer or log. Layer 1 adds one test per open item on lines the writer's wake already
  reads. Layer 2 runs inside the render the page already does (unmeasured).
- Tests: `skills/waiting-page/test_stale_pages.py` and `skills/waiting-page/tests/page.test.mjs`.

Kind: process
Home: skills/waiting-page/page.html
