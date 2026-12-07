# Question sheet, round 2, directed designer 1: design notes

Mockup: `docs/design/waiting-card-r2-directed-1.html`. Screen: `skills/waiting-page/page.html` on main (after #4439), `buildCard`, `optCard`, `recLine`, `threadEl`, `sorted`.
Designer kind: directed. Direction: a table-like sheet, one row-block per question, with the question full width on top and the options in columns beneath.
Deep links: `#s=sheet|picked|none|bgopen|compact|sent|empty|failed|bgall|facts|nonecol|swipe`, `&w=390`, `&t=light|dark`, `&lab=off`, `&hide=density,bgall,facts,nonecol,swipe`.
Sizes: Mac at 1280 (the brief names no Mac size, and `layout.py devices` prints `unknown`; 1280 sits in page.html's wide band, 961 px and up) and phone at 390, from the brief. The frame reads its own width, so the same link draws either size. Themes: light and dark; with no `t`, the system theme decides.
Tokens: page.html `:root`, its dark block and its `[data-theme]` block, word for word. The font link is left out, so the file opens with no network.
Content: sample items, marked Sample on the page. Source: round 1 informed-1 (No. 912, 921, 915, 924, 919, 923) and directed-1 (No. 408, 377), with numbers, titles and options unchanged. Changes: No. 912 has four paragraphs of background and No. 921 two; No. 377 replaces informed-1's No. 918, because a font picture cannot draw with no network; No. 919 joins No. 377 in the group "Rail rows". No. 915's command carries both shells.

## 1. The sheet: one row-block per question (pick), state `sheet`, focus `#rb912`

- The open list is one ruled surface. Each item is a row-block: a 72 px number gutter (No., tier shape, "stops N"), then a body at full width: meta line, title, stake line, background, facts, earlier answer, the options, the answer row.
- The tier edge sits on the row-block's left side, as on today's card.
- Gain: the owner scans one column of numbers down the gutter, and every question reads at full width. The question sits over its answers, which round 1's verdict asked for.
- Loss: no card shadow or gap between items; the rule line alone separates them.
- Departs from: page.html `buildCard` and `.card` — each card becomes a row-block in one sheet. Not blocking.

## 2. Tier bands inside the sheet (pick), state `sheet`, focus `#band-holds`

- Each tier opens with a band row: its shape, its count and one sentence of its order ("2 stop work until you answer, most stopped first."). The tier word shows once, in the rail (ux-label-once).
- Gain: the order rule is said where it applies. Loss: the band is a sentence, not a name, so the eye reads the shape first.
- Departs from: page.html `.tier > header h2` — a heading becomes a band row. Not blocking.

## 3. Options in ruled columns, rows aligned (pick), state `sheet`, focus `#og912`

- The options of one item sit side by side in one bordered grid, one column per option. Rows line up across columns with subgrid: label with label, how with how, gain with gain, lose with lose, picture with picture.
- The header row of the grid is shaded, like a sheet header. A pick fills its whole column and rings it.
- Gain and lose show in every column with no press (brief rule).
- Today: page.html `.opts` already lines rows up with subgrid. New: the columns touch and share rules, so the grid reads as a table, not a row of cards.
- Gain: comparing gain against gain is one horizontal glance. Loss: four options at 1280 give columns of about 190 px; long labels wrap to three lines.
- Departs from: page.html `optCard` `.opt` — separate cards become columns of one grid. Not blocking.

## 4. The star and its reason in the starred column (pick), state `sheet`, focus `#rec912`

- The starred option carries the star in its header cell, and the `why` sits at the foot of the same column in the gold panel. The word "Recommended" shows on the first star of the page only; later stars say it to a screen reader.
- On a ranked item the stars read "1st" and "2nd", and the reason opens with the order ("In this order: A, then B.").
- Gain: the reason sits on the option it argues for (brief rule). Loss: on a two-column item the gold panel makes the starred column taller.
- Departs from: page.html `recLine` and `.recline` — the card-level gold panel is drawn no more. Not blocking.

## 5. Background: first paragraph, then Read all in place (pick), states `sheet` and `bgopen`, focus `#bg912`

- The first paragraph shows at 72 characters wide. A link button under it names what is left: "Read all background: 3 more paragraphs, 151 words". A press opens every paragraph in place; Show less folds them.
- Gain: the owner sees how much is hidden before the press, and reads all of it in its own place. Loss: a long first paragraph still shows whole.
- Departs from: page.html `buildCard` `.ctx.clamp` and `More context` — a 3-line clamp over 220 characters becomes a fold by paragraph with a count. Not blocking.

## 6. Background always open (other way), state `bgall`, focus `#bg921`

- Every paragraph on every row is open; no button.
- Gain: nothing to press. Loss: No. 912 alone grows by about 200 px at 1280; the sheet loses its density. Pick: no.

## 7. Facts in one strip under the background (pick), state `sheet`, focus `#facts912`

- Waiting on, Departs from, Goes to (the `ref`) and Why here (`rankWhy`) sit in one dashed-ruled strip, each with its own icon. The words show on the first row that has each fact; later rows keep the icon and say the words to a screen reader, as page.html `placeFirst` does for "Why here" today.
- Gain: four lines that each sat on their own become one block, under the text they explain. Loss: on a later row the owner reads the icon, not the word.
- Departs from: page.html `.waitline`, `.about` and `.whyhere` — three places become one strip. Not blocking.

## 8. Facts beside the background (other way), state `facts`, focus `#facts912`

- On the Mac, the facts take a 15 rem column to the right of the background. At 390 they stack, as in the pick.
- Gain: the row is shorter. Loss: the background gets a narrower column, and a left/right split comes back under the question. Pick: no.

## 9. None of these and the note under the grid (pick), state `none`, focus `#foot921`

- Under the grid, one row: None of these, Park, the note box, the ready line. None of these opens the need on the note ("Needed: None of these sends only with a note.") and the Send bar says why it waits.
- Today: page.html `.alts` and `.note` hold the same parts. No departure.

## 10. None of these as a column (other way), state `nonecol`, focus `#none912`

- None of these is the last column of the grid, set off by a dashed rule (the dashed style of today's None of these button), with one line on the note.
- Gain: it sits beside the options it refuses. Loss: it takes a fifth of the width from real options, and a multi item cannot use it. Pick: no.

## 11. Density switch: Comfortable and Compact (pick), state `compact`, focus `#densitySwitch`

- The sheet header holds a two-part switch. Compact drops the how row and every fact but Waiting on, folds the background to two lines, and tightens every row. Every row keeps "Read all background and facts", which opens the whole background and the hidden facts in place. Gain, lose, the star and its reason stay.
- Gain: about 15% shorter at 1280; the owner picks the view per visit. Loss: one more control; a choice to remember.
- Departs from: page.html has no density control. New control, so it adds to the spec. Owner grant: yes.

## 12. Order shown by default (pick), state `sheet`, focus `#sortLine`

- The sheet header says the order in one line: what stops work first, most stopped first, then the nearest deadline, then the writer's rank. Groups sit at their best member.
- Departs from: page.html `sorted` `keys.due` — today Upcoming orders by the writer's rank first, then the deadline; the brief's rule puts the deadline first. SKILL.md "The database", `rank`, says rank orders items inside a tier. Owner grant: yes.
- Kept, not drawn: arrivals first and new before seen ("Asked before") inside a tier, from `sorted` `part`.

## 13. One Send for many answers, with Undo (pick), states `picked` and `sent`, focus `#sendBar` and `#undoBar`

- The Send bar lists each ready answer as a chip in sheet order ("No. 912: C") and sends them in one press. After Send, the sent rows sink to a band at the end, folded to one line ("You picked C, Merge alone, with a lock. Filing pending, sent 11:02 AM"), and the bar holds Undo with its seconds.
- Today: page.html Send, Undo and `SENT_MOVE` "sink". The bar is fixed to the window bottom on the page; the mockup draws it at the end of the frame so a full-page capture does not cover a row. No departure.

## 14. Ranked multi: your order in each ticked column (pick), state `picked`, focus `#og408`

- Ticks are checkboxes. A ticked column shows "Yours: 1st" with Earlier and Later; the first has no Earlier and the last no Later. Nothing is ticked on load (decision `page-never-preselects`).
- Gain: the order sits in the column it orders. Loss: the star's "1st" and your "1st" sit in one column; the word "Yours" tells them apart.
- Departs from: page.html ranked `.opts.ranked` order controls — they move into a row of the grid. Not blocking.

## 15. Task: steps and command in two ruled columns (pick), state `sheet`, focus `#tg915`

- Steps on the left, the Mac and PowerShell commands on the right, each in a closed disclosure with Copy. Mark done, Park and the note sit in the answer row, as on a decision.
- Today: page.html `cmdBlocks` and `.steps`. New: side by side on the Mac. Not blocking.

## 16. Phone: the gutter joins the meta line, the columns stack (pick), state `sheet` at `w=390`, focus `#og912`

- Under 600 px of sheet width the number and shape move into the first line, and each option becomes a block, one under the other, with the same rows inside. The page keeps today's rail above the list.
- Gain: every option and its gain and lose show with no sideways scroll. Loss: a three-option item is about 900 px tall.
- Today: page.html `.opts` `auto-fit` also stacks at 390. No departure.

## 17. Phone: swipe the columns (other way), state `swipe`, focus `#og912`

- At 390 the columns stay side by side at 82% width and scroll sideways, with a line that says so.
- Gain: the row stays short. Loss: the starred column and its reason can sit off screen. Pick: no.

## 18. States the page must keep apart

- `empty`: one sentence and one control (Write an ask). `failed`: says the read failed, shows "?" as the count, never 0, and offers Try again (ux-unknown-is-not-empty). The rail is hidden in both.
