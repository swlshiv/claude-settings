# An item the owner still owes comes back from Answered

## The ruling

A question that still waits on the owner does not stay in the Answered section. When the page writer
replies after a saved answer that asked something back, the item leaves Answered and returns to the open
list, where the owner reads it.

- Covers: an open item whose saved answer asked something back, and whose reply is newer than that answer.
  An answer asked something back when it is "None of these" with a note, or a task answer with a note and
  a `done` that is not `true`.
- Does not cover: a plain option pick, a park answer, a closed item, an arbiter ruling, an item with `waits`,
  or an item with a filing receipt at or after its answer. These stay in Answered. An item on a lane stays in
  Answered only when its `lastAnswer.at` equals the answer's `at`.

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

## What it does

Layer 1, the writer side. `skills/waiting-page/stale_pages.py` (the page writer's check) names an open item
when its reply is newer than its kept saved answer, its saved answer asked something back (the same test as
layer 2), the item has no `waits` (a malformed `waits` counts as one), and no routing holds it. A plain pick is
never named.

- Line: `kept-answer: item <n> (<id>) is open and its reply is newer than answers/<id>`.
- Remedy (skill `waiting-page`, "Route and close", `SKILL.md`): write the reply and `replied`, write the
  receipt with `read`, and delete `answers/<id>` (pinned). Put all three in one `batch` call.

Layer 2, the page. `skills/waiting-page/page.html`:

- `asksBack()` is true for a saved answer that is not a park answer, has a note (not the legacy note), and
  is either "None of these" on a decision or a task whose `done` is not `true`.
- `superseded()` is true when the item is open (status not `closed`), not a ruling, has reply text, has no `waits` (a malformed
  one counts as `waits`), is not on a lane (a lane counts only when its `lastAnswer.at` equals the saved
  answer's `at`),
  has no filing receipt at or after the answer, its answer asked something back, and `replied` is later than
  the answer's `at`. Both times must read.
- A superseded answer is no saved answer. The card leaves Answered and sorts into the open list in its place
  (Blocking, Upcoming or Whenever). Its thread still shows "Your last answer".
- A plain option pick never returns on the page, and layer 1 never names one.
- On load, an item that could supersede (open, reply newer than its answer, answer asks back) waits for its
  receipts before it sorts. Every other saved answer sorts at once, as on main. A filing receipt that arrives
  keeps the item in Answered. Without one, the item stays in the open list. So a card can move when its
  receipts arrive.

## Departs from the old behaviour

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
