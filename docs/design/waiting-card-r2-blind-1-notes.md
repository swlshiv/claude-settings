# waiting-card-r2-blind-1: notes

Designer kind: blind. Mockup: `waiting-card-r2-blind-1.html` in this folder. It opens from disk with no
network. Every figure, name, date, command and link on it is sample data.

As a blind designer I did not see the current screen. So the mockup has no dashed "Today:" labels and
these notes have no "Departs from:" lines. Every part is marked "New:". A reviewer who knows today's
screen should mark which parts already exist.

## Deep links

Add the hash to the file's address. Keys: `c` concept (`sheet`, `board`), `d` device (`phone`; desktop
is the default), `t` theme (`light`, `dark`; the system theme is the default), `n=30` busy day, `s` state,
`open` item id, `tab=answered` (phone), `ann=0` hides the New labels, `hide` hides a concept.

| View | Hash |
|---|---|
| Sheet, first screen | `#c=sheet` |
| Sheet, busy day, picks made | `#c=sheet&n=30&s=drafted` |
| Sheet, a question open (code in the background) | `#c=sheet&open=q2` |
| Sheet, a chore open | `#c=sheet&open=q5` |
| Line board, first screen | `#c=board` |
| Line board, busy day | `#c=board&n=30` |
| Line board, picture options and an earlier note | `#c=board&open=q3` |
| Phone, Sheet | `#c=sheet&d=phone` |
| Phone, Line board, a question open | `#c=board&d=phone&open=q2&n=30` |
| States | `s=loading`, `s=failed`, `s=unknown`, `s=empty`, `s=drafted`, `s=sent`, `s=sendfail` |
| Dark | add `&t=dark` |
| Item 6, the other way: no chip on phone rows | `#c=sheet&d=phone&o6=nochip` |
| Item 10, the other way: command behind a disclosure | `#c=sheet&open=q5&o10=disclose` |

Focus ids for the page writer: `concept-sheet` and `concept-board` (the screen of each concept), and
`pick-sheet` and `pick-board` (the concept buttons in the mockup bar).

Sizes: the brief gives no desktop width and no phone height. Desktop is drawn fluid and checked at 1280
and 1440 px. Phone is drawn at 390 px wide, and its frame grows with the page.

## Choices

1. **Concept: Sheet.** One dense table. Rows are grouped by urgency: blocks work, has a deadline, can
   wait. Each row shows the title, the one-sentence problem, the stream, what it stops or its due time,
   and the options as chips. You can pick in the row without opening it. A click opens the full question
   in place, under its row, at full width. Keys: `j` `k` move, `o` opens, `1` to `4` pick, `s` sends.
   Gain: the most questions in one look (8 rows and their group headers on a 1280 by 900 screen, above the send tray). It answers the
   "sheet look" ask directly. Loss: rows treat each question alone, so the stopped work is a column,
   not a shape. Hide it with the x beside "Sheet" in the mockup bar. Pick: keep.
2. **Concept: Line board (the bold one).** One line per work stream, drawn like a transit line. Each
   question or chore is a stop on its line, ordered with the stops that block first. The line ends at a
   bar that names the work it stops ("Release 2.4, 3 pieces wait"). Picking turns a stop green with a
   tick, and its segment of the line turns green. Send says how many streams start again. A press on a
   stop opens it under its line, at full width, with Previous stop and Next stop. Arrow keys move along
   a line and between lines. On a phone the line runs down the screen, and an open question keeps a
   small strip of its line on top for moving between stops. Gain: you see which work is stuck and what
   one answer frees. A busy day (30) fits in about two screens, because streams sit two across. Loss:
   a new structure to learn. Each title is cut to two lines, so the options stay hidden until you open
   a stop. Hide it with the x beside "Line board". Pick: keep, and show it to the owner beside Sheet.
3. **Question order inside the reader.** Title, then the problem sentence, then the full background
   (lists and code shown in full), then "It rests on" and "Stays stopped until you answer", then your
   earlier note and its reply, then the options. The other way: the brief's order, background before
   the problem sentence. Gain: you know what is being asked before the long text. Loss: the problem is
   read before its context. Pick: problem first.
4. **Options side by side on desktop, stacked on a phone.** All options sit below the question, never
   beside it. On desktop they sit in up to three columns, so you can compare gain and loss across a row.
   Gain: easy to compare. Loss: long option text makes tall cards. The other way: always one column.
   Pick: side by side.
