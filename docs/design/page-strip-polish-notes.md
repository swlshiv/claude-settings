# Waiting page rail strip polish: design notes (informed designer 1)

Mockup: `docs/design/page-strip-polish.html`. Screen: `skills/waiting-page/page.html` at main d5d16bf8df:
the rail CSS (`.rail`, `.chips-n`, `.nchip`, `.pairchips` and the two width media queries), the turn mark CSS (the `.turn` rules and `.tlegend`), `TURN` and `turnShape`, and `renderRail`.
Deep links: `#s=open|wait|mate|repos|send|long|empty|cbefore|cafter`, `&v=new|today`, `&t=auto|light|dark|both`, `&w=all|390|700|1020|1100`, `&p=auto|coarse|fine`,
`&hide=quiet` (or `&o=disc`), `&lab=off`, `&check=1`, `&focus=<id>`.
States: `open` is the owner's screenshot (27 open, 2 of 29 sent). `wait` puts 1093 and 1079 in "Waiting on triage".
`mate` has 1030 waiting on triage while its group mates are open, so it stays in Whenever.
In both, the new rail reads 2 of 29 sent (item 11). Today's view reads 4 and 3.
`repos` splits Whenever into two repo runs. The second repo, "home", is a placeholder.
`send`, `long` and `empty` are the foot of card No. 1093 (item 10). `cbefore` and `cafter` are a comment-only Send (item 11).
The card's title and option names are placeholders.
Sizes: 390 (phone, touch, 44 px chips), 700 (one column, mouse), 1020 (side rail, mouse). Light and dark.
`layout.py devices` prints `unknown` for this repo, so these are the brief's sizes.
The frames read their own width, not the window. In page.html the 961 px media query stays as it is.
The harness class `sim-coarse` stands for `(pointer: coarse)` in the 390 frame. It is not for the builder.
Tokens: page.html's own, with the `--r-*` values that page.html's `derive()` gives for brand `#b45f06`.
Fonts fall back offline, so the titles are cut with the fallback face.
Titles past the twelve in the owner's screenshot are placeholders.
`&check=1` prints a verdict on each frame. It checks that the chips on a row share one centre (1 px), that a column's numbers share one
left edge, that no number is cut, and that no chip or frame leaves the rail.
New: PASS on every state, width and theme, with and without the option.
Today (`&v=today`): FAIL, 5 px off the centre line at 390 and 700, and 5 px off the left edge at 1020.
The CSS the builder needs is in `<style id="newcss">`. Its `.v-new` scope is for the harness only.

## 1. One centre line for each chip row

- What: `.chips-n { align-items: center; }`. A chip in a dashed group frame now shares its row's centre line.
  Today `.chips-n` sets no `align-items`, so a framed chip sits 5.5 px lower: 4 px padding plus a 1.5 px border.
  The frame keeps its padding and border.
  A repo run (`.rrun`) is its own flex row inside `.chips-n`, so it gets the same rule and the same gaps: `.rrun { align-items: center; gap: 12px 8px; }`.
  In the side rail it stays a column with a 4 px gap.
- Gain: every chip on a row lines up, on touch (44 px) and with a mouse (32 px).
- Loss: a row with a frame stands 11 px taller than a row without one.
- Pick: this one (owner agreed, 15:38 to 15:40 CST Dec 10).

## 2. More room

