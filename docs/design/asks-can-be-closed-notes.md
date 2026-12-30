# Waiting page, step asks-can-be-closed: "That answers it" on an ask (design notes)

Mockup: `docs/design/asks-can-be-closed.html`. Screen: the Ask area of `skills/waiting-page/page.html` at main b56a04a52.
Its CSS is copied whole into the mockup. Only `#newcss` is new, and it uses page tokens only.
Owner, 14:34 CST Dec 26, 2026: "I need a "that answers it" type setup here just like other areas else all I can do here is just
fold it doesn't seem like theres a way to dismiss from here?"
Deep links: `#s=page|opened|writing|pressed|unread|failed|returned|unsent|next-load|today`, options
`#s=row-under|row-beside|words-read|words-closed`, with `&w=all|390|1280`, `&t=light|dark`, `&lab=off`, `&hide=<state>,...`.
Sizes: 390 and 1280, from the brief (`layout.py devices` prints `unknown`). Themes: light and dark.
Not drawn: the Questions list and the send bar. They do not change, except the counts in item 3.

## 1. The press, on an ask with a reply

Owner, 21:06 CST Dec 27, 2026: "I get "that answers it" option for questoins i've never heard back from you yet on". An ask
whose thread holds no reply draws no press.

- What: one press, "That answers it", the words of the kept question (`keptBackEls`). Its name for a screen reader adds the ask's words.
  - Answered and open: beside Reply, filled, as on the kept question. Mark unread stays after it on a read ask.
  - No reply yet: no press.
  - Folded, routed to one line, or folded with his own reply waiting: beside the row, quiet. It is a sibling of the row button, never inside it.
- Gain: one press takes any ask off the list, with no need to open it. Loss: each waiting card grows by one button row.
- While his reply box is open, its Close and Send reply take the foot, as today. The press is back after Close.
- Where the page takes no sends (`noSends`), the press is absent.
- Departs from: `askReplyEnd`, which `askItem` leaves out on an ask with no answer; and `askItem`, whose folded row has no side press. Not blocking.

## 2. Where the press sits on a folded ask

- Under the row, with the row in its phone shape, where the Ask list is narrower than 720px. Beside "Show answer" from 720px.
  So the ask's words keep 170px or more at every width.
- Departs from: the mockup's rule at 521px, which left the words a few pixels up to about 961px.

## 3. What it stores. Owner grant: yes

- What: today's read mark, `dismissed` (ISO time) on the thread's root ask, with `update` (`writeRead`). No new field. The owner's words and
  every reply stay in the store.
- The time: with no record waiting, the press writes the time now, as opening a reply does. With a record waiting, it writes the thread's
  newest `at` or `answered`.
- The rule: a thread is off the list when `dismissed` is at or after every `answered` in it, and, while a record waits, only when `dismissed`
  equals that newest time. So a mark made by opening a reply closes no waiting thread.
- A record that has a reply and whose `at` equals `dismissed` waited at the press. The thread shows, though the reply has no `answered` or an
  earlier one. "New replies" reads the same rule, except it drops a row whose `answered` is earlier than the ask's `at`.
- The spec sentence this changes is in SKILL.md, "The database".
- Gain: a waiting ask can leave. A later reply, his or a session's, is newer than the mark, so it brings the thread back.
- Loss: a reply he sends on one device just before he opens the same ask on another can stay hidden until its answer lands.
- The session is not told, and may still answer (`reference/routing-and-sessions.md`: a record with `dismissed` is answered as any other).
- The Ask count, the Ask button's count, the rail's Ask row and the line on an item's card leave out an ask that is off the list.
- Opening an answered ask still marks it read and keeps it in place, as today. Only the press takes it off at once.

## 4. After the press, and the way back

- What (`#s=pressed`): today's `.askc.dropped` line, in the ask's place: "Marked read. <ask>" with Mark unread. It stays until the next load, then
  it is off the page (`#s=next-load`). An ask that waits adds "It comes back if a reply lands."