5. **Pick in the row (Sheet).** Chips with each option's name. A star marks the recommended one.
   Gain: a known question takes one press. Loss: you can answer without reading the background. The
   other way: rows only open the question. Pick: keep the chips.
6. **Phone rows show one chip only: the recommended pick.** Gain: one tap with one hand. Loss: it is
   the easiest way to answer unread. The other way: no chip on phone rows, drawn with "Notes item 6" in the
   mockup bar. Pick: keep. **Owner grant:
   yes**, because it makes accepting a recommendation a one-tap act.
7. **One send for many answers.** A pick is held on the screen until Send. The tray at the bottom lists
   each held pick, each with an x to remove it. Send sends them all, and the answer shows at the
   button: "Sent 3. 7 left." The sent rows sink to Answered, and the rest keep their order. Gain: decide
   several, send once, see what is left. Loss: a pick left unsent does nothing. The tray shows it. Pick:
   keep.
8. **Urgency by shape and colour, words once.** A filled mark blocks work, a half-filled mark has a
   deadline, and a hollow mark can wait. A circle is a question and a square is a chore. A green tick is
   a pick not yet sent. Each word shows once: Sheet uses group headers, and Line board uses one legend.
   The label-once check passes. The only repeats are stream names in data columns. Gain: less text.
   Loss: a new reader learns six marks. Pick: keep.
9. **Answered can be reopened and changed.** Opening an answered item shows your sent pick checked.
   A different pick goes into the tray as "Change: <title>" and goes out with the next Send. Pick: keep.
10. **A chore's command shows in clear, with Copy.** House guidance `ux-machine-text-hidden` hides
    machine text behind a disclosure. A command to copy is the content of the chore, so hiding it costs
    a press and hides what will run. The other way: the command behind a "Show the command"
    disclosure, with Copy outside it, drawn with "Notes item 10" in the mockup bar. Gain: you see what you will run. Loss: it departs from the house
    guidance. Pick: show in clear. **Owner grant: yes**, because it sets how the guidance applies.
11. **A chore's Mark done shows its minutes in the row: an empty box and "5 min".** The box fills
    with a tick once marked. Gain: the time cost is visible in the dense view. Loss: a box with minutes
    is less plain than the words "Mark done". The other way: a plain "Mark done" button, with the
    minutes in the stops column. Pick: keep, and test it.
18. **Sent items have their own mark**: a grey filled circle with a tick. They do not reuse the hollow
    can-wait mark, so each mark has one meaning (`ux-one-plain-name`). Pick: keep.
12. **Send is never hidden.** With nothing picked it shows as off. On hover or focus it says "Pick an
    answer first." Pick: keep.
13. **Fonts.** The screen uses the system font. Long background text uses the system serif
    (`ui-serif`), and code uses the system monospace. Gain: long text reads like a document, not a
    form. Loss: two families. Pick: keep.
14. **Colours (my own; the house tokens give none).** Roles: page, surface, raised, sunk, text,
    muted, rule, accent (a petrol blue-green), stop (red), due (amber), wait (grey), go (green), and a
    light and a dark set. Spacing is on the 4 px step, and the radius is 8 px. Pick: keep, open to the
    repo's own tokens.
15. **States.** Loading keeps the size of the rows. A failed read says so, keeps your picks, and has
    Try again, with the server's words behind "What the server said". When some streams do not report,
    a strip names them and has Read again, and Line board draws their lines dashed. With nothing open
    the summary reads "All is well." and the page offers "Look back at answered". A failed send keeps
    the picks and says so at the button. Pick: keep.
16. **Where held picks live.** The mockup keeps them in the browser, so they survive a reload
    (`ux-keep-what-was-made`). A real screen used from two devices needs them held by the server. This
    is for the builder, not a design pick.
17. **Line board takes the order of its lines once, from the whole day.** A send removes the lines it
    cleared and never reorders the lines that stay (`ux-order-holds-still`). On a wide screen it sets
    lines two across. An open line spans the full width, so the
    line beside it moves below and leaves a gap. Gain: no other line changes order. Loss: the gap. The
    other way: fill the gap, which reorders lines while one is open. Pick: keep the gap.
