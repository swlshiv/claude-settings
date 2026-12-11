# Mockups in questions: design notes (informed designer 1)

Mockup: `docs/design/page-mockup-crop/page-mockup-crop-informed-1.html`. Designer kind: informed.
Screen: `skills/waiting-page/page.html` at origin/main 22c920f2c5: `optPic` (line 1944), `optCard` (line 1973),
`fitFrame`, `MIN_PIC`, `PHONE_H`, `FIT_W` (lines 3846 to 3905), `picEdges` and `picKeys` (lines 3910 to 3919),
`showDesign` and `openViewer` (lines 3934 to 3951), the `.dfitwrap` and `.dsheet` CSS (lines 503 to 530).
Rules: `skills/waiting-page/reference/designs.md`.
Owner's pick: option C, "approved", 14:44 CST Dec 11, 2026, relayed by the mockups session. No counted limits as rules (owner, 13:54 CST Dec 11).

Deep links: `#s=card|sheet|book|dash|nomark|badfocus|nomark-tall|loading|view|view-next|whole|view-nopic|view-book|view-dash|compare|flip|compare-dash`,
`&w=390|1100` (both when absent), `&t=light|dark` (both when absent), `&sample=line|chip`, `&cmp=question|viewer|both`, `&lab=off`.
Sizes: 390 (phone) and 1100 (wide), light and dark. `layout.py devices` prints `unknown` for this repo, so these are the brief's sizes.
Tokens: page.html's own defaults, no repo brand. Fonts fall back offline, so text is set in the fallback face.
Sample shapes: a phone screen (inbox, four options: two new, keep today, no picture), a tall design sheet (the part sits mid-sheet),
a two-screen shot (Duo open), and a wide dashboard. Each question's options share one mockup shape.
The frames work: press a picture, Prev, Next, Whole screen, Pick; drag to pan; Ctrl and scroll, or two fingers, to zoom; double click for the whole screen.
Ctrl and scroll stands in for a trackpad pinch; touch pinch is wired but not shot.

## 1. The part a card shows

- What: the page finds each option's part by the design's `focus` selector, else the first element in the mockup with `data-mark` (the dashed New: or Today: box).
  It takes the one box that holds every option's part, adds a small margin and room for the mark's tag, and shows that box on every card of the question at one zoom.
  So the same part sits at the same place in every picture, and the difference is the only thing that changes.
- Gain: most designs get a crop with no writer work, since the designer rules already ask for the dashed box. Today 3 of 66 Home designs set `focus` (brief).
- Loss: a writer must put `data-mark` on the dashed box, or the page falls back to item 2. Two marks far apart give a wide box and a small zoom.
- Pick: this one.
- Departs from: `fitFrame` (page.html) scales each option to its own `focus` box, so two options can show different zooms; and with no `focus` it shows the whole mockup from its top.
- Owner grant: yes. It adds `data-mark` to the writer contract in `reference/designs.md` and to `agents/designer.md`.

## 2. A mockup with no mark (`#s=nomark`)

- What: the card shows the whole mockup fitted to its own shape, less the Sample banner (`data-sample`) when it sits at the top, and less the designer notes (`data-notes`).
- Gain: no designer's notes and no repeated Sample banner inside a picture.
- Loss: the writer marks the banner and the notes. An unmarked banner still shows.
- Pick: this one.
- Owner grant: yes. It adds `data-sample` and `data-notes` to the writer contract.

## 3. A tall sheet with no mark (`#s=nomark-tall`): open question

- What: rule 1 of the pick gives the whole sheet fitted to its shape. On a card that is a picture taller than a phone screen, as the state shows.
- Choices:
  - Draw it as rule 1 says (as drawn). Gain: no new rule. Loss: a long card with tiny text; the view is the only way to read it.
  - The write-time check (`check_designs.mjs`, rule `page-item-design`) refuses an unmarked design that is longer than one screen of the device it shows, and asks for a mark. Gain: every card shows a readable part. Loss: one more refusal for the writer. The length comes from the device, not a number we set.
- Pick: the write-time check.
- Owner grant: yes. It changes the check and the writer rule.

## 4. The picture box

- What: the box takes the shape of the part. Cards in one row are one width, so their pictures are one height. The picture fills the card's width. No scroll inside the box, no More pill, no floor width.
- Gain: no picture is cut, none scrolls, and rows line up.
- Loss: a wide part on a phone card is small (`#s=book` at 390). The view is one tap away.
- Pick: this one.
- Departs from: `fitFrame`'s 480px box with scroll, `MIN_PIC` (120px floor), `PHONE_H` and `FIT_W` scroll scaling, `picEdges`, `picKeys`, and the `.dcue` More pill. These are the counted limits the owner's 13:54 ruling retires.

## 5. The picture is the tap target

- What: the whole picture is one button that opens the view. A small expand mark sits in its bottom right corner. A tap on the rest of the card picks the option, as today.
- Gain: the picture gets the full card width back; the View bar is gone.
- Loss: the mark covers a corner of the picture. A picture with no mark would look like decoration on touch.
- Pick: the corner mark.
- Departs from: `optPic`'s `.view` bar ("View", 44px high, full width) and the `designs.md` line that asks for it.

## 6. Sample once per question

- What, two options (control "Sample shows as"):
  - A line above the options: a Sample tag and "The pictures are drawn with made-up data." (`#alt-sample-line`).
  - A Sample chip on the first picture only (`#alt-sample-chip`).