- Mark unread (`#s=unread`): the ask is back as it was, in its place, with today's line "Marked unread. It stays on the list."
- Pick "Words after: Marked read" (`#s=words-read`, focus `#row-wait`): the page's own words. Gain: nothing to learn. Loss: on an ask with no reply,
  "Marked read" is not quite what he did.
- Option "Words after: Closed" (`#s=words-closed`, focus `#row-wait`): "Closed." with Reopen, near the kept question's receipt "No. 5 is closed."
  Gain: true for every ask. Loss: one stored mark gets two names on the page. Departs from: `restoreBtn` and `markRowLine`. Not blocking.
- No way back after the next load, as today for a read ask. The words are only in the store then.

## 5. A failed save

- What (`#s=failed`): today's words, "Not marked read (<code>). It stays on the list.", above the buttons on an open card and under a folded one.
  The press stays on and tries again. While the save runs (`#s=writing`) it reads "Marking…" in the same box.

## 6. A reply that lands after

- What (`#s=returned`): the thread is back under "New reply", with the press again. An open card says why: "You marked this read Dec 26, 13:50 CST.
  This reply landed after." A folded one shows its new answer line, as today.
- The sentence shows when an answer in the thread is later than `dismissed`, or waited at the press. His own reply that waits never draws it.
  It names the time only where `dismissed` is not a record's own time, since the press on a waiting ask does not store when he pressed.
- Gain: he knows why the ask is back. Loss: one more line on that card.
- When the reply lands on an open page, the thread takes the place of its Marked read line.

## 7. A reply typed and not sent

- What (`#s=unsent`): the line keeps his words, "Not sent: …" (`heldWords`), and stays at the next load until he sends or clears them. Mark unread
  brings back the ask, and Reply opens his words.
- Departs from: `renderAskList`, which keeps such a thread only where no send is taken. The strip "New replies" keeps such a row already. Not blocking.

## 8. For the builder

- `askDismissed`: the rule in item 3. `askWaiting`: leave out threads that are off the list. `writeDismissed` returns on a thread that waits: keep that
  for an open (`opened`), drop it for the press.
- `askState.gone[k]` gains a mark that the press made it, so a thread read by opening keeps its card and a pressed one draws the line.
- `renderAskList`, `shown`: drop the `askWaitsIn` test, and keep a thread with unsent words. A newer answer clears `gone[k]`.
- Ids: `#close-<root id>` for the press, `#row-<root id>` for the line. After the press, focus goes to the line; after a failure, it stays on the press;
  after Mark unread, it goes to the press.
- While the 8-second Undo of a reply counts in that thread, or its send runs, the press is off and says "Off until Undo ends.", so the Undo
  stays in reach. Add the press to `SENDS`.
- A press made while the write of an open is under way takes over that write. The press keeps its width while it reads "Marking…".
- SKILL.md, "The database" (`asks/<id>`), and `routing-and-sessions.md`: say that the press also writes `dismissed`, on a waiting ask too.
- Tests: each kind of ask pressed, a failed save, the count, a reply landing after, his own later reply, Mark unread, and unsent words at a load.

## Checked

- `shoot`, 14 states at 390 and 1280, light and dark: no sideways scroll, no part past the edge, no two buttons overlap, and new text is 4.5:1 or more.
  Each new press is 44 px or taller. Every ask has the press or its line. The check went red on a broken copy (a 20 px, pale press).
- Not run: `check_designs.mjs`, which reads a live waiting-page item. Run it when the two options are posted.
- impeccable critique in one context (no tool to start an agent; no snapshot). The detector found nothing, but it does not read the drawn screen.
  Fixed: the phone row cut the words and the home; a waiting ask's line did not say what brings it back; the rule over a waiting reply stopped short
  of the card's edge; a gap before the press on a new-reply row at 1280.
- Left as today: the store's code in the failure line, and Fold at 38 px wide.
