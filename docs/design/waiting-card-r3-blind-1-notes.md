# Waiting question card: blind designer notes

Designer kind: blind. Designer: waiting-card-r3-blind-1. Mockup: `waiting-card-r3-blind-1.html`.

I saw no current screen, spec, token file or other mockup. Every value comes from the house
token file, or is my own pick where it gives none. Each item below says what it is, the gain,
the loss and my pick. Each option the page draws has a control that hides it: the × beside each
concept in the control bar, and the × on each dashed "New:" label.

There are no "Today:" labels. A blind designer has no current screen to label, so every labelled
part is "New:". For the same reason no item cites today's file and symbol, and no item has a
"Departs from:" line.

Deep links (open the file, then add the hash): `#c=queue|court|both`, `s=<state>`,
`d=desktop|phone`, `t=dark|light`. The states are `yours`, `expanded`, `pick`, `none`, `triage`,
`long`, `picked`, `parked`, `unknown`, `loading`, `failed` and `empty`. Focus ids for the waiting
page: `concept-queue` and `concept-court`.

## 1. Structure: Queue or Court

- **Queue** (`#c=queue`): one list of one-line rows. One question is open at a time, in place.
  The open question puts its reading part on the left and the conversation with the answer box
  on the right. Keys move and act.
  - Gain: a familiar shape. It is the fastest with keys, and the closed rows are 44 px, so many
    questions fit on one screen.
  - Loss: whose turn it is shows only as a small ball on each row. The conversation is hidden
    until the row is opened.