- Gain of the line: it says what Sample means, and it covers a picture that has none. Loss: one more row.
- Gain of the chip: no row. Loss: it covers a corner of one picture, and says less.
- Pick: the line.

## 7. No empty frames (`#s=card`, option D; `#s=loading`)

- What: an option with no design shows a plain box in the picture's place: "No picture for this option. Ask the session for one." A "keep today" option shows today's screen, drawn by the writer with a dashed Today: box.
  While a mockup loads, the box shows "Loading the picture", at the shape the page measured last time or the design's `size`.
  A picture never depends on the page's width: each mockup is laid out at its own drawn width and then scaled, so a design that draws at 390 draws the same at 1280.
  A `focus` that names nothing in its mockup (`#s=badfocus`) gives that option's own card a plain state: "This option's part was not found." The other cards keep their part, and no warning names another option.
  An unmarked design with no `focus` is not broken: it takes item 2.
- Gain: rows keep one height, and missing, broken, loading and drawn read as four states.
- Loss: the no-picture box takes the same room as a picture.
- Pick: this one.
- Departs from: `optPic`'s warning line (`dwarn`) that replaces the picture.

## 8. The full-screen view (`#s=view`, `#s=whole`, `#s=view-next`)

- What: the view opens on the part, fitted to the stage, and never smaller than the mockup's own pixels, so a wide part on a phone opens readable and pans.
  The foot line names what shows ("The part this question is about.", "Whole screen.", or the zoom), so no tag covers the picture. Drag pans; pinch, or Ctrl and scroll, zooms; double tap or the Whole screen button steps to the whole screen and back.
  Prev and Next keep the zoom and the place, so a press flips one option to the next in place. Pick, with the option's key, sits in the foot on phone and wide.
  The title names the device: "Due date at the right edge (Phone)", "Menu on the page you hold (Duo, open)". On a phone the title takes its own row under the buttons, so the device is never cut.
  Open full size stays. On a phone its icon is the new-tab arrow, as page.html's links use, so the expand mark on a card keeps one meaning (Departs from: `#dFull`'s `&#10530;` icon).
- Gain: the owner reads the part at once, compares in place, and picks without leaving the view.
- Loss: a wide part on a phone opens cut at both sides (`#s=view-book` at 390); the owner pans, or steps to the whole screen.
- Pick: this one.
- Departs from: `stageFrame` fits the whole mockup to the stage's width only; the sheet has no Pick; and the title reads `d.width || "Phone"`, which named a Duo picture "(Phone)".
- Device name: a design carries `device`, a name from the repo's device list (`layout.py devices`). With no device list, the title shows the option's name only. Owner grant: yes (writer contract).

## 9. Prev and Next cover every option (`#s=view-nopic`)

- What: Prev and Next step through the question's options in order, an option with no picture included. Its stage shows the plain no-picture state, and Pick still works. Whole screen and Open full size hide there.
- Gain: the owner can pick any option from the view.
- Loss: one stop with nothing to see.
- Pick: this one.
- Departs from: `openViewer`, whose list holds only options with a design, and lists each extra width of an option as one more stop.
- Not drawn: an option's extra widths. A stop per width breaks "same zoom, same place". Suggest a width switch inside the view, beside the title. Ask before building.

## 10. Compare side by side (wide, `#s=compare`, `#s=compare-dash`)

- What: on the page's wide layout (961px and up, page.html's own break), a view with one column per option, the same part at the same zoom in each.
  One drag or zoom moves every column together. Option chips choose the columns; two stay at least, and the last two say why on hover. Each column has its Pick. Whole screen, in the header, steps every column at once. The single view's readable floor does not apply here: each column shows the whole part.
- Where it starts, two options (control "Compare starts"):
  - "Compare side by side" on the question, beside the Sample line (`#alt-cmp-question`).
  - "Side by side" in the view's header (`#alt-cmp-viewer`).
- Gain of the question button: found before any picture is opened. Loss: one more control on every question with two or more pictures.
- Gain of the view button: no new control on the card. Loss: found only after opening one picture.
- Pick: both places.
- On a phone there is no compare view: Prev and Next flip in place (item 8).

## 11. Flip in place (wide, `#s=flip`)

- What: in the compare view, Flip shows one option at a time on one large stage. The option chips, or the left and right arrow keys, change the option; the zoom and place stay.
- Gain: a small difference shows as a change in place, which side by side can hide.
- Loss: one option at a time.
- Pick: this one.

## 12. Keys

- What: in the view, the left and right arrow keys are Prev and Next, and Escape closes. In Flip, the arrows change the option. Escape closes compare.
  In side by side, the arrows move between the columns' Pick buttons; the column in focus gets the accent ring, and Enter picks. Behaviour 4 of the pick asks for arrows between options.
- Gain: a keyboard reaches every option and every act without the pointer.
- Loss: in side by side the arrows do not pan; drag, or Whole screen, does.
- Pick: this one.

## What stays as today

The card header, Details, the Recommended line, the key and label, the how line, gain and lose, the recommended mark, None of these, Park and Send (combo rulings 1 to 14; ruling 8, facts behind Details, gain and lose visible).
The Designs tab, which pages through every item's mockups and keeps "Answer No. N", is not redrawn.
