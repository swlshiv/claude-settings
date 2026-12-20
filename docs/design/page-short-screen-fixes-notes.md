# Waiting page short screens: failed Send and Ask sheet focus (design notes, WIP)

WIP: stopped by the coordinator before any mockup or measurement. Nothing here is measured. Each figure is read
from the code, or quoted from a note. The mockup `page-short-screen-fixes.html` is not written yet.

Designer kind: informed. Screen: `skills/waiting-page/page.html` on origin/main at 91a427a67c.
Rulings that bind: decision `page-ask-sheet-bar` (the 40% limit, the 9.5rem floor at 500px high or less, the
ask receipt's first line and the newest send receipt kept in view).

## Defect 1: a failed Send pushes the Send row off a short screen (note `failed-send-runs-off-short`)

Cause, read from the code: on a failed Send, `renderBar` puts `state.barNote` ("Not saved (code) from No. N. Copy
the answers and paste them in chat.") in `#barStatus`, and `state.copyOffer` shows Copy answers. In `.brow` the
status is `flex: 1 1 0`, so beside Copy answers and Send it wraps to several lines. The bar's 9.5rem floor
(`@media (max-height: 500px)` near the `.bar` rules) has no room for the taller row.

Options to draw, each with a hide control:
1. Grow the floor: while the note shows, the floor rises by the note's extra height. Gain: nothing is cut.
   Loss: at 360x300 the bar takes about two thirds of the screen. Unmeasured.
2. Receipts give way: while the note shows, the send receipts go behind (as `.behind` does for the sheet).
   Gain: the floor holds. Loss: the newest send's Undo is out of view. This departs from the 13:56 CST Dec 19
   ruling, so it needs an owner grant.
3. Short words: at 500px high or less, the note is one line ("Not saved (denied) from No. N."). The rest of the
   sentence shows at the Copy answers press ("Copied. Paste it in chat." is already there). Gain: the row keeps
   52px, and the floor holds. Loss: the instruction moves to the press, and the test "a failed Send tells the
   owner to paste the copied answers in chat" expects the long words. Departs from: `sendAll` bar note wording.
Lean, not final: 3, with 1 as fallback where one line still wraps.

## Defect 2: the control that answers a press in the Ask sheet is out of view (note `ask-sheet-focus-out-of-view`)

Cause, read from `renderStack`: with the sheet at its end (`.tight`), the code only ever scrolls the form down
(`Math.max(0, r.top - top)`). When a Remove makes the last row taller, Undo remove at the row's top sits above
the form's top, and nothing scrolls it back. For Edit, `atEnd` is off on purpose, so the edit box grows under
the stuck button row.

Fix to draw: one rule for every press in the list. After the render, the focused control sits whole in the band
between the form's top and the stuck button row's top. Where it is taller than the band, its top line shows.
Option: the removed row shows one line, cut with an ellipsis, so a Remove never makes the row taller.
Lean: both.

## Left to do

- Measure the real page in each state at 360x300, 480x320, 667x300, 640x300 and 568x320, light and dark, with
  `shoot` (config mode, file baseUrl, a wait step on a done marker).
- Write the mockup: the real page in each frame, before and after, with the new CSS and the patched
  `renderStack`.
- Run the impeccable critique; write the report.