- **Court** (`#c=court`), the bold one: each question is a rally across a net. Your side is on
  the left, the question is in the middle, and triage's side is on the right. Each message sits
  on its writer's side, one level below the last, so the exchange reads as a zigzag. The side
  that owes the next move is lit, with a wash and a 4 px top bar in its colour. So a scan down
  the left edge shows every question waiting on you, even on closed rows.
  - Gain: whose turn it is becomes where the colour is, which is what the owner asked for ("the
    ball is in AI's court"). It uses the 1460 px width, so the conversation sits beside the
    question and adds no height.
  - Loss: the middle column is narrower, at about 720 px. The structure is new, so it must be
    learned. Each message renders a hidden copy on the other side to keep the zigzag level,
    which doubles the message nodes.
- Pick: **Court** on the desktop. Both concepts become the same single column on the phone.
- Owner grant: yes. It sets the page's structure, and a blind designer cannot tell whether that
  changes the spec.

## 2. Turn mark: a ball

A filled amber ball means it is your turn. A hollow blue ring means it is triage's turn. A dashed
grey ring means the turn is not known. The words "Your turn" and "Triage's turn" show once, in the
legend or the court header, with counts. On the phone, Court hides its header, and the tab bar carries
the words and counts instead. Every other place shows the turn by shape and colour only (rule
`ux-label-once`, a label shows once per screen). `label_once` passes on each single-concept shot.
Its one hit is "Questions" in the `c=both` view, which draws two screens on one page.
- Gain: one glance gives the turn, and shape tells it apart without colour.
- Loss: a new reader needs the legend once.
- Pick: keep. Hide control: "New: turn ball".

## 3. One answer box for every answer

Pick, None of these, Park and a message all leave through one Send button. The button names its
act: "Send pick", "Send none of these", "Park for later", or "Send to triage" (blue, because the
ball moves to triage). A message with no pick is a question. The box says so in one line, and
after the send the message carries "Sent. Triage answers next." This follows the owner's words
that a message with no pick puts the ball in AI's court. A pick or None of these can carry a
note.
- None of these is sent as a message. It opens with "None of these.", the question stays open, and
  the ball goes to triage, the same as any message with no pick. It never closes the question.
- The draft must survive closing the question, switching tabs and leaving the page (rule
  `ux-keep-what-was-made`). The mockup keeps it while the page is open. The build must store it.
- Gain: there is one place to act, so a pick with a comment needs no second act. The send label
  says what will happen before the press.
- Loss: a pick takes two presses (choose, then send), not one.
- Pick: keep. Hide control: "New: one box for every answer".
- Send stays disabled until there is a pick, None of these, Park or text. Its reason is the
  visible line above the text box, tied to the button with `aria-describedby`, so the reason
  shows on focus as well as on hover (rule `ux-control-earns-place`).

## 4. Choices side by side

On a wide box, the choices sit in three columns. A subgrid lines up the rows: name, what it
does, gain (+), loss (−), and Why. The words "gain" and "lose" show once, under the grid. The
recommended choice has a heavier border, a "Recommended" tag on its edge, and its reason as the
last row. On the phone, and in any box under 600 px, the choices stack as rows. Each column's name
is its radio button, so no "Pick" word repeats.
- Gain: you compare gain against gain and loss against loss on one line.
- Loss: three narrow columns wrap long names to two lines.
- Pick: keep. Hide control: "New: choices side by side".

## 5. Background: first paragraph, then read more in place

The first paragraph shows, in a reading serif. "Read 3 more paragraphs" opens the rest in
place, with no jump.
- Gain: you understand the question briefly by default, and in full with one press.
- Loss: the rest is one press away.
- Pick: keep. State `s=expanded` shows it open.

## 6. Facts as a two-by-two grid

The facts are Waiting, Changes, Answer goes to, and Listed first. They sit in four columns on a
wide box and two on the phone.
- Gain: the four facts take two lines.
- Loss: the "Waiting" fact repeats part of the stop line.
- Pick: keep. Hide control: "New: facts grid".

## 7. "Answer goes to: Step merge-queue" shows a record name

This is machine text on the face of the card. The house guidance `ux-machine-text-hidden` puts it
behind a disclosure.
- Show it: the owner reads step names daily, and it tells him where the ruling lands.
- Hide it: the card is cleaner, but the place is one press away.
- Pick: show it, because the owner is the only reader.
- Owner grant: yes. It departs from the house guidance.

## 8. Conversation length

Queue shows the last two messages, with "Show 2 earlier messages" above them. Court shows every
message, because the zigzag sits beside the question and adds no height. State `s=long` shows a
three-paragraph reply holding in both concepts.
- Gain: Queue stays short. Court never hides context.
- Loss: in Queue, an older message needs one press. In Court, a very long thread grows taller than
  the question.
- Pick: as drawn. If a Court thread outgrows the question, collapse the oldest messages the same
  way Queue does.

## 9. After an answer: a stub in place, with Undo

A sent pick leaves a one-line stub in the question's slot: "Answered: <choice>", the time, and
Undo. The next question takes the slot under it, and the item joins Answered. Park does the
same with Unpark, and it says the lanes stay stopped. This follows `ux-order-holds-still` (a row
may leave, and the next takes its slot) and `ux-answer-at-press` (the answer shows where you
pressed).
- Gain: you see your act land, and one press undoes a wrong pick.
- Loss: the stub uses one line until it leaves.
- Pick: keep. Hide control: "New: answer stub with Undo".

## 10. Keys (Queue)

`j` and `k` move. `1` to `3` pick. `n` is None of these, `p` is Park, `r` writes, and ⌘↵ sends.
Court has `j` for the next question in your court.
- Gain: you can answer a run of questions without the mouse.
- Loss: the key line costs header width. It is hidden on the phone.
- Pick: keep. Hide control: "New: keys".

## 11. Separation between questions

In Queue, the open question has a 4 px rule down its left edge and space above and below it.
Closed rows are 44 px, with a hairline between them. In Court, a 3 px rule runs between rallies,
and each number is set large at the start of its title.
- Gain: you see where one question ends without empty space between them.
- Loss: the rules add a little visual weight.
- Pick: keep.

## 12. States

The page draws these states:
- your turn
- read in full
- choice picked
- none of these, with a note
- triage's turn: you asked, so the ball moved
- long reply
- answer sent
- parked
- turn unknown: the conversation read failed, so neither side is lit and the ball is a dashed ring
- loading: rows keep their size
- read failed: a plain sentence, Try again, and the server's words behind a disclosure
- empty: one sentence and "Write to triage"

These follow `ux-unknown-is-not-empty`. None of them has a hide control, because each is a state
the build must handle.

## 13. Phone (390 px)

On the phone, a bottom tab bar holds Open, Parked and Answered in Queue, and Your court, Triage's
court and Parked in Court. The answer box docks above the tab bar, in thumb reach. The question
reads first, then the conversation as a chat: yours on the left and triage's on the right, the
same sides as the desktop. The answer box is a direct child of the open question, so it stays
docked while any part of that question is on screen, including while you read or pick.

The brief gives no phone height, so I set none. Shots are full length, so the docking cannot be
seen in a shot. Its check stays unknown until it runs on a phone.
- Pick: keep.

## 14. Theme and type

- Themes: dark and light, set by `data-theme` on the root. With no `t=` in the hash, the page
  follows `prefers-color-scheme`.
- Colour roles:
  - surface: slate
  - your turn: amber
  - triage's turn: periwinkle
  - stop and loss: red
- Type: the system font for all chrome, which is the house rule. The question title and the
  background prose use the system serif (`ui-serif`), so the question reads as a brief and the
  controls read as tools.
- Size and space: type sizes are in rem. Spacing is on the 4 px step, and the corner radius is
  8 px.

## 15. Forced colours

Forced colours remove backgrounds and shadows. So in forced-colors mode:
- your-turn ball, picked radio dot and stop mark: a system colour, through
  `forced-color-adjust: none`
- Court's lit side: a real 4 px top border in Highlight
- picked choice and new message: Highlight borders

This covers rule `ux-forced-colors-hold`. `shoot` cannot emulate forced colours, so the check is
unknown until it runs in Playwright with `forcedColors: 'active'`.

## 16. Navigation in the mockup

- Queue: a row head opens its question and closes the one that was open. After a send or a park,
  the next question opens in the same place.
- Court: Open and Close toggle a neighbour.
- Read failed and Turn unknown: Try again reloads the page.
- Empty: Write to triage opens a message box.
- Not wired: the tab bars, and Court's `j`.

## 17. Build note: the page frame reads its box

In the mockup, the phone and desktop frames switch with container queries on the frame, so
both can show on one page. The product should switch the tab bar and the court columns with a
screen breakpoint, which `layout.md` allows for the page frame. The card's own parts (choices and
facts) should keep their container queries.
