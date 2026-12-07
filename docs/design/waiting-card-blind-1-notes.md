# waiting-card-blind-1: notes

Designer kind: blind. I did not see the current screen, its code, its mockups, or the repo's spec
and tokens. I took colour, type and spacing from the house tokens file only, and chose my own values
where it gives none. So I cannot tell which choices depart from today's page. The owner or an
informed designer has to make that check. Every figure on the mockup is a sample.

Mockup: `waiting-card-blind-1.html`. It opens from disk. The bar at the top switches the concept,
the state, the device, the theme and the dashed "New:" labels. Each concept has a Hide button.

Deep links: add these after `#`. They also work as a query string.

- `c=focus` or `c=ballot`
- `s=open` (default), `busy` (30 open), `answered`, `empty`, `loading`, `error`
- `t=light` or `t=dark` (the default follows the system)
- `d=phone`: a 390 px frame. Its height is the viewer's window height, because the brief gives none.
- `i=<item>` (Focus only), such as `i=cert` for a chore, `i=signup` for options with pictures, or
  `i=index` for an earlier note with a reply.

Focus ids for the page: `concept-focus` and `concept-ballot`.

Sizes: on desktop the layout is fluid, because the brief gives no desktop size. I checked it at
1440 px. On a phone it is 390 px wide. One container query switches both concepts to the phone
layout below 40rem, so the frame and a real phone show the same layout.

## Choices

1. **Priority model, shared by both concepts.** There are three tiers. First: blocks work, ordered
   by how many pieces it has stopped. Next: has a deadline, soonest first. Last: can wait, oldest
   first. An item whose blocked count could not be read stays in the first tier, after the counted
   ones, and shows "?". It never shows 0. The list is sorted once. A send only removes a row.
   Gain: the first thing on screen is the thing that costs most to leave. Loss: a large count of
   small pieces can outrank one small but critical item. Pick: this model. A "pinned first" act
   could fix that loss later. Owner grant: yes, because it sets the ordering rule.

2. **Each tier word shows once. Tier shape and colour show everywhere.** Blocks work is a filled
   square. Has a deadline is a diamond. Can wait is a ring. Gain: it follows ux-label-once and still
   works without colour. Loss: someone who sees the page for the first time has to learn three
   shapes. Pick: shapes.

3. **The question's own words are set in a serif. Controls use the system sans.** Gain: the eye
   can tell what to read from what to press. The house rule allows a separate font for content.
   Loss: the page has two type families. Pick: serif for content.

4. **Concept Focus: one item at a time, with a priority spine.** Desktop: a spine on the left lists
   everything, grouped by tier. The main pane shows one item. On a phone the spine becomes a row of
   tier marks, one per item, with an "All N" sheet. Gain: one decision fills the screen, nothing
   else competes, and "Send and open next" ends on the next item. Loss: answering 30 items means
   30 sends. Pick: offer it.

5. **Focus options as comparison rows.** Each option is one row: the answer, what you gain, what
   it costs. The gains line up in one column and the costs in another. The suggested option has a
   dashed ring and the tag "Suggested", and its reason sits under the list. "None of these" is the
   last row, and the note is always open. Gain: you can compare the options in one look down the
   columns. Loss: a long gain or cost makes its row tall. Pick: rows.

6. **The stake line comes before the title.** For example: "5 pieces of Payments retry work stay
   stopped until you answer." Gain: the reason to act now comes first. Loss: the title is no
   longer the first line. Pick: stake first.

7. **Concept Ballot (the bold one): every open question on one sheet, sent together.** Each row
   shows the title, the problem sentence, the options as chips with a dot on the suggestion, and
   "None of these". "Why, and what each costs" opens the facts, the gain and cost for each option,
   the pictures, the earlier note and reply, the note box and the background. Nothing is picked for
   you. Y takes the suggestion, and 1 to 4 picks an option. One "Send N" sends every marked row.
   Rows left blank stay open. Gain: on a busy day you clear all the easy calls in one pass and keep
   reading only the hard ones. Loss: it is easy to agree to suggestions without reading them. The
   send bar names the marked titles, and Undo brings the whole batch back, but the risk remains.
   Pick: offer it beside Focus. Owner grant: yes, because a batch send changes how answers reach
   the work streams.

8. **The stake gutter in Ballot.** A bar on the left of each row in the first tier. Its length is
   the work that row has stopped, so the rows form a falling staircase. When the count is unknown,
   the bar is a dashed outline. Deadline rows show the date and the days left. Rows that can wait
   show their age. Gain: you can see the priority before you read a word. Loss: bar lengths across
   rows are only roughly comparable. Pick: the gutter.

9. **Chores share the same list.** A chore sits in its tier and shows its steps, one command with
   Copy, its links, the minutes it takes and Mark done. Copy answers "Copied" next to the button.
   Gain: one place holds everything that needs you. Loss: a chore and a question look alike at a
   glance. Pick: share the list, and tell them apart by their controls.

10. **Answered items.** In Focus they are a spine entry. In Ballot they are a closed section at the
    end. Each answered item shows the pick and the time, with a Change button that reopens it. A
    send gives Undo at the button. Gain: you can change your mind with no separate screen. Pick:
    this. In the mockup, Change works on the first answered row and on rows you send. On the
    other sample rows it is off and says why. "Back to open" leaves the answered view.

11. **On a busy day, "Can wait" folds after three rows** and shows "N more". The other tiers never
    fold. Gain: thirty items stay scannable. Loss: the folded items are one press away. Pick: fold.

12. **States.** Loading keeps the layout's size. Failed load says so, keeps your notes, gives Try
    again, and puts the server's text under "What the server said". Nothing open shows one sentence
    and one control (look back at answered). An unknown count shows "?", never 0 or empty.

13. **Keyboard.** Focus: J and K move, 1 to 4 pick, N picks none, Y takes the suggestion, and Enter
    sends. Ballot: J and K move between rows, 1 to 4, N and Y pick, E opens a row, and Cmd+Enter
    sends. On a phone the send button sits at the bottom, in reach of the thumb.

## Not drawn

- A third structure: a map of the stakes, with time on one axis and work stopped on the other.
  It shows priority well but does not help you answer, so I left it out.
- Whether a pick saves on the server before you send it. The mockup keeps picks and notes on the
  device (ux-keep-what-was-made).