- What:
  - Chips are 56 px wide (`.nchip`, today 48).
  - The gap between chips is 8 px, both outside and inside a frame. Today it is 6 px outside (`.chips-n`) and 4 px inside (`.pairchips`).
  - Rows wrap 12 px apart.
  - At 960 px and narrower, the rail keeps 16 px padding and a 16 px gap (the 960 px media query's `.main > .rail` rule, today 12 px and 10 px). Each tier gets a 12 px top padding and a 12 px gap (today 8 px).
  - The `○` before an Answered number gets a 4 px gap.
- Gain: the strip reads as separate targets, and a number with a disc still fits in its chip.
- Loss: at 390 a row holds 5 chips, not 6, so the phone rail grows by about one chip row per long tier. The height in pixels is unmeasured.
- Pick: this one (owner agreed).

## 3. Side rail: framed numbers on the same left edge

- What: at 961 px and wider, the frame takes `margin-inline: -5.5px`. It sits in the rail's 16 px padding, so 1091 starts on the same edge as 1075.
  Today a framed number sits 5.5 px to the right (`.pairchips`, with the column block in the 961 px media query).
  The negative margin offsets one box on purpose, which `ux-gap-on-parent` allows.
- Gain: the side list reads as one column of numbers.
- Loss: the dashed frame comes within 10.5 px of the rail's edge.
- Pick: this one. It is the side-list form of item 1.

## 4. No pen. A disc on each Triage's-turn chip, wherever it sits.

- What: `renderRail` stops drawing `turnShape("you")` on a chip. A chip with no mark is your turn.
  A chip that is Triage's turn keeps the disc (`glyph("wait")`), in "Waiting on triage" or in a tier.
  It sits in a tier in two cases: a group mate is still open (decision `answered-returns-waiting`, the group rule), or the owner is changing the answer.
  Each chip's `aria-label` keeps its turn words ("Your turn" or "Triage's turn").
- Gain: the dense strip loses 27 pens. The one mark left is rare, so it stands out.
- Loss: "no mark means your turn" is learned, not stated. The list's cards still carry the "Your turn" pill.
- Pick: this one (owner agreed; coordinator correction, Dec 10).
- Owner grant: yes. Decision `answered-returns-waiting` says each tier card is marked "Your turn" and the left list's legend names both shapes. The record needs that sentence rewritten for the rail.

## 5. Legend: one entry, only while a disc shows

- What: the legend holds one entry, the disc and "Triage's turn". It shows only while a chip on the rail carries a disc.
  Departs from: `renderRail`'s `tlegend` line, which names both shapes whenever any chip has a turn mark. Not blocking.
- Gain: in the common state (`#s=open`) the legend is gone. That is one line less, with nothing on the rail for it to explain.
- Loss: the disc's meaning shows only while a disc is on screen. That is also the only time it is needed.
- Pick: this one. Owner grant: yes (the same record as item 4).

## 6. Option "Quiet chip": the answer to "a better way than an icon"

- What: a Triage's-turn chip also takes the `--chip` fill, no edge and `--muted` ink. Hover still draws the accent edge.
  The disc stays, so the turn is shown by shape, not by colour alone. "Hide Quiet chip" (`&hide=quiet`) shows the disc alone.
- Gain: the chip reads as "not in your hands" before the eye finds the 10 px disc. It reads the same way inside a group frame (`#s=mate`).
  Contrast, measured: muted ink on the chip fill is 5.71:1 in light and 6.37:1 in dark. The accent disc on that fill is 4.95:1 in both.
- Loss: a quiet chip can look disabled, but it still opens the thread. A ready-to-send chip keeps its accent fill and is not quiet.
- Pick: Quiet chip. The owner culls.
- Focus for this choice: Quiet chip `#s=wait&focus=c-1079`. Disc only `#s=wait&hide=quiet&focus=c-1079`.

## 7. "Waiting on triage" when empty: no change

- What: the group prints nothing when it has no item, as today (`if (by.wait.length)` in `renderRail`). No empty line is drawn.
- Pick: keep today's behaviour (coordinator correction, Dec 10).

## 8. Ask row: no change, and one icon now has two meanings

- What: the "Ask 0" row (`askRailRow`) keeps its half disc, and it lines up with the other row heads (checked).
- Open question: the legend now says the disc means "Triage's turn", and the Ask row shows the same shape. Rule `ux-one-plain-name` says each icon has one meaning.
- Options:
  - (a) Keep both. Both mean "with someone else".
  - (b) Give the Ask row its own glyph.
- Pick: (a) for this lane. The coordinator said to leave the row as it is.

## 9. For the builder

- Test, 390 and 700 (touch and mouse): each chip's vertical centre on a row equals its row neighbours' centres within 1 px. Include a group in the row, both directly in `.chips-n` and inside a repo run.
- Test, 1020: each `.nchip .no` left edge is equal within 1 px, framed or not.
- Test: no pen SVG in `#rail`.
- Test: `.tlegend` is absent when no chip is Triage's turn. It holds one entry when one is.
- Test: each chip's `aria-label` still names its turn.
- The `&check=1` code in the mockup shows the measurement.

## 10. Card Send row: the ready line on the buttons' centre line

Owner, 16:05 to 16:09 CST Dec 10: "weird spacing here too" (the foot of a question card).

- Cause:
  - The ready line lives in the `.readybox` rule. It is a grid cell shared with hidden copies of every line the item could show (`readyFits`), so the card never moves.
  - When one hidden copy wraps to two lines, the cell grows to two lines.
  - The live line (the `.ready` rule) stretches to the cell and draws its text at the top.
  - Measured in the mockup at 1100 px: the text sits 12 px above Send's centre (`#s=send&v=today&w=1100&check=1`).
- Fix: `.readybox > .ready { align-self: center; }`.
  - The cell keeps its reserved height, so nothing moves.
  - The live line sits on the cell's centre. Beside the buttons that is their centre line.
  - Under the buttons (a card under 700 px, the `@container (max-width: 699px)` rule) the line sits in the middle of its reserved row.
- The divider:
  - `.sendrow { padding-bottom: 8px; }` puts 22 px between Send and the "Lands in" rule. Today it is 14 px, the card's gap.
  - The other gaps in the row stay at 8 px.
- Kept from the approved card (decision record of design `waiting-card-combo`, items 5, 6 and 13):
  - None of these, Park and Send stay in one row, with Send at the right end.
  - The ready line stays right-aligned beside Send when it fits, so it reads as what Send will send.
  - The reserved room for the longest line stays. In the `empty` state that is the empty room under the buttons.
- Gain: the line and the buttons read as one row, at every width.
- Loss: none measured. A one-line live line in a two-line cell now shows half a line of space above it as well as below.
- Pick: this one.
- Sizes:
  - At 390, 700 and 1020 the card is under 700 px wide, so the ready line takes its own row under the buttons.
  - At 1100 (about the owner's screenshot width) it shares the row. The 1100 frame shows only in the three Send row states.
- Check: `&check=1` on `send`, `long` and `empty`, all widths and both themes.
  - New: PASS.
  - Today: FAIL. The line is 12 px off at 1100, and the divider is 14 px under Send.
- Builder's test: at 1100 px, the ready text's range rect (not the `<p>` box) has its centre within 1 px of Send's centre, with an item whose longest fit line wraps.

## 11. A comment-only Send is not counted as sent

The owner sent a comment with no pick. The rail counted it in "2 of 29 sent", and the receipt said "Sent", so it read as answered. The card goes to Waiting on triage.

- Count:
  - The rail's "N of 29 sent" counts an answer only when it does not wait on triage (`!withTriage(it)`, the `withTriage` helper).
  - A comment-only Send leaves the count as it was.
  - Today `renderRail` counts `isAnswered`, so every saved answer counts.
  - The count rises when triage replies and the owner answers with a pick, done or park.
- Departs from: `renderRail`'s `sent`. Not blocking.
- Open case: "None of these" with a note also waits on triage (decision `answered-returns-waiting`), so under this rule it is not counted either.
  The brief names only a pick, done or park. I count it with the comment, because triage still owes a reply.
- Receipt (`soloCard`):
  - Same style and the same Undo. The bold line reads "Comment sent. Waiting on triage." A "None of these" with a note and a note-only task read "Note sent. Waiting on triage."; an add to a waiting question reads "Message added. Waiting on triage."
  - Built, not drawn: every Send keeps its own receipt in the panel above the Send bar, oldest first, each with its own Undo and its own 8 s. A receipt is never replaced by a later card Send (round 2 of review; the mockup drew it inside the card).
  - Built after round 2 of review, not drawn: the receipt box is capped at 40% of the screen height and scrolls inside itself, scrolled to the newest receipt (designer's pick; the other choice was one folded line per older receipt, each keeping its Undo). An older receipt's stamp never replays when a newer one arrives. The bar's height pushes the page's bottom padding, so no card's Send sits under it.
  - The "N earlier" line sits in its own 24 px row above the list, as a plain line, not a button. With two or more receipts the row is always there at that height. It reads "N earlier" when N is 1 or more, and nothing when N is 0. N counts the receipts whose top edge lies more than 0.5 px above the list's top edge. A receipt cut by that edge counts, except the newest receipt, which never counts. A receipt whose top sits at the edge does not, so a landing at a receipt's top edge counts none. With one receipt the row is gone.
  - Pinned by the sweep tests `strip polish: earlier line: 390 by 844, three comment receipts swept 2 px at a time` and its `(control)` twin.
  - New on this branch, with no counterpart on main: `updateEarlier` counts by the top edge, as the bullets above say.
  - A receipt that leaves at or above the list's top edge does not move the receipts in view, since the list's scroll takes its footprint. The row appears or goes only when the receipts go from one to two or from two to one. A close, an Undo or an expiry that leaves one receipt lands it by the Send rule, since the row goes with it.
  - After a Send the list lands at its bottom stop. When the newest receipt plus 16 px is taller than the list, it lands at that receipt's top edge.
  - The chip list inside a receipt has no cap of its own. Only the receipt box scrolls.
  - At 390 px, Undo and Close sit in the receipt's head row, so a tall receipt lands with both in view, before any scroll. Pinned by `strip polish: earlier line: 390 by ${h}, a bar Send of 14 picks with 2 blocking items` for h 844, 700 and 600.
  - Choice, built on this branch: the newest receipt's Undo and Close stick to the list's top. `.sent-one:last-child > .row` is sticky at `top: -1px`. At `top: 0` the row showed one pixel of the receipt above its buttons. Older receipts' rows are not sticky, so they scroll with their receipts and never cover an older receipt's words. Pinned by `strip polish: earlier line: ${scheme}: ${w} by ${h}, ${label}: at the top, middle and bottom stops the line never lies over the scrolling part, and at the bottom the newest receipt's Undo and Close are in the box, 44 px tall`. Without it, 8 cases fail (builder's run, not re-run here).
  - Departs from: main's `.sent .in`, which wraps `.row` below `.sent-head` when the two do not fit side by side. `.sent-one` uses `wrap-reverse`, so the row goes above the head instead.
  - At rest the page makes no layout reads. A Send's reads grow with the receipts: `updateEarlier` reads the list's rect, then one rect per receipt up to the one its count stops at. The page test `strip polish: earlier line: six comment receipts at rest` pins it: one more receipt on six makes at most `CHANGE_READS` (24) layout reads, the Send's and the line's together, and the page makes none at rest. A Send also reads one card for each card scrolled past (`holdView`), so the test puts the Send button at the screen's middle before it counts.
  - At 500 px high or less, a receipt draws no stamp (`page-sheet-bar-fixes-notes.md` item 7).
  - The stamp sits at the top of the head, aligned with the headline. At 700 it draws 17.2 px higher, and at 1020 and 1100 5.6 px higher, than in the strip tree; the strip mockup draws no stamp. A receipt at the list's top edge hides its own top rule, so one rule shows under the "N earlier" row. A landing hides it, and so does a return to the bottom stop. That is a change to the receipts while the list is held at its bottom stop (`updateEarlier(grew || sentPinned)`), or a size change that moves the held list off the stop, which `repin` then returns (`updateEarlier(lost)`). A user's scroll takes the rule back (`clearAtEdge` in the scroll listener). Pinned by `strip polish: earlier line: ${w} wide, ${lo} to ${hi} high, ${count} comment receipts: after each landing no two rules lie within 3 px at the list's top edge`. Without the return rule, 4 two-rules cases fail (builder's run, not re-run here).
  - Drawn but not built: the second line "It moves there in 8 s." The builder found it would be false, since a comment-only Send asks back and never folds in its slot. What the built receipt says there is a review point.
  - The wake line stays as today ("A wake was sent.").
  - A comment-only receipt carries no SENT stamp. A receipt with a pick keeps it. Pinned by `comment receipt: a comment-only Send reads Comment sent. Waiting on triage., carries no SENT stamp, ...` and `comment receipt: a Send with a pick still counts ...`.
  - Departs from: `renderSent` on main, which stamps every receipt with a live item, comments included. `sentBlock` stamps only a receipt with an answer, or one whose writes are all withdrawn.
  - By my read of `pickedWords`, today's bold line for a comment is "Sent alone. You picked , .", because a comment saves `choice: "none"` with no letter. Unmeasured on a live page.
  - The mockup's Today view draws only "Sent alone.".
- During the Undo window, the card's rail chip shows the Triage's-turn disc in its tier. It moves to "Waiting on triage" when the window ends.
- States:
  - Before Send: `#s=cbefore` (2 of 29 sent, "Ready to send: your comment.").
  - After Send: `#s=cafter` (new: 2 of 29 and the new receipt; `&v=today`: 3 of 29 and "Sent alone.").
- Gain: the count and the receipt both say the question is still open.
- Loss: the progress bar no longer shows that the owner acted on a comment-only item. The disc and the receipt show it instead.
- Pick: this one. Owner grant: yes. It changes what "sent" counts on the rail.
- Builder's tests:
  - After a comment-only Send, `#rail .ov-prog .big b` is unchanged.
  - The solo receipt's bold line equals "Comment sent. Waiting on triage.".
