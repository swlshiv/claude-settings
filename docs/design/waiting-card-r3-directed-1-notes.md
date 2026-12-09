# Question card as one stream: notes

Designer kind: directed. Direction: conversation first. Mockup: `waiting-card-r3-directed-1.html`.
Prior work: the merged mockup `waiting-card-final.html` at commit 7553e9e2e3 (version 8). It is cited below as
"merged", with its function or class.

Deep links: `#s=open|details|picked|comment|none|park|sent-comment|sent-pick`, plus `&t=light|dark`.
To swap a design option: `&pick=rows`, `&facts=shown` or `&fold=off`. The page also has a press control for each one.

Height of card 912 at 1456 px, dark, with Details closed: merged about 700 px. This mockup is about 900 px with older
messages folded (the default), and about 1050 px with every message shown.

1. **The card is one stream.** Triage's question post comes first. It holds the background, Read more and the choices.
   Each message follows in time order. Your reply place comes last. A spine and an avatar lane join the stream. On a
   wide card, a message puts who and when in a lane beside its text, as today's thread does (merged `threadHtml`).
   - Gain: the card reads like the comments board between you and triage, as the owner asked. The question sits
     above its choices. One place answers and comments.
   - Loss: the card is about 200 px taller than today's (see the heights above). Most of that is the choice rows and
     the answer chips, not empty space.
   - Pick: the stream.
   - Departs from: merged `rowBlock`, which stacks the background, facts, options, the None/Park foot and the thread as
     separate blocks, with the thread below the options.

2. **Whose turn, in the header.** "Your turn" is a filled ball. "Triage's turn" is a hollow ball. The word shows once
   per page for each kind (`ux-label-once`). After that, only the ball shows, with words for screen readers. The turn
   comes from the last message, or from a comment that you sent and triage has not answered.
   - Gain: the ball tells you which cards are yours to act on.
   - Loss: a builder must derive the turn, a new rule on the page. A card after the first of its kind shows only the
     ball.
   - Pick: show it.
   - Departs from: merged `.newrep` "New reply" chip in the header meta. Item 10 moves "New reply" into the stream.

3. **Pick in the reply place** (design option; the other option is "Pick in the choice rows").
   - Reply place (default): the answer is one radiogroup of chips in the reply box: A, B, C, then None of these. Each
     chip carries its full label. The recommended chip carries a star. The choice rows in the question post are for
     reading only.
     - Gain: picking is one act in the stream, next to the text box. On a phone it is in thumb reach (`ux-thumb-zone`).
     - Loss: on a wide screen you read the gain and loss up in the post and press down in the reply place.
   - Choice rows: the rows become the radios, and None of these is a last row. The reply place keeps only the text box.
     - Gain: you press where you read.
     - Loss: on a phone the pick sits far above the text box.
   - Pick: the reply place. Item 5 restates the loss you accept at the press.
   - Departs from: merged `options()`, where the rows are the radios. Only one control holds the value in either option.

4. **A message with no pick is a comment, and it is triage's turn next.** Owner grant: yes.
   - Gain: it matches the owner's ruling ("the ball is in AI's court to respond").
   - Loss: none on the screen. The data rule must change.
   - Pick: comment.
   - Departs from: `skills/waiting-page/SKILL.md`, "The database", `answers/<id>`: "A note typed with no option picked
     is the same answer: `choice: "none"` plus the note." A builder changes that rule and the answer the page writes.

5. **The status line says what the reply adds to Send, and whose turn follows.** Examples: "Adds your comment to Send.
   Then it is triage's turn; 912 stays open." and "Adds C, Merge alone, with a lock, to Send. That answers 912; the
   batch runner merges next. You accept: a crashed session holds the lock until it expires." None of these with no
   note gives a red line and a red edge on the reply box. Park says that the item leaves the list.
   - Gain: you see the effect and the cost before Send.
   - Loss: the line is longer than "Ready: C".
   - Pick: show it.
   - Departs from: merged `readyOf`, which shows "Ready:" or "Not ready:".

6. **Facts under Read more** (design option; the other option is "Facts always shown"). The 4 facts (Waiting on,
   Changes, Answer goes to, First because) sit in a 2-column list under Read more, with the 3 more paragraphs.
   - Gain: the card stays short.
   - Loss: you need a press to see who acts next.
   - Pick: under Read more. This is today's behaviour: merged `.facts` is hidden until Details.

