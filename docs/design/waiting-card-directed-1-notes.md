# Waiting page, one question at a time: design notes (directed designer 1)

Designer kind: directed. Direction: one question at a time, large, with the queue beside it.

Mockup: `docs/design/waiting-card-directed-1.html`. Screen: `skills/waiting-page/page.html` on main at 72849ccfeb (`buildCard`, `optCard`, `recLine`, `splitWait`, `sorted`, `renderRail`, the `.bar` block).
Deep links: `#s=main|picked|none|asked|details|multi|task|look|group|sent|empty|failed|queue`, `&o=matters|today|ranked`, `&p=sheet|strip`, `&k=line|fold`, `&w=both|mac|390`, `&t=light|dark`, `&lab=off`, `&hide=matters,today,ranked,sheet,strip,line,fold`.
Sizes: Mac desktop at 1280 wide, phone at 390 wide (the brief's sizes; `layout.py devices` prints `unknown` for this repo, so no device list sets them). Themes: light and dark.
Tokens: page.html's `:root` blocks, word for word, plus one new fluid token, `--type-fluid-title` (24 px to 34 px), read by the question title only. The file loads nothing from the network, so Atkinson Hyperlegible Next and IBM Plex Mono fall back to the system faces.
Focus: each choice's picture is the phone frame, `#framePhone`, at its own link, because the screen sits in iframe srcdoc and only outer ids resolve. A 1280-wide frame drawn into a 390-px card scales to about 0.3, the thin strip that `page-item-design` refuses, so no choice uses `#frameMac` as its card picture.

| Choice | Link (focus `#framePhone`) |
|---|---|
| Order: what matters most | `#s=queue&w=390&o=matters` |
| Order: today's order | `#s=queue&w=390&o=today` |
| Order: one ranked list | `#s=queue&w=390&o=ranked` |
| Phone: queue sheet | `#s=queue&w=390&p=sheet` |
| Phone: queue strip | `#s=main&w=390&p=strip` |
| Stake: one line | `#s=main&w=390&k=line` |
| Stake: in Details | `#s=main&w=390&k=fold` |

## 1. The desk: the queue beside one large question (pick), all states

- Mac: a Sidebar primitive. The queue sits left at 300 px, where the rail sits today (`.main`, `.rail`). The open item takes the rest, one card at a time.
- The queue replaces both the rail's number chips (`renderRail`, `.nchip`) and the long list of cards (`.list`, `.tier`). Each row shows `n` and `short` (or the cut `title`). A second line shows "stops N" in Blocking and "by <date>" in Upcoming. A Whenever row has no second line, so no enum word repeats down the list. "stops" repeats from row to row as a unit beside its count, as `stopsMark` does on each Blocking card today. The open row carries `aria-current` and an accent bar.
- A row press opens that item in place of the current one. Drafts stay per item (`state.drafts` today), so moving away keeps a pick and a note (ux-keep-what-was-made).
- Gain: one question fills the view. Its title is the largest text on the page, and you read nothing else first. The queue shows the whole load and your place in it.
- Loss: you can no longer scroll past every card at once. To compare two items, you open each one in turn.
- Departs from: `page.html` `renderList`. Every open card is drawn in one column today. Owner grant: yes (skill `waiting-page`, "The database", `rank`, describes cards in tiers on one list).

## 2. Card order: answer first (pick, owner approved 18:40 CST Dec 6), state `main`

- Top to bottom: the head row (`No. n`, "1 of 7", minutes, "about <repo>"), the stake line, the plain `title`, the options, None of these and Park, the note box, the ready line and Next, then Details.
- Today `buildCard` draws the stake, the Waiting on line, the thread, the context and `ref` before the options. This mockup moves all of them below the answer, or into one line.
- "No. n" stays in the head row, because the owner answers by `n`.
- Gain: the options sit in the first screen at both sizes. Loss: the context is one press away.

## 3. The stake stays visible, as one line (pick), state `main`, element `stake412`

- The `holds` sentence keeps today's solid fill (`.stake.holds`), cut to one line. `by` keeps `.stake.due`. The full sentence and the `stops` list sit in Details, under "What it stops".
- Gain: you see why this item is first before you read the question. Loss: on a phone, a long `holds` sentence is cut (state `main` at 390).
- Other choice, drawn as `&k=fold` (hide: "Hide in Details"): the stake and the deadline move into Details. The title then opens the card, but the card no longer says why it is first. The queue row still shows "stops N" or "by <date>".

## 4. Recommended on the option card only (pick, owner approved), state `main`, element `recOnCard`

- The starred card ends in a gold panel with the sparkle, "Recommended" and `why`. `recLine` (the card-level line above the options) is gone. The word "Recommended" shows on the first starred card on the screen only (ux-label-once, as `SEEN_WORDS` does today). A later star shows the sparkle and, on a ranked item, its ordinal ("2nd"), and keeps the word for a screen reader. The `why` shows once, on the first starred card (states `multi` and `group`).
- The page still never preselects (decision `page-never-preselects`). No card renders `.sel` on load. State `picked` shows a pick that the owner pressed.
- Gain: the reason sits beside the thing it recommends, once. Loss: on a phone the starred card is the tallest card.
- Departs from: `page.html` `recLine` and `.opt .pick.star`. The `why` has had one home, the card-level line. It moves to the starred card.

## 5. The earlier answer in one line (pick, owner approved), state `asked`, element `earlier412`

- `lastAnswer` and `reply` show as one line under the title: "You said <time>: <answer>, <note> Reply: <reply>". The line is cut, with a Show control. Show opens the full thread in place.
- It replaces the `.thread` panel and the "Asked before" divider (`seenHead`) on the open card.
- Gain: a re-asked item reads as a re-ask at once, at the cost of one line. Loss: the reply is cut until you press Show.

## 6. Details folded (pick, owner approved), state `details`, element `details412`

- One `<details>` named "Details", followed by the names of its parts, such as "context, waiting on, why here, lands in and more". It holds:
  - context, with its Departs from line
  - What it stops (`holds` and `stops`)
  - Waiting on (`splitWait`)
  - Why here (`rankWhy`)
  - Goes with (the group)
  - About (`ref`)
  - From (`owner`)
  - Repo
  - Lands in (`home`)
  - Added
  - on a task, Why yours.
- Gain: the card is short. Loss: "Waiting on" (the `question-form` line) is no longer seen without a press.

## 7. Order of the queue: what matters most (pick), toolbar `#order-matters`, focus `#frameMac`

- Who sets priority: the page writer, as today. It sets `rank` and `rankWhy` (`placementProblem`). What it ranks by: tier first (Blocking, Upcoming, Whenever). In Blocking, most stopped work first (`stops`, union per group), then `rank`, then newest. In Upcoming, `rank`, then deadline, then newest. In Whenever, `rank`, then decisions, then newest. This repo first inside each tier, as today.
- What changes: arrival and seen status no longer sort. A new item takes its place by the keys above and carries a small accent dot. The "arrived after placing" line (`page-rank-key` item 2) stays at the top of the queue.
- Gain: the first row is always the item that stops the most work, whether you have seen it or not. Loss: an item you have not seen can sit below one you have.
- Departs from: `page.html` `sorted()` `part()`: "an arrival after load comes first, then new items before seen ones". Owner grant: yes (skill `waiting-page`, "The database", `rank`: "Inside a tier, new items come first, then seen ones").
- Hide: "Hide what matters most".

## 8. Today's order (hide: "Hide today's order"), `#order-today`

- `sorted()` as it is: arrivals first, then new before seen, then the tier keys. In the sample, the new group (No. 399 and No. 401) sits above No. 412.
- Gain: no change to build or to the skill. Loss: the first row is the newest item, not the item that matters most. This is what the owner asked to change (19:22 CST Dec 6).

## 9. One ranked list (hide: "Hide one ranked list"), `#order-ranked`

- No tier heads. The page writer's `rank` orders the whole queue. Each row shows its tier by shape only. An unranked item goes last.
- Gain: one person's judgement sets one order, and a deadline task can sit above a light Blocking item. Loss: a Blocking item can sit below a calm one when the writer is stale. The order is only as fresh as the writer's last wake.
- Departs from: `sorted()` keys and SKILL.md "`rank` never moves an item to another tier". Owner grant: yes.

## 10. Next, not auto-advance (pick), state `picked`, element `next412`

- After a pick, the ready line turns green and "Next" fills. It has one name, "Next", at both sizes. The page never moves on by itself. On Mac, Next sits beside the ready line. On a phone, it sits in the bar.
- One Send still sends every ready item, as the `.bar` does today. The queue marks each ready row with an accent diamond.
- Gain: a pick never changes the screen under the pointer (ux-answer-at-press). Loss: one more press per item.
- Other choice, not drawn: auto-advance after a pick. It is faster, but a misclick moves you away from the pick.

## 11. After Send: the next item takes the slot (pick), state `sent`

- The stamp and Undo show above the bar, as today. The sent row leaves the queue for Answered, whose count goes up by one. The next open item opens in the question area, as `SENT_MOVE` "sink" does today.
- An item that arrives after load never replaces the open card. It lands in the queue with the new mark.

## 12. A group is one stop (pick), state `group`, element `group399`

- A group row in the queue is one dashed frame (as `.pairchips`). Opening it shows the group head (`title`, `why`), one stake, and every member's card in full, with one Next for the whole group.
- Gain: related answers are given together. Loss: a group of three is long.

## 13. Phone: queue sheet (pick), state `queue`, toolbar `#phone-sheet`, focus `#framePhone`

- The bar holds "1 of 7" (it opens the queue as a bottom sheet), Next and Send, all in thumb reach (ux-thumb-zone). The sheet holds the same queue as on the Mac.
- Gain: the question keeps the full width. Loss: the queue is one press away.

## 14. Phone: queue strip (hide: "Hide queue strip"), `#phone-strip`, `&p=strip`

- A sticky strip of number chips under the tabs, with each tier's shape. It scrolls sideways inside its own box. The page does not scroll sideways.
- Gain: the queue is always in view, as the direction asks. Loss: numbers only, with no names, so a chip means little until you press it.

## 15. Answered, Arbiter rulings, Parked by you and Ask, at the foot of the queue (pick)

- Each is a closed disclosure with a count. A row in it opens that item, ruling or ask thread in the question area.
- Departs from: `page.html` sections after the tiers (Answered, Arbiter rulings, Parked by you, the Ask box). Owner grant: yes (SKILL.md "Answered", "sits in the Answered section, after the open tiers").

## 16. Empty and failed (pick), states `empty`, `failed`

- Empty: "Nothing waits on you. A new question shows here when a session asks one." Its one control is "Write an ask". With no data, the filters are hidden (ux-unknown-is-not-empty).
- Failed: "The page could not read the items, so it cannot tell what waits on you." Its one control is "Try again". It never shows zero.

## Every field stays reachable

From the `itemFields` block (`page.html`, line 1101 on main):

| Where | Fields |
|---|---|
| Visible on the card | `n`, `kind` (head row label for screen readers), `title`, `holds` (one line), `by`, `minutes`, `repo` (when not this repo), `options` (with `label`, `how`, `gain`, `lose`, `design`, `links`, `note`, `differs`, `widens`), `recommended` / `pick`, `why`, `multi`, `ranked`, `look`, `designs`, `steps`, `links`, `command`, `lane` and `waits` (head row, as today) |
| One line, opens in place | `lastAnswer`, `reply`, `replied` (its "New reply" mark stays in the head row) |
| In the queue row | `n`, `short`, `stops` (count), `by`, `rank` (order), `group` (frame), `added` (the new mark) |
| In Details | `context`, `stops` (list), `rankWhy`, `alone`, `group` mates, `ref`, `owner`, `repo`, `home`, `added`, `port` (the Departs from line in context) |
| In the foot of the queue | `status` / `closed` / `dismissed` (Answered and read state), `arbiter`, `ruled` |
| Not drawn today, unchanged | `id`, `holdsLane`, `stands`, `shown`, `checked_with` |

## Builder must know

- Every write is in `page.html`. The skill text that items 1, 7, 9 and 15 change is in `skills/waiting-page/SKILL.md`. Both are outside this designer's scope.
- `recLine` goes away. Its `why` moves into `optCard`, on the first starred option.
- The ready mark is a diamond and the new mark is a filled dot. No tier uses either shape, so each icon keeps one meaning (ux-one-plain-name). Today's tier shapes stay as they are.
- `label_once.py` on the shoot output printed nothing. It read the harness document, not the srcdoc screen, so the screen's labels are unmeasured.

## Critique (impeccable, degraded: single context, no sub-agent tool)

The detector printed `[]`, but that result is unknown, not clean. The screen's CSS sits in a `<script type="text/plain">` block, and its markup is built in srcdoc, so the detector most likely read only the harness.

Fixed:
- The queue and the card overflowed sideways at 390 px. Their grid columns now use `minmax(0, 1fr)`.
- The ready mark (a filled square) matched the Blocking shape, and the new mark (a ring) matched the Whenever shape. They are now a diamond and a dot.
- The queue's key took five lines. It is now one sentence.
- The task's command lines carried machine-style copy. They now read "Mac command" and "PowerShell command".
- "Recommended" showed on every starred card. It now shows once per screen.
- Next had two names, "Next question" and "Next". It is now "Next" everywhere.
- The queue-foot tag said "Today:" for a new placement. It now says "New:".
- The stake-in-Details choice and "Hide what matters most" had no control. Both now have one.

Open:
- At 1280 px, Answered, Arbiter rulings and Parked sit below the queue's first screen. They are reachable, but only by scrolling.
- On a phone, a cut stake can hide the end of the `holds` sentence (item 3).
- There are no keyboard shortcuts for Next or Previous. This is unmeasured need. A power user moves through the queue by Tab or pointer.
