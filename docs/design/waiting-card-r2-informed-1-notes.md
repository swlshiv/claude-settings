# Question sheet: design notes

Designer kind: informed. Designer: waiting-card-r2-informed-1.
Mockup: `docs/design/waiting-card-r2-informed-1.html`. Screen: `skills/waiting-page/page.html` (main after #4439, the last page change).
The task: round 1 blind-1's Ballot sheet (every open item on one page, sent together), with round 1 informed-1's card content.
Tokens: the page's own `:root` sets, light and dark. Every figure is a sample.

Sizes: Mac desktop at 1440 px, phone at 390 px, light and dark. `layout.py devices` prints `unknown` for this repo, so the sizes come from the brief.
The layout reads its stage's width (the page frame, at 960 px) and the sheet's width (options stack under 620 px) with container queries. So `w=390` draws the phone inside a desktop window.

## Deep links

Hash keys, joined with `&`:

- `s=`: `open` (default), `picked` (three items ready), `none` (None of these with a note), `more` (No. 912's context open), `sent` (after Send, with Undo), `busy` (20 items), `empty`, `failed`.
- Each choice value is also a state, as the page passes it (`stateHash` in `page.html`): `s=opts-rows`, `s=opts-cards`, `s=bg-clamp`, `s=bg-full`, `s=stake-bar`, `s=stake-line`. The keys `opts=`, `bg=` and `stake=` set a choice beside another state.
- `t=light|dark` (default: `prefers-color-scheme`). `w=390`. `lab=off` hides the dashed labels. `kit=off` hides the mockup panel. `only=912` (or `only=faces`) draws one item.
- `hide=<choice>-<value>,...` holds the options hidden with their Hide control.

Waiting-page focus. One item per choice, each option in its own state. The focus and the `data-state` markers are in the HTML before the script runs (`pictureProblem` reads raw HTML), and the drawn sheet keeps the same ids. A parse of the file with no script finds all nine.

| Choice | Option | State | `focus` |
|---|---|---|---|
| Option layout | Rows: gain and loss in columns | `opts-rows` | `#opts-912` |
| Option layout | Cards side by side (today) | `opts-cards` | `#opts-912` |
| Background | Three lines, then More context (today) | `bg-clamp` | `#bg-912` |
| Background | Always in full | `bg-full` | `#bg-912` |
| What it stops | A bar in the top row | `stake-bar` | `#stake-912` |
| What it stops | A line under the title (today) | `stake-line` | `#stake-912` |

## Choices

1. **One sheet, sent together.** Every open item on one page, in its tier, with one Send for all that are ready, and Undo.
   This is today's page (`renderBar`, `undoSend`, `SENT_MOVE` "sink"), so the sheet keeps it. From Ballot it takes the head sentence ("8 wait on you. 2 stop work, 3 have a deadline.") and the staircase of stake bars (item 3).
   The send bar names the ready items in page order and says that blank items stay open. After Send, the sent items sink to Answered, folded to one line with Change, as today.
   Gain: one pass clears the easy calls. Loss: none beyond today. Pick: as drawn.
2. **The question sits above its answers, full width.** Ballot's 9rem left gutter is gone: it narrowed the question, and the owner ruled out a left and right split.
   Order inside an item: top row (number, stake, facts), title, background, earlier note and reply, options, answer row (None of these, Park, note), ready line, Details.
3. **What it stops.** Option "A bar in the top row" (my pick): Ballot's bar, 96 px wide, at the same place on every Blocking item, so the items read as a falling staircase. Its length is the item's `stops` count against the most on the page, taken once at load, so a Send does not stretch the bars that stay. `holds` follows it in plain words. Upcoming shows the shape, "due in 20 hours" and the `by` time. Whenever shows "rank 2".
   Option "A line under the title (today)": today's solid `holds` line (`.stake.holds` in `buildCard`).
   Gain of the bar: one line less per Blocking and Upcoming item (unmeasured), and the priority shows before a word is read. Loss: the strongest red block on the page gets smaller.
   Departs from: `buildCard`, `.stake.holds` and `.stake.due` lines under the title. Not blocking.
4. **Options as rows** (my pick). Each option is one full-width row: key letter, label with `how` under it, then "+ gain" and "− loss" in two columns that line up down the item. Under 620 px the gain and loss stack under the label.
   Option "Cards side by side (today)": `optCard` in `.opts`, as today and as informed-1.
   Gain: gain and loss show with no press, and compare in one look down a column. Four options (No. 408) stay one per row, where cards wrap or squeeze.
   Loss: rows are not shorter. No. 912's three options take about 268 px as rows and about 238 px as cards at 1440 (read off this lane's renders, 1 sample each). A long `how` makes the label cell two or three lines. At 390 px both stack the same way.
   Departs from: `buildCard`, `.opts` cards (`optCard`). Not blocking.
   An item with pictures (`look`, `designs`) keeps cards with the picture at card width, in both options, so the check at write (decision `page-item-design`, `MIN_PIC` at 390 px) still measures the same box. Sample: No. 918.
5. **The star and its reason on the recommended option.** A gold strip inside the starred option: a star, "Recommended." and `why`. Nothing is picked on load (decision `page-never-preselects`). A ranked item stars each recommended key with its place ("Recommended, 1st.") and gives `why` once, on the first.
   Departs from: `recLine` (`.recline`), today's separate line above the options. Informed-1 had this; the owner approved the answer-first card at 18:40 CST Dec 6.
6. **Background.** Option "Three lines, then More context (today)" (my pick): today's clamp (`.ctx.clamp`, 3 lines over 220 characters, `morebtn`), now under the title. The button names the paragraph count: "More context, 4 paragraphs". It opens the text in place, at 72ch.
   When clamped, the paragraph breaks close up, so no clamped line is a blank one.
   Option "Always in full": every item shows all its context. Gain: nothing to press. Loss: No. 912 grows by about 8 lines (unmeasured).
   Informed-1's fold of the context into Details is not offered: the brief needs the long text to have room. Details now holds Waiting on, Departs from, About, Lands in, From, Repo, Added, Checked with and the writer's rank reason.
   Departs from: `buildCard` order (context after the stakes, the wait line and the thread); `splitWait`, `.waitline` (Waiting on as its own line). **Owner grant: yes** (the Waiting on move changes a sentence in `skills/waiting-page/SKILL.md` "The database").
7. **Earlier note and reply.** The owner's `lastAnswer` shows as one cut line with "Show all". The `reply` shows in full under it, because the new answer rests on it. The "New reply" mark is in the top row. As informed-1.
8. **None of these, Park and the note on one row.** The note box is one line, 44 px, and grows. Its label is for screen readers until "None of these" is pressed; then the label shows, red: "Note (needed with None of these)".
   Gain: one label line less per item (unmeasured). Loss: a sighted owner reads the placeholder, not a label. Pick: as drawn.
   Departs from: `buildCard` `.note` with its visible label. Not blocking.
9. **Tasks.** Steps, the Mac and PowerShell command disclosures with Copy (today's `cmdBlocks`), links, then Mark done, Park and the note. `minutes` in the top row. Samples: No. 915 (command), No. 923 (link).
10. **Ranked multi.** Ticks, then "Your order: 1st" with Up and Down on each ticked option, and the hint "Tick any that apply, then order them, best first." (today's `multihint`). Sample: No. 408, from round 1 directed-1.
11. **Group.** The group frame keeps its title and `why`, and carries the order reason once ("rank 1"). Its members show no stake, as today (`buildCard`, the comment above `stopsMark`).

## Order

12. **The page rule, shown once.** The sheet's head says: "In this order: most stopped work first, then the nearest deadline, then the writer's rank", with the tier shapes. Each item's top row gives its own reason (the bar and "stops 3", "due in 20 hours", "rank 2").
    Blocking sorts by `stops` count, Upcoming by nearest `by`, then `rank`. The tier word shows once, on the section head (`ux-label-once`); the rail shows the shape and a count.
    Departs from: `page.html` `sorted` and `keys` (`rank` leads in Upcoming and Whenever) and `part()` (new items above seen ones, with the "Asked before" divider); `SKILL.md` "The database", the `rank` paragraph. **Owner grant: yes**. Not blocking.
13. **No fold on a busy day.** Ballot folded "Can wait" after three rows. Today an item the owner still owes never folds (`SKILL.md`, "The database"), so the sheet keeps every item open. `s=busy` draws 20 items.

## Samples

From round 1: No. 912 (stops 3, earlier note and reply), 921, 915 (task with a command), 924, the Page faces group (No. 918 with a picture per option, No. 919) and 923, all from informed-1; No. 408 (ranked multi) from directed-1.
No round 1 item had long context, so No. 912 and No. 924 now carry four paragraphs each.
The mockup loads no web font. In the No. 918 pictures, Verdana stands in for Atkinson Hyperlegible, so the two pictures differ.

## Not drawn

- Ballot's other concept, Focus (one item at a time): the owner called it fine to keep but not valuable. Dropped from this mockup.
- Keyboard keys (Ballot's Y and 1 to 4). Today's page has none.
- A loading state. Today's page has one; this sheet does not change it.

## Critique (impeccable, single context)

The run had no sub-agent tool, so both assessments ran in one context. The browser overlay was skipped: a mockup is never opened in the built-in browser by a `file:` address.

Fixed in the mockup:
- The phone layout was 542 px wide: long top-row and Details text widened each item. Each grid now has one `minmax(0, 1fr)` column.
- The two No. 918 pictures were identical without the web font. They now differ.
- The stake bars stretched after a Send. Their scale is now taken once.
- The head said "0 have a deadline" when a tier was empty. It now names only what is there.
- The send bar listed items by number, not in page order. Fixed.
- The send bar covered content in a full-page shot. The mockup draws it at the stage's foot; the page keeps it fixed, as today.

Detector: one warning, cramped padding on `.hdr`. False alarm: its child `.in` pads 16 px, as on today's page.
`label_once.py` on the rendered HTML: no hit.

Open findings (Input Needed):
- At 1440 x 900, one screen shows one item (No. 912). The sheet is denser per item, not in items per screen. A titles-only sheet would show more, but it hides gain and loss behind a press, which the brief rules out. Question: is one long item per screen dense enough?
- The ready line ("Pick one, or None of these with a note.") shows on every open item, as today (`readyText`). It could show only after a pick, one line less per item. Question: drop it until a pick?
