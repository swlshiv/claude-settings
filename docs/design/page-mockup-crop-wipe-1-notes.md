# Wipe line compare for option pictures: design notes

Mockup: `docs/design/page-mockup-crop-wipe-1.html`. Designer kind: informed.
Screen: `skills/waiting-page/page.html` (the question card and its option rows). Base look and tokens: `docs/design/page-item-1121/page-mockup-crop-informed-1.html`, its `.vw` full-screen view, `partPlace`, `wholePlace` and `gestures`. The wipe replaces that mockup's side-by-side compare and its flip (`openCompare`).
Owner picks this mockup keeps (owner, 2026-12-11): the wipe line (16:14 CST, "2. b"); a tap on a picture opens the full-screen view with a whole-screen button; Sample is a badge on the question card (16:12 CST); a wide picture on a phone keeps reading size and slides sideways; pictures show as drawn in either page theme; a question with many pictures keeps the list.

Deep links: `#s=card|mid|end|phone|keys|labels|wide|one-pic`, plus `&w=390|1100|all` (default: the state's own sizes), `&t=light|dark`, `&lab=off`, `&names=line`, `&swap=off`, `&anchor=picture`.
Each state is a literal `<section data-state="...">` in the file, so the page's picture check can find it.
Sizes: 1100 (mouse and keyboard) and 390 (touch), from the brief. `layout.py devices` prints `unknown` for this repo, so no other size is drawn. Themes: light and dark page. The pictures stay as drawn in both.

## 1. Compare opens from the card, state `card`, focus `#wipe-open`

- A "Compare pictures" button sits above the option row, beside the options it compares.
- It shows only when two or more options have a picture (state `one-pic`: no button).
- It opens the compare view over the page, in the same frame as the full-screen view.
- Gain: one entry point, at every width. The informed mockup hid compare on a phone; a wipe works at 390.
- Loss: one more button on a card that has pictures.
- Pick: keep it.

## 2. One picture, a line across it, states `mid` and `end`, focus `#wipe-grip`

- Left of the line shows one option's picture. Right of the line shows the other's. Both share one scale and one offset, so the line cuts the same place in each.
- The picture opens on the part the question is about, as the full-screen view does (`partPlace`). "Whole screen" in the header steps to the whole picture and back.
- A drag that starts on the line or its handle moves the line. A drag anywhere else moves the picture. Ctrl and scroll, or a pinch, zooms. Double click steps to the whole screen.
- Gain: the eye stays on one place while the difference passes under it. Loss: you see only part of each option at a time.
- Pick: as drawn.

## 3. The handle and its touch target, state `phone`

- The handle is a dark pill on the line: a chevron, the left key, a bar, the right key, a chevron.
- The line and pill use the picture-cue pair (dark with a white edge), not the page accent, because they sit on pictures that are always light. In the dark theme the accent is pale grey and would vanish on a white picture.
- The line is drawn with borders, so forced-colours mode keeps it.
- On touch the pill is taller and the strip that takes a drag is wider than on a mouse. The pill stays whole inside the picture, so near an edge it sits off-centre from the line.
- The mockup uses the frame width as its touch flag. The built page uses `@media (pointer: coarse)`, which the mockup also carries.
- Pick: as drawn.

## 4. Keyboard, state `keys`

- The handle is one tab stop, `role="slider"`, with a value from 0 to 100 and a value text that names both options and their sides.
- Left and Right arrows move the line by a small step. With Shift, or Page Up and Page Down, by a larger step. Home and End go to an edge. Esc closes.
- Focus look: a dark ring around the pill with a gap of picture between, and a thicker line. The ring is an `outline`, so forced colours keep it.
- The footer hint names the keys while the handle has focus.
- Pick: as drawn.

## 5. Which side is which, state `labels`, focus `#wipe-sides`

- A bar above the picture holds the two option names. The left name sits over the picture's left edge, and the right name over its right edge, each with a chevron that points to its side. The bar follows the picture's edges, not the screen's, so on a wide screen with a narrow picture the names stay over the picture. The key letter in each name matches the letter on the handle.
- The footer has "Pick" for each side, at the same side.
- On a phone each name takes up to two lines before it is cut.
- Other choice (hide: `&names=line`): the names sit on the picture, at the top, one each side of the line, and ride with it. Gain: the name is next to what it names. Loss: it covers the top of the picture, and near an edge one name has no room (see `#s=end&names=line`).
- Pick: names in a bar.

## 6. Swap sides (hide: `&swap=off`), focus `#wipe-swap`

- A button between the two names exchanges the sides. The line stays where it is.
- Gain: you can put either option on the side you read first.
- Loss: one more control. With two options the line already reaches both edges, so swap shows nothing you cannot see by a drag. With more than two options, the name lists (item 7) swap too.
- Pick: drop it. Drawn because the brief asked for a judgement.

## 7. A question with more than two pictures: which two, state `labels`, focus `#wipe-which`

- Proposal: the view opens on the recommended option on the left and the next option with a picture on the right. With no recommended option, or one with no picture, it opens on the first two options with pictures.
- Each side's name is then a button that opens a list of all the question's options. Pick one to show it on that side.
- Picking the option that is on the other side swaps the sides.
- An option with no picture shows in the list, greyed, with "No picture, so it cannot be compared". It is never shown on a side.
- Gain: any two can be compared, and the list shows every option, so none is hidden. Loss: one more press to change a side.
- With two pictures the names are plain labels, not buttons.

## 8. An option with no picture, state `one-pic`

- Proposal: an option with no picture never takes a side.
- With fewer than two options that have a picture, there is no Compare button. The card's own "No picture for this option" state stays as the informed mockup draws it.
- With three or more options, an option with no picture shows in the which-two list as in item 7.
- Gain: the wipe never shows a blank half. Loss: an option with no picture cannot be seen against the others in the view.
- Pick: as proposed.

## 9. A picture wider than the screen, state `wide`

- On a phone the picture keeps the size it was drawn at when it was drawn wider than the phone. That is the floor the full-screen view's `partPlace` uses. A part wider than the screen opens at its left edge.
- A one-finger drag on the picture slides it sideways. A soft dark edge with a chevron marks each side that has more, and the hint says "Slide the picture sideways to see the rest".
- A phone picture on a phone fits the width, with no floor and no sideways slide.
- The line stays where it is on the screen while the picture slides, so whatever passes under it changes side.
- Other choice (hide: `&anchor=picture`): the line rides the picture and keeps the same place on it. Gain: the line marks one spot of the design. Loss: the line can slide off the screen, and the person has to find it again.
- Pick: the line stays on screen.

## 10. Sample label in the compare view

- The compare view covers the card, so the card's Sample badge is out of sight. The view header carries one "Sample" tag, as the informed full-screen view does. That is the only Sample label on that screen (ux-label-once).
- Gain: the person still knows the pictures are made up after the card is covered. Loss: one more Sample label in the product.
- Pick: keep the tag in the view header.
- Owner grant: yes. The owner's 16:12 pick puts Sample on the card. This keeps a second Sample in the full-screen views, which the pick did not name.

## 11. Pick from the compare view

- Each side has its own "Pick" button, at that side, in the footer. Pick closes the view and marks the option chosen on the card, as the full-screen view's Pick does.
- On a phone the two buttons share the footer row, in thumb reach.
- Gain: the person picks where they decided, with no trip back to the card. Loss: two filled buttons of equal weight; the view does not mark the recommended one.
- Pick: as drawn.

## 12. A picture that fails to load in the compare view (not drawn)

- Proposal: that side of the line shows the card's own failed state, in words, over a plain ground. The other side still shows its picture, and the line still moves.
- Its Pick button stays, because the option can still be picked from its words.
- Not drawn in this mockup: the informed mockup has no failed state yet to copy.
- Gain: one failed picture does not close the compare. Loss: half the view shows text, not a picture.
- Pick: as proposed.

Departs from: `docs/design/page-item-1121/page-mockup-crop-informed-1.html` `openCompare`. The side-by-side compare and the flip are not drawn. The owner's 16:14 pick replaces them with the wipe.