7. **Older messages folded** (design option; the other option is "Every message shown").
   - Folded (default): a thread of more than 3 messages shows the last 2 and one "Show 2 earlier messages" press.
     This is today's rule (merged `threadHtml`).
     - Gain: about 150 px less at 1456 px.
     - Loss: you press to read the start of the conversation.
   - Every message shown:
     - Gain: you read the whole conversation in order.
     - Loss: the card grows with each message.
   - Pick: folded. The height measure decided it: the card is still taller than today's.

8. **Choices are ruled rows.** On a wide screen each row is key, choice, gain, loss. Below 40rem of message width,
   the gain and the loss go under the choice. The recommended row adds its reason under the row.
   - Gain: you compare gains down one column and losses down another. There is one layout at every option count.
   - Loss: the choice column is narrower than in today's columns.
   - Pick: rows.
   - Departs from: merged `options()`, which puts the options side by side at 42rem and up (subgrid).

9. **Recommended.** The word, its star and its reason show once, on the recommended row. The chip in the reply place
   shows the star only. Nothing is preselected.
   - Gain: the mark and its reason are visible without a press.
   - Loss: the chip's star has no word, so it depends on the row above.
   - Pick: keep. This is today's behaviour (merged `.rec`, `.c-why`).

10. **New reply is a line in the stream**, placed before the first unread message.
    - Gain: it shows which message is new, not only that one is.
    - Loss: it does not show in the card header, so the turn ball carries the cue there.
    - Pick: the line.
    - Departs from: merged `.newrep` chip.

11. **Avatars are glyphs, not letters.** Triage is a filled tile with a sort glyph. You are an outlined person glyph.
    - Gain: an avatar never reads as an option key A, B or C.
    - Loss: a glyph needs the name beside it to be read.
    - Pick: glyphs, with the name always beside them.

12. **None of these is a dashed chip in the answer group. Park is a dashed button at the end of the reply place.**
    - Gain: both stay reachable, in the one place you answer.
    - Loss: Park sits away from the choices.
    - Pick: keep.
    - Departs from: merged `.foot`, a separate row of two dashed buttons under the options.

13. **The header has two lines.** Line 1: the number, the question and the turn. Line 2: what it stops, in the tier
    colour. "asked 1 day ago" moves to the question post's who line.
    - Gain: less header, and the age sits where it is true.
    - Loss: the age is no longer in the header for a quick scan.
    - Pick: two lines.
    - Departs from: merged `.meta`, which held the stake, New reply and the age.

14. **Sent states.** A sent comment, or None of these with a note, shows as your newest message. Then a dashed triage
    row says "replies at its next wake", and the header turns to triage's turn. A sent pick or Park shows as your
    message with the chip and any note, then its state and Undo. The card's sink to Answered stays as it is
    (`SENT_MOVE`, "sink").
    - Gain: "picking is one act in the stream" is visible after Send too.
    - Loss: none known.
    - Pick: show all four.

15. **The tier bar is a 4 px left border**, not an inset shadow.
    - Gain: forced-colours mode keeps it (`ux-forced-colors-hold`).
    - Loss: none on screen.
    - Pick: border.
    - Departs from: merged `.rb.holds` `box-shadow`.

16. **The page keeps one Send.** The reply place is a draft. The page's Send bar (merged `.sendbar`) sends it, with
    its 8-second Undo. It is drawn as "Today".
    - Gain: many answers go in one Send, as today.
    - Loss: the reply place has no Send of its own, unlike a chat box.
    - Pick: one Send.

17. **Data the stream needs (for a builder).** An item stores one `reply` and a `lastAnswer` today (SKILL.md "The
    database"; `itemFields` in `page.html`). It has no list of messages. The stream needs one: a list of
    `{who, at, text}` on the item, or the page's comment threads. The merged mockup's `thread` sample field is not
    in `itemFields`. Owner grant: yes, because it adds an item field.
    - Gain: the stream can show every message.
    - Loss: a new field, and its guard and writer rules.
    - Pick: an item field.

## Sample clash

The brief gives "Asked 1 day ago", and the first message is from Dec 6. Today is Dec 9 in the sample. The mockup prints
the brief's words and adds no time of its own.

## Checks

`label_once.py` on the 1456 dark and 390 light renders flags "gain", "loss", "triage" and "you". "Gain" and "loss" are
hidden screen-reader labels, as in the merged mockup. "Triage" and "you" name who wrote each message, which is data.
All four pass.
